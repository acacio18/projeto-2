"""Prazo de guarda dos eventos de auditoria (PRC-14).

O padrão é guardar tudo: nem o Regimento nem os documentos do projeto fixam um prazo, e quem decide é o
Encarregado de dados do IFPB. Com um prazo configurado, os eventos mais antigos saem do começo da
sequência, e um evento novo guarda até qual número saiu e a assinatura dele: a conferência continua
possível e o expurgo não se confunde com uma adulteração.
"""

from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import connection, transaction
from django.utils import timezone

from apps.auditoria import cadeia
from apps.auditoria.models import EventoAuditoria, TipoEvento
from apps.auditoria.registro import registrar

# O Marco Civil da Internet (Lei 12.965/2014, Art. 15) fala em 6 meses de guarda dos registros de acesso.
# Um prazo menor aqui seria quase sempre erro de digitação, e apagar não tem volta.
PRAZO_MINIMO_DIAS = 180


def expurgar() -> int:
    """Apaga os eventos vencidos e devolve quantos eram. Sem prazo configurado, não faz nada."""
    dias = settings.AUDITORIA_GUARDA_DIAS
    if not dias:
        return 0
    if dias < PRAZO_MINIMO_DIAS:
        raise ImproperlyConfigured(f"AUDITORIA_GUARDA_DIAS precisa ser 0 ou no mínimo {PRAZO_MINIMO_DIAS}.")
    limite = timezone.now() - timedelta(days=dias)
    with transaction.atomic():
        cadeia.travar()
        eventos = EventoAuditoria.objects.order_by("numero")
        primeiro_a_ficar = eventos.filter(momento__gte=limite).first()
        vencidos = eventos.filter(numero__lt=primeiro_a_ficar.numero) if primeiro_a_ficar else eventos
        ultimo, quantidade = vencidos.last(), vencidos.count()
        if ultimo is None:
            return 0
        registrar(
            TipoEvento.AUDITORIA_EXPURGADA,
            ate_numero=ultimo.numero,
            quantidade=quantidade,
            assinatura=ultimo.assinatura,
            prazo_dias=dias,
        )
        with connection.cursor() as cursor:
            cursor.execute("SELECT set_config('suap.expurgo_auditoria', 'on', true)")
            cursor.execute(
                "DELETE FROM auditoria_eventoauditoria WHERE numero <= %s",
                [ultimo.numero],
            )
            cursor.execute("SELECT set_config('suap.expurgo_auditoria', 'off', true)")
    return quantidade
