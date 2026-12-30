from django.urls import path

from apps.paineis import views

app_name = "paineis"

urlpatterns = [
    path("painel/em-andamento/", views.em_andamento, name="em_andamento"),
    path("turmas/<int:pk>/", views.painel_da_turma, name="turma"),
    path("estudantes/<matricula:matricula>/", views.painel_do_estudante, name="estudante"),
    path("diarios/<int:pk>/historico/", views.historico_do_diario, name="historico"),
]
