"""Migrações sobem e descem (E2): inclusive os gatilhos e os parâmetros iniciais do Regimento.

Não supõe nada do estado inicial do banco: os testes transacionais rodam por último e limpam o banco
(TRUNCATE) ao terminar, inclusive os dados criados por migração. A restauração automática do
pytest-django (serialized_rollback) não funciona depois dos testes com Playwright, porque a conexão do
Django passa a ser outro objeto. Por isso este teste desce e sobe as migrações e confere o resultado.
"""

import pytest
from django.core.management import call_command
from django.db import DatabaseError, connection, transaction

from apps.auditoria import cadeia
from apps.notas.models import ParametroRegra

GATILHOS = {"importacao_versao_congelada", "notas_resultado_imutavel", "notas_registro_imutavel"}


def _gatilhos():
    with connection.cursor() as cursor:
        cursor.execute("SELECT tgname FROM pg_trigger WHERE NOT tgisinternal")
        return {linha[0] for linha in cursor.fetchall()}


@pytest.mark.django_db(transaction=True)
def test_migracoes_da_e2_descem_e_sobem():
    call_command("migrate", "notas", "0001", verbosity=0)
    assert not GATILHOS & _gatilhos()
    assert not ParametroRegra.objects.exists()
    call_command("migrate", "importacao", "zero", verbosity=0)
    call_command("migrate", "academico", "zero", verbosity=0)
    call_command("migrate", verbosity=0)
    assert _gatilhos() >= GATILHOS
    assert ParametroRegra.objects.count() == 22  # 19 da E2 + 3 da E5
    call_command("makemigrations", "--check", "--dry-run", verbosity=0)


@pytest.mark.django_db(transaction=True)
def test_eventos_antigos_ganham_numero_e_assinatura():
    """E9: os eventos gravados antes do encadeamento são assinados, e o gatilho volta a barrar."""
    call_command("migrate", "auditoria", "0008", verbosity=0)
    with connection.cursor() as cursor:
        for i in range(3):
            cursor.execute(
                "INSERT INTO auditoria_eventoauditoria (momento, tipo, email_informado, objeto_tipo,"
                " objeto_id, agente, detalhes, ip) VALUES (now(), 'LOGIN_FALHA', %s, '', '', '', %s, %s)",
                [f"ação{i}@ifpb.edu.br", '{"taxa": 1.50, "n": 3}', "10.0.0.1"],
            )
    call_command("migrate", "auditoria", verbosity=0)
    resultado = cadeia.verificar()
    assert (resultado.integra, resultado.total) == (True, 3)
    with (
        pytest.raises(DatabaseError, match="nao podem ser alterados"),
        transaction.atomic(),
        connection.cursor() as cursor,
    ):
        cursor.execute("UPDATE auditoria_eventoauditoria SET agente = 'x'")
