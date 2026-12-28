"""Geometria dos gráficos dos painéis (apps/paineis/graficos.py): escalas, faixas, ordem e lacunas."""

from decimal import Decimal

import pytest

from apps.paineis import graficos


@pytest.mark.parametrize(
    ("maior", "esperado"),
    [(0, 5), (1, 5), (5, 5), (6, 10), (11, 20), (21, 25), (26, 50), (51, 100), (101, 200), (260, 500)],
)
def test_maximo_redondo(maior, esperado):
    assert graficos.maximo_redondo(maior) == esperado


def test_histograma_conta_por_faixa_e_inclui_o_100_na_ultima():
    g = graficos.histograma(["0", "9.9", "10", "69.5", "70", "100", None], referencia=70, titulo="t")
    quantidades = [f["quantidade"] for f in g["faixas"]]
    assert quantidades == [2, 1, 0, 0, 0, 0, 1, 1, 0, 1]
    assert g["n"] == 6  # o ausente ("-") não entra
    assert g["teto"] == 5
    assert g["marcas"] == [5, None, 0]
    assert g["faixas"][0]["rotulo"] == "0 a menos de 10"
    assert g["faixas"][-1]["rotulo"] == "90 a 100"
    primeira = g["faixas"][0]
    assert (primeira["x"], primeira["largura"]) == ("0.60", "8.80")  # folga de 1,2 entre colunas
    assert (primeira["y"], primeira["altura"]) == ("60.00", "40.00")  # 2 de 5 = 40% da altura
    assert g["rotulos_x"] == [0, 20, 40, 60, 80, 100]


def test_histograma_vazio_nao_divide_por_zero():
    g = graficos.histograma([], referencia=70, titulo="t")
    assert g["n"] == 0
    assert g["teto"] == 5
    assert {f["altura"] for f in g["faixas"]} == {"0.00"}


def test_barras_ordenam_do_maior_para_o_menor_e_marcam_abaixo_da_referencia():
    g = graficos.barras(
        [
            {"rotulo": "B", "valor": "65"},
            {"rotulo": "C", "valor": None},
            {"rotulo": "A", "valor": "80"},
            {"rotulo": "D", "valor": "80"},
            {"rotulo": "E", "valor": "120"},
        ],
        referencia=70,
        titulo="t",
    )
    assert [linha["rotulo"] for linha in g["linhas"]] == ["E", "A", "D", "B", "C"]
    e, a, _, b, c = g["linhas"]
    assert e["largura"] == "100.00"  # limitada à escala
    assert (a["valor_formatado"], a["abaixo"]) == ("80", False)
    assert (b["valor_formatado"], b["abaixo"]) == ("65", True)
    assert (c["largura"], c["valor_formatado"], c["abaixo"]) == (None, "–", False)


def test_barras_sem_ordenar_e_sem_referencia():
    g = graficos.barras(
        [{"rotulo": "2025", "valor": "50"}, {"rotulo": "2026", "valor": "90"}],
        referencia=None,
        titulo="t",
        ordenar=False,
    )
    assert [linha["rotulo"] for linha in g["linhas"]] == ["2025", "2026"]
    assert not any(linha["abaixo"] for linha in g["linhas"])


def test_segmentos_dividem_o_todo_com_folga_so_entre_partes_visiveis():
    g = graficos.segmentos(
        [
            {"rotulo": "a", "quantidade": 1, "classe": "1"},
            {"rotulo": "b", "quantidade": 0, "classe": "2"},
            {"rotulo": "c", "quantidade": 3, "classe": "3"},
        ],
        titulo="t",
    )
    a, b, c = g["partes"]
    assert g["total"] == 4
    assert (a["x"], a["largura"], a["percentual"]) == ("0.00", "24.70", "25")
    assert (b["largura"], b["percentual"]) == ("0.00", "0")
    assert (c["x"], c["largura"], c["percentual"]) == ("25.90", "74.10", "75")
    assert Decimal(c["x"]) + Decimal(c["largura"]) == 100


def test_segmentos_sem_alunos():
    g = graficos.segmentos([{"rotulo": "a", "quantidade": 0, "classe": "1"}], titulo="t")
    assert g["total"] == 0
    assert g["partes"][0]["percentual"] == "–"


def test_linhas_poem_os_pontos_no_centro_e_quebram_onde_falta_valor():
    g = graficos.linhas(
        [
            {"rotulo": "Estudante", "valores": ["60", None, "80", "90"], "classe": "1"},
            {"rotulo": "Turma", "valores": ["70", "70", "70", "70"], "classe": "2"},
        ],
        ["1º", "2º", "3º", "4º"],
        referencia=70,
        titulo="t",
    )
    estudante, turma = g["series"]
    assert [p["x"] for p in turma["pontos"]] == ["12.50", "37.50", "62.50", "87.50"]
    assert estudante["caminho"] == "M 12.50 40.00 M 62.50 20.00 L 87.50 10.00"
    assert estudante["valores_formatados"] == ["60", "–", "80", "90"]
    assert g["y_referencia"] == "30.00"
    assert g["legenda"] is True


def test_uma_serie_so_dispensa_a_legenda():
    g = graficos.linhas(
        [{"rotulo": "x", "valores": [None], "classe": "1"}], ["1º"], referencia=None, titulo="t"
    )
    assert g["legenda"] is False
    assert g["y_referencia"] is None
    assert g["series"][0]["caminho"] == ""


def test_caixa_do_resumo():
    resumo = {"n": 5, "minimo": "10", "q1": "40", "mediana": "55.5", "q3": "70", "maximo": "100"}
    c = graficos.caixa(resumo)
    assert (c["q1"], c["largura"], c["mediana"]) == ("40.00", "30.00", "55.50")
    assert c["descricao"] == "Mínima 10, 1º quartil 40, mediana 55,5, 3º quartil 70, máxima 100"
    assert graficos.caixa({"n": 0}) is None
    g = graficos.caixas([{"rotulo": "E1", "resumo": {"n": 0}}], referencia=70, titulo="t")
    assert g["linhas"] == [{"rotulo": "E1", "caixa": None}]
