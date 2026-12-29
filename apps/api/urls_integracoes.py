from django.urls import path

from apps.api import views_integracoes as views

app_name = "integracoes"

urlpatterns = [
    path("", views.lista, name="lista"),
    path("nova/", views.nova, name="nova"),
    path("<int:pk>/revogar/", views.revogar, name="revogar"),
]
