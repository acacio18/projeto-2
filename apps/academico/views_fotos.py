"""Entrega a foto do carômetro de um estudante, só para quem pode vê-la (dado pessoal de adolescente)."""

from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404
from django.views.decorators.http import require_GET

from apps.academico.models import FotoEstudante
from apps.contas import escopo


@login_required
@require_GET
def foto(request, matricula):
    registro = FotoEstudante.objects.filter(matricula=matricula).first()
    if registro is None or not escopo.pode_ver_foto(request.user, registro):
        raise Http404  # fora do escopo: não revela se a foto existe
    resposta = FileResponse(registro.arquivo.open("rb"), content_type="image/jpeg")
    resposta["Cache-Control"] = "private, max-age=600"  # nunca em cache compartilhado
    resposta["X-Content-Type-Options"] = "nosniff"
    return resposta
