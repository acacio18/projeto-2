"""O conjunto de dados de um relatório (E7): a fonte única dos 4 formatos (PDF, Excel, CSV e JSON).

Há um conjunto por escopo: um diário, uma turma ou um estudante. Cada um é montado a partir do que o
painel correspondente já mostra (E4 a E6), por isso os números são os da tela: nada é recalculado, e o
arredondamento é o mesmo (2 casas nas notas, 1 nos percentuais, meio para cima). ``dados`` só tem tipos
do JSON e é o próprio arquivo JSON exportado (esquema em ``esquemas/relatorio-v1.schema.json``); os
outros formatos leem dele. ``graficos`` leva a geometria dos gráficos da tela para o PDF.

Quem chama já conferiu o escopo do objeto; dentro dele, os painéis filtram os diários que a pessoa vê.
"""

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

from django.utils import timezone
from django.utils.text import slugify

from apps.analytics import parametros
from apps.analytics.indicadores import ROTULOS_DO_RESUMO, VERSAO_DO_CALCULO
from apps.analytics.servicos import indicadores_da_versao
from apps.paineis import estudante as painel_estudante
from apps.paineis import turma as painel_turma
from apps.paineis.comum import classe_da_nota, regras_do_ano
from apps.paineis.diario import graficos_do_diario
from dominio.analise.recomendacoes import CATALOGO
from dominio.estatistica import descritiva

ESQUEMA = "suap-v2/relatorio"
VERSAO_DO_ESQUEMA = 1

AVISO = (
    "Situação, risco, posição, projeção e sugestões são estimativas de apoio pedagógico. Não substituem as "
    "notas oficiais do SUAP nem as decisões do Conselho de Classe."
)

# Casas decimais de cada estatística na tela (apresentacao._celula); o resto usa 2.
CASAS = {"coeficiente_de_variacao": 1, "percentual_satisfatorio": 1, "percentual_critico": 1}
INTEIROS = {"n", "ausentes"}


@dataclass(frozen=True)
class Conjunto:
    dados: dict
    nome: str  # base do nome do arquivo, sem dado pessoal
    graficos: dict = field(default_factory=dict)

    @property
    def tipo(self) -> str:
        return self.dados["tipo"]

    @property
    def fontes(self) -> list[dict]:
        return self.dados["fontes"]


def arredondar(valor, casas: int = 2) -> int | float | None:
    """O número como aparece na tela, em tipo numérico: "82.756" → 82.76; "70.00" → 70."""
    if valor is None:
        return None
    exato = Decimal(valor).quantize(Decimal(1).scaleb(-casas), rounding=ROUND_HALF_UP)
    return int(exato) if exato == exato.to_integral_value() else float(exato)


def _momento(valor) -> str | None:
    return None if valor is None else timezone.localtime(valor).isoformat(timespec="seconds")


def _regras(ano: int) -> dict:
    p = regras_do_ano(ano)
    return {
        "ano_letivo": ano,
        "versao_do_calculo": VERSAO_DO_CALCULO,
        "assinatura": parametros.assinatura(p),
        "rendimento_satisfatorio_minimo": p.rendimento_satisfatorio_minimo,
        "media_minima_avaliacao_final": p.media_minima_avaliacao_final,
        "frequencia_minima_percentual": p.frequencia_minima_percentual,
        "alerta_do_conselho_percentual": p.alerta_conselho_percentual,
        "faixas_de_desempenho": list(p.faixas_desempenho),
        "parametros_provisorios": sorted(p.pendentes),
    }


def _fonte(diario, versao) -> dict:
    return {
        "diario": diario.codigo,
        "disciplina": diario.disciplina.nome,
        "ano_letivo": diario.ano_letivo,
        "versao": versao.numero_versao,
        "bimestre_corte": versao.bimestre_corte,
        "confirmada_em": _momento(versao.confirmada_em),
        "sha256_do_boletim": versao.sha256,
    }


def _comum(tipo: str, *, por, em, anos, fontes) -> dict:
    return {
        "esquema": ESQUEMA,
        "versao_do_esquema": VERSAO_DO_ESQUEMA,
        "tipo": tipo,
        "gerado_em": _momento(em),
        "gerado_por": por.nome,
        "aviso": AVISO,
        "regras": [_regras(ano) for ano in anos],
        "fontes": fontes,
    }


def _situacao(s: dict) -> dict:
    return {
        "codigo": s["codigo"],
        "rotulo": s["rotulo"],
        "motivo": s["motivo"],
        "artigos": list(s["artigos"]),
    }


def _risco(risco: dict | None) -> dict | None:
    if risco is None:
        return None
    return {
        "codigo": risco["codigo"],
        "rotulo": risco["rotulo"],
        "motivos": [m["texto"] for m in risco["motivos"]],
    }


def _frequencia(f: dict | None) -> dict | None:
    if f is None:
        return None
    return {
        "presenca_percentual": arredondar(f["presenca"], 1),
        "faltas": f["faltas"],
        "faltas_ate_o_limite": f["faltas_restantes"],
        "acima_do_limite": f["abaixo_do_minimo"],
    }


def _sugestoes(codigos) -> list[dict]:
    return [
        {
            "codigo": c,
            "titulo": CATALOGO[c].titulo,
            "texto": CATALOGO[c].texto,
            "fundamento": CATALOGO[c].fundamento,
        }
        for c in codigos
        if c in CATALOGO
    ]


# --- Diário -----------------------------------------------------------------------------------------


def _estatisticas(coluna: dict) -> dict:
    resumo = coluna["resumo"]
    valores = {}
    for chave, _ in ROTULOS_DO_RESUMO:
        if chave == "modas":
            valores[chave] = [arredondar(v) for v in resumo[chave]]
        elif chave == "homogeneidade" or chave in INTEIROS:
            valores[chave] = resumo[chave]
        else:
            valores[chave] = arredondar(resumo[chave], CASAS.get(chave, 2))
    conselho = coluna["conselho"]
    return (
        {"etapa": coluna["titulo"]}
        | valores
        | {
            "alerta_do_conselho": None
            if conselho is None
            else {
                "abaixo": conselho["abaixo"],
                "percentual": arredondar(conselho["percentual"], 1),
                "dispara": conselho["dispara"],
            }
        }
    )


def _resumo_da_media(dados: dict, p) -> dict:
    """A média usada na análise (MD ou a média até o corte), como no painel da turma."""
    resumo = descritiva.resumir(
        [a["referencia"] for a in dados["alunos"] if a["conta"]],
        satisfatorio=p.rendimento_satisfatorio_minimo,
        critico=p.media_minima_avaliacao_final,
    )
    return {
        "n": resumo.n,
        "media": arredondar(resumo.media),
        "mediana": arredondar(resumo.mediana),
        "percentual_satisfatorio": arredondar(resumo.percentual_satisfatorio, 1),
        "percentual_critico": arredondar(resumo.percentual_critico, 1),
    }


def _estudante_do_diario(aluno: dict, limites) -> dict:
    return {
        "ordem": aluno["ordem"],
        "matricula": aluno["matricula"],
        "nome": aluno["nome"],
        "cancelado": aluno["cancelado"],
        "notas": [arredondar(n) for n in aluno["notas"]],
        "media": arredondar(aluno["referencia"]),
        "faixa": classe_da_nota(aluno["referencia"], limites),
        "situacao_estimada": _situacao(aluno["situacao"]),
        "frequencia": _frequencia(aluno["frequencia"]),
        "risco_estimado": _risco(aluno["risco"]),
        "projecao": None if aluno["projecao"] is None else aluno["projecao"]["texto"],
        "posicao": aluno["posicao"],
        "sugestoes": _sugestoes(aluno["recomendacoes"]),
    }


def do_diario(usuario, diario, versao, *, em=None) -> Conjunto:
    """O relatório de uma versão confirmada do diário (a vigente ou uma anterior)."""
    dados = indicadores_da_versao(versao)
    p = regras_do_ano(diario.ano_letivo)
    em = em or timezone.now()
    recuperacao = {
        nome: {
            "casos": indice["casos"],
            "recuperados": indice["recuperados"],
            "percentual": arredondar(indice["percentual"], 1),
            "ganho_medio": arredondar(indice["ganho_medio"], 1),
        }
        for nome, indice in dados["recuperacao"].items()
    }
    comum = _comum("diario", por=usuario, em=em, anos=[diario.ano_letivo], fontes=[_fonte(diario, versao)])
    return Conjunto(
        dados=comum
        | {
            "diario": {
                "codigo": diario.codigo,
                "disciplina": diario.disciplina.nome,
                "codigo_da_disciplina": diario.disciplina.codigo,
                "curso": diario.curso.nome,
                "turma": diario.turma.identificador if diario.turma else None,
                "professor": diario.professor.nome if diario.professor else None,
                "ano_letivo": diario.ano_letivo,
                "periodo_letivo": diario.periodo_letivo,
                "bimestre_corte": dados["corte"],
                "ano_completo": dados["completo"],
                "media_usada": dados["referencia"],
                "versao_vigente": versao.vigente,
                "aulas_dadas": dados["aulas"]["dadas"],
                "aulas_previstas": dados["aulas"]["previstas"],
                # Só a quantidade: quem foi marcado (Art. 72) não é identificado no arquivo.
                "fora_das_comparacoes": sum(a["fora_das_comparacoes"] for a in dados["alunos"]),
            },
            "resumo_da_media": _resumo_da_media(dados, p),
            "estatisticas": [_estatisticas(c) for c in dados["colunas"]],
            "faixas": [
                {
                    "rotulo": f["rotulo"],
                    "inicio": f["inicio"],
                    "fim": f["fim"],
                    "quantidade": f["quantidade"],
                    "percentual": arredondar(f["percentual"], 1),
                }
                for f in dados["faixas"]
            ],
            "situacoes": dados["situacoes"],
            "riscos": [{c: r[c] for c in ("codigo", "rotulo", "quantidade")} for r in dados["riscos"]],
            "recuperacao": recuperacao,
            "sugestoes_da_turma": _sugestoes(dados["recomendacoes_da_turma"]),
            "estudantes": [_estudante_do_diario(a, p.faixas_desempenho) for a in dados["alunos"]],
        },
        graficos=graficos_do_diario(dados, referencia=p.rendimento_satisfatorio_minimo),
        nome=f"diario-{slugify(diario.codigo)}-{diario.ano_letivo}-versao-{versao.numero_versao}",
    )


# --- Turma ------------------------------------------------------------------------------------------


def da_turma(usuario, turma, *, em=None) -> Conjunto:
    painel = painel_turma.painel_da_turma(usuario, turma)
    em = em or timezone.now()
    com_notas = [(i, c) for i, c in enumerate(painel["colunas"]) if c["tem_notas"]]
    disciplinas = []
    for coluna in painel["colunas"]:
        diario = coluna["diario"]
        disciplinas.append(
            {
                "diario": diario.codigo,
                "disciplina": diario.disciplina.nome,
                "professor": diario.professor.nome if diario.professor else None,
                "com_notas": coluna["tem_notas"],
                "bimestre_corte": coluna.get("corte"),
                "ano_completo": coluna.get("completo"),
                "estudantes_com_media": coluna.get("n"),
                "media": arredondar(coluna.get("media")),
                "percentual_satisfatorio": arredondar(coluna.get("percentual_satisfatorio"), 1),
                "alertas_do_conselho": coluna.get("alertas", []),
                "em_risco": coluna.get("em_risco"),
            }
        )
    estudantes = [
        {
            "matricula": linha["matricula"],
            "nome": linha["nome"],
            "medias_abaixo": linha["abaixo"],
            "disciplinas_em_risco": linha["em_risco"],
            "situacao_do_ano_estimada": _situacao(linha["situacao_do_ano"]),
            "disciplinas": [
                {
                    "diario": coluna["diario"].codigo,
                    "disciplina": coluna["diario"].disciplina.nome,
                    "media": arredondar(linha["celulas"][i]["referencia"]),
                    "faixa": linha["celulas"][i]["classe"],
                    "situacao_estimada": linha["celulas"][i]["situacao"],
                    "risco_estimado": linha["celulas"][i]["risco"]["rotulo"]
                    if linha["celulas"][i]["risco"]
                    else None,
                }
                for i, coluna in com_notas
                if linha["celulas"][i]
            ],
        }
        for linha in painel["linhas"]
    ]
    fontes = [_fonte(c["diario"], c["vigente"]) for _, c in com_notas]
    return Conjunto(
        dados=_comum("turma", por=usuario, em=em, anos=[turma.ano_letivo], fontes=fontes)
        | {
            "turma": {
                "identificador": turma.identificador,
                "curso": turma.curso.nome,
                "serie": turma.serie,
                "ano_letivo": turma.ano_letivo,
                "visao_parcial": painel["so_os_seus"],
            },
            "resumo": {
                "estudantes": painel["resumo"]["estudantes"],
                "disciplinas": painel["resumo"]["disciplinas"],
                "disciplinas_com_notas": painel["resumo"]["com_notas"],
                "disciplinas_com_alerta_do_conselho": painel["resumo"]["com_alerta"],
                "estudantes_com_media_abaixo": painel["resumo"]["com_componente_abaixo"],
                "estudantes_em_risco": painel["resumo"]["em_risco"],
            },
            "disciplinas": disciplinas,
            "estudantes": estudantes,
        },
        graficos={"medias": painel["grafico_medias"]},
        nome=f"turma-{slugify(turma.identificador.replace('.', '-'))}-{turma.ano_letivo}",
    )


# --- Estudante --------------------------------------------------------------------------------------


def _componente(c: dict) -> dict:
    return {
        "diario": c["diario"].codigo,
        "disciplina": c["diario"].disciplina.nome,
        "versao": c["vigente"].numero_versao,
        "bimestre_corte": c["corte"],
        "ano_completo": c["completo"],
        "cancelado": c["cancelado"],
        "notas": [arredondar(n) for n in c["notas_brutas"]],
        "media": arredondar(c["referencia"]),
        "faixa": c["classe"],
        "situacao_estimada": _situacao(c["situacao"]),
        "frequencia": _frequencia(c["frequencia"]),
        "risco_estimado": _risco(c["risco"]),
        "projecao": c["projecao"]["texto"] if c["projecao"] else None,
        "a_frente_de_percentual": arredondar(c["percentual_a_frente"], 0),
    }


def do_estudante(usuario, estudante, *, em=None) -> Conjunto:
    """Todos os anos do estudante nos diários que a pessoa vê, sem dados de nenhum colega."""
    painel = painel_estudante.painel_do_estudante(usuario, estudante)
    em = em or timezone.now()
    anos, fontes, graficos = [], [], {"por_ano": painel["anos_a_anos"], "anos": {}}
    for a in painel["anos"]:
        do_aluno, das_turmas = a["evolucao"]["series"]
        fontes += [_fonte(c["diario"], c["vigente"]) for c in a["componentes"]]
        graficos["anos"][a["ano"]] = {"evolucao": a["evolucao"], "por_disciplina": a["por_disciplina"]}
        anos.append(
            {
                "ano_letivo": a["ano"],
                "media": arredondar(a["media_do_ano"]),
                "disciplinas_abaixo": a["abaixo"],
                "situacao_do_ano_estimada": _situacao(a["situacao_do_ano"]),
                "disciplinas": [_componente(c) for c in a["componentes"]],
                "disciplinas_sem_notas": [
                    {"diario": d.codigo, "disciplina": d.disciplina.nome} for d in a["sem_notas"]
                ],
                "evolucao": {
                    "estudante": [arredondar(v) for v in do_aluno["valores"]],
                    "turmas": [arredondar(v) for v in das_turmas["valores"]],
                },
                "sugestoes": [
                    {chave: s[chave] for chave in ("titulo", "texto", "fundamento")}
                    | {"disciplinas": s["disciplinas"]}
                    for s in a["recomendacoes"]
                ],
            }
        )
    return Conjunto(
        dados=_comum("estudante", por=usuario, em=em, anos=[a["ano_letivo"] for a in anos], fontes=fontes)
        | {
            "estudante": {
                "matricula": estudante.matricula,
                "nome": estudante.nome,
                "turmas": [
                    {"identificador": t.identificador, "ano_letivo": t.ano_letivo} for t in painel["turmas"]
                ],
                "visao_parcial": painel["so_os_seus"],
            },
            "anos": anos,
        },
        graficos=graficos,
        nome=f"estudante-{estudante.pk}",  # nem o nome nem a matrícula: são dados pessoais
    )
