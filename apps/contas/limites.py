"""Limites de tentativas por endereço de rede e por e-mail, contados na própria trilha de auditoria.

Completam o bloqueio por conta (django-axes): aquele para quem insiste numa conta; este, para quem testa
poucas senhas em muitas contas ou enche a caixa de alguém com pedidos de senha. O limite por IP é alto de
propósito, porque na rede de um campus todos saem pelo mesmo endereço.
"""

from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from apps.auditoria.models import EventoAuditoria, TipoEvento
from apps.auditoria.registro import registrar_uma_vez
from apps.contas.rede import ip_do_cliente


def _quantos(tipo, minutos: int, **filtro) -> int:
    desde = timezone.now() - timedelta(minutes=minutos)
    return EventoAuditoria.objects.filter(tipo=tipo, momento__gte=desde, **filtro).count()


def _avisar(request, onde: str, chave: str, minutos: int, email: str = "") -> None:
    registrar_uma_vez(
        minutos * 60,
        f"{onde}:{chave}",
        TipoEvento.LIMITE_ATINGIDO,
        request=request,
        email_informado=email,
        onde=onde,
    )


def login_limitado(request) -> bool:
    """Falhas demais vindas do mesmo IP, em qualquer conta."""
    ip = ip_do_cliente(request)
    minutos = settings.CONTAS_LIMITE_IP_MINUTOS
    if ip is None or _quantos(TipoEvento.LOGIN_FALHA, minutos, ip=ip) < settings.CONTAS_LIMITE_IP_FALHAS:
        return False
    _avisar(request, "login", ip, minutos)
    return True


def pedido_de_senha_limitado(request, email: str) -> bool:
    """Pedidos demais de redefinição, para o mesmo e-mail ou vindos do mesmo IP, na última hora."""
    ip = ip_do_cliente(request)
    tipo = TipoEvento.SENHA_REDEFINICAO_PEDIDA
    if _quantos(tipo, 60, email_informado__iexact=email) >= settings.CONTAS_LIMITE_SENHA_POR_EMAIL:
        _avisar(request, "redefinicao_de_senha", email.lower(), 60, email)
        return True
    if ip is not None and _quantos(tipo, 60, ip=ip) >= settings.CONTAS_LIMITE_SENHA_POR_IP:
        _avisar(request, "redefinicao_de_senha", ip, 60)
        return True
    return False
