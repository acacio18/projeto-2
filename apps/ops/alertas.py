"""O que está errado na operação e quem precisa saber.

A rotina diária chama ``avisar``: os administradores recebem um e-mail só, com tudo o que foi achado. O
que o próprio site não consegue avisar (ele fora do ar ou a fila parada) é visto de fora, pela rotina de
backup do computador (``rotina_de_backup``).
"""

import logging
from datetime import timedelta
from smtplib import SMTPException

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.utils import timezone
from django_q.models import Failure

from apps.auditoria.models import EventoAuditoria, TipoEvento
from apps.auditoria.servicos import ultima_verificacao
from apps.contas.models import Perfil
from apps.ops import prontidao

registro = logging.getLogger(__name__)
ASSUNTO = "[SUAP V2] O sistema precisa de atenção"


def ultimo_backup():
    """Momento do último backup que deu certo, pela auditoria."""
    eventos = EventoAuditoria.objects.filter(tipo=TipoEvento.BACKUP_CONCLUIDO)
    return eventos.values_list("momento", flat=True).first()


def backup_em_dia() -> bool | None:
    """``None`` quando ninguém pediu para vigiar (``BACKUP_ALERTA_DIAS`` = 0)."""
    if not settings.BACKUP_ALERTA_DIAS:
        return None
    ultimo = ultimo_backup()
    return ultimo is not None and timezone.now() - ultimo < timedelta(days=settings.BACKUP_ALERTA_DIAS)


def problemas() -> list[str]:
    achados = []
    conferencia = ultima_verificacao()
    if conferencia is not None and not conferencia.detalhes.get("integra"):
        achados.append("A auditoria foi adulterada. Veja em Auditoria > Conferir integridade.")
    if backup_em_dia() is False:
        ultimo = ultimo_backup()
        quando = f"é de {timezone.localtime(ultimo):%d/%m/%Y}" if ultimo else "nunca foi feito"
        achados.append(f"O backup está atrasado: o último {quando}. Ligue o computador que faz o backup.")
    if not prontidao.tem_espaco():
        achados.append("O espaço para dados está acabando. Veja o guia de operação, seção Espaço.")
    falhas = Failure.objects.filter(stopped__gte=timezone.now() - timedelta(days=1)).count()
    if falhas:
        achados.append(f"Tarefas da fila com erro nas últimas 24 horas: {falhas}. O motivo está no log.")
    return achados


def administradores() -> list[str]:
    ativos = get_user_model().objects.filter(perfil=Perfil.ADMIN, is_active=True)
    return list(ativos.order_by("pk").values_list("email", flat=True))


def enviar(achados: list[str], destinatarios: list[str]) -> bool:
    """Um e-mail por administrador, para ninguém ver o endereço dos outros."""
    corpo = "O SUAP V2 encontrou o seguinte:\n\n" + "\n".join(f"- {a}" for a in achados)
    if settings.ENDERECO_PUBLICO:
        corpo += f"\n\nPainel do administrador: {settings.ENDERECO_PUBLICO}/painel/"
    corpo += "\n\nEsta mensagem se repete todo dia, até o problema ser resolvido.\n"
    try:
        for email in destinatarios:
            send_mail(ASSUNTO, corpo, None, [email])
    except (SMTPException, OSError) as erro:
        registro.error("O alerta não saiu por e-mail: %s", erro)
        return False
    return bool(destinatarios)


def avisar() -> list[str]:
    achados = problemas()
    for achado in achados:
        registro.error("ALERTA: %s", achado)
    if achados:
        enviar(achados, administradores())
    return achados
