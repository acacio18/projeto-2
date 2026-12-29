"""O contrato OpenAPI e a matriz de permissões: todo endpoint está documentado e é testado aqui.

``OPERACOES`` precisa ter exatamente as operações do OpenAPI: um endpoint novo sem linha na tabela falha.
"""

from dataclasses import dataclass
from functools import cache as guardar

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import get_resolver, reverse
from drf_spectacular.generators import SchemaGenerator
from drf_spectacular.validation import validate_schema
from jsonschema import Draft202012Validator

from apps.api.documentacao import so_a_api
from apps.api.models import Permissao
from apps.relatorios import servicos as relatorios
from apps.relatorios.models import Formato, Tipo
from tests.apoio import boletins
from tests.apoio.fabricas import AdminFactory, ProfessorFactory

pytestmark = pytest.mark.django_db

P = Permissao


@guardar
def contrato() -> dict:
    return SchemaGenerator().get_schema(request=None, public=True)


@dataclass(frozen=True)
class Operacao:
    metodo: str
    caminho: object  # função da escola
    permissao: Permissao | None
    corpo: object = None  # função da escola
    quem: str = "professor"  # papel que consegue
    ok: int = 200
    fora: int | str = 404  # o que um professor de fora recebe: um código ou "vazio" (lista sem nada)


def _em(modelo):
    return lambda e: modelo.format(
        curso=e["turma"].curso_id,
        turma=e["turma"].pk,
        disciplina=e["diarios"][0].disciplina_id,
        diario=e["diarios"][0].pk,
        matricula=e["estudante"].matricula,
        importacao=e["vigentes"][0].pk,
        pedido=e.get("pedido"),
    )


def _pdf(_escola):
    return {
        "arquivos": [SimpleUploadedFile("boletim.pdf", boletins.BOLETIM_EXEMPLO.read_bytes())],
        "bimestre_corte": 4,
    }


EM_JSON = {"formato": "json"}
OPERACOES = {
    "eu": Operacao("get", _em("eu/"), None, fora=200),
    "cursos_list": Operacao("get", _em("cursos/"), P.CADASTROS_LER, fora="vazio"),
    "cursos_retrieve": Operacao("get", _em("cursos/{curso}/"), P.CADASTROS_LER),
    "cursos_create": Operacao(
        "post",
        _em("cursos/"),
        P.CADASTROS_ESCREVER,
        lambda e: {"codigo": "999", "nome": "Curso novo"},
        quem="admin",
        ok=201,
        fora=403,
    ),
    "cursos_partial_update": Operacao(
        "patch", _em("cursos/{curso}/"), P.CADASTROS_ESCREVER, lambda e: {"nome": "Outro nome"}, quem="admin"
    ),
    "turmas_list": Operacao("get", _em("turmas/"), P.CADASTROS_LER, fora="vazio"),
    "turmas_retrieve": Operacao("get", _em("turmas/{turma}/"), P.CADASTROS_LER),
    "turmas_create": Operacao(
        "post",
        _em("turmas/"),
        P.CADASTROS_ESCREVER,
        lambda e: {"curso": e["turma"].curso_id, "ano_letivo": 2023, "identificador": "2023.1.B"},
        quem="coordenador",
        ok=201,
        fora=403,
    ),
    "turmas_partial_update": Operacao(
        "patch", _em("turmas/{turma}/"), P.CADASTROS_ESCREVER, lambda e: {"serie": 2}, quem="coordenador"
    ),
    "turmas_indicadores_retrieve": Operacao("get", _em("turmas/{turma}/indicadores/"), P.ESTUDANTES_LER),
    "turmas_relatorio_create": Operacao(
        "post", _em("turmas/{turma}/relatorio/"), P.RELATORIOS_GERAR, lambda e: EM_JSON
    ),
    "disciplinas_list": Operacao("get", _em("disciplinas/"), P.CADASTROS_LER, fora="vazio"),
    "disciplinas_retrieve": Operacao("get", _em("disciplinas/{disciplina}/"), P.CADASTROS_LER),
    "disciplinas_create": Operacao(
        "post",
        _em("disciplinas/"),
        P.CADASTROS_ESCREVER,
        lambda e: {"curso": e["turma"].curso_id, "codigo": "TIN.9999", "nome": "Nova"},
        quem="coordenador",
        ok=201,
        fora=403,
    ),
    "disciplinas_partial_update": Operacao(
        "patch",
        _em("disciplinas/{disciplina}/"),
        P.CADASTROS_ESCREVER,
        lambda e: {"optativa": True},
        quem="coordenador",
    ),
    "diarios_list": Operacao("get", _em("diarios/"), P.CADASTROS_LER, fora="vazio"),
    "diarios_retrieve": Operacao("get", _em("diarios/{diario}/"), P.CADASTROS_LER),
    "diarios_create": Operacao(
        "post",
        _em("diarios/"),
        P.CADASTROS_ESCREVER,
        lambda e: {
            "codigo": "99999",
            "curso": e["turma"].curso_id,
            "disciplina": e["diarios"][0].disciplina_id,
            "ano_letivo": 2023,
        },
        quem="coordenador",
        ok=201,
        fora=403,
    ),
    "diarios_partial_update": Operacao(
        "patch",
        _em("diarios/{diario}/"),
        P.CADASTROS_ESCREVER,
        lambda e: {"professor": e["colega"].email},
        quem="coordenador",
    ),
    "diarios_versoes_list": Operacao("get", _em("diarios/{diario}/versoes/"), P.ESTUDANTES_LER),
    "diarios_notas_retrieve": Operacao("get", _em("diarios/{diario}/notas/"), P.ESTUDANTES_LER),
    "diarios_indicadores_retrieve": Operacao("get", _em("diarios/{diario}/indicadores/"), P.ESTUDANTES_LER),
    "diarios_riscos_retrieve": Operacao(
        "get", _em("diarios/{diario}/riscos/?nivel_minimo=ADEQUADO"), P.ESTUDANTES_LER
    ),
    "diarios_relatorio_create": Operacao(
        "post", _em("diarios/{diario}/relatorio/"), P.RELATORIOS_GERAR, lambda e: EM_JSON
    ),
    "estudantes_list": Operacao("get", _em("estudantes/"), P.ESTUDANTES_LER, fora="vazio"),
    "estudantes_retrieve": Operacao("get", _em("estudantes/{matricula}/"), P.ESTUDANTES_LER),
    "estudantes_indicadores_retrieve": Operacao(
        "get", _em("estudantes/{matricula}/indicadores/"), P.ESTUDANTES_LER
    ),
    "estudantes_relatorio_create": Operacao(
        "post", _em("estudantes/{matricula}/relatorio/"), P.RELATORIOS_GERAR, lambda e: EM_JSON
    ),
    "importacoes_list": Operacao("get", _em("importacoes/"), P.BOLETINS_ENVIAR, fora="vazio"),
    "importacoes_retrieve": Operacao("get", _em("importacoes/{importacao}/"), P.BOLETINS_ENVIAR),
    "importacoes_create": Operacao(
        "post", _em("importacoes/"), P.BOLETINS_ENVIAR, _pdf, ok=202, fora=202
    ),  # qualquer pessoa ativa envia; o diário de outro professor é recusado na leitura
    "relatorios_retrieve": Operacao("get", _em("relatorios/{pedido}/"), P.RELATORIOS_GERAR),
    "relatorios_arquivo_retrieve": Operacao("get", _em("relatorios/{pedido}/arquivo/"), P.RELATORIOS_GERAR),
}
TODAS = pytest.mark.parametrize("nome", OPERACOES)


@pytest.fixture
def cenario(escola, django_capture_on_commit_callbacks):
    """A escola com um relatório da fila já pronto, pedido pelo professor."""
    alvo = relatorios.obter_alvo(escola["professor"], Tipo.DIARIO, pk=escola["diarios"][0].pk)
    with django_capture_on_commit_callbacks(execute=True):
        escola["pedido"] = relatorios.pedir(escola["professor"], alvo, Formato.PDF).pk
    return escola | {"admin": AdminFactory()}


def _chamar(client, escola, operacao, cabecalho=None):
    corpo = operacao.corpo(escola) if operacao.corpo else None
    tipo = {} if corpo is None or "arquivos" in corpo else {"content_type": "application/json"}
    endereco = "/api/v1/" + operacao.caminho(escola)
    return getattr(client, operacao.metodo)(endereco, corpo, **tipo, **(cabecalho or {}))


def _operacoes_do_contrato() -> dict:
    return {
        o["operationId"]: (metodo, caminho, o)
        for caminho, metodos in contrato()["paths"].items()
        for metodo, o in metodos.items()
    }


# --- Contrato ---------------------------------------------------------------------------------------


def test_contrato_valido_e_completo():
    validate_schema(contrato())
    operacoes = _operacoes_do_contrato()
    assert set(operacoes) == set(OPERACOES), "atualize a tabela OPERACOES"
    for nome, (metodo, _, o) in operacoes.items():
        assert metodo == OPERACOES[nome].metodo, nome
        assert all(o[campo] for campo in ("summary", "description", "tags")), nome
        assert {"401", "403", "429"} <= set(o["responses"]), nome
        permissao = OPERACOES[nome].permissao
        assert (f"`{permissao}`" if permissao else "qualquer credencial") in o["description"], nome


def test_ordem_dos_endpoints_e_sempre_a_mesma():
    fora_de_ordem = [
        ("/api/v1/b/", "", "PATCH", None),
        ("/api/v1/b/", "", "GET", None),
        ("/api/openapi.json", "", "GET", None),
        ("/api/v1/a/", "", "POST", None),
        ("/api/v1/a/", "", "GET", None),
    ]
    assert [(e[0][-2], e[2]) for e in so_a_api(fora_de_ordem)] == [
        ("b", "GET"),
        ("b", "PATCH"),
        ("a", "GET"),
        ("a", "POST"),
    ]


def test_toda_rota_da_api_esta_no_contrato():
    documentados = {(m, c) for m, c, _ in _operacoes_do_contrato().values()}
    esperados = set()
    api = next(p for p in get_resolver().url_patterns if getattr(p, "app_name", "") == "api")
    for padrao in api.url_patterns:
        internos = [(f"{padrao.pattern}{i.pattern}", i.callback) for i in getattr(padrao, "url_patterns", [])]
        for _, view in internos or [(str(padrao.pattern), padrao.callback)]:
            if hasattr(view, "actions"):  # viewset: método HTTP → ação
                esperados |= {(m, view.cls, a) for m, a in view.actions.items() if m != "head"}
    assert len(esperados) == len(documentados) - 1  # mais o /eu/, que não é viewset


def _validar(resposta, esquema: dict) -> None:
    documento = {**esquema, "components": contrato()["components"]}
    erros = [
        f"{list(e.absolute_path)}: {e.message[:200]}"
        for e in Draft202012Validator(documento).iter_errors(resposta.json())
    ]
    assert not erros, erros[:5]


# --- Matriz de permissões ---------------------------------------------------------------------------


@TODAS
def test_sem_credencial_ou_com_token_errado_responde_401(client, cenario, nome):
    for cabecalho in ({}, {"headers": {"Authorization": "Bearer suapv2_naoexiste_segredo"}}):
        resposta = _chamar(client, cenario, OPERACOES[nome], cabecalho)
        assert resposta.status_code == 401
        assert resposta["WWW-Authenticate"] == "Bearer"
        assert resposta.json()["detail"]


@TODAS
def test_so_com_a_permissao_certa_e_a_resposta_segue_o_contrato(client, cenario, credencial, nome):
    operacao = OPERACOES[nome]
    pessoa = cenario[operacao.quem]
    if operacao.permissao:
        outras = [p for p in Permissao if p != operacao.permissao]
        negada = _chamar(client, cenario, operacao, credencial(pessoa, *outras))
        assert negada.status_code == 403
    exata = [operacao.permissao] if operacao.permissao else [Permissao.BOLETINS_ENVIAR]
    resposta = _chamar(client, cenario, operacao, credencial(pessoa, *exata))
    assert resposta.status_code == operacao.ok, resposta.content[:500]
    assert resposta["Cache-Control"] == "private, no-store"
    _, _, documentada = _operacoes_do_contrato()[nome]
    tipo = resposta["Content-Type"].split(";")[0]
    conteudo = documentada["responses"][str(operacao.ok)]["content"][tipo]
    if tipo == "application/json":
        _validar(resposta, conteudo["schema"])


@TODAS
def test_professor_de_fora_nao_ve_nem_grava(client, cenario, credencial, nome):
    """Mesmo com todas as permissões, a credencial não passa do escopo da pessoa (e a sessão também não)."""
    operacao = OPERACOES[nome]
    estranho = ProfessorFactory()
    client.force_login(estranho)
    for cabecalho in (credencial(estranho), {}):
        resposta = _chamar(client, cenario, operacao, cabecalho)
        if operacao.fora == "vazio":
            assert (resposta.status_code, resposta.json()["count"]) == (200, 0)
        elif nome == "importacoes_create" and not cabecalho:
            assert resposta.status_code == 400  # o mesmo arquivo, já enviado na volta anterior
        else:
            assert resposta.status_code == operacao.fora
        if resposta.status_code >= 400:
            _validar(resposta, {"$ref": "#/components/schemas/Erro"})


ESCRITAS = [n for n, o in OPERACOES.items() if o.permissao == Permissao.CADASTROS_ESCREVER]


@pytest.mark.parametrize("nome", ESCRITAS)
def test_quem_ve_mas_nao_gerencia_recebe_403(client, cenario, credencial, nome):
    pessoas = ["professor"] + (["coordenador"] if nome.startswith("cursos") else [])
    for pessoa in pessoas:
        assert _chamar(client, cenario, OPERACOES[nome], credencial(cenario[pessoa])).status_code == 403


def test_contrato_e_documentacao_pedem_login(client, credencial):
    professor = ProfessorFactory()
    assert client.get(reverse("api:contrato")).status_code == 401
    assert client.get(reverse("api:documentacao")).status_code == 302
    com_token = client.get(reverse("api:contrato"), **credencial(professor, Permissao.CADASTROS_LER))
    assert com_token.status_code == 200
    client.force_login(professor)
    assert client.get(reverse("api:contrato")).json()["info"]["title"] == "API do SUAP V2"
    pagina = client.get(reverse("api:documentacao")).content.decode()
    assert "swagger-ui-bundle" in pagina
    assert "https://" not in pagina  # nada vem de fora
