"""Configuração dos testes de navegador (Playwright).

A API síncrona do Playwright mantém um loop de eventos ativo na thread do teste. Sem esta
variável, o Django bloqueia o acesso ao banco nessa thread (SynchronousOnlyOperation) quando
o pytest-django limpa o banco usado pelo live_server.
"""

import os

import pytest

os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")


@pytest.fixture(autouse=True)
def sem_violacao_da_csp(request):
    """Todo teste de navegador falha se alguma página pedir algo que a política de conteúdo barra (E9).

    As capturas ficam de fora: o Playwright injeta estilos na página para fotografar.
    """
    if "page" not in request.fixturenames or "test_capturas" in request.node.nodeid:
        yield
        return
    pagina, barrados = request.getfixturevalue("page"), []
    pagina.on("console", lambda m: barrados.append(m.text) if "Content Security Policy" in m.text else None)
    yield
    assert not barrados, barrados
