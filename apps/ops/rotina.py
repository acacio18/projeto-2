"""Rotina diária: confere a auditoria, apaga o que venceu e avisa os administradores do que está errado.

Roda na fila (``apps/ops/apps.py`` agenda). O log do servidor recebe o código do último evento: é uma
cópia fora do banco, que denuncia quem apagar os eventos mais recentes.
"""

import logging
from datetime import timedelta

from axes.models import AccessAttempt, AccessFailureLog, AccessLog
from django.conf import settings
from django.contrib.sessions.models import Session
from django.utils import timezone

from apps.auditoria import guarda, servicos
from apps.ops import alertas

registro = logging.getLogger(__name__)


def apagar_acessos_antigos() -> int:
    """Registros do django-axes (e-mail, IP e navegador): a auditoria já guarda o que interessa deles."""
    limite = timezone.now() - timedelta(days=settings.ACESSOS_GUARDA_DIAS)
    return sum(
        modelo.objects.filter(attempt_time__lt=limite).delete()[0]
        for modelo in (AccessAttempt, AccessFailureLog, AccessLog)
    )


def diaria() -> dict:
    resultado = servicos.verificar()
    if resultado.integra:
        registro.info(
            "Auditoria íntegra: %s eventos, código %s", resultado.total, resultado.ultimo_codigo or "-"
        )
    else:
        registro.error(
            "AUDITORIA ADULTERADA: %s problema(s). Primeiros: %s",
            resultado.quantidade_de_problemas,
            " ".join(resultado.problemas[:5]),
        )
    # Com a trilha adulterada nada é expurgado: apagar o começo dela esconderia parte da prova.
    feito = {
        "auditoria_integra": resultado.integra,
        "eventos_expurgados": guarda.expurgar() if resultado.integra else 0,
        "sessoes_apagadas": Session.objects.filter(expire_date__lt=timezone.now()).delete()[0],
        "acessos_apagados": apagar_acessos_antigos(),
    }
    return feito | {"alertas": alertas.avisar()}
