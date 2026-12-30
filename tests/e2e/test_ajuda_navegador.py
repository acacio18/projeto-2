"""Ajuda (E10) no Chromium: chegar pelo cabeçalho e pelo menu, sumário, larguras e acessibilidade."""

import pytest
from axe_playwright_python.sync_playwright import Axe
from playwright.sync_api import expect

from tests.apoio.fabricas import AdminFactory
from tests.e2e.test_paineis_navegador import REGRAS_WCAG, _entrar

pytestmark = [pytest.mark.e2e, pytest.mark.django_db(transaction=True)]
ADMIN = "ada.admin@ifpb.edu.br"


@pytest.fixture
def logado(page, live_server):
    AdminFactory(email=ADMIN, nome="Ada Lovelace")
    page.goto(f"{live_server.url}/entrar/")
    _entrar(page, live_server.url, ADMIN)
    return page


def test_abrir_pelo_cabecalho_e_seguir_o_sumario(logado, live_server):
    logado.get_by_role("link", name="Ajuda", exact=True).locator("visible=true").click()
    expect(logado.get_by_role("heading", level=1)).to_have_text("Ajuda")
    logado.get_by_role("link", name="Riscos e recomendações").click()
    titulo = logado.get_by_role("heading", name="Riscos e recomendações")
    expect(titulo).to_be_in_viewport()
    cabecalho = logado.locator(".cabecalho").bounding_box()
    assert titulo.bounding_box()["y"] >= cabecalho["y"] + cabecalho["height"]  # não fica atrás dele


@pytest.mark.parametrize("largura", [375, 768, 1024, 1440])
def test_larguras_e_acessibilidade(logado, live_server, largura):
    logado.set_viewport_size({"width": largura, "height": 900})
    logado.goto(f"{live_server.url}/ajuda/")
    assert logado.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
    if largura >= 1024:  # com o botão novo, o cabeçalho continua em uma linha
        assert logado.locator(".cabecalho").bounding_box()["height"] < 80
    for tema in ("light", "dark"):
        logado.emulate_media(color_scheme=tema, reduced_motion="reduce")
        logado.reload()  # a troca de tema com a página aberta passa por cores intermediárias
        resultado = Axe().run(logado, options=REGRAS_WCAG)
        assert resultado.violations_count == 0, resultado.generate_report()


def test_abrir_pelo_menu_no_celular(logado):
    logado.set_viewport_size({"width": 375, "height": 800})
    logado.get_by_role("button", name="Abrir menu de navegação").click()
    logado.get_by_role("navigation").get_by_role("link", name="Ajuda").click()
    expect(logado.get_by_role("heading", level=1)).to_have_text("Ajuda")
