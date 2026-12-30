"""Verificações para monitoramento, sem login: só dizem o que funciona, sem números nem nomes."""

from django.http import JsonResponse
from django.views.decorators.http import require_GET

from apps.ops import prontidao, saude


@require_GET
def healthz(request):
    verificacoes = saude.verificar()
    saudavel = all(verificacoes.values())
    return JsonResponse(
        {"status": "ok" if saudavel else "falha", "verificacoes": verificacoes},
        status=200 if saudavel else 503,
    )


@require_GET
def readyz(request):
    """Pronto para uso: além da saúde, a fila, as migrações e o espaço."""
    verificacoes = prontidao.verificar()
    if False in verificacoes.values():
        situacao = "falha"
    else:
        situacao = "iniciando" if None in verificacoes.values() else "ok"
    return JsonResponse(
        {"status": situacao, "verificacoes": verificacoes}, status=200 if situacao == "ok" else 503
    )
