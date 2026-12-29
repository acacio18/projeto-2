"""O conteúdo das respostas: igual às telas, filtros, versões, gravação, boletins e relatórios."""

import pytest

from apps.academico.models import Diario
from apps.importacao import servicos as versoes
from apps.paineis.comum import ordem_alfabetica
from apps.relatorios import servicos as relatorios
from apps.relatorios.models import Formato, RelatorioNaFila, StatusRelatorio, Tipo
from tests.apoio import boletins_simulados as simulados
from tests.apoio.fabricas import (
    AdminFactory,
    CursoFactory,
    DisciplinaFactory,
    ProfessorFactory,
    TurmaFactory,
)

pytestmark = pytest.mark.django_db
JSON = "application/json"


# --- Listas, filtros e páginas ----------------------------------------------------------------------


def test_cada_perfil_lista_os_seus_diarios(api, escola):
    total = [api(escola[p], "diarios/").json()["count"] for p in ("professor", "colega", "coordenador")]
    assert total == [3, 1, 4]
    assert api(AdminFactory(), "diarios/").json()["count"] == 4


def test_paginas(api, escola):
    primeira = api(escola["coordenador"], "diarios/?por_pagina=3").json()
    assert (primeira["count"], len(primeira["results"]), primeira["previous"]) == (4, 3, None)
    segunda = api(escola["coordenador"], "diarios/?por_pagina=3&pagina=2").json()
    assert (len(segunda["results"]), segunda["next"]) == (1, None)
    assert {d["id"] for d in primeira["results"] + segunda["results"]} == {d.pk for d in escola["diarios"]}
    assert api(escola["coordenador"], "diarios/?pagina=9").status_code == 404


def test_filtros_dos_diarios(api, escola):
    diario = escola["diarios"][0]
    TurmaFactory(curso=diario.curso, ano_letivo=2024)
    casos = {
        f"codigo={diario.codigo}": 1,
        f"disciplina={diario.disciplina_id}": 1,
        f"turma={diario.turma_id}": 4,
        f"curso={diario.curso_id}&ano_letivo={diario.ano_letivo}": 4,
        "ano_letivo=2024": 0,
    }
    obtidos = {f: api(escola["coordenador"], f"diarios/?{f}").json()["count"] for f in casos}
    assert obtidos == casos
    assert api(escola["coordenador"], "turmas/?ano_letivo=2024").json()["count"] == 1


@pytest.mark.parametrize(
    ("caminho", "campo"),
    [
        ("diarios/?ano_letivo=ontem", "ano_letivo"),
        ("diarios/?turma=a", "turma"),
        ("importacoes/?status=PERDIDA", "status"),
        ("diarios/{d}/riscos/?nivel_minimo=ALTISSIMO", "nivel_minimo"),
        ("diarios/{d}/notas/?versao=0", "versao"),
    ],
)
def test_filtro_invalido_responde_400_com_o_campo(api, escola, caminho, campo):
    resposta = api(escola["professor"], caminho.format(d=escola["diarios"][0].pk))
    assert resposta.status_code == 400
    assert list(resposta.json()) == [campo]


def test_estudantes_por_busca_diario_e_turma(api, escola):
    estudante, professor = escola["estudante"], escola["professor"]
    por_matricula = api(professor, f"estudantes/?busca={estudante.matricula}").json()
    assert por_matricula["results"] == [{"matricula": estudante.matricula, "nome": estudante.nome}]
    todos = api(professor, "estudantes/").json()["count"]
    assert api(professor, f"estudantes/?turma={escola['turma'].pk}").json()["count"] == todos > 1
    assert api(professor, f"estudantes/?diario={escola['diarios'][0].pk}").json()["count"] > 1


def test_filtro_nao_conta_nada_sobre_diarios_de_outros(api, escola):
    """O professor vê o estudante, mas o filtro não pode revelar que ele está no diário do colega."""
    do_colega = Diario.objects.get(professor=escola["colega"])
    assert api(escola["professor"], f"estudantes/?diario={do_colega.pk}").json()["count"] == 0
    outra = TurmaFactory(curso=do_colega.curso, ano_letivo=2023)
    Diario.objects.filter(pk=do_colega.pk).update(turma=outra)
    assert api(escola["professor"], f"estudantes/?turma={outra.pk}").json()["count"] == 0
    detalhe = api(escola["professor"], f"estudantes/{escola['estudante'].matricula}/").json()
    assert do_colega.pk not in {d["id"] for d in detalhe["diarios"]}
    assert len(detalhe["diarios"]) == 3


# --- Notas e análises -------------------------------------------------------------------------------


def test_notas_sao_as_do_boletim(api, escola):
    diario, vigente = escola["diarios"][0], escola["vigentes"][0]
    dados = api(escola["professor"], f"diarios/{diario.pk}/notas/").json()
    boletim = simulados.ate_o_bimestre(simulados.dados_completos(simulados.DISCIPLINAS[0]), 3)
    assert len(dados["estudantes"]) == vigente.resultados.count() == len(boletim["alunos"])
    assert dados["versao"]["bimestre_corte"] == 3
    primeiro = dados["estudantes"][0]
    assert primeiro["matricula"] == boletim["alunos"][0]["matricula"]
    assert [b["bimestre"] for b in primeiro["bimestres"]] == [1, 2, 3, 4]
    assert primeiro["bimestres"][3]["nota"] is None  # ausente não é zero


def test_versao_antiga_e_versao_que_nao_existe(api, escola):
    professor, diario = escola["professor"], escola["diarios"][0]
    nova = versoes.registrar_versao(
        por=professor,
        dados=simulados.dados_completos(simulados.DISCIPLINAS[0]),
        bimestre_corte=4,
        sha256="n" * 64,
    )
    pendente = api(professor, f"diarios/{diario.pk}/versoes/").json()
    assert [v["versao"] for v in pendente] == [1]  # a que espera a conferência ainda não aparece
    versoes.confirmar_versao(por=professor, importacao=nova)
    lista = api(professor, f"diarios/{diario.pk}/versoes/").json()
    assert [(v["versao"], v["vigente"]) for v in lista] == [(2, True), (1, False)]
    for recurso in ("notas", "indicadores", "riscos"):
        caminho = f"diarios/{diario.pk}/{recurso}/"
        assert api(professor, caminho).json() != api(professor, f"{caminho}?versao=1").json()
        assert api(professor, f"{caminho}?versao=7").status_code == 404


def test_indicadores_sao_os_mesmos_do_relatorio(api, escola):
    professor = escola["professor"]
    for tipo, objeto, caminho in (
        (Tipo.DIARIO, escola["diarios"][1], f"diarios/{escola['diarios'][1].pk}"),
        (Tipo.TURMA, escola["turma"], f"turmas/{escola['turma'].pk}"),
        (Tipo.ESTUDANTE, escola["estudante"], f"estudantes/{escola['estudante'].matricula}"),
    ):
        chave = {"matricula": objeto.matricula} if tipo == Tipo.ESTUDANTE else {"pk": objeto.pk}
        alvo = relatorios.obter_alvo(professor, tipo, **chave)
        esperado = relatorios.montar_conjunto(professor, alvo).dados
        obtido = api(professor, f"{caminho}/indicadores/").json()
        assert {k: v for k, v in obtido.items() if k != "gerado_em"} == {
            k: v for k, v in esperado.items() if k != "gerado_em"
        }


def test_riscos_do_mais_alto_para_o_mais_baixo(api, escola):
    caminho = f"diarios/{escola['diarios'][0].pk}/"
    todos = api(escola["professor"], f"{caminho}riscos/?nivel_minimo=ADEQUADO").json()["estudantes"]
    do_painel = {
        e["matricula"]: e["risco_estimado"]["codigo"]
        for e in api(escola["professor"], f"{caminho}indicadores/").json()["estudantes"]
        if e["risco_estimado"]
    }
    assert {e["matricula"]: e["nivel"] for e in todos} == do_painel
    ordem = ["CRITICO", "ALTO", "MODERADO", "ATENCAO", "ADEQUADO"]
    posicoes = [ordem.index(e["nivel"]) for e in todos]
    assert posicoes == sorted(posicoes)
    padrao = api(escola["professor"], f"{caminho}riscos/").json()
    assert "estimativa" in padrao["aviso"].lower()
    assert padrao["estudantes"] == [e for e in todos if e["nivel"] in ordem[:3]]
    assert 0 < len(padrao["estudantes"]) < len(todos)
    assert all(e["motivos"] for e in padrao["estudantes"])


def test_a_marca_fora_das_comparacoes_sai_so_como_contagem(api, escola):
    """Art. 72: como no relatório, a API diz quantos são, mas não quem foi marcado."""
    escola["estudante"].matriculas.update(excluir_das_comparacoes=True)
    dados = api(escola["professor"], f"diarios/{escola['diarios'][0].pk}/indicadores/").json()
    assert dados["diario"]["fora_das_comparacoes"] == 1
    assert not any("fora_das_comparacoes" in e for e in dados["estudantes"])


def test_sem_notas_confirmadas_responde_404(api, escola):
    vazia = TurmaFactory(curso=escola["turma"].curso)
    resposta = api(escola["coordenador"], f"turmas/{vazia.pk}/indicadores/")
    assert (resposta.status_code, resposta.json()) == (404, {"detail": "Ainda não há notas confirmadas."})


# --- Cadastros --------------------------------------------------------------------------------------


def test_coordenador_so_grava_nos_seus_cursos(api, escola):
    outro = CursoFactory()
    dados = {"curso": outro.pk, "ano_letivo": 2026, "identificador": "X"}
    recusada = api(escola["coordenador"], "turmas/", dados, "post")
    assert recusada.status_code == 400
    assert list(recusada.json()) == ["curso"]
    assert api(AdminFactory(), "turmas/", dados, "post").status_code == 201


def test_diario_criado_e_alterado(api, escola):
    curso, professor = escola["turma"].curso, ProfessorFactory()
    dados = {
        "codigo": "88888",
        "curso": curso.pk,
        "disciplina": DisciplinaFactory(curso=curso).pk,
        "professor": professor.email,
        "ano_letivo": 2026,
    }
    criado = api(escola["coordenador"], "diarios/", dados, "post").json()
    assert (criado["professor"]["email"], criado["versao_vigente"]) == (professor.email, None)
    caminho = f"diarios/{criado['id']}/"
    alterado = api(escola["coordenador"], caminho, {"professor": None}, "patch").json()
    assert (alterado["professor"], alterado["codigo"]) == (None, "88888")
    assert api(escola["coordenador"], caminho, dados, "put").status_code == 405
    assert api(escola["coordenador"], caminho, None, "delete").status_code == 405
    assert Diario.objects.filter(pk=criado["id"]).exists()


# --- Relatórios -------------------------------------------------------------------------------------

INICIO = {Formato.PDF: b"%PDF-", Formato.EXCEL: b"PK", Formato.CSV: b"\xef\xbb\xbf", Formato.JSON: b"{"}


@pytest.mark.parametrize("formato", Formato)
def test_relatorio_na_hora(api, escola, formato):
    caminho = f"diarios/{escola['diarios'][0].pk}/relatorio/"
    resposta = api(escola["professor"], caminho, {"formato": formato.value}, "post")
    assert resposta.status_code == 200
    assert resposta["Content-Type"] == relatorios.TIPOS_MIME[formato]
    assert resposta["Content-Disposition"].startswith("attachment")
    conteudo = b"".join(resposta) if resposta.streaming else resposta.content
    assert conteudo.startswith(INICIO[formato])


def test_relatorio_grande_vai_para_a_fila(api, escola, settings, django_capture_on_commit_callbacks):
    settings.RELATORIOS_LINHAS_NA_HORA = 1
    professor = escola["professor"]
    pedir = (professor, f"turmas/{escola['turma'].pk}/relatorio/", {"formato": "pdf"}, "post")
    pendente = api(*pedir)
    assert pendente.status_code == 202
    acompanhar = pendente["Location"].split("/api/v1/")[1]
    assert api(professor, acompanhar).json()["status"] == StatusRelatorio.NA_FILA
    cedo = api(professor, f"{acompanhar}arquivo/")
    assert (cedo.status_code, cedo.json()["detail"]) == (404, "O arquivo ainda não está pronto.")
    RelatorioNaFila.objects.all().delete()
    with django_capture_on_commit_callbacks(execute=True):
        acompanhar = api(*pedir)["Location"].split("/api/v1/")[1]
    assert api(professor, acompanhar).json()["status"] == StatusRelatorio.PRONTO
    arquivo = api(professor, f"{acompanhar}arquivo/")
    assert (arquivo.status_code, arquivo["Content-Type"]) == (200, "application/pdf")
    assert api(escola["coordenador"], acompanhar).status_code == 404  # só quem pediu


def test_formato_desconhecido(api, escola):
    resposta = api(escola["professor"], f"turmas/{escola['turma'].pk}/relatorio/", {"formato": "doc"}, "post")
    assert (resposta.status_code, list(resposta.json())) == (400, ["formato"])


def test_listas_nao_fazem_uma_consulta_por_linha(client, escola, django_assert_max_num_queries):
    client.force_login(escola["coordenador"])
    with django_assert_max_num_queries(10):
        assert client.get("/api/v1/diarios/").json()["count"] == 4


def test_ordem_dos_estudantes(api, escola):
    nomes = [e["nome"] for e in api(escola["professor"], "estudantes/?por_pagina=200").json()["results"]]
    assert nomes == sorted(nomes, key=ordem_alfabetica)
