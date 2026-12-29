"""Envio de boletins, erros dos cadastros e respostas de erro (num banco vazio, sem a escola pronta)."""

import pytest
from django.core.exceptions import NON_FIELD_ERRORS, ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.academico.models import Curso, Diario
from apps.api.erros import tratar
from apps.importacao.models import Importacao, StatusImportacao
from tests.apoio import boletins
from tests.apoio.fabricas import AdminFactory, CursoFactory, DisciplinaFactory, ProfessorFactory

pytestmark = pytest.mark.django_db
JSON = "application/json"


@pytest.mark.parametrize(
    ("dados", "campo"),
    [({"codigo": "1"}, "nome"), ({"codigo": "repetido", "nome": "Outro"}, "codigo")],
)
def test_erro_de_cadastro_diz_o_campo(api, dados, campo):
    CursoFactory(codigo="repetido")
    resposta = api(AdminFactory(), "cursos/", dados, "post")
    assert resposta.status_code == 400
    assert list(resposta.json()) == [campo]
    assert Curso.objects.count() == 1


def test_regra_do_cadastro_tambem_vale_na_api(api):
    """O serviço recusa com o erro do Django; a API responde 400 com o mesmo campo e o mesmo texto."""
    dados = {
        "codigo": "88888",
        "curso": CursoFactory().pk,
        "disciplina": DisciplinaFactory().pk,
        "ano_letivo": 2026,
    }
    resposta = api(AdminFactory(), "diarios/", dados, "post")
    assert resposta.status_code == 400
    assert resposta.json() == {"disciplina": ["A disciplina precisa ser do mesmo curso do diário."]}


# --- Boletins ---------------------------------------------------------------------------------------


def _pdf(nome="boletim.pdf", conteudo=None):
    return SimpleUploadedFile(nome, conteudo or boletins.BOLETIM_EXEMPLO.read_bytes())


def test_boletim_enviado_e_lido_mas_nao_confirmado(api, django_capture_on_commit_callbacks):
    professor = ProfessorFactory()
    with django_capture_on_commit_callbacks(execute=True):
        dados = {"arquivos": [_pdf(), _pdf("copia.pdf")], "bimestre_corte": 4}
        resposta = api(professor, "importacoes/", dados, "post", tipo=None)
    assert resposta.status_code == 202
    recebido = resposta.json()
    assert [i["nome"] for i in recebido["ignorados"]] == ["copia.pdf"]
    lida = api(professor, f"importacoes/{recebido['importacoes'][0]['id']}/").json()
    assert (lida["status"], lida["vigente"]) == ("AGUARDANDO_CONFIRMACAO", False)
    diario = Diario.objects.get(pk=lida["diario"])
    assert api(professor, f"diarios/{diario.pk}/notas/").status_code == 404
    assert api(professor, f"importacoes/?diario={diario.pk}&status=RECEBIDA").json()["count"] == 0


@pytest.mark.parametrize(
    ("dados", "campo"),
    [
        ({"bimestre_corte": 4}, "arquivos"),
        ({"bimestre_corte": 5, "arquivos": ["pdf"]}, "bimestre_corte"),
        ({"bimestre_corte": 4, "arquivos": ["texto"]}, "detail"),
    ],
)
def test_envio_invalido(api, dados, campo):
    arquivos = {"pdf": _pdf(), "texto": _pdf("notas.txt", b"nada")}
    dados = {k: [arquivos[a] for a in v] if k == "arquivos" else v for k, v in dados.items()}
    resposta = api(ProfessorFactory(), "importacoes/", dados, "post", tipo=None)
    assert resposta.status_code == 400, resposta.content
    assert list(resposta.json()) == [campo]
    assert not Importacao.objects.exists()


def test_envio_em_json_responde_415(api):
    assert api(ProfessorFactory(), "importacoes/", {"bimestre_corte": 1}, "post").status_code == 415


def test_motivo_da_falha_da_leitura(api):
    professor = ProfessorFactory()
    falhou = Importacao.objects.create(
        enviada_por=professor,
        bimestre_corte=4,
        sha256="f" * 64,
        status=StatusImportacao.FALHOU,
        relatorio_validacao={"mensagem": "Não é um boletim do SUAP."},
    )
    dados = api(professor, f"importacoes/{falhou.pk}/").json()
    assert (dados["status"], dados["mensagem"]) == ("FALHOU", "Não é um boletim do SUAP.")


# --- Erros ------------------------------------------------------------------------------------------


@pytest.mark.parametrize("caminho", ["nada/", "cursos", "cursos/abc/", ""])
def test_endereco_desconhecido_responde_json(api, caminho):
    resposta = api(ProfessorFactory(), caminho)
    assert (resposta.status_code, resposta["Content-Type"]) == (404, "application/json")
    assert "não existe na API" in resposta.json()["detail"]


def test_sempre_json_mesmo_pedindo_html(client):
    client.force_login(ProfessorFactory())
    resposta = client.get("/api/v1/eu/", headers={"Accept": "text/html"})
    assert (resposta.status_code, resposta["Content-Type"]) == (200, "application/json")


def test_json_quebrado_responde_400(client):
    client.force_login(AdminFactory())
    resposta = client.post("/api/v1/cursos/", "{", content_type=JSON)
    assert (resposta.status_code, list(resposta.json())) == (400, ["detail"])


def test_erro_do_formulario_inteiro_vira_non_field_errors():
    resposta = tratar(ValidationError({NON_FIELD_ERRORS: ["Datas trocadas."], "nome": ["Curto."]}), {})
    assert resposta.status_code == 400
    assert resposta.data == {"nome": ["Curto."], "non_field_errors": ["Datas trocadas."]}
