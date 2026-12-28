"""Cores dos gráficos (E6): as contas do validador da skill de visualização de dados, nos dois temas."""

import pytest

from tests.apoio import paleta
from tests.paineis.test_contraste import CLARO, ESCURO, _resolver

SUPERFICIE = "--cor-superficie"
SERIES = ["--cor-serie-1", "--cor-serie-2"]
FAIXAS = ["--cor-faixa-1", "--cor-faixa-2", "--cor-faixa-3", "--cor-faixa-4"]


def _cores(tokens, nomes):
    return [_resolver(tokens, f"var({nome})") for nome in nomes]


@pytest.mark.parametrize(("modo", "tokens"), [("claro", CLARO), ("escuro", ESCURO)])
def test_series_passam_em_todas_as_verificacoes(modo, tokens):
    superficie = _resolver(tokens, f"var({SUPERFICIE})")
    assert paleta.problemas_das_series(_cores(tokens, SERIES), modo=modo, superficie=superficie) == []


@pytest.mark.parametrize("tokens", [CLARO, ESCURO])
def test_faixas_vizinhas_se_distinguem_com_e_sem_daltonismo(tokens):
    """As faixas são ordenadas (crítica → excelente), então só os vizinhos precisam se distinguir. O
    contraste com o fundo pode ficar abaixo de 3:1 porque a legenda traz nome, quantidade e percentual."""
    cores = _cores(tokens, FAIXAS)
    for c1, c2 in zip(cores, cores[1:], strict=False):
        assert (
            min(paleta.distancia(c1, c2, "protan"), paleta.distancia(c1, c2, "deutan"))
            >= paleta.DALTONISMO_ALVO
        )
        assert paleta.distancia(c1, c2) >= paleta.VISAO_NORMAL_PISO


def test_as_contas_conferem_com_valores_conhecidos():
    assert paleta.contraste("#000000", "#ffffff") == pytest.approx(21)
    assert paleta.luminosidade("#ffffff") == pytest.approx(1, abs=1e-6)
    assert paleta.croma("#808080") == pytest.approx(0, abs=1e-6)
    assert paleta.distancia("#048428", "#048428", "protan") == 0
    falhas = paleta.problemas_das_series(["#f6b0a9", "#f6b0a8"], modo="claro", superficie="#ffffff")
    assert len(falhas) == 8  # 2 fora da faixa, 2 sem croma, iguais com e sem daltonismo, 2 sem contraste
