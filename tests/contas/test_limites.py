"""Limites por endereço de rede e por e-mail (E9), e o endereço de quem acessa atrás de um proxy."""

from datetime import timedelta

import pytest
from django.core import mail
from django.urls import reverse
from django.utils import timezone

from apps.auditoria.models import EventoAuditoria, TipoEvento
from apps.contas import tarefas
from apps.contas.rede import ip_do_cliente
from tests.apoio.fabricas import SENHA_PADRAO, ProfessorFactory

pytestmark = pytest.mark.django_db
ENTRAR = reverse("contas:entrar")
ESQUECI = reverse("contas:esqueci_senha")
CAMPUS, CASA = "198.51.100.1", "203.0.113.5"


def _entrar(client, email, senha, ip=CAMPUS):
    return client.post(ENTRAR, {"username": email, "password": senha}, REMOTE_ADDR=ip)


def _eventos(tipo):
    return EventoAuditoria.objects.filter(tipo=tipo)


def test_muitas_contas_com_a_mesma_senha_param_o_ip(client, settings):
    settings.CONTAS_LIMITE_IP_FALHAS = 6
    professor = ProfessorFactory()
    for i in range(6):
        assert _entrar(client, f"alvo{i}@ifpb.edu.br", "Ifpb@2026").status_code == 200
    resposta = _entrar(client, professor.email, SENHA_PADRAO)
    assert resposta.status_code == 429
    assert "Muitas tentativas de entrar" in resposta.content.decode()
    assert "_auth_user_id" not in client.session
    # Outra rede não é afetada, e a parada acaba sozinha.
    assert _entrar(client, professor.email, SENHA_PADRAO, ip=CASA).status_code == 302


def test_so_contam_as_falhas_recentes(client, settings, monkeypatch):
    settings.CONTAS_LIMITE_IP_FALHAS = 1
    EventoAuditoria.objects.create(
        tipo=TipoEvento.LOGIN_FALHA, ip=CAMPUS, momento=timezone.now() - timedelta(minutes=16)
    )
    assert _entrar(client, ProfessorFactory().email, SENHA_PADRAO).status_code == 302


def test_sem_ip_nao_ha_limite_por_ip(client, settings):
    settings.CONTAS_LIMITE_IP_FALHAS = 1
    settings.CONTAS_LIMITE_SENHA_POR_IP = 1
    settings.CABECALHO_DO_IP = "HTTP_CF_CONNECTING_IP"
    for i in range(3):
        assert _entrar(client, f"alvo{i}@ifpb.edu.br", "errada").status_code == 200
        client.post(ESQUECI, {"email": f"alvo{i}@ifpb.edu.br"})
    assert set(EventoAuditoria.objects.values_list("ip", flat=True)) == {None}
    assert not _eventos(TipoEvento.LIMITE_ATINGIDO).exists()


def test_pedidos_de_senha_para_o_mesmo_email(client, settings):
    settings.CONTAS_LIMITE_SENHA_POR_EMAIL = 2
    professor = ProfessorFactory(email="alvo@ifpb.edu.br")
    respostas = {client.post(ESQUECI, {"email": e}).url for e in ["alvo@ifpb.edu.br", "ALVO@ifpb.edu.br"] * 2}
    assert respostas == {reverse("contas:esqueci_senha_enviado")}  # quem pede não fica sabendo do limite
    assert [m.to for m in mail.outbox] == [[professor.email]] * 2
    assert _eventos(TipoEvento.SENHA_REDEFINICAO_PEDIDA).count() == 2
    assert _eventos(TipoEvento.LIMITE_ATINGIDO).get().detalhes == {"onde": "redefinicao_de_senha"}


def test_pedidos_de_senha_do_mesmo_ip(client, settings):
    settings.CONTAS_LIMITE_SENHA_POR_IP = 2
    for _ in range(3):
        client.post(ESQUECI, {"email": ProfessorFactory().email}, REMOTE_ADDR=CASA)
    assert len(mail.outbox) == 2
    client.post(ESQUECI, {"email": ProfessorFactory().email}, REMOTE_ADDR=CAMPUS)
    assert len(mail.outbox) == 3


def test_a_pagina_nao_envia_o_email_e_so_agenda(client, monkeypatch):
    """O tempo de resposta não pode contar se a conta existe: o envio fica para a fila nos dois casos."""
    agendadas = []
    monkeypatch.setattr("apps.contas.views.async_task", lambda *args: agendadas.append(args))
    professor = ProfessorFactory()
    for email in (professor.email, "ninguem@ifpb.edu.br"):
        client.post(ESQUECI, {"email": email})
    assert [a[:2] for a in agendadas] == [
        ("apps.contas.tarefas.enviar_redefinicao", professor.email),
        ("apps.contas.tarefas.enviar_redefinicao", "ninguem@ifpb.edu.br"),
    ]
    assert not mail.outbox


def test_tarefa_com_email_invalido_nao_faz_nada():
    tarefas.enviar_redefinicao("isto não é e-mail", "exemplo", True)
    assert not mail.outbox


@pytest.mark.parametrize(
    ("cabecalho", "meta", "esperado"),
    [
        ("", {"REMOTE_ADDR": CASA}, CASA),
        ("", {"REMOTE_ADDR": CASA, "HTTP_X_FORWARDED_FOR": CAMPUS}, CASA),  # cabeçalho forjado não vale
        ("", {"REMOTE_ADDR": CASA, "HTTP_CF_CONNECTING_IP": CAMPUS}, CASA),
        ("HTTP_CF_CONNECTING_IP", {"REMOTE_ADDR": "10.1.2.3", "HTTP_CF_CONNECTING_IP": f" {CASA} "}, CASA),
        ("HTTP_CF_CONNECTING_IP", {"REMOTE_ADDR": "10.1.2.3"}, None),
        ("HTTP_CF_CONNECTING_IP", {"REMOTE_ADDR": "10.1.2.3", "HTTP_CF_CONNECTING_IP": "lixo"}, None),
        ("HTTP_CF_CONNECTING_IP", {"HTTP_CF_CONNECTING_IP": "2001:DB8::1"}, "2001:db8::1"),
    ],
)
def test_ip_de_quem_acessa(rf, settings, cabecalho, meta, esperado):
    settings.CABECALHO_DO_IP = cabecalho
    assert ip_do_cliente(rf.get("/", **meta)) == esperado
