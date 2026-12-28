"""Painel do estudante (ID 20), visto por professores e coordenação (não há perfil Aluno).

Por ano letivo: notas por bimestre e disciplina, frequência, situação projetada com o motivo, risco,
posição relativa à turma (percentual de colegas com média menor, sem nomes) e as recomendações.
Só entram os diários que a pessoa vê; a situação do ano junta esses componentes pelas regras dos
Arts. 89, 92 a 94 e avisa quando pode faltar algum.
"""

from collections import OrderedDict
from decimal import Decimal

from django.urls import reverse

from apps.academico.models import FotoEstudante
from apps.analytics.apresentacao import numero
from apps.contas import escopo
from apps.paineis import graficos
from apps.paineis.comum import (
    atualizado_em,
    classe_da_nota,
    com_versao_vigente,
    etiqueta_da_situacao,
    etiqueta_do_risco,
    legenda_das_faixas,
    regras_do_ano,
    situacao,
)
from dominio.analise.recomendacoes import CATALOGO
from dominio.estatistica import descritiva
from dominio.regras.situacao import situacao_do_estudante

NUMERO_DE_BIMESTRES = 4


def _media(valores) -> Decimal | None:
    presentes = [Decimal(v) for v in valores if v is not None]
    return sum(presentes) / len(presentes) if presentes else None


def _componente(diario, vigente, dados, aluno, p) -> dict:
    da_turma = [a["referencia"] for a in dados["alunos"] if a["conta"]]
    a_frente = descritiva.a_frente_de(aluno["referencia"], da_turma) if aluno["conta"] else None
    notas = list(aluno["notas"]) + [None] * (NUMERO_DE_BIMESTRES - len(aluno["notas"]))
    return {
        "diario": diario,
        "vigente": vigente,
        "corte": dados["corte"],
        "completo": dados["completo"],
        "cancelado": aluno["cancelado"],
        "notas": [
            {
                "valor": numero(n),
                "classe": classe_da_nota(n, p.faixas_desempenho),
                "depois_do_corte": k > dados["corte"],
            }
            for k, n in enumerate(notas, start=1)
        ],
        "notas_brutas": notas,
        "referencia": aluno["referencia"],
        "referencia_formatada": numero(aluno["referencia"]),
        "classe": classe_da_nota(aluno["referencia"], p.faixas_desempenho),
        "situacao": etiqueta_da_situacao(aluno["situacao"]),
        "frequencia": aluno["frequencia"],
        "presenca": None if not aluno["frequencia"] else numero(aluno["frequencia"]["presenca"], "-1"),
        "risco": etiqueta_do_risco(aluno["risco"]),
        "projecao": aluno["projecao"],
        "percentual_a_frente": a_frente,
        "a_frente_de": None if a_frente is None else numero(a_frente, "0"),
        "fora_das_comparacoes": aluno["fora_das_comparacoes"],
        "recomendacoes": aluno["recomendacoes"],
        "medias_da_turma": [c["resumo"]["media"] for c in dados["colunas"] if c["titulo"] != "MD"],
        "optativa": diario.disciplina.optativa,
        "situacao_do_dominio": situacao(aluno["situacao"]),
        "href": reverse("diarios:detalhe", args=[diario.pk]) + "?aba=indicadores#abas",
    }


def _recomendacoes(componentes) -> list[dict]:
    """As sugestões dos componentes do ano, sem repetir, das que mais aparecem para as que menos."""
    por_codigo: OrderedDict[str, list[str]] = OrderedDict()
    for c in componentes:
        for codigo in c["recomendacoes"]:
            por_codigo.setdefault(codigo, []).append(c["diario"].disciplina.nome)
    ordem = sorted(por_codigo.items(), key=lambda item: -len(item[1]))
    return [
        {
            "titulo": CATALOGO[codigo].titulo,
            "texto": CATALOGO[codigo].texto,
            "fundamento": CATALOGO[codigo].fundamento,
            "disciplinas": disciplinas,
        }
        for codigo, disciplinas in ordem
        if codigo in CATALOGO
    ]


def _ano(ano: int, componentes: list[dict], sem_notas: list, p) -> dict:
    ativos = [c for c in componentes if not c["cancelado"]]
    do_ano = situacao_do_estudante([(c["situacao_do_dominio"], c["optativa"]) for c in ativos], p)
    evolucao = graficos.linhas(
        [
            {
                "rotulo": "Média do estudante",
                "valores": [_media(c["notas_brutas"][k] for c in ativos) for k in range(NUMERO_DE_BIMESTRES)],
                "classe": "1",
            },
            {
                "rotulo": "Média das turmas",
                "valores": [
                    _media(c["medias_da_turma"][k] if k < len(c["medias_da_turma"]) else None for c in ativos)
                    for k in range(NUMERO_DE_BIMESTRES)
                ],
                "classe": "2",
            },
        ],
        [f"{k}º bim." for k in range(1, NUMERO_DE_BIMESTRES + 1)],
        referencia=p.rendimento_satisfatorio_minimo,
        titulo="Evolução nas disciplinas do ano",
    )
    media = _media(c["referencia"] for c in ativos)
    return {
        "ano": ano,
        "componentes": componentes,
        "sem_notas": sem_notas,
        "media_do_ano": media,
        "media": numero(media),
        "abaixo": sum(
            1
            for c in ativos
            if c["referencia"] is not None and Decimal(c["referencia"]) < p.rendimento_satisfatorio_minimo
        ),
        "situacao_do_ano": etiqueta_da_situacao(do_ano),
        "evolucao": evolucao,
        "por_disciplina": graficos.barras(
            [
                {"rotulo": c["diario"].disciplina.nome, "valor": c["referencia"], "href": c["href"]}
                for c in ativos
            ],
            referencia=p.rendimento_satisfatorio_minimo,
            titulo="Média em cada disciplina",
        ),
        "recomendacoes": _recomendacoes(ativos),
    }


def painel_do_estudante(usuario, estudante) -> dict:
    diarios = (
        escopo.diarios_visiveis(usuario)
        .filter(matriculas__estudante=estudante)
        .select_related("disciplina", "turma", "curso")
        .order_by("-ano_letivo", "disciplina__nome", "codigo")
    )
    trios = com_versao_vigente(diarios)
    por_ano: dict[int, dict] = OrderedDict()
    for diario, vigente, dados in trios:
        grupo = por_ano.setdefault(diario.ano_letivo, {"componentes": [], "sem_notas": []})
        aluno = None
        if dados is not None:
            aluno = next((a for a in dados["alunos"] if a["matricula"] == estudante.matricula), None)
        if aluno is None:
            grupo["sem_notas"].append(diario)
            continue
        grupo["componentes"].append(
            _componente(diario, vigente, dados, aluno, regras_do_ano(diario.ano_letivo))
        )

    anos = [_ano(ano, g["componentes"], g["sem_notas"], regras_do_ano(ano)) for ano, g in por_ano.items()]
    foto = FotoEstudante.objects.filter(matricula=estudante.matricula).first()
    medias_por_ano = [
        (a["ano"], _media(c["referencia"] for c in a["componentes"] if not c["cancelado"])) for a in anos
    ]
    medias_por_ano = [(ano, media) for ano, media in reversed(medias_por_ano) if media is not None]
    return {
        "estudante": estudante,
        "legenda": legenda_das_faixas(
            regras_do_ano(anos[0]["ano"]).faixas_desempenho
        ),  # sempre há um diário visível
        "foto": foto is not None and escopo.pode_ver_foto(usuario, foto),
        "anos": anos,
        "turmas": sorted(
            {d.turma for d, _, _ in trios if d.turma_id}, key=lambda t: (-t.ano_letivo, t.identificador)
        ),
        "so_os_seus": not usuario.eh_admin
        and any(not escopo.pode_gerenciar_curso(usuario, d.curso) for d, _, _ in trios),
        "atualizado_em": atualizado_em(v for _, v, _ in trios),
        "anos_a_anos": None
        if len(medias_por_ano) < 2
        else graficos.linhas(
            [{"rotulo": "Média do estudante", "valores": [m for _, m in medias_por_ano], "classe": "1"}],
            [str(ano) for ano, _ in medias_por_ano],
            referencia=regras_do_ano(medias_por_ano[-1][0]).rendimento_satisfatorio_minimo,
            titulo="Média do estudante em cada ano",
        ),
    }
