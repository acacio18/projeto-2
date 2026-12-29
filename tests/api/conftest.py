"""Uma escola com notas confirmadas (a dos relatórios) e credenciais da API para cada caso."""

import pytest
from django.core.cache import cache

from apps.api import servicos
from apps.api.models import Permissao
from tests.apoio.fabricas import AdminFactory
from tests.relatorios.conftest import _escola_pronta, escola  # noqa: F401 (fixtures)


@pytest.fixture(autouse=True)
def _isolado(settings, tmp_path):
    settings.MEDIA_ROOT = str(tmp_path)
    cache.clear()  # contadores do limite de requisições


@pytest.fixture
def credencial(db):
    """``credencial(usuario, *permissoes)``: cabeçalho pronto para ``client.get(url, **cabecalho)``."""
    criadas = []

    def criar(usuario, *permissoes, validade_dias=30) -> dict:
        cliente, token = servicos.criar_cliente(
            por=AdminFactory(),
            nome=f"Sistema {len(criadas)}",
            usuario=usuario,
            permissoes=list(permissoes or Permissao.values),
            validade_dias=validade_dias,
        )
        criadas.append(cliente)
        return {"headers": {"Authorization": f"Bearer {token}"}}

    criar.criadas = criadas
    return criar


@pytest.fixture
def api(client):
    """``api(pessoa, "diarios/", metodo="get", dados)``: pela sessão, que tem todas as permissões."""

    def chamar(pessoa, caminho, dados=None, metodo="get", tipo="application/json"):
        client.force_login(pessoa)
        extra = {} if metodo == "get" or tipo is None else {"content_type": tipo}
        return getattr(client, metodo)(f"/api/v1/{caminho}", dados, **extra)

    return chamar
