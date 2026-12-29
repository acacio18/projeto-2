"""Erros em JSON, no mesmo formato para tudo: ``{"detail": "..."}`` ou ``{"campo": ["..."]}``."""

from django.core.exceptions import NON_FIELD_ERRORS, ValidationError
from django.http import JsonResponse
from rest_framework import exceptions
from rest_framework.views import exception_handler


def tratar(erro, contexto):
    """Os serviços do sistema recusam com ``ValidationError`` do Django: na API, é um 400."""
    if isinstance(erro, ValidationError):
        if hasattr(erro, "error_dict"):
            campos = dict(erro.message_dict)
            if NON_FIELD_ERRORS in campos:
                campos["non_field_errors"] = campos.pop(NON_FIELD_ERRORS)
            erro = exceptions.ValidationError(campos)
        else:
            erro = exceptions.ValidationError({"detail": " ".join(erro.messages)})
    return exception_handler(erro, contexto)


def endereco_desconhecido(request, *args, **kwargs):
    return JsonResponse(
        {"detail": "Este endereço não existe na API. Confira o caminho, inclusive a barra no fim."},
        status=404,
        json_dumps_params={"ensure_ascii": False},
    )
