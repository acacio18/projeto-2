"""Rotas principais do SUAP V2."""

from django.urls import include, path

from apps.academico.views_fotos import foto
from apps.ops.views import healthz, readyz
from apps.paineis import views as paineis

urlpatterns = [
    path("", paineis.inicio, name="inicio"),
    path("painel/", paineis.painel, name="painel"),
    path("ajuda/", paineis.ajuda, name="ajuda"),
    path("", include("apps.contas.urls")),
    path("usuarios/", include("apps.contas.urls_usuarios")),
    path("diarios/", include("apps.academico.urls_diarios")),
    path("importacoes/", include("apps.importacao.urls")),
    path("cadastros/", include("apps.academico.urls_cadastros")),
    path("estudantes/<matricula:matricula>/foto/", foto, name="foto_do_estudante"),
    path("relatorios/", include("apps.relatorios.urls")),
    path("auditoria/", include("apps.auditoria.urls")),
    path("api/", include("apps.api.urls")),
    path("cadastros/integracoes/", include("apps.api.urls_integracoes")),
    path("", include("apps.paineis.urls")),
    path("healthz", healthz, name="healthz"),
    path("readyz", readyz, name="readyz"),
]
