"""Gráficos do diário (ID 21) a partir dos indicadores guardados da versão (E4/E5): nada é recalculado."""

from django.urls import reverse

from apps.paineis import graficos


def classe_da_faixa(indice: int) -> str:
    """Cor da faixa de desempenho (há 4 cores; se o parâmetro PRC-06 mudar, as extras repetem a última)."""
    return f"faixa-{min(indice + 1, 4)}"


def graficos_do_diario(dados: dict, *, referencia: int) -> dict:
    contam = [a for a in dados["alunos"] if a["conta"]]
    etapas = [c for c in dados["colunas"] if c["titulo"] != "MD"]
    return {
        "histograma": graficos.histograma(
            [a["referencia"] for a in contam],
            referencia=referencia,
            titulo=f"Distribuição da {dados['referencia']}",
        ),
        "faixas": graficos.segmentos(
            [
                {
                    "rotulo": f["rotulo"],
                    "detalhe": f"{f['inicio']} a {f['fim']}"
                    if i == len(dados["faixas"]) - 1
                    else f"{f['inicio']} a menos de {f['fim']}",
                    "quantidade": f["quantidade"],
                    "classe": classe_da_faixa(i),
                }
                for i, f in enumerate(dados["faixas"])
            ],
            titulo="Faixas de desempenho",
        ),
        "caixas": graficos.caixas(
            [{"rotulo": c["titulo"], "resumo": c["resumo"]} for c in dados["colunas"]],
            referencia=referencia,
            titulo="Dispersão das notas por etapa",
        ),
        "evolucao": graficos.linhas(
            [
                {"rotulo": "Média", "valores": [c["resumo"]["media"] for c in etapas], "classe": "1"},
                {"rotulo": "Mediana", "valores": [c["resumo"]["mediana"] for c in etapas], "classe": "2"},
            ],
            [c["titulo"] for c in etapas],
            referencia=referencia,
            titulo="Evolução da turma por bimestre",
        ),
        "ranking": graficos.barras(
            [
                {
                    "rotulo": a["nome"],
                    "valor": a["referencia"],
                    "posicao": a["posicao"],
                    "href": reverse("paineis:estudante", args=[a["matricula"]]),
                }
                for a in contam
                if a["referencia"] is not None
            ],
            referencia=referencia,
            titulo=f"Ranking pela {dados['referencia']}",
        ),
    }
