"""Riscos, projeção e recomendações por versão (E5) e a aba "Riscos e recomendações" do diário."""

import pytest
from django.urls import reverse

from apps.analytics import apresentacao, servicos
from apps.importacao import servicos as versoes
from tests.apoio import boletins_simulados as simulados
from tests.apoio.fabricas import ProfessorFactory

pytestmark = pytest.mark.django_db


def _versao(dados, corte):
    professor = ProfessorFactory()
    importacao = versoes.registrar_versao(por=professor, dados=dados, bimestre_corte=corte, sha256="e" * 64)
    return professor, importacao


def test_riscos_projecao_e_sugestoes_no_meio_do_ano():
    web = simulados.ate_o_bimestre(
        simulados.dados_completos(simulados.DISCIPLINAS[1]), 2, simulados.NOTAS_FALTANDO
    )
    _, importacao = _versao(web, 2)
    dados = servicos.indicadores_da_versao(importacao)
    assert sum(n["quantidade"] for n in dados["riscos"]) == 29  # 32 menos 3 cancelados
    por_ordem = {a["ordem"]: a for a in dados["alunos"]}
    assert por_ordem[24]["risco"] is None  # cancelado
    sem_nota = por_ordem[8]  # nº 8 sem nota no 2º bimestre (NOTAS_FALTANDO)
    assert any(m["fundamento"] == "Regimento, Arts. 59 a 61" for m in sem_nota["risco"]["motivos"])
    assert "NOTA_AUSENTE" in sem_nota["recomendacoes"]
    assert all(a["projecao"] for a in dados["alunos"] if not a["cancelado"])
    assert "bimestres restantes" in por_ordem[1]["projecao"]["texto"]


def test_ano_completo_sem_projecao_e_com_sugestoes_de_situacao():
    _, importacao = _versao(simulados.dados_completos(simulados.DISCIPLINAS[3]), 4)  # Matemática III
    dados = servicos.indicadores_da_versao(importacao)
    assert all(a["projecao"] is None for a in dados["alunos"])
    conselho = [a for a in dados["alunos"] if a["situacao"]["codigo"] == "CONSELHO_FINAL"]
    assert conselho
    assert all("CONSELHO_DE_CLASSE" in a["recomendacoes"] for a in conselho)
    assert dados["recomendacoes_da_turma"][:2] == ["TURMA_CONSELHO", "TURMA_DIAGNOSTICO"]  # Art. 64


def test_aba_de_riscos_na_tela(client):
    web = simulados.ate_o_bimestre(simulados.dados_completos(simulados.DISCIPLINAS[3]), 2)
    professor, importacao = _versao(web, 2)
    client.force_login(professor)
    url = reverse("diarios:detalhe", args=[importacao.diario_id])
    html = client.get(url + "?aba=riscos").content.decode()
    assert f'href="?importacao={importacao.pk}&amp;aba=riscos#abas" aria-current="page"' in html
    for texto in [
        "Riscos e recomendações das notas aguardando confirmação",
        "Estudantes por nível",
        "Sugestões para a turma",
        "Estudantes que pedem atenção",
        "Para chegar a 70",
        "O que cada sugestão quer dizer",
        "Hattie e Timperley (2007)",
        "a decisão pedagógica é sua",
    ]:
        assert texto in html, texto
    assert "Estatísticas por etapa" not in html  # fica na aba de análise
    notas = client.get(url).content.decode()
    assert "Riscos e recomendações</span>" in notas  # a aba aparece também na tela das notas
    assert "Estudantes por nível" not in notas


def test_ordem_do_maior_para_o_menor_risco_e_turma_sem_sugestoes(gabarito_exemplo):
    _, importacao = _versao(gabarito_exemplo, 4)
    tela = apresentacao.riscos_para_a_tela(servicos.indicadores_da_versao(importacao))
    niveis = [a["risco"]["nivel"] for a in tela["em_risco"]]
    assert niveis == sorted(niveis, reverse=True)
    assert all(a["risco"]["codigo"] == "ADEQUADO" for a in tela["sem_risco"])
    assert len(tela["em_risco"]) + len(tela["sem_risco"]) == 29
    assert all(len(a["sugestoes"]) <= 3 for a in tela["em_risco"])
    mostradas = {s["codigo"] for a in tela["em_risco"] + tela["sem_risco"] for s in a["sugestoes"]}
    assert {s["codigo"] for s in tela["legenda"]} == mostradas
