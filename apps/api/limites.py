"""Limite de requisições por minuto, por credencial ou por pessoa (o contador fica no cache do processo)."""

from django.conf import settings
from rest_framework.throttling import SimpleRateThrottle

from apps.api.models import ClienteApi


class _LimitePorIdentidade(SimpleRateThrottle):
    def get_rate(self):
        return f"{settings.API_LIMITES[self.scope]}/min"

    def get_cache_key(self, request, view):
        dono = "cliente" if isinstance(request.auth, ClienteApi) else "usuario"
        pk = request.auth.pk if dono == "cliente" else request.user.pk
        return f"api-limite-{self.scope}-{dono}-{pk}"


class LimiteGeral(_LimitePorIdentidade):
    scope = "geral"


class LimitePesado(_LimitePorIdentidade):
    """Envio de boletins e geração de relatórios: usam bem mais processador que uma consulta."""

    scope = "pesado"

    def allow_request(self, request, view):
        return request.method != "POST" or super().allow_request(request, view)
