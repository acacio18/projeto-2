"""O que uma credencial pode fazer. O escopo (quais dados) continua em ``apps/contas/escopo.py``."""

from rest_framework.permissions import BasePermission

from apps.api.models import ClienteApi


class PermissaoDoCliente(BasePermission):
    """Exige da credencial a permissão que a view declara em ``permissoes``, por método HTTP.

    Quem entrou pelo navegador não tem credencial: vale só o perfil. View sem declaração é recusada para
    credenciais, para um endpoint novo não ficar aberto por esquecimento.
    """

    message = "Esta credencial não tem permissão para esta operação."

    def has_permission(self, request, view):
        cliente = request.auth
        if not isinstance(cliente, ClienteApi):
            return True
        exigida = view.permissoes.get("GET" if request.method == "HEAD" else request.method, "não declarada")
        return exigida is None or exigida in cliente.permissoes
