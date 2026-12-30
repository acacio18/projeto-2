"""Painéis da E6: o inicial de cada perfil, o da turma, o do estudante e o histórico do diário.

Confere o escopo (fora dele, 404), que os números mostrados são os do snapshot da E4 e o que cada
perfil vê.
"""

import copy
from decimal import Decimal

import pytest
from django.urls import reverse

from apps.academico.models import CoordenacaoCurso, Diario
from apps.analytics.apresentacao import numero
from apps.analytics.servicos import indicadores_da_versao
from apps.importacao import servicos as versoes
from apps.importacao.models import StatusImportacao
from tests.apoio import boletins_simulados as simulados
from tests.apoio.cenario import banco_do_arquivo
from tests.apoio.fabricas import AdminFactory, CoordenadorFactory, ProfessorFactory, TurmaFactory

pytestmark = pytest.mark.django_db


def _versao(por, dados, corte, sha, confirmar=True):
    importacao = versoes.registrar_versao(por=por, dados=dados, bimestre_corte=corte, sha256=sha * 64)
    if confirmar:
        importacao = versoes.confirmar_versao(por=por, importacao=importacao)
    return importacao


def _montar_escola() -> dict:
    """Uma turma com as 4 disciplinas simuladas: 3 do professor e Matemática III de outro professor."""
    professor, colega = ProfessorFactory(), ProfessorFactory()
    vigentes = [
        _versao(professor, simulados.dados_completos(d), 4, str(i))
        for i, d in enumerate(simulados.DISCIPLINAS[:3])
    ]
    vigentes.append(_versao(colega, simulados.dados_completos(simulados.DISCIPLINAS[3]), 4, "9"))
    diarios = [v.diario for v in vigentes]
    turma = TurmaFactory(curso=diarios[0].curso, ano_letivo=diarios[0].ano_letivo)
    Diario.objects.filter(pk__in=[d.pk for d in diarios]).update(turma=turma)
    coordenador = CoordenadorFactory()
    CoordenacaoCurso.objects.create(curso=turma.curso, usuario=coordenador)
    estranho = ProfessorFactory()  # professor de outro curso, sem diários nesta turma
    _versao(estranho, _de_outro_curso(), 4, "e")
    return {
        "professor": professor,
        "colega": colega,
        "coordenador": coordenador,
        "estranho": estranho,
        "turma": turma,
        "vigentes": vigentes,
        "diarios": diarios,
        "matricula": vigentes[0].resultados.order_by("ordem").first().matricula.estudante.matricula,
    }


@pytest.fixture(scope="module")
def _escola_pronta(django_db_setup, django_db_blocker):
    with banco_do_arquivo(django_db_blocker):
        yield _montar_escola()


@pytest.fixture
def escola(_escola_pronta, db):
    return copy.deepcopy(_escola_pronta)


def _de_outro_curso():
    dados = copy.deepcopy(simulados.dados_completos(simulados.DISCIPLINAS[0]))
    dados["curso"] = {"texto": "999 - Outro curso", "codigo": "999", "nome": "Outro curso"}
    dados["diario"] = dados["diario"] | {
        "texto": "99999 - OUT.0001 - Outra",
        "codigo": "99999",
        "disciplina_codigo": "OUT.0001",
        "disciplina_nome": "Outra",
    }
    return dados


def _html(client, usuario, url, status=200, dados=None):
    client.force_login(usuario)
    resposta = client.get(url, dados)
    assert resposta.status_code == status
    return resposta


# --- painel inicial ---------------------------------------------------------------------------------


def test_painel_do_professor_mostra_os_seus_diarios_e_os_alertas(client, escola):
    resposta = _html(client, escola["colega"], reverse("painel"))
    contexto = resposta.context
    assert [c["diario"] for c in contexto["cartoes"]] == [escola["diarios"][3]]
    cartao = contexto["cartoes"][0]
    dados = indicadores_da_versao(escola["vigentes"][3])
    assert cartao["alertas"] == [
        c["titulo"] for c in dados["colunas"] if c["conselho"] and c["conselho"]["dispara"]
    ]
    assert cartao["alertas"]  # Matemática III tem o alerta do Art. 64
    rotulos = [a["rotulo"] for a in contexto["alertas"]]
    assert "Art. 64" in rotulos
    assert "Risco" in rotulos
    assert contexto["turmas"] is None
    assert contexto["administracao"] is None
    html = resposta.content.decode()
    assert "O que pede atenção" in html
    assert "Uso e funcionamento" not in html
    assert escola["diarios"][0].disciplina.nome not in html  # diário de outro professor


def test_painel_lista_versoes_para_conferir_e_leituras_que_falharam(client, escola):
    professor = escola["professor"]
    pendente = _versao(
        professor, simulados.dados_completos(simulados.DISCIPLINAS[0]), 2, "p", confirmar=False
    )
    falha = versoes.registrar_versao(
        por=professor,
        dados=simulados.dados_completos(simulados.DISCIPLINAS[1]),
        bimestre_corte=1,
        sha256="f" * 64,
    )
    type(falha).objects.filter(pk=falha.pk).update(
        status=StatusImportacao.FALHOU, nome_arquivo_original="x.pdf"
    )
    alertas = _html(client, professor, reverse("painel")).context["alertas"]
    assert [a["rotulo"] for a in alertas][:2] == ["Leitura falhou", "Para conferir"]
    assert alertas[1]["href"].endswith(f"?importacao={pendente.pk}")
    assert "x.pdf" in alertas[0]["texto"]


def test_painel_da_coordenacao_tem_as_turmas_do_curso(client, escola):
    turmas = _html(client, escola["coordenador"], reverse("painel")).context["turmas"]
    assert len(turmas) == 1
    linha = turmas[0]
    assert (linha["turma"], linha["disciplinas"], linha["com_notas"]) == (escola["turma"], 4, 4)
    assert linha["com_alerta"] >= 1
    assert linha["em_risco"] >= 1


def test_painel_do_admin_mostra_uso_e_saude(client, escola):
    resposta = _html(client, AdminFactory(), reverse("painel"))
    administracao = resposta.context["administracao"]
    assert administracao["importacoes"]["confirmadas"] == 5
    assert [s["nome"] for s in administracao["saude"]] == [
        "Banco de dados",
        "Tesseract (OCR em português)",
        "Fila de leitura dos boletins",
        "Espaço para dados",
    ]
    assert "Uso e funcionamento do sistema" in resposta.content.decode()


def test_painel_escolhe_o_ano(client, escola):
    contexto = _html(client, escola["professor"], reverse("painel") + "?ano=1999").context
    assert contexto["ano"] == escola["turma"].ano_letivo  # ano sem diários: fica no mais recente
    assert (
        _html(client, escola["professor"], reverse("painel") + "?ano=abc").context["ano"] == contexto["ano"]
    )


def test_em_andamento_conta_so_o_que_a_pessoa_ve(client, escola):
    importacao = _versao(
        escola["colega"], simulados.dados_completos(simulados.DISCIPLINAS[3]), 2, "a", confirmar=False
    )
    type(importacao).objects.filter(pk=importacao.pk).update(status=StatusImportacao.PROCESSANDO)
    url = reverse("paineis:em_andamento")
    assert _html(client, escola["colega"], url).json() == {"itens": [], "pendentes": 1, "terminal": False}
    assert _html(client, escola["professor"], url).json() == {"itens": [], "pendentes": 0, "terminal": True}
    html = _html(client, escola["colega"], reverse("painel")).content.decode()
    assert f'data-acompanhar="{url}"' in html
    assert "js/acompanhar.js" in html


def test_paineis_exigem_login(client, escola):
    for url in [
        reverse("painel"),
        reverse("paineis:em_andamento"),
        reverse("paineis:turma", args=[escola["turma"].pk]),
        reverse("paineis:estudante", args=[escola["matricula"]]),
        reverse("paineis:historico", args=[escola["diarios"][0].pk]),
    ]:
        assert client.get(url).status_code == 302, url


# --- turma ------------------------------------------------------------------------------------------


def test_turma_para_a_coordenacao_tem_todas_as_disciplinas_e_os_numeros_do_snapshot(client, escola):
    resposta = _html(client, escola["coordenador"], reverse("paineis:turma", args=[escola["turma"].pk]))
    contexto = resposta.context
    assert [c["diario"] for c in contexto["colunas"]] == sorted(
        escola["diarios"], key=lambda d: d.disciplina.nome
    )
    assert not contexto["so_os_seus"]
    for coluna in contexto["colunas"]:
        vigente = next(v for v in escola["vigentes"] if v.diario_id == coluna["diario"].pk)
        media_do_snapshot = indicadores_da_versao(vigente)["colunas"][-1]["resumo"]["media"]  # coluna MD
        assert coluna["media_formatada"] == numero(Decimal(media_do_snapshot))
    linhas = contexto["linhas"]
    alunos = indicadores_da_versao(escola["vigentes"][0])["alunos"]
    assert {e["matricula"] for e in linhas} == {a["matricula"] for a in alunos if not a["cancelado"]}
    assert [(-e["abaixo"], -e["em_risco"]) for e in linhas] == sorted(
        (-e["abaixo"], -e["em_risco"]) for e in linhas
    )
    html = resposta.content.decode()
    assert "Estudantes × disciplinas" in html
    assert "Você vê só os diários" not in html


def test_turma_para_o_professor_so_tem_os_diarios_dele(client, escola):
    contexto = _html(client, escola["professor"], reverse("paineis:turma", args=[escola["turma"].pk])).context
    assert len(contexto["colunas"]) == 3
    assert contexto["so_os_seus"]
    assert escola["diarios"][3] not in [c["diario"] for c in contexto["colunas"]]


def test_turma_fora_do_escopo_responde_404(client, escola):
    _html(client, escola["estranho"], reverse("paineis:turma", args=[escola["turma"].pk]), status=404)
    _html(client, escola["professor"], reverse("paineis:turma", args=[escola["turma"].pk + 1000]), status=404)


# --- estudante --------------------------------------------------------------------------------------


def test_estudante_mostra_as_disciplinas_visiveis_e_a_posicao_sem_nomes_dos_colegas(client, escola):
    url = reverse("paineis:estudante", args=[escola["matricula"]])
    resposta = _html(client, escola["coordenador"], url)
    contexto = resposta.context
    assert contexto["estudante"].matricula == escola["matricula"]
    (ano,) = contexto["anos"]
    assert len(ano["componentes"]) == 4
    componente = next(c for c in ano["componentes"] if c["diario"] == escola["diarios"][0])
    aluno = next(
        a
        for a in indicadores_da_versao(escola["vigentes"][0])["alunos"]
        if a["matricula"] == escola["matricula"]
    )
    assert componente["notas_brutas"] == aluno["notas"]
    assert componente["situacao"]["rotulo"] == aluno["situacao"]["rotulo"]
    html = resposta.content.decode()
    colegas = [
        a["nome"]
        for a in indicadores_da_versao(escola["vigentes"][0])["alunos"]
        if a["matricula"] != escola["matricula"]
    ]
    assert not any(nome in html for nome in colegas)  # posição relativa sem expor a turma


def test_estudante_para_o_professor_so_tem_as_disciplinas_dele(client, escola):
    contexto = _html(
        client, escola["colega"], reverse("paineis:estudante", args=[escola["matricula"]])
    ).context
    assert [c["diario"] for c in contexto["anos"][0]["componentes"]] == [escola["diarios"][3]]
    assert contexto["so_os_seus"]


def test_estudante_fora_do_escopo_responde_404(client, escola):
    outro = ProfessorFactory()
    _html(client, outro, reverse("paineis:estudante", args=[escola["matricula"]]), status=404)
    _html(client, escola["professor"], reverse("paineis:estudante", args=["000000000000"]), status=404)


# --- histórico --------------------------------------------------------------------------------------


def test_historico_compara_a_vigente_com_a_anterior(client, escola):
    professor = escola["professor"]
    diario = escola["diarios"][1]
    dados = simulados.dados_completos(simulados.DISCIPLINAS[1])
    dados["alunos"][0]["etapas"][0]["nota"] = "12"
    nova = _versao(professor, dados, 4, "n")
    assert nova.diario_id == diario.pk
    assert nova.numero_versao == 2
    resposta = _html(client, professor, reverse("paineis:historico", args=[diario.pk]))
    comparacao = resposta.context["comparacao"]
    assert (comparacao["antes"].numero_versao, comparacao["depois"].numero_versao) == (1, 2)
    (mudanca,) = comparacao["diferencas"]
    assert mudanca["tipo"] == "mudou"
    assert mudanca["matricula"] == dados["alunos"][0]["matricula"]
    assert "O que mudou entre versões" in resposta.content.decode()
    invertida = _html(
        client, professor, reverse("paineis:historico", args=[diario.pk]) + f"?de={nova.pk}&para={nova.pk}"
    )
    assert invertida.context["comparacao"] is None  # a mesma versão dos dois lados


def test_historico_fora_do_escopo_responde_404(client, escola):
    _html(client, escola["colega"], reverse("paineis:historico", args=[escola["diarios"][0].pk]), status=404)


# --- diário: gráficos, ranking, filtro de risco e lista ------------------------------------------


def test_aba_de_indicadores_tem_os_graficos_e_o_ranking(client, escola):
    diario = escola["diarios"][3]
    html = _html(client, escola["colega"], reverse("diarios:detalhe", args=[diario.pk]) + "?aba=indicadores")
    texto = html.content.decode()
    for trecho in [
        "Gráficos da turma",
        "Ranking da turma",
        "Ver os números do gráfico",
        "Faixas de desempenho",
    ]:
        assert trecho in texto, trecho
    assert reverse("paineis:historico", args=[diario.pk]) in texto
    assert reverse("paineis:turma", args=[escola["turma"].pk]) in texto


def test_aba_de_riscos_filtra_por_nivel(client, escola):
    diario = escola["diarios"][3]
    url = reverse("diarios:detalhe", args=[diario.pk])
    todos = _html(client, escola["colega"], url + "?aba=riscos").context["riscos"]
    nivel = todos["em_risco"][0]["risco"]["codigo"]
    filtrado = _html(client, escola["colega"], url + f"?aba=riscos&nivel={nivel}").context["riscos"]
    assert filtrado["nivel"] == nivel
    assert {a["risco"]["codigo"] for a in filtrado["em_risco"]} == {nivel}
    assert len(filtrado["em_risco"]) <= len(todos["em_risco"])
    assert (
        "Mostrar todos"
        in _html(client, escola["colega"], url + f"?aba=riscos&nivel={nivel}").content.decode()
    )


def test_lista_de_diarios_filtra_por_turma_disciplina_e_bimestre(client, escola):
    _versao(
        escola["professor"],
        simulados.ate_o_bimestre(simulados.dados_completos(simulados.DISCIPLINAS[0]), 2),
        2,
        "b",
    )
    url = reverse("diarios:lista")

    def contar(**filtros):
        return _html(client, escola["professor"], url, dados=filtros).context["pagina"].paginator.count

    assert contar(turma=escola["turma"].pk) == 3
    assert contar(disciplina=escola["diarios"][1].disciplina_id) == 1
    assert contar(bimestre=2) == 1  # a nova versão vigente vai até o 2º bimestre
    assert contar(bimestre=4) == 2
    html = _html(client, escola["professor"], url).content.decode()
    assert "até o 2º bim." in html
    turmas = _html(client, escola["estranho"], url).context["filtro"].fields["turma"].queryset
    assert escola["turma"] not in turmas  # o filtro só oferece o que a pessoa vê


def test_diario_sem_versao_vigente_aparece_sem_notas(client, escola):
    """Outro diário da mesma disciplina na turma, com o boletim ainda aguardando confirmação."""
    dados = copy.deepcopy(simulados.dados_completos(simulados.DISCIPLINAS[0]))
    dados["diario"] = dados["diario"] | {"texto": "88888 - TIN.0054 - Repetido", "codigo": "88888"}
    pendente = _versao(escola["professor"], dados, 4, "r", confirmar=False)
    Diario.objects.filter(pk=pendente.diario_id).update(turma=escola["turma"])
    coluna = next(
        c
        for c in _html(
            client, escola["coordenador"], reverse("paineis:turma", args=[escola["turma"].pk])
        ).context["colunas"]
        if c["diario"].pk == pendente.diario_id
    )
    assert not coluna["tem_notas"]
    (ano,) = _html(
        client, escola["coordenador"], reverse("paineis:estudante", args=[escola["matricula"]])
    ).context["anos"]
    assert [d.pk for d in ano["sem_notas"]] == [pendente.diario_id]
    historico = _html(
        client, escola["professor"], reverse("paineis:historico", args=[escola["diarios"][0].pk])
    )
    assert (
        historico.context["outros_anos"] is None
    )  # o outro diário não tem notas; sozinho, não há o que comparar


def test_historico_mostra_quem_entrou_e_quem_saiu(client, escola):
    professor, diario = escola["professor"], escola["diarios"][2]
    dados = simulados.dados_completos(simulados.DISCIPLINAS[2])
    ultimo = dados["alunos"][-1]
    dados["alunos"] = dados["alunos"][:-1]
    nova = _versao(professor, dados, 4, "s")
    url = reverse("paineis:historico", args=[diario.pk])
    (saiu,) = _html(client, professor, url).context["comparacao"]["diferencas"]
    assert (saiu["tipo"], saiu["matricula"]) == ("saiu", ultimo["matricula"])
    primeira = escola["vigentes"][2]
    (entrou,) = _html(client, professor, url, dados={"de": nova.pk, "para": primeira.pk}).context[
        "comparacao"
    ]["diferencas"]
    assert (entrou["tipo"], entrou["nome"]) == ("entrou", ultimo["nome"])


def test_mapa_da_turma_ordena_nomes_com_acento(client, escola):
    turma = _html(client, escola["coordenador"], reverse("paineis:turma", args=[escola["turma"].pk]))
    nomes = [x["nome"] for x in turma.context["linhas"] if not x["abaixo"] and not x["em_risco"]]
    assert nomes.index("Camila Rocha Ferreira") < nomes.index("Érica Machado de Assis")
    assert nomes.index("Érica Machado de Assis") < nomes.index("Felipe Duarte Barbosa")


def test_etiquetas_sem_valor():
    from apps.paineis import comum

    assert comum.etiqueta_do_risco(None) is None
    assert comum.classe_da_nota(None, (40, 70, 86)) is None
    assert [comum.classe_da_nota(v, (40, 70, 86)) for v in ("39.9", "40", "70", "86", "100")] == [
        "critica",
        "mediana",
        "boa",
        "excelente",
        "excelente",
    ]
