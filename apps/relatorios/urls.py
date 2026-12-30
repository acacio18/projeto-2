from django.urls import path

from apps.relatorios import views

app_name = "relatorios"

urlpatterns = [
    path("diarios/<int:pk>/", views.diario, name="diario"),
    path("turmas/<int:pk>/", views.turma, name="turma"),
    path("estudantes/<matricula:matricula>/", views.estudante, name="estudante"),
    path("pedidos/<uuid:pk>/", views.pedido, name="pedido"),
    path("pedidos/<uuid:pk>/situacao/", views.situacao, name="situacao"),
    path("pedidos/<uuid:pk>/baixar/", views.baixar, name="baixar"),
]
