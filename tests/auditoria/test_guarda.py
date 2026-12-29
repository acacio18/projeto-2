"""Prazo de guarda da auditoria: desligado por padrão e, ligado, sem quebrar a conferência."""

from datetime import timedelta

import pytest
from django.core.exceptions import ImproperlyConfigured
from django.db import DatabaseError, connection, transaction
from django.utils import timezone

from apps.auditoria import cadeia, guarda, servicos
from apps.auditoria.models import EventoAuditoria, TipoEvento

pytestmark = pytest.mark.django_db


def _evento(dias_atras: int):
    return EventoAuditoria.objects.create(
        tipo=TipoEvento.LOGOUT, momento=timezone.now() - timedelta(days=dias_atras)
    )


def _numeros():
    return list(EventoAuditoria.objects.order_by("numero").values_list("numero", flat=True))


def test_por_padrao_guarda_tudo(settings):
    assert settings.AUDITORIA_GUARDA_DIAS == 0
    _evento(4000)
    assert guarda.expurgar() == 0
    assert _numeros() == [1]


def test_prazo_curto_demais_e_recusado(settings):
    settings.AUDITORIA_GUARDA_DIAS = 30
    _evento(400)
    with pytest.raises(ImproperlyConfigured, match="180"):
        guarda.expurgar()
    assert _numeros() == [1]


def test_expurgo_tira_so_os_vencidos_e_a_conferencia_continua(settings):
    settings.AUDITORIA_GUARDA_DIAS = 365
    for dias in (900, 800, 400, 300, 10):
        _evento(dias)
    codigo_antigo = cadeia.codigo(
        *EventoAuditoria.objects.filter(numero=2).values_list("numero", "assinatura")[0]
    )
    assert guarda.expurgar() == 3
    assert _numeros() == [4, 5, 6]
    expurgo = EventoAuditoria.objects.get(tipo=TipoEvento.AUDITORIA_EXPURGADA)
    assert (expurgo.detalhes["ate_numero"], expurgo.detalhes["quantidade"]) == (3, 3)
    assert cadeia.verificar().integra
    assert cadeia.verificar(
        codigo_antigo
    ).integra  # o evento do código saiu pelo prazo, e isso está registrado
    assert guarda.expurgar() == 0
    assert _numeros() == [4, 5, 6]


def test_tudo_vencido_sobra_o_registro_do_expurgo(settings):
    settings.AUDITORIA_GUARDA_DIAS = 365
    for dias in (900, 800):
        _evento(dias)
    assert guarda.expurgar() == 2
    assert _numeros() == [3]
    assert cadeia.verificar().integra
    _evento(0)
    assert cadeia.verificar().integra


def test_trilha_vazia(settings):
    settings.AUDITORIA_GUARDA_DIAS = 365
    assert guarda.expurgar() == 0


def test_so_o_expurgo_apaga(settings):
    """A exceção do gatilho vale só na transação do expurgo e só para DELETE."""
    settings.AUDITORIA_GUARDA_DIAS = 365
    _evento(900)
    _evento(1)
    guarda.expurgar()
    for sql in ("DELETE FROM auditoria_eventoauditoria", "UPDATE auditoria_eventoauditoria SET agente = 'x'"):
        with (
            pytest.raises(DatabaseError, match="nao podem ser alterados"),
            transaction.atomic(),
            connection.cursor() as cursor,
        ):
            cursor.execute(sql)
    # Quem ligar a opção na mão consegue apagar, mas a conferência percebe.
    with connection.cursor() as cursor:
        cursor.execute("SELECT set_config('suap.expurgo_auditoria', 'on', true)")
        cursor.execute("DELETE FROM auditoria_eventoauditoria WHERE numero = 2")
        cursor.execute("SELECT set_config('suap.expurgo_auditoria', 'off', true)")
    assert not servicos.verificar().integra
