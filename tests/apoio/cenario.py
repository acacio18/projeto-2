"""Cenário caro (várias versões de notas) montado uma vez por arquivo de testes, e não a cada teste.

Os dados ficam numa transação aberta durante o arquivo e desfeita no fim. A fixture ``db`` de cada teste
abre um ponto de retorno dentro dela, então o que um teste muda não chega ao seguinte. Uso:

    @pytest.fixture(scope="module")
    def _escola_pronta(django_db_setup, django_db_blocker):
        with banco_do_arquivo(django_db_blocker):
            yield montar_escola()

    @pytest.fixture
    def escola(_escola_pronta, db):
        return copy.deepcopy(_escola_pronta)  # os objetos em memória também não passam adiante
"""

from contextlib import contextmanager

from django.db import transaction


@contextmanager
def banco_do_arquivo(bloqueio):
    with bloqueio.unblock(), transaction.atomic():
        try:
            yield
        finally:
            transaction.set_rollback(True)
