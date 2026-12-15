"""Comparações entre diários (ID 9): atalhos, escolha livre, escopo e avisos."""

import datetime

import pytest
from django.urls import reverse

from apps.importacao import servicos as versoes
from apps.notas.models import ParametroRegra
from tests.apoio import boletins_simulados as simulados
from tests.apoio.fabricas import DiarioFactory, ProfessorFactory, TurmaFactory

pytestmark = pytest.mark.django_db
URL = reverse("diarios:comparar")


def _diario(professor, disciplina, corte=4, sha="1", turma=None):
    dados = simulados.dados_completos(disciplina)
    if corte < 4:
        dados = simulados.ate_o_bimestre(dados, corte)
    versao = versoes.registrar_versao(por=professor, dados=dados, bimestre_corte=corte, sha256=sha * 64)
    versoes.confirmar_versao(por=professor, importacao=versao)
    diario = versao.diario
    if turma is not None:
        diario.turma = turma
        diario.save()
    return diario


@pytest.fixture
def cenario(client):
    professor = ProfessorFactory()
    client.force_login(professor)
    mat = _diario(professor, simulados.DISCIPLINAS[3], sha="1")
    turma = TurmaFactory(curso=mat.curso, ano_letivo=mat.ano_letivo)
    mat.turma = turma
    mat.save()
    web = _diario(professor, simulados.DISCIPLINAS[1], corte=2, sha="2", turma=turma)
    return {"professor": professor, "mat": mat, "web": web, "turma": turma}


def test_atalho_da_turma_compara_as_disciplinas_lado_a_lado(client, cenario):
    html = client.get(URL, {"base": cenario["mat"].pk, "modo": "turma"}).content.decode()
    assert "Outras disciplinas da mesma turma." in html
    assert "Matemática III" in html
    assert "Programação para Web" in html
    assert "Os diários estão em bimestres diferentes" in html  # 4º × 2º
    assert '<svg class="boxplot"' in html
    assert "Evolução por bimestre" in html
    assert "Não há teste estatístico aqui" in html


def test_escolha_livre_e_escopo(client, cenario):
    alheio = DiarioFactory()  # de outro professor: fica fora mesmo se pedido pelo id
    resposta = client.get(URL, {"diarios": [cenario["mat"].pk, cenario["web"].pk, alheio.pk, "x"]})
    html = resposta.content.decode()
    assert html.count('class="tabela__principal"') == 2
    assert alheio.disciplina.nome not in html
    assert client.get(URL, {"base": alheio.pk, "modo": "turma"}).status_code == 404


def test_um_diario_so_grupo_pequeno_e_diario_sem_notas(client, cenario):
    ParametroRegra.objects.create(
        chave="COMPARACAO_N_MINIMO",
        valor="50",
        tipo="INTEIRO",
        descricao="Teste",
        fundamento="Teste",
        confirmada=True,
        vigente_desde=datetime.date(2020, 1, 1),
    )
    sem_notas = DiarioFactory(professor=cenario["professor"])
    html = client.get(URL, {"diarios": [cenario["mat"].pk, sem_notas.pk]}).content.decode()
    assert "Só há um diário com notas nesta comparação" in html
    assert "menos de 50 alunos" in html
    assert f"Sem notas vigentes, ficaram de fora: {sem_notas.disciplina.nome}" in html


def test_atalhos_por_disciplina_e_por_ano(client, cenario):
    from apps.analytics.comparacoes import diarios_do_atalho

    professor, mat = cenario["professor"], cenario["mat"]
    assert set(diarios_do_atalho(professor, mat, "disciplina")) == {mat}
    assert set(diarios_do_atalho(professor, mat, "anos")) == {mat}
    assert set(diarios_do_atalho(professor, mat, "outro")) == {mat}
    mat.turma = None
    assert set(diarios_do_atalho(professor, mat, "turma")) == {mat}  # sem turma: só ele


def test_pagina_inicial_e_atalhos_na_aba_de_analise(client, cenario):
    html = client.get(URL).content.decode()
    assert "Escolha dois ou mais diários." in html
    assert 'name="diarios"' in html
    assert '<details class="recolhivel" open>' in html
    analise = client.get(
        reverse("diarios:detalhe", args=[cenario["mat"].pk]) + "?aba=indicadores"
    ).content.decode()
    assert "Comparar com:" in analise
    assert "modo=turma" in analise
    lista = client.get(reverse("diarios:lista")).content.decode()
    assert "Comparar diários" in lista


def test_sem_nenhum_diario_com_notas(client):
    client.force_login(ProfessorFactory())
    assert "Ainda não há diários com notas vigentes para comparar." in client.get(URL).content.decode()
    client.logout()
    assert client.get(URL).status_code == 302


def test_diario_com_todos_fora_das_comparacoes_nao_tem_desenho(client, cenario):
    from apps.academico.models import MatriculaDiario

    MatriculaDiario.objects.filter(diario=cenario["web"]).update(excluir_das_comparacoes=True)
    html = client.get(URL, {"diarios": [cenario["mat"].pk, cenario["web"].pk]}).content.decode()
    assert html.count('<svg class="boxplot"') == 1  # só Matemática III tem alunos nas comparações
