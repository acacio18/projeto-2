"""Documentação interativa (Swagger UI) e o contrato OpenAPI, só para quem tem acesso ao sistema (ID 28)."""

from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.views.decorators.http import require_GET
from drf_spectacular.renderers import OpenApiJsonRenderer
from drf_spectacular.views import SpectacularAPIView
from rest_framework.permissions import IsAuthenticated


class Contrato(SpectacularAPIView):
    """O documento OpenAPI: não tem dados, então aceita qualquer credencial válida."""

    renderer_classes = [OpenApiJsonRenderer]
    permission_classes = [IsAuthenticated]


@login_required
@require_GET
def documentacao(request):
    return render(request, "api/documentacao.html")
