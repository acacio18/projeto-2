"""Exportação no Chromium (E7): baixar cada formato, a fila do PDF grande, larguras, teclado e axe-core."""

import json
from datetime import timedelta

import pytest
from axe_playwright_python.sync_playwright import Axe
from django.utils import timezone
from playwright.sync_api import expect

from apps.contas.models import Usuario
from apps.relatorios.models import RelatorioNaFila, StatusRelatorio
from tests.e2e.test_paineis_navegador import REGRAS_WCAG, _entrar, _escola

pytestmark = [pytest.mark.e2e, pytest.mark.django_db(transaction=True)]


@pytest.fixture(autouse=True)
def _arquivos_no_temporario(settings, tmp_path):
    settings.MEDIA_ROOT = str(tmp_path)


def _pedido(escola, status):
    return RelatorioNaFila.objects.create(
        tipo="turma",
        objeto_id=escola["turma"].pk,
        formato="pdf",
        status=status,
        pedido_por=Usuario.objects.get(email="coord@ifpb.edu.br"),
        expira_em=timezone.now() + timedelta(hours=24),
    )


def _caminhos(escola):
    return [
        f"/relatorios/turmas/{escola['turma'].pk}/",
        f"/relatorios/diarios/{escola['diarios'][3].pk}/",
        f"/relatorios/estudantes/{escola['aluno'].matricula}/",
        *(
            f"/relatorios/pedidos/{_pedido(escola, status).pk}/"
            for status in (StatusRelatorio.NA_FILA, StatusRelatorio.PRONTO, StatusRelatorio.FALHOU)
        ),
    ]


def test_do_painel_da_turma_aos_4_arquivos(page, live_server):
    escola = _escola()
    _entrar(page, live_server.url, "coord@ifpb.edu.br")
    page.goto(f"{live_server.url}/turmas/{escola['turma'].pk}/")
    page.get_by_role("link", name="Exportar").click()
    expect(page.get_by_role("heading", level=1)).to_have_text("Relatório e exportação")
    for botao, extensao in (("PDF", "pdf"), ("Excel", "xlsx"), ("CSV", "csv"), ("JSON", "json")):
        with page.expect_download() as espera:
            page.get_by_role("button", name=f"Baixar {botao}").click()
        assert espera.value.suggested_filename.startswith("turma-2023-1-a-2023-")
        assert espera.value.suggested_filename.endswith(f".{extensao}")
    dados = json.loads(espera.value.path().read_text(encoding="utf-8"))
    assert dados["turma"]["identificador"] == "2023.1.A"
    # Depois de baixar, a página continua utilizável (o botão não fica preso em "carregando").
    expect(page.get_by_role("button", name="Baixar PDF")).to_be_enabled()


def test_estudante_e_versao_do_diario_pelo_teclado(page, live_server):
    escola = _escola()
    _entrar(page, live_server.url, "prof@ifpb.edu.br")
    page.goto(f"{live_server.url}/estudantes/{escola['aluno'].matricula}/")
    page.get_by_role("link", name="Exportar").focus()
    page.keyboard.press("Enter")
    expect(page.get_by_role("link", name=escola["aluno"].nome)).to_be_visible()  # "voltar"
    page.get_by_role("button", name="Baixar CSV").focus()
    with page.expect_download() as espera:
        page.keyboard.press("Enter")
    assert escola["aluno"].matricula not in espera.value.suggested_filename
    page.goto(f"{live_server.url}/diarios/{escola['diarios'][0].pk}/")
    page.get_by_role("link", name="Versão 1").click()
    page.get_by_role("link", name="Exportar").click()
    expect(page.get_by_text("versão 1 das notas (anterior à vigente)")).to_be_visible()


def test_pdf_grande_passa_pela_fila(page, live_server, settings):
    settings.RELATORIOS_LINHAS_NA_HORA = 10
    escola = _escola()
    _entrar(page, live_server.url, "coord@ifpb.edu.br")
    page.goto(f"{live_server.url}/relatorios/turmas/{escola['turma'].pk}/")
    page.get_by_role("button", name="Preparar PDF").click()
    expect(page.get_by_text("O relatório está pronto.")).to_be_visible()
    with page.expect_download() as espera:
        page.get_by_role("link", name="Baixar PDF").click()
    assert espera.value.path().read_bytes().startswith(b"%PDF-")


def test_pagina_da_fila_se_atualiza_sozinha(page, live_server):
    escola = _escola()
    pedido = _pedido(escola, StatusRelatorio.GERANDO)
    _entrar(page, live_server.url, "coord@ifpb.edu.br")
    page.goto(f"{live_server.url}/relatorios/pedidos/{pedido.pk}/")
    expect(page.get_by_text("Gerando o arquivo")).to_be_visible()
    RelatorioNaFila.objects.filter(pk=pedido.pk).update(status=StatusRelatorio.PRONTO)
    expect(page.get_by_text("O relatório está pronto.")).to_be_visible(timeout=10_000)


@pytest.mark.parametrize("tema", ["light", "dark"])
def test_exportacao_sem_violacoes_e_sem_rolagem_horizontal(page, live_server, tema):
    escola = _escola()
    page.emulate_media(color_scheme=tema)
    _entrar(page, live_server.url, "coord@ifpb.edu.br")
    for caminho in _caminhos(escola):
        page.goto(live_server.url + caminho)
        for largura in (375, 768, 1024, 1440):
            page.set_viewport_size({"width": largura, "height": 800})
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), (
                caminho,
                largura,
            )
        resultado = Axe().run(page, options=REGRAS_WCAG)
        assert resultado.violations_count == 0, f"{caminho}: {resultado.generate_report()}"
