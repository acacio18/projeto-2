"""Dados de rede da requisição, usados pela auditoria e pelos limites de tentativas.

O IP vem do REMOTE_ADDR. Cabeçalhos como X-Forwarded-For podem ser forjados por quem acessa, então só
vale o cabeçalho que a configuração indicar (``CABECALHO_DO_IP``), escrito por um proxy por onde toda
requisição passa. Com ele configurado, a falta dele vira "sem IP": o REMOTE_ADDR seria o do proxy, e os
limites por IP tratariam todas as pessoas como uma só.
"""

import ipaddress

from django.conf import settings


def ip_do_cliente(request) -> str | None:
    endereco = request.META.get(settings.CABECALHO_DO_IP or "REMOTE_ADDR")
    try:
        return str(ipaddress.ip_address((endereco or "").strip()))
    except ValueError:
        return None


def agente_do_cliente(request) -> str:
    return request.META.get("HTTP_USER_AGENT", "")[:300]
