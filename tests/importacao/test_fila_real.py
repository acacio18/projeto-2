"""A fila de verdade: um ``qcluster`` em outro processo lê o boletim enviado e gera o relatório pedido.

Os outros testes rodam a fila na hora, no mesmo processo (``sync``). Este confere a montagem de
produção e de desenvolvimento: a tarefa vai para a tabela da fila no PostgreSQL, o processo do
``qcluster`` (iniciado como no ``scripts/dev.ps1``) a executa e o gancho final roda.
"""

import os
import subprocess  # nosec B404 - inicia o próprio manage.py do projeto, sem entrada externa
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import quote

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django_q.conf import Conf

from apps.importacao import envio
from apps.importacao import servicos as versoes
from apps.importacao.models import Importacao, StatusImportacao
from apps.relatorios import servicos as relatorios
from apps.relatorios.models import Formato, StatusRelatorio, Tipo
from tests.apoio import boletins_simulados as simulados
from tests.apoio.fabricas import ProfessorFactory

pytestmark = [pytest.mark.fila, pytest.mark.django_db(transaction=True)]

RAIZ = Path(__file__).resolve().parents[2]


def _url_do_banco_de_teste() -> str:
    d = connection.settings_dict
    usuario, senha = quote(d["USER"], safe=""), quote(d["PASSWORD"], safe="")
    return f"postgres://{usuario}:{senha}@{d['HOST'] or 'localhost'}:{d['PORT'] or 5432}/{d['NAME']}"


def _encerrar(processo: subprocess.Popen) -> None:
    if sys.platform == "win32":
        # o qcluster cria processos filhos: encerra a árvore inteira, como o dev.ps1
        subprocess.run(  # nosec B603 B607 - comando fixo do Windows, sem entrada externa
            ["taskkill", "/PID", str(processo.pid), "/T", "/F"], capture_output=True, check=False
        )
    else:
        processo.kill()
    processo.wait(timeout=30)


@contextmanager
def _qcluster(pasta_dos_arquivos):
    ambiente = {
        **os.environ,
        "DJANGO_SETTINGS_MODULE": "config.settings.dev",
        "DATABASE_URL": _url_do_banco_de_teste(),
        "DJANGO_MEDIA_ROOT": str(pasta_dos_arquivos),
        "FILA_PROCESSOS": "1",
    }
    processo = subprocess.Popen(  # nosec B603 - o próprio Python do .venv com o manage.py do projeto
        [sys.executable, str(RAIZ / "manage.py"), "qcluster"],
        cwd=RAIZ,
        env=ambiente,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        yield
    finally:
        _encerrar(processo)


def _esperar_enquanto(objeto, *em_andamento) -> None:
    limite = time.monotonic() + 90
    while time.monotonic() < limite:
        objeto.refresh_from_db()
        if objeto.status not in em_andamento:
            return
        time.sleep(0.5)


@pytest.fixture
def fila(settings, tmp_path, monkeypatch):
    settings.MEDIA_ROOT = str(tmp_path)
    monkeypatch.setattr(Conf, "SYNC", False)  # a tarefa vai para a fila no banco, não roda aqui
    return tmp_path


def test_qcluster_le_o_boletim_enviado(fila, boletim_exemplo):
    lote = envio.receber_envio(
        por=ProfessorFactory(),
        arquivos_enviados=[SimpleUploadedFile("boletim.pdf", boletim_exemplo.read_bytes())],
        bimestre_corte=4,
    )
    importacao = lote.importacoes.get()
    assert importacao.status == StatusImportacao.RECEBIDA

    with _qcluster(fila):
        _esperar_enquanto(importacao, StatusImportacao.RECEBIDA, StatusImportacao.PROCESSANDO)

    assert importacao.status == StatusImportacao.AGUARDANDO_CONFIRMACAO
    assert importacao.diario.codigo == "70764"
    assert importacao.relatorio_validacao["metodo"] == "TEXTO"
    assert Importacao.objects.count() == 1


def test_qcluster_gera_o_relatorio_pedido(fila):
    professor = ProfessorFactory()
    dados = simulados.dados_completos(simulados.DISCIPLINAS[0])
    versao = versoes.registrar_versao(por=professor, dados=dados, bimestre_corte=4, sha256="a" * 64)
    versao = versoes.confirmar_versao(por=professor, importacao=versao)
    alvo = relatorios.obter_alvo(professor, Tipo.DIARIO, pk=versao.diario_id)
    pedido = relatorios.pedir(professor, alvo, Formato.PDF)
    assert pedido.status == StatusRelatorio.NA_FILA

    with _qcluster(fila):
        _esperar_enquanto(pedido, StatusRelatorio.NA_FILA, StatusRelatorio.GERANDO)

    assert pedido.status == StatusRelatorio.PRONTO
    assert relatorios.baixar(pedido).conteudo.startswith(b"%PDF-")
