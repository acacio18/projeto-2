"""Endereço com lixo nunca vira erro 500 (achado do OWASP ZAP na E10): toda tela e toda consulta da API.

As telas e o cenário são os da matriz de acesso; uma tela nova já entra aqui sozinha. Os parâmetros também
não são uma lista escrita à mão: o teste abre cada tela e anota quais ela procura no endereço.
"""

import pytest
from django.http import QueryDict
from django.urls import get_resolver, reverse
from django.utils.datastructures import MultiValueDict

from apps.ops.enderecos import numero_inteiro
from tests.test_matriz_de_acesso import TELAS, _cenario_pronto, cenario  # noqa: F401

LIXO = {
    "texto": "abc",
    "algarismo que não é número": "²",
    "algarismos de outra escrita": "٣",
    "negativo": "-1",
    "maior que o banco aceita": "9" * 30,
    "maior que o Python converte": "9" * 5000,
    "caractere nulo": "\x00",
    "injeção": "1' OR '1'='1",
    "vazio": "",
}
DA_API = ("cursos", "turmas", "disciplinas", "diarios", "estudantes", "importacoes")
DO_DIARIO_NA_API = ("versoes", "notas", "indicadores", "riscos")


def _enderecos(cenario) -> dict[str, str]:  # noqa: F811
    telas = {r: reverse(r, args=[cenario[a] for a in quais]) for r, (quais, _) in TELAS.items()}
    listas = {f"api:{nome}": reverse(f"api:{nome}-list") for nome in DA_API}
    diario = {
        f"api:diarios-{nome}": reverse(f"api:diarios-{nome}", args=[cenario["diario"]])
        for nome in DO_DIARIO_NA_API
    }
    return telas | listas | diario


def _que_a_tela_le(client, endereco, valido, monkeypatch) -> set[str]:
    """Os parâmetros procurados no endereço, inclusive os que só importam quando há outro ("modo")."""
    procurados = set()

    def anotar(metodo):
        original = getattr(MultiValueDict, metodo)

        def espiao(self, nome, *args, **kwargs):
            if isinstance(self, QueryDict):
                procurados.add(nome)
            return original(self, nome, *args, **kwargs)

        return espiao

    with monkeypatch.context() as troca:
        for metodo in ("__contains__", "__getitem__", "get", "getlist"):
            troca.setattr(MultiValueDict, metodo, anotar(metodo))
        antes = None
        while procurados != antes:
            antes = set(procurados)
            client.get(endereco, {"nada": "1"} | dict.fromkeys(antes, valido))
    return {p for p in procurados if isinstance(p, str)} - {"nada"}


def test_parametros_com_lixo(client, cenario, monkeypatch):  # noqa: F811
    # Sem o limite de requisições, que responderia 429 antes de a tela ler o parâmetro.
    monkeypatch.setattr("rest_framework.throttling.SimpleRateThrottle.allow_request", lambda *a: True)
    client.force_login(cenario["pessoas"]["admin"])
    client.raise_request_exception = False
    lidos, quebradas = {}, []
    for tela, endereco in _enderecos(cenario).items():
        lidos[tela] = _que_a_tela_le(client, endereco, cenario["diario"], monkeypatch)
        for parametro in lidos[tela]:
            for caso, valor in LIXO.items():
                if client.get(endereco, {parametro: valor}).status_code >= 500:
                    quebradas.append(f"{tela}?{parametro} ({caso})")
    assert quebradas == []
    # A descoberta funciona: alguns dos parâmetros que se sabe que existem.
    assert {"base", "modo", "diarios"} <= lidos["diarios:comparar"]
    assert {"q", "ano", "turma", "bimestre", "pagina"} <= lidos["diarios:lista"]
    assert {"aba", "importacao"} <= lidos["diarios:detalhe"]
    assert {"de", "para"} <= lidos["paineis:historico"]
    assert "importacao" in lidos["relatorios:diario"]
    assert "ano" in lidos["painel"]
    assert "curso" in lidos["cadastros:turma_nova"]
    assert {"curso", "ano_letivo"} <= lidos["api:turmas"]
    assert "versao" in lidos["api:diarios-notas"]


@pytest.mark.parametrize("valor", ["abc", "²", "9" * 30, "9" * 5000, "%00", "1'"])
def test_caminho_com_lixo(client, cenario, valor):  # noqa: F811
    client.force_login(cenario["pessoas"]["admin"])
    client.raise_request_exception = False
    enderecos = [
        (reverse(rota, args=[cenario[a] for a in quais]), str(cenario[quais[0]]))
        for rota, (quais, _) in TELAS.items()
        if quais
    ]
    enderecos.append((f"/api/v1/estudantes/{cenario['matricula']}/", cenario["matricula"]))
    enderecos.append((f"/api/v1/diarios/{cenario['diario']}/notas/", str(cenario["diario"])))
    respostas = {e: client.get(e.replace(verdadeiro, valor)).status_code for e, verdadeiro in enderecos}
    assert {e: codigo for e, codigo in respostas.items() if codigo >= 500} == {}


def test_toda_rota_com_matricula_usa_o_formato_dela():
    """``<str:...>`` aceita o caractere nulo, que o PostgreSQL recusa com erro."""

    def rotas(resolvedor):
        for item in resolvedor.url_patterns:
            if hasattr(item, "url_patterns"):
                yield from rotas(item)
            else:
                yield str(item.pattern)

    todas = list(rotas(get_resolver()))
    assert any("<matricula:" in rota for rota in todas)
    assert [rota for rota in todas if "<str:" in rota] == []


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [("12", 12), ("007", 7), (5, 5), ("9" * 18, int("9" * 18)), (None, None), ("", None), ("²", None)]
    + [("٣", None), ("-1", None), (" 1", None), ("1.0", None), ("9" * 19, None), ("\x00", None)],
)
def test_numero_inteiro(texto, esperado):
    assert numero_inteiro(texto) == esperado
