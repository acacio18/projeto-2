"""O resumo do ZAP precisa reprovar achado grave, relatório ausente e varredura que não entrou."""

import json

import pytest

from tests.apoio import resumo_zap


def _relatorio(pasta, nome, *riscos, uri="http://interno/usuarios/"):
    alertas = [
        {"riskcode": r, "name": "Achado", "pluginid": f"1000{r}", "count": "1", "instances": [{"uri": uri}]}
        for r in riscos
    ]
    caminho = pasta / f"{nome}.json"
    caminho.write_text(json.dumps({"site": [{"alerts": alertas}]}), encoding="utf-8")
    return str(caminho)


@pytest.mark.parametrize(("riscos", "codigo"), [("", 0), ("01", 0), ("2", 1), ("013", 1)])
def test_reprova_medio_e_alto(tmp_path, capsys, riscos, codigo):
    assert resumo_zap.principal([_relatorio(tmp_path, "visitante", *riscos)]) == codigo
    saida = capsys.readouterr().out
    assert saida.startswith("::error" if codigo else "::notice")
    assert ("nenhum achado" in saida) == (not riscos)


def test_achado_aceito_nao_reprova(tmp_path, monkeypatch):
    monkeypatch.setattr(resumo_zap, "ACEITOS", {("10002", "/usuarios/"): "motivo"})
    assert resumo_zap.principal([_relatorio(tmp_path, "visitante", "2")]) == 0
    assert resumo_zap.principal([_relatorio(tmp_path, "visitante", "2", uri="http://x/outra/")]) == 1
    assert resumo_zap.principal([_relatorio(tmp_path, "visitante", "3")]) == 1  # outra regra, mesmo endereço


def test_relatorio_ausente_e_varredura_que_nao_entrou(tmp_path, capsys):
    assert resumo_zap.principal([str(tmp_path / "nenhum.json")]) == 1
    fora = _relatorio(tmp_path, "administrador", "0", uri="http://interno/entrar/")
    assert resumo_zap.principal([fora]) == 1
    assert "a varredura não entrou" in capsys.readouterr().out
    assert resumo_zap.principal([_relatorio(tmp_path, "administrador", "0")]) == 0
