"""Prepara os indicadores guardados para a tela (números no formato brasileiro, etiquetas e ícones)."""

from decimal import Decimal

from django.template.defaultfilters import floatformat

from apps.analytics.indicadores import ROTULOS_DO_RESUMO
from dominio.analise.recomendacoes import CATALOGO

# Código da situação projetada → (estilo da etiqueta, ícone). A cor nunca vem sozinha: há texto e ícone.
ESTILOS = {
    "APROVADO": ("sucesso", "circle-check"),
    "APROVADO_NA_AVALIACAO_FINAL": ("sucesso", "circle-check"),
    "AVALIACAO_FINAL": ("aviso", "triangle-alert"),
    "AVALIACAO_FINAL_ABAIXO_DE_40": ("aviso", "triangle-alert"),
    "CONSELHO_4O_BIMESTRE": ("erro", "circle-alert"),
    "CONSELHO_FINAL": ("erro", "circle-alert"),
    "RISCO_DE_RETENCAO": ("erro", "circle-alert"),
    "EM_CURSO": ("neutra", "history"),
    "CANCELADO": ("neutra", "circle-x"),
}

MODAS_LISTADAS = 3  # acima disso, a lista de modas não ajuda a ler a turma

SUGESTOES_POR_ESTUDANTE = 3  # as mais urgentes; mais que isso polui a linha e dilui o foco

# Nível de risco → (estilo da etiqueta, ícone). Texto e ícone acompanham sempre a cor.
ESTILOS_DO_RISCO = {
    "CRITICO": ("erro", "circle-alert"),
    "ALTO": ("erro", "triangle-alert"),
    "MODERADO": ("aviso", "triangle-alert"),
    "ATENCAO": ("neutra", "info"),
    "ADEQUADO": ("sucesso", "circle-check"),
}


def numero(valor, casas: str = "-2") -> str:
    """ "82.75" → "82,75"; "70" → "70"; vazio → "–"."""
    if valor is None:
        return "–"
    texto = floatformat(Decimal(valor), casas)
    if "," in texto and casas.startswith("-"):
        texto = texto.rstrip("0").rstrip(",")  # 77,50 → 77,5 (sem zero sobrando)
    return texto


def _celula(chave: str, resumo: dict) -> str:
    valor = resumo.get(chave)
    if chave == "modas":
        if not valor:
            return "não há"
        if len(valor) > MODAS_LISTADAS:
            return f"{len(valor)} notas empatadas"
        return ", ".join(numero(v) for v in valor)
    if chave == "coeficiente_de_variacao":
        return numero(valor, "1")
    if chave == "homogeneidade":
        return valor or "–"
    if chave.startswith("percentual") and valor is not None:
        return f"{numero(valor, '-1')}%"
    return numero(valor)


def tabela_de_estatisticas(dados: dict) -> list[dict]:
    """Linhas (indicador) × colunas (etapas e MD), já formatadas."""
    return [
        {"rotulo": rotulo, "valores": [_celula(chave, coluna["resumo"]) for coluna in dados["colunas"]]}
        for chave, rotulo in ROTULOS_DO_RESUMO
    ]


def para_a_tela(dados: dict) -> dict:
    alunos = []
    for aluno in dados["alunos"]:
        estilo, icone = ESTILOS[aluno["situacao"]["codigo"]]
        alunos.append(
            aluno | {"estilo": estilo, "icone": icone, "referencia_formatada": numero(aluno["referencia"])}
        )
    alertas = [
        {
            "etapa": coluna["titulo"],
            "abaixo": coluna["conselho"]["abaixo"],
            "percentual": numero(coluna["conselho"]["percentual"], "-1"),
        }
        for coluna in dados["colunas"]
        if coluna["conselho"] and coluna["conselho"]["dispara"]
    ]
    return dados | {
        "estatisticas": tabela_de_estatisticas(dados),
        "alunos": alunos,
        "alertas_do_conselho": alertas,
        "faixas": [f | {"percentual_formatado": numero(f["percentual"], "-1")} for f in dados["faixas"]],
        "situacoes": [
            s | dict(zip(("estilo", "icone"), ESTILOS[s["codigo"]], strict=True)) for s in dados["situacoes"]
        ],
        "tem_fora_das_comparacoes": any(a["fora_das_comparacoes"] for a in alunos),
        "recuperacao_formatada": {
            nome: indice
            | {
                "percentual_formatado": numero(indice["percentual"], "-1"),
                "ganho": numero(indice["ganho_medio"], "-1"),
            }
            for nome, indice in dados["recuperacao"].items()
        },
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


def riscos_para_a_tela(dados: dict, estatistico: dict | None = None, *, nivel: str | None = None) -> dict:
    """Aba "Riscos e recomendações": estudantes do maior para o menor risco e as sugestões usadas.

    ``nivel`` (código de ``ESTILOS_DO_RISCO``) filtra a tabela a um nível só (ID 21: tabela filtrável)."""
    estudantes = []
    for aluno in dados["alunos"]:
        if aluno["risco"] is None:
            continue
        estilo, icone = ESTILOS_DO_RISCO[aluno["risco"]["codigo"]]
        estudantes.append(
            aluno
            | {
                "estilo_do_risco": estilo,
                "icone_do_risco": icone,
                "referencia_formatada": numero(aluno["referencia"]),
                "sugestoes": _sugestoes(aluno["recomendacoes"][:SUGESTOES_POR_ESTUDANTE]),
                "chance": (estatistico or {}).get("chances", {}).get(aluno["ordem"]),
            }
        )
    estudantes.sort(key=lambda a: (-a["risco"]["nivel"], Decimal(a["referencia"] or 0), a["ordem"]))
    usadas = dict.fromkeys(s["codigo"] for a in estudantes for s in a["sugestoes"])
    nivel = nivel if nivel in ESTILOS_DO_RISCO else None
    if nivel:
        em_risco, sem_risco = [a for a in estudantes if a["risco"]["codigo"] == nivel], []
    else:
        em_risco = [a for a in estudantes if a["risco"]["codigo"] != "ADEQUADO"]
        sem_risco = [a for a in estudantes if a["risco"]["codigo"] == "ADEQUADO"]
    return {
        "corte": dados["corte"],
        "completo": dados["completo"],
        "nivel": nivel,
        "em_risco": em_risco,
        "sem_risco": sem_risco,
        "niveis": [
            n | dict(zip(("estilo", "icone"), ESTILOS_DO_RISCO[n["codigo"]], strict=True))
            for n in dados["riscos"]
        ],
        "sugestoes_da_turma": _sugestoes(dados["recomendacoes_da_turma"]),
        "legenda": _sugestoes(usadas),
        "modelo": estatistico,
    }
