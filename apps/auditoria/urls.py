from django.urls import path

from apps.auditoria import views

app_name = "auditoria"

urlpatterns = [
    path("", views.lista, name="lista"),
    path("exportar/", views.exportar, name="exportar"),
    path("integridade/", views.integridade, name="integridade"),
    path("<int:numero>/", views.evento, name="evento"),
]
