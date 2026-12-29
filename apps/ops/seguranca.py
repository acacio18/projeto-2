"""Cabeçalhos de segurança e registro dos acessos negados (revisão da E9).

A política de conteúdo (CSP) só deixa o navegador usar o que vem do próprio site: um texto malicioso que
escapasse para uma página não conseguiria rodar script nem mandar dados para fora.
"""

from django.conf import settings

from apps.auditoria.models import TipoEvento
from apps.auditoria.registro import registrar_uma_vez

CSP = {
    "default-src": "'self'",
    "script-src": "'self'",
    "style-src": "'self'",
    "img-src": "'self' data:",
    "font-src": "'self'",
    "connect-src": "'self'",
    "object-src": "'none'",
    "base-uri": "'none'",
    "form-action": "'self'",
    "frame-ancestors": "'none'",
}
# O Swagger UI escreve estilos dentro dos elementos. Só estilos, e só na página dele.
ROTAS_COM_ESTILO_EM_LINHA = {"api:documentacao"}
SEM_RECURSOS_DO_APARELHO = "camera=(), geolocation=(), microphone=(), payment=(), usb=()"
INTERVALO_DO_ACESSO_NEGADO = 60  # segundos


def _csp(rota: str) -> str:
    politica = CSP
    if rota in ROTAS_COM_ESTILO_EM_LINHA:
        politica = CSP | {"style-src": "'self' 'unsafe-inline'"}
    return "; ".join(f"{diretiva} {origem}" for diretiva, origem in politica.items())


class CabecalhosDeSeguranca:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        resposta = self.get_response(request)
        rota = request.resolver_match.view_name if request.resolver_match else ""
        if not (settings.DEBUG and resposta.status_code in (404, 500)):  # a página de erro do Django
            resposta.headers.setdefault("Content-Security-Policy", _csp(rota))
        resposta.headers.setdefault("Permissions-Policy", SEM_RECURSOS_DO_APARELHO)
        resposta.headers.setdefault("Cross-Origin-Resource-Policy", "same-origin")
        usuario = getattr(request, "user", None)
        if usuario is not None and usuario.is_authenticated:
            # Computador compartilhado: depois do "Sair", o botão Voltar não pode mostrar notas de alunos.
            resposta.headers.setdefault("Cache-Control", "private, no-store")
            if resposta.status_code == 403:
                self._registrar_acesso_negado(request, usuario)
        return resposta

    @staticmethod
    def _registrar_acesso_negado(request, usuario):
        # A rota, e não o endereço: ele pode ter a matrícula de um estudante.
        caminho = request.resolver_match.route if request.resolver_match else ""
        registrar_uma_vez(
            INTERVALO_DO_ACESSO_NEGADO,
            f"{usuario.pk}:{request.method}:{caminho}",
            TipoEvento.ACESSO_NEGADO,
            request=request,
            usuario=usuario,
            rota=caminho,
            metodo=request.method,
        )
