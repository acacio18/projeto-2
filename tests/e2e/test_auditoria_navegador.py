"""Auditoria (E9) no Chromium: filtrar, ver, exportar e conferir; larguras de 375 a 1440 px e
acessibilidade (axe-core, WCAG 2.1 A e AA) nos dois temas."""

import pytest
from axe_playwright_python.sync_playwright import Axe
from django.core.cache import cache
from django.db import connection
from django.test import RequestFactory
from playwright.sync_api import expect

from apps.auditoria.models import EventoAuditoria, TipoEvento
from apps.auditoria.registro import registrar
from tests.apoio.fabricas import AdminFactory, DiarioFactory, ProfessorFactory
from tests.e2e.test_paineis_navegador import REGRAS_WCAG, _entrar

pytestmark = [pytest.mark.e2e, pytest.mark.django_db(transaction=True)]

ADMIN = "ada.admin@ifpb.edu.br"
FIREFOX = "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:146.0) Gecko/20100101 Firefox/146.0"


def _trilha() -> int:
    """Eventos de vários tipos; devolve o número de um com mudanças e textos longos."""
    cache.clear()
    pedido = RequestFactory().get("/", REMOTE_ADDR="198.51.100.23", HTTP_USER_AGENT=FIREFOX)
    admin = AdminFactory(email=ADMIN, nome="Ada Lovelace")
    professor = ProfessorFactory(email="cecilia.meireles@ifpb.edu.br", nome="Cecília Meireles")
    diario = DiarioFactory(professor=professor)
    comum = {"request": pedido, "usuario": professor}
    registrar(TipoEvento.LOGIN_FALHA, request=pedido, email_informado="cecilia.meireles@ifpb.edu.br")
    registrar(TipoEvento.LOGIN_SUCESSO, **comum)
    registrar(TipoEvento.IMPORTACAO_RECEBIDA, objeto=diario, tamanho=48213, **comum)
    registrar(TipoEvento.VERSAO_CONFIRMADA, objeto=diario, versao=2, **comum)
    registrar(TipoEvento.RELATORIO_GERADO, objeto=diario, formato="pdf", **comum)
    registrar(TipoEvento.ACESSO_NEGADO, rota="usuarios/<int:pk>/", metodo="GET", **comum)
    registrar(TipoEvento.LIMITE_ATINGIDO, request=pedido, onde="login")
    registrar(TipoEvento.CLIENTE_API_USADO, **comum)
    alterado = registrar(
        TipoEvento.USUARIO_ALTERADO,
        request=pedido,
        usuario=admin,
        objeto=professor,
        mudancas={
            "nome": {"de": "Cecília Benevides de Carvalho", "para": "Cecília Meireles"},
            "perfil": {"de": "PROFESSOR", "para": "COORDENADOR"},
        },
    )
    return alterado.numero


def _adulterar():
    with connection.cursor() as cursor:
        cursor.execute("ALTER TABLE auditoria_eventoauditoria DISABLE TRIGGER auditoria_somente_insercao")
        cursor.execute("UPDATE auditoria_eventoauditoria SET ip = '203.0.113.99' WHERE numero = 2")
        cursor.execute("DELETE FROM auditoria_eventoauditoria WHERE numero IN (5, 6)")
        cursor.execute("ALTER TABLE auditoria_eventoauditoria ENABLE TRIGGER auditoria_somente_insercao")


def test_filtrar_ver_e_exportar(page, live_server, tmp_path):
    _trilha()
    _entrar(page, live_server.url, ADMIN)
    page.get_by_role("link", name="Auditoria").first.click()
    expect(page.get_by_role("heading", level=1)).to_have_text("Auditoria")
    page.get_by_label("Tipo de evento").select_option(label="Usuário alterado")
    page.get_by_role("button", name="Filtrar").click()
    expect(page.get_by_text("1 evento com esses filtros")).to_be_visible()
    with page.expect_download() as baixado:
        page.get_by_role("button", name="Exportar 1 evento (CSV)").click()
    baixado.value.save_as(tmp_path / "a.csv")
    assert "USUARIO_ALTERADO" in (tmp_path / "a.csv").read_text(encoding="utf-8-sig")
    page.get_by_role("link", name="Ver o evento").click()
    expect(page.get_by_role("heading", level=1)).to_have_text("Usuário alterado")
    expect(page.get_by_text("Perfil: Professor → Coordenador")).to_be_visible()


def test_copiar_o_codigo_conferir_e_descobrir_a_adulteracao(page, live_server):
    _trilha()
    page.context.grant_permissions(["clipboard-read", "clipboard-write"])
    _entrar(page, live_server.url, ADMIN)
    page.goto(f"{live_server.url}/auditoria/integridade/")
    page.get_by_role("button", name="Copiar código").click()
    expect(page.get_by_role("button", name="Copiado")).to_be_visible()
    codigo = page.evaluate("navigator.clipboard.readText()")
    page.get_by_label("Código anotado antes").fill(codigo)
    page.get_by_role("button", name="Conferir").click()
    expect(page.get_by_text("Nenhuma adulteração encontrada.")).to_be_visible()
    _adulterar()
    page.get_by_role("button", name="Conferir").click()
    expect(page.get_by_text("O evento 2 foi alterado ou não foi gravado pelo sistema.")).to_be_visible()
    expect(page.get_by_text("Faltam os eventos de 5 a 6.")).to_be_visible()


def _caminhos(evento):
    return ["/auditoria/", "/auditoria/?ip=999", f"/auditoria/{evento}/", "/auditoria/integridade/"]


@pytest.mark.parametrize("largura", [375, 768, 1024, 1440])
def test_sem_rolagem_horizontal(page, live_server, largura):
    evento = _trilha()
    page.set_viewport_size({"width": largura, "height": 800})
    _entrar(page, live_server.url, ADMIN)
    for caminho in _caminhos(evento):
        page.goto(live_server.url + caminho)
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), (caminho, largura)
        if largura >= 1024:  # com o item novo, o menu continua em uma linha
            assert page.locator(".cabecalho").bounding_box()["height"] < 80


@pytest.mark.parametrize("tema", ["light", "dark"])
def test_sem_violacoes_de_acessibilidade(page, live_server, tema):
    evento = _trilha()
    page.emulate_media(color_scheme=tema, reduced_motion="reduce")
    _entrar(page, live_server.url, ADMIN)
    axe = Axe()

    def conferir(nome):
        resultado = axe.run(page, options=REGRAS_WCAG)
        assert resultado.violations_count == 0, f"{nome} ({tema}):\n{resultado.generate_report()}"

    for caminho in _caminhos(evento):
        page.goto(live_server.url + caminho)
        conferir(caminho)
    _adulterar()
    page.get_by_role("button", name="Conferir").click()
    expect(page.get_by_role("heading", name="O que está errado")).to_be_visible()
    conferir("adulterada")
    page.goto(f"{live_server.url}/painel/")
    conferir("painel com alerta")
    assert EventoAuditoria.objects.filter(tipo=TipoEvento.AUDITORIA_VERIFICADA).count() == 1
