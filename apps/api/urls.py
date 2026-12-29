"""``/api/v1/`` (dados), ``/api/openapi.json`` (contrato) e ``/api/`` (documentação interativa)."""

from django.urls import include, path, re_path
from rest_framework.routers import SimpleRouter

from apps.api import views, views_documentacao
from apps.api.erros import endereco_desconhecido

app_name = "api"

rotas = SimpleRouter()
rotas.include_format_suffixes = False
rotas.register("cursos", views.Cursos, basename="cursos")
rotas.register("turmas", views.Turmas, basename="turmas")
rotas.register("disciplinas", views.Disciplinas, basename="disciplinas")
rotas.register("diarios", views.Diarios, basename="diarios")
rotas.register("estudantes", views.Estudantes, basename="estudantes")
rotas.register("importacoes", views.Importacoes, basename="importacoes")
rotas.register("relatorios", views.Relatorios, basename="relatorios")

urlpatterns = [
    path("", views_documentacao.documentacao, name="documentacao"),
    path("openapi.json", views_documentacao.Contrato.as_view(), name="contrato"),
    path("v1/eu/", views.Eu.as_view(), name="eu"),
    path("v1/", include(rotas.urls)),
    re_path(r"^v1/.*$", endereco_desconhecido),
]
