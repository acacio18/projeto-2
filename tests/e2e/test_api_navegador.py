"""Integrações e documentação da API (E8) no Chromium: criar, copiar e revogar um token; testar um
endpoint na própria página; larguras de 375 a 1440 px e acessibilidade (axe-core, WCAG 2.1 A e AA)."""

import pytest
from axe_playwright_python.sync_playwright import Axe
from django.core.cache import cache
from django.test import Client
from django.utils import timezone
from playwright.sync_api import expect

from apps.academico.models import Curso
from apps.api import servicos
from apps.api.models import ClienteApi, Permissao
from tests.apoio.fabricas import AdminFactory, CursoFactory, ProfessorFactory
from tests.e2e.test_paineis_navegador import REGRAS_WCAG, _entrar

pytestmark = [pytest.mark.e2e, pytest.mark.django_db(transaction=True)]

ADMIN = "ada.admin@ifpb.edu.br"


def _integracoes():
    """Um administrador, um professor e integrações em cada situação."""
    cache.clear()
    admin = AdminFactory(email=ADMIN, nome="Ada Lovelace")
    professor = ProfessorFactory(email="prof@ifpb.edu.br", nome="Cecília Meireles")
    CursoFactory(codigo="211", nome="Técnico em Informática")
    clientes = [
        servicos.criar_cliente(por=admin, nome=nome, usuario=pessoa, permissoes=permissoes, validade_dias=90)[
            0
        ]
        for nome, pessoa, permissoes in (
            ("Painel do campus", admin, [Permissao.CADASTROS_LER, Permissao.ESTUDANTES_LER]),
            ("Envio automático de boletins", professor, [Permissao.BOLETINS_ENVIAR]),
            ("Planilha antiga", professor, list(Permissao)),
        )
    ]
    servicos.revogar_cliente(por=admin, cliente=clientes[2])
    ClienteApi.objects.filter(pk=clientes[1].pk).update(expira_em=timezone.now())
    return clientes


def _abrir_documentacao(page, base):
    page.goto(f"{base}/api/")
    expect(page.locator(".opblock").first).to_be_visible(timeout=15_000)


def _caminhos(clientes):
    return [
        "/cadastros/",
        "/cadastros/integracoes/",
        "/cadastros/integracoes/nova/",
        f"/cadastros/integracoes/{clientes[0].pk}/revogar/",
    ]


def _criar_token(page, base, nome="Boletim eletrônico"):
    page.goto(f"{base}/cadastros/integracoes/")
    page.get_by_role("link", name="Nova integração").click()
    page.get_by_label("Nome do sistema").fill(nome)
    page.get_by_label("Age em nome de").select_option(label="Cecília Meireles (Professor)")
    page.get_by_label("Consultar cursos, turmas, disciplinas e diários").check()
    page.get_by_role("button", name="Criar token").click()
    expect(page.get_by_role("heading", level=1)).to_have_text("Token criado")


def test_admin_cria_copia_e_revoga(page, live_server):
    _integracoes()
    page.context.grant_permissions(["clipboard-read", "clipboard-write"])
    _entrar(page, live_server.url, ADMIN)
    _criar_token(page, live_server.url)
    token = page.get_by_role("textbox", name="Token").input_value()
    page.get_by_role("button", name="Copiar token").click()
    expect(page.get_by_role("button", name="Copiado")).to_be_visible()
    assert page.evaluate("navigator.clipboard.readText()") == token
    cabecalho = {"headers": {"Authorization": f"Bearer {token}"}}
    assert Client().get("/api/v1/eu/", **cabecalho).status_code == 200

    page.get_by_role("link", name="Já guardei o token").click()
    page.get_by_role("link", name="Revogar o acesso de Boletim eletrônico").click()
    page.get_by_role("button", name="Sim, revogar").click()
    expect(page.get_by_text("O acesso de “Boletim eletrônico” foi revogado.")).to_be_visible()
    assert Client().get("/api/v1/eu/", **cabecalho).status_code == 401


def test_sem_escolher_nada_o_formulario_explica(page, live_server):
    _integracoes()
    _entrar(page, live_server.url, ADMIN)
    page.goto(f"{live_server.url}/cadastros/integracoes/nova/")
    page.get_by_role("button", name="Criar token").click()
    expect(page.get_by_text("Escolha pelo menos uma permissão.")).to_be_visible()
    expect(page.get_by_role("group", name="O que este sistema pode fazer")).to_be_visible()


def test_testar_um_endpoint_na_documentacao(page, live_server):
    """Consulta e gravação pela sessão, com o CSRF; nenhum pedido sai para outro endereço."""
    _integracoes()
    fora = []
    page.on("request", lambda r: None if r.url.startswith((live_server.url, "data:")) else fora.append(r.url))
    _entrar(page, live_server.url, ADMIN)
    _abrir_documentacao(page, live_server.url)
    consulta = page.locator("#operations-Acesso-eu")
    consulta.locator(".opblock-summary-control").click()
    consulta.get_by_role("button", name="Try it out").click()
    consulta.get_by_role("button", name="Execute").click()
    expect(consulta.locator(".live-responses-table .response .response-col_status")).to_contain_text("200")
    expect(consulta.locator(".live-responses-table")).to_contain_text("Ada Lovelace")

    gravacao = page.locator("#operations-Cadastros-cursos_create")
    gravacao.locator(".opblock-summary-control").click()
    gravacao.get_by_role("button", name="Try it out").click()
    gravacao.locator("textarea").first.fill('{"codigo": "999", "nome": "Curso pela documentação"}')
    gravacao.get_by_role("button", name="Execute").click()
    expect(gravacao.locator(".live-responses-table .response .response-col_status")).to_contain_text("201")
    assert Curso.objects.filter(codigo="999").exists()
    assert fora == []


@pytest.mark.parametrize("largura", [375, 768, 1024, 1440])
def test_api_sem_rolagem_horizontal(page, live_server, largura):
    clientes = _integracoes()
    page.set_viewport_size({"width": largura, "height": 800})
    _entrar(page, live_server.url, ADMIN)
    cabe = "document.documentElement.scrollWidth <= window.innerWidth"
    for caminho in _caminhos(clientes):
        page.goto(live_server.url + caminho)
        assert page.evaluate(cabe), (caminho, largura)
    _criar_token(page, live_server.url)
    assert page.evaluate(cabe)
    _abrir_documentacao(page, live_server.url)
    page.locator("#operations-Cadastros-diarios_list .opblock-summary-control").click()
    assert page.evaluate(cabe)


@pytest.mark.parametrize("tema", ["light", "dark"])
def test_api_sem_violacoes_de_acessibilidade(page, live_server, tema):
    clientes = _integracoes()
    page.set_default_timeout(8_000)
    page.emulate_media(color_scheme=tema, reduced_motion="reduce")
    _entrar(page, live_server.url, ADMIN)
    axe = Axe()

    def conferir(nome):
        resultado = axe.run(page, options=REGRAS_WCAG)
        assert resultado.violations_count == 0, f"{nome} ({tema}):\n{resultado.generate_report()}"

    for caminho in _caminhos(clientes):
        page.goto(live_server.url + caminho)
        conferir(caminho)
    _criar_token(page, live_server.url)
    conferir("token criado")
    _abrir_documentacao(page, live_server.url)
    conferir("documentação")
    for operacao in ("-eu", "-cursos_create", "-diarios_riscos_retrieve"):
        page.locator(f".opblock[id$='{operacao}'] .opblock-summary-control").click()
    page.locator("#operations-Acesso-eu").get_by_role("button", name="Try it out").click()
    page.locator("#operations-Acesso-eu").get_by_role("button", name="Execute").click()
    expect(page.locator("#operations-Acesso-eu .live-responses-table")).to_contain_text("Ada Lovelace")
    conferir("documentação aberta")
