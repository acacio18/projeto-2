"""Autenticação da API: ``Authorization: Bearer <token>`` (integrações) ou a sessão do navegador."""

from datetime import timedelta

from django.utils import timezone
from drf_spectacular.extensions import OpenApiAuthenticationExtension
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed

from apps.api.models import PREFIXO_DO_TOKEN, ClienteApi
from apps.auditoria.models import TipoEvento
from apps.auditoria.registro import registrar_uma_vez
from apps.contas.rede import ip_do_cliente

INTERVALO_DO_ULTIMO_USO = timedelta(minutes=1)  # evita uma gravação no banco a cada requisição
INTERVALO_DA_AUDITORIA = 3600  # segundos: um evento de uso por hora, por credencial e endereço
RECUSADO = "Token inválido, expirado ou revogado."  # a mesma resposta para todos os casos


class TokenDeCliente(BaseAuthentication):
    """O usuário da requisição passa a ser aquele em nome de quem a credencial foi emitida."""

    def authenticate(self, request):
        partes = get_authorization_header(request).split()
        if not partes or partes[0].lower() != b"bearer":
            return None  # sem token: tenta a sessão
        cliente = self._cliente(request._request, partes[1:])
        agora = timezone.now()
        if cliente.ultimo_uso is None or agora - cliente.ultimo_uso >= INTERVALO_DO_ULTIMO_USO:
            ClienteApi.objects.filter(pk=cliente.pk).update(ultimo_uso=agora)
        request._request.cliente_api = cliente  # a auditoria grava por qual integração a ação veio
        self._auditar(request._request, cliente, TipoEvento.CLIENTE_API_USADO, usuario=cliente.usuario)
        return cliente.usuario, cliente

    @staticmethod
    def _auditar(request, cliente, tipo, **dados) -> None:
        chave = f"{cliente.pk}:{ip_do_cliente(request)}"
        registrar_uma_vez(INTERVALO_DA_AUDITORIA, chave, tipo, request=request, objeto=cliente, **dados)

    def _cliente(self, request, valores) -> ClienteApi:
        if len(valores) == 1:
            pedacos = valores[0].decode("latin-1").split("_", 2)
            if len(pedacos) == 3 and pedacos[0] == PREFIXO_DO_TOKEN:
                _, identificador, segredo = pedacos
                cliente = (
                    ClienteApi.objects.select_related("usuario").filter(identificador=identificador).first()
                    if identificador.isalnum()
                    else None
                )
                if cliente:
                    confere = cliente.confere(segredo)
                    if confere and cliente.situacao == "ativo":
                        return cliente
                    # Só credenciais que existem: um identificador inventado não diz nada e encheria a trilha.
                    motivo = cliente.situacao if confere else "segredo errado"
                    self._auditar(request, cliente, TipoEvento.TOKEN_API_RECUSADO, motivo=motivo)
        raise AuthenticationFailed(RECUSADO)

    def authenticate_header(self, request):
        return "Bearer"  # faz a falta de credencial responder 401, e não 403


class EsquemaDoToken(OpenApiAuthenticationExtension):
    target_class = "apps.api.autenticacao.TokenDeCliente"
    name = "token"

    def get_security_definition(self, auto_schema):
        return {
            "type": "http",
            "scheme": "bearer",
            "description": "Token emitido por um administrador em Cadastros → Integrações.",
        }
