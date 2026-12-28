"""Painel da turma (ID 21): todas as disciplinas da turma que a pessoa vê, lado a lado.

Para o Conselho de Classe: médias por disciplina, alertas do Art. 64, um mapa estudante × disciplina e
a situação do ano de cada estudante, juntando os componentes pelas regras dos Arts. 89, 92 a 94
(``dominio.regras.situacao.situacao_do_estudante``). O professor vê só os próprios diários da turma, e a
situação do ano usa só os componentes visíveis (a tela avisa).
"""

from decimal import Decimal

from django.urls import reverse

from apps.analytics.apresentacao import numero
from apps.contas import escopo
from apps.paineis import graficos
from apps.paineis.comum import (
    NIVEIS_DE_RISCO_ALTO,
    atualizado_em,
    classe_da_nota,
    com_versao_vigente,
    etiqueta_da_situacao,
    etiqueta_do_risco,
    legenda_das_faixas,
    ordem_alfabetica,
    regras_do_ano,
    situacao,
)
from dominio.estatistica import descritiva
from dominio.regras.situacao import situacao_do_estudante


def _coluna(diario, vigente, dados, p) -> dict:
    coluna = {"diario": diario, "vigente": vigente, "tem_notas": dados is not None}
    if dados is None:
        return coluna
    referencias = [a["referencia"] for a in dados["alunos"] if a["conta"]]
    resumo = descritiva.resumir(
        referencias, satisfatorio=p.rendimento_satisfatorio_minimo, critico=p.media_minima_avaliacao_final
    )
    alertas = [c["titulo"] for c in dados["colunas"] if c["conselho"] and c["conselho"]["dispara"]]
    em_risco = sum(1 for a in dados["alunos"] if a["risco"] and a["risco"]["codigo"] in NIVEIS_DE_RISCO_ALTO)
    return coluna | {
        "corte": dados["corte"],
        "completo": dados["completo"],
        "media": resumo.media,
        "media_formatada": numero(resumo.media),
        "percentual_satisfatorio": resumo.percentual_satisfatorio,
        "satisfatorio": numero(resumo.percentual_satisfatorio, "-1"),
        "alertas": alertas,
        "em_risco": em_risco,
        "n": resumo.n,
    }


def painel_da_turma(usuario, turma) -> dict:
    p = regras_do_ano(turma.ano_letivo)
    diarios = (
        escopo.diarios_visiveis(usuario)
        .filter(turma=turma)
        .select_related("disciplina", "professor")
        .order_by("disciplina__nome", "codigo")
    )
    trios = com_versao_vigente(diarios)
    colunas = [_coluna(d, v, dados, p) for d, v, dados in trios]
    estudantes: dict[str, dict] = {}
    for indice, (diario, _, dados) in enumerate(trios):
        if dados is None:
            continue
        for aluno in dados["alunos"]:
            if aluno["cancelado"]:
                continue
            linha = estudantes.setdefault(
                aluno["matricula"],
                {"matricula": aluno["matricula"], "nome": aluno["nome"], "celulas": {}, "situacoes": []},
            )
            linha["celulas"][indice] = {
                "referencia": aluno["referencia"],
                "valor": numero(aluno["referencia"]),
                "abaixo": aluno["referencia"] is not None
                and Decimal(aluno["referencia"]) < p.rendimento_satisfatorio_minimo,
                "classe": classe_da_nota(aluno["referencia"], p.faixas_desempenho),
                "situacao": aluno["situacao"]["rotulo"],
                "risco": etiqueta_do_risco(aluno["risco"]),
            }
            linha["situacoes"].append((situacao(aluno["situacao"]), diario.disciplina.optativa))

    linhas = []
    for linha in estudantes.values():
        celulas = [linha["celulas"].get(i) for i in range(len(colunas))]
        presentes = [c for c in celulas if c]
        do_ano = situacao_do_estudante(linha["situacoes"], p)
        linhas.append(
            {
                "matricula": linha["matricula"],
                "nome": linha["nome"],
                "href": reverse("paineis:estudante", args=[linha["matricula"]]),
                "celulas": celulas,
                "abaixo": sum(c["abaixo"] for c in presentes),
                "em_risco": sum(
                    bool(c["risco"]) and c["risco"]["codigo"] in NIVEIS_DE_RISCO_ALTO for c in presentes
                ),
                "situacao_do_ano": etiqueta_da_situacao(do_ano),
            }
        )
    linhas.sort(key=lambda linha: (-linha["abaixo"], -linha["em_risco"], ordem_alfabetica(linha["nome"])))

    com_notas = [c for c in colunas if c["tem_notas"]]
    return {
        "turma": turma,
        "colunas": colunas,
        "linhas": linhas,
        "referencia": p.rendimento_satisfatorio_minimo,
        "legenda": legenda_das_faixas(p.faixas_desempenho),
        "so_os_seus": not escopo.pode_gerenciar_curso(usuario, turma.curso),
        "atualizado_em": atualizado_em(v for _, v, _ in trios),
        "resumo": {
            "estudantes": len(linhas),
            "disciplinas": len(colunas),
            "com_notas": len(com_notas),
            "com_alerta": sum(1 for c in com_notas if c["alertas"]),
            "com_componente_abaixo": sum(1 for linha in linhas if linha["abaixo"]),
            "em_risco": sum(1 for linha in linhas if linha["em_risco"]),
        },
        "grafico_medias": graficos.barras(
            [
                {
                    "rotulo": c["diario"].disciplina.nome,
                    "valor": c["media"],
                    "detalhe": f"até o {c['corte']}º bim." if not c["completo"] else "MD",
                    "href": reverse("diarios:detalhe", args=[c["diario"].pk]) + "?aba=indicadores#abas",
                }
                for c in com_notas
            ],
            referencia=p.rendimento_satisfatorio_minimo,
            titulo="Média da turma em cada disciplina",
        ),
    }
