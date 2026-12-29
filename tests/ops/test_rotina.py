"""Rotina diária de segurança: agenda, conferência da auditoria e limpeza do que venceu."""

import logging
from datetime import timedelta

import pytest
from axes.models import AccessAttempt, AccessLog
from django.apps import apps
from django.contrib.sessions.models import Session
from django.db import connection
from django.utils import timezone
from django_q.models import Schedule

from apps.auditoria.models import EventoAuditoria, TipoEvento
from apps.auditoria.registro import registrar
from apps.ops import rotina
from apps.ops.apps import ROTINA, agendar_rotina

pytestmark = pytest.mark.django_db


def test_agendada_uma_vez_todo_dia():
    Schedule.objects.filter(name=ROTINA).delete()
    for _ in range(2):
        agendar_rotina(apps.get_app_config("ops"))
    agenda = Schedule.objects.get(name=ROTINA)
    assert (agenda.func, agenda.schedule_type) == ("apps.ops.rotina.diaria", Schedule.DAILY)
    assert agenda.next_run > timezone.now()
    assert timezone.localtime(agenda.next_run).hour == 3


def test_confere_e_deixa_o_codigo_no_log(caplog):
    registrar(TipoEvento.LOGOUT)
    with caplog.at_level(logging.INFO, logger="apps.ops.rotina"):
        assert rotina.diaria()["auditoria_integra"]
    primeiro = EventoAuditoria.objects.get(numero=1)
    assert f"Auditoria íntegra: 1 eventos, código 1-{primeiro.assinatura[:16]}" in caplog.text


def test_trilha_adulterada_vira_erro_no_log_e_nao_e_expurgada(caplog, settings):
    settings.AUDITORIA_GUARDA_DIAS = 365
    antigo = timezone.now() - timedelta(days=900)
    EventoAuditoria.objects.create(tipo=TipoEvento.LOGOUT, momento=antigo)
    with connection.cursor() as cursor:
        cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
        cursor.execute("ALTER TABLE auditoria_eventoauditoria DISABLE TRIGGER auditoria_somente_insercao")
        cursor.execute("UPDATE auditoria_eventoauditoria SET agente = 'x'")
        cursor.execute("ALTER TABLE auditoria_eventoauditoria ENABLE TRIGGER auditoria_somente_insercao")
    resultado = rotina.diaria()
    assert (resultado["auditoria_integra"], resultado["eventos_expurgados"]) == (False, 0)
    assert "AUDITORIA ADULTERADA: 1 problema(s)" in caplog.text
    assert EventoAuditoria.objects.filter(momento=antigo).exists()


def test_apaga_sessoes_vencidas_e_acessos_antigos(settings):
    agora = timezone.now()
    for chave, dias in (("vencida", -1), ("valendo", 1)):
        Session.objects.create(session_key=chave, session_data="", expire_date=agora + timedelta(days=dias))
    for modelo in (AccessAttempt, AccessLog):
        campos = {"username": "a@ifpb.edu.br", "ip_address": "203.0.113.5", "user_agent": "x"}
        if modelo is AccessAttempt:
            campos["failures_since_start"] = 1
        for dias in (settings.ACESSOS_GUARDA_DIAS + 1, 1):
            registro = modelo.objects.create(**campos | {"path_info": str(dias), "user_agent": str(dias)})
            modelo.objects.filter(pk=registro.pk).update(attempt_time=agora - timedelta(days=dias))
    resultado = rotina.diaria()
    assert (resultado["sessoes_apagadas"], resultado["acessos_apagados"]) == (1, 2)
    assert Session.objects.get().session_key == "valendo"
    assert [AccessAttempt.objects.count(), AccessLog.objects.count()] == [1, 1]
