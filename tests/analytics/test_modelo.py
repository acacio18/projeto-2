"""Modelo estatístico opcional (ID 25, camada b): desligado por padrão, treinado com anos anteriores."""

import pytest
from django.urls import reverse

from apps.analytics import modelo, servicos
from apps.importacao import servicos as versoes
from tests.apoio import boletins_simulados as simulados
from tests.apoio.fabricas import ProfessorFactory

pytestmark = pytest.mark.django_db


def _versao(professor, dados, ano, corte, sha, confirmar=True):
    dados = dict(dados) | {"periodo_letivo": dados["periodo_letivo"] | {"ano": ano}}
    versao = versoes.registrar_versao(por=professor, dados=dados, bimestre_corte=corte, sha256=sha * 64)
    if confirmar:
        versoes.confirmar_versao(por=professor, importacao=versao)
    return versao


@pytest.fixture
def historico():
    """Dois anos anteriores completos (Banco de Dados e Matemática III) e o ano atual até o 2º bimestre."""
    professor = ProfessorFactory()
    for ano, shas in [(2021, "ab"), (2022, "cd")]:
        for indice, sha in zip((2, 3), shas, strict=True):
            _versao(professor, simulados.dados_completos(simulados.DISCIPLINAS[indice]), ano, 4, sha)
    atual = simulados.ate_o_bimestre(simulados.dados_completos(simulados.DISCIPLINAS[3]), 2)
    return professor, _versao(professor, atual, 2023, 2, "3", confirmar=False)


def test_desligado_por_padrao(historico):
    _, atual = historico
    assert modelo.probabilidades(atual, servicos.indicadores_da_versao(atual)) is None


def test_ligado_treina_com_anos_anteriores_e_estima_a_chance(settings, historico, client):
    settings.ANALYTICS_MODELO_ESTATISTICO = True
    professor, atual = historico
    exemplos = modelo.exemplos_historicos(atual.diario, 2)
    assert {e.ano for e in exemplos} == {2021, 2022}
    assert len(exemplos) == 4 * 29  # 4 diários, 29 alunos ativos em cada
    resultado = modelo.probabilidades(atual, servicos.indicadores_da_versao(atual))
    assert resultado["disponivel"] is True
    assert (resultado["ano_de_teste"], resultado["anos_de_treino"]) == (2022, "2021")
    assert all(0 <= c <= 100 for c in resultado["chances"].values())
    assert len(resultado["chances"]) == 29
    client.force_login(professor)
    html = client.get(reverse("diarios:detalhe", args=[atual.diario_id]) + "?aba=riscos").content.decode()
    assert "Modelo estatístico (experimental):" in html
    assert "chance estimada de ficar abaixo de 70:" in html


def test_ligado_sem_historico_suficiente_ou_com_o_ano_completo(settings, client):
    settings.ANALYTICS_MODELO_ESTATISTICO = True
    professor = ProfessorFactory()
    atual = _versao(
        professor, simulados.ate_o_bimestre(simulados.dados_completos(simulados.ORIGINAL), 2), 2023, 2, "4"
    )
    assert modelo.probabilidades(atual, servicos.indicadores_da_versao(atual)) == {"disponivel": False}
    client.force_login(professor)
    html = client.get(reverse("diarios:detalhe", args=[atual.diario_id]) + "?aba=riscos").content.decode()
    assert "sem histórico suficiente neste curso" in html
    completo = _versao(professor, simulados.dados_completos(simulados.DISCIPLINAS[1]), 2023, 4, "5")
    assert modelo.probabilidades(completo, servicos.indicadores_da_versao(completo)) is None


def test_alunos_sem_nota_ate_o_corte_ficam_fora_do_modelo(settings):
    settings.ANALYTICS_MODELO_ESTATISTICO = True
    professor = ProfessorFactory()
    for ano, shas in [(2021, "ef"), (2022, "gh")]:
        for indice, sha in zip((2, 3), shas, strict=True):
            dados = simulados.dados_completos(simulados.DISCIPLINAS[indice])
            dados["alunos"][0]["etapas"][0]["nota"] = None  # sem nota no 1º bimestre (a MD existe)
            _versao(professor, dados, ano, 4, sha)
    atual = simulados.ate_o_bimestre(
        simulados.dados_completos(simulados.DISCIPLINAS[3]), 1, simulados.NOTAS_FALTANDO
    )  # nº 3 e 12 sem nota no 1º bimestre
    importacao = _versao(professor, atual, 2023, 1, "i", confirmar=False)
    assert len(modelo.exemplos_historicos(importacao.diario, 1)) == 4 * 28
    resultado = modelo.probabilidades(importacao, servicos.indicadores_da_versao(importacao))
    assert resultado["disponivel"] is True
    assert set(resultado["chances"]).isdisjoint({3, 12})
    assert len(resultado["chances"]) == 27
