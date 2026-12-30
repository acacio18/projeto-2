"""Monitoramento (E10, ID 14): prontidão, alertas aos administradores e a vigia feita de fora.

As falhas são simuladas: o alerta precisa disparar em cada uma.
"""

import io
import json
import logging
import urllib.error
from datetime import timedelta
from io import StringIO

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.core.management import CommandError, call_command
from django.db import OperationalError, ProgrammingError, connection
from django.urls import reverse
from django.utils import timezone
from django_q.models import Failure, Schedule

from apps.auditoria import servicos as auditoria
from apps.auditoria.models import EventoAuditoria, TipoEvento
from apps.ops import alertas, prontidao, rotina, saude, vigia
from apps.ops.apps import SINAL, agendar_rotina
from apps.ops.backup import servicos as backup
from apps.ops.models import SinalDeVida
from tests.apoio.fabricas import AdminFactory, ProfessorFactory

SITE = "https://exemplo.ifpb.edu.br"


@pytest.fixture(autouse=True)
def _tesseract_presente(monkeypatch):
    monkeypatch.setattr(saude, "tesseract_tem_portugues", lambda: True)


@pytest.fixture
def ligado_ha_muito_tempo(monkeypatch):
    monkeypatch.setattr(prontidao, "_inicio_do_processo", float("-inf"))


# --- /readyz -------------------------------------------------------------------------------------
@pytest.mark.django_db
def test_pronto_com_a_fila_viva(client):
    prontidao.dar_sinal()
    assert str(SinalDeVida.objects.get()) == "fila"
    resposta = client.get(reverse("readyz"))
    assert resposta.status_code == 200
    assert resposta.json() == {
        "status": "ok",
        "verificacoes": dict.fromkeys(("banco", "tesseract_por", "migracoes", "fila", "espaco"), True),
    }
    assert client.post(reverse("readyz")).status_code == 405


@pytest.mark.django_db
def test_logo_depois_de_ligar_a_fila_ainda_esta_iniciando(client, monkeypatch):
    monkeypatch.setattr(prontidao, "_inicio_do_processo", prontidao.time.monotonic())
    SinalDeVida.objects.create(nome=prontidao.FILA, momento=timezone.now() - timedelta(hours=9))
    resposta = client.get(reverse("readyz"))
    assert (resposta.status_code, resposta.json()["status"]) == (503, "iniciando")


@pytest.mark.django_db
@pytest.mark.parametrize("sinal", [None, timedelta(minutes=16)])
def test_fila_parada(client, ligado_ha_muito_tempo, sinal):
    if sinal:
        SinalDeVida.objects.create(nome=prontidao.FILA, momento=timezone.now() - sinal)
    resposta = client.get(reverse("readyz"))
    assert (resposta.status_code, resposta.json()["status"]) == (503, "falha")
    assert resposta.json()["verificacoes"]["fila"] is False


@pytest.mark.django_db
def test_migracao_pendente(client):
    prontidao.dar_sinal()
    with connection.cursor() as cursor:
        cursor.execute("DELETE FROM django_migrations WHERE app = 'ops' AND name LIKE '0002%'")
    assert client.get(reverse("readyz")).json()["verificacoes"]["migracoes"] is False


def test_banco_fora_do_ar_ou_sem_as_tabelas(client, monkeypatch):
    monkeypatch.setattr(saude, "banco_responde", lambda: False)
    resposta = client.get(reverse("readyz"))
    assert resposta.status_code == 503
    assert not any(v for k, v in resposta.json()["verificacoes"].items() if k != "tesseract_por")

    def sem_tabela():
        raise ProgrammingError('relation "ops_sinaldevida" does not exist')

    monkeypatch.setattr(saude, "banco_responde", lambda: True)
    monkeypatch.setattr(prontidao, "migracoes_em_dia", lambda: False)
    monkeypatch.setattr(prontidao, "fila_viva", sem_tabela)
    assert client.get(reverse("readyz")).json()["verificacoes"] == {
        "banco": True,
        "tesseract_por": True,
        "migracoes": False,
        "fila": False,
        "espaco": False,
    }


@pytest.mark.django_db
def test_espaco_pelo_limite_do_banco_ou_pelo_disco(settings, tmp_path):
    tamanho = prontidao.tamanho_do_banco_mb()
    assert tamanho > 1
    settings.BANCO_LIMITE_MB = tamanho * 1.3  # 77% usados
    assert prontidao.tem_espaco()
    settings.BANCO_LIMITE_MB = tamanho * 1.2  # 83% usados
    assert not prontidao.tem_espaco()
    settings.BANCO_LIMITE_MB = 0
    settings.MEDIA_ROOT = str(tmp_path / "ainda" / "não existe")
    settings.DISCO_MINIMO_MB = 1
    assert prontidao.tem_espaco()
    settings.DISCO_MINIMO_MB = 10**9
    assert not prontidao.tem_espaco()


@pytest.mark.django_db
def test_sinal_de_vida_agendado_uma_vez():
    for _ in range(2):
        agendar_rotina(apps.get_app_config("ops"))
    agenda = Schedule.objects.get(name=SINAL)
    assert (agenda.func, agenda.minutes) == ("apps.ops.prontidao.dar_sinal", 5)


# --- alertas -------------------------------------------------------------------------------------
@pytest.fixture
def tudo_certo(db, settings):
    settings.BACKUP_ALERTA_DIAS = 3
    settings.DISCO_MINIMO_MB = 1
    settings.ENDERECO_PUBLICO = SITE
    AdminFactory(email="ada.admin@ifpb.edu.br")
    AdminFactory(email="alan.admin@ifpb.edu.br")
    AdminFactory(email="inativo@ifpb.edu.br", is_active=False)
    ProfessorFactory()
    EventoAuditoria.objects.create(tipo=TipoEvento.BACKUP_CONCLUIDO)


def _tarefa_com_erro():
    agora = timezone.now()
    Failure.objects.create(id="a" * 32, name="x", func="x", started=agora, stopped=agora, success=False)


def _backup_antigo():
    with connection.cursor() as cursor:
        cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
        cursor.execute("TRUNCATE auditoria_eventoauditoria")
    antigo = timezone.now() - timedelta(days=4)
    EventoAuditoria.objects.create(tipo=TipoEvento.BACKUP_CONCLUIDO, momento=antigo)


def test_sem_problema_ninguem_recebe_nada(tudo_certo):
    assert rotina.diaria()["alertas"] == []
    assert mail.outbox == []


def test_cada_falha_simulada_dispara_o_alerta(tudo_certo, settings, monkeypatch, caplog):
    casos = {
        "backup está atrasado: o último é de": _backup_antigo,
        "Tarefas da fila com erro": _tarefa_com_erro,
        "O espaço para dados": lambda: setattr(settings, "DISCO_MINIMO_MB", 10**9),
        "auditoria foi adulterada": lambda: monkeypatch.setattr(
            alertas, "ultima_verificacao", lambda: EventoAuditoria(detalhes={"integra": False})
        ),
    }
    for quantos, (texto, estragar) in enumerate(casos.items(), start=1):
        estragar()
        mail.outbox.clear()
        with caplog.at_level(logging.ERROR, logger="apps.ops.alertas"):
            achados = rotina.diaria()["alertas"]
        assert len(achados) == quantos
        assert any(texto in a for a in achados)
        assert f"ALERTA: {achados[0]}" in caplog.text
        assert [m.to for m in mail.outbox] == [["ada.admin@ifpb.edu.br"], ["alan.admin@ifpb.edu.br"]]
        assert texto in mail.outbox[0].body
        assert f"{SITE}/painel/" in mail.outbox[0].body


def test_backup_nunca_feito_e_backup_sem_vigia(tudo_certo, settings):
    with connection.cursor() as cursor:
        cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
        cursor.execute("TRUNCATE auditoria_eventoauditoria")
    assert "nunca foi feito" in alertas.problemas()[0]
    settings.BACKUP_ALERTA_DIAS = 0
    assert alertas.backup_em_dia() is None
    assert alertas.problemas() == []


def test_email_que_nao_sai_nao_derruba_a_rotina(settings, monkeypatch, caplog):
    def fora_do_ar(*argumentos):
        raise OSError("sem rede")

    monkeypatch.setattr(alertas, "send_mail", fora_do_ar)
    settings.ENDERECO_PUBLICO = ""
    assert alertas.enviar(["x"], ["a@ifpb.edu.br"]) is False
    assert "O alerta não saiu por e-mail: sem rede" in caplog.text
    assert alertas.enviar(["x"], []) is False


def test_painel_do_administrador_mostra_a_operacao(client, tudo_certo, settings, ligado_ha_muito_tempo):
    client.force_login(get_user_model().objects.get(email="ada.admin@ifpb.edu.br"))

    def painel():
        cache.clear()
        return client.get(reverse("painel")).content.decode()

    texto = painel()
    assert 'Último backup<span class="etiqueta etiqueta--sucesso">' in texto
    assert "com problema" in texto  # a fila nunca deu sinal
    prontidao.dar_sinal()
    assert "com problema" not in painel()
    _backup_antigo()
    assert "atrasado: " in painel()
    with connection.cursor() as cursor:
        cursor.execute("TRUNCATE auditoria_eventoauditoria")
    assert "nunca feito" in painel()
    settings.BACKUP_ALERTA_DIAS = 0
    assert "nenhum</span>" in painel()


# --- vigia (de fora) -----------------------------------------------------------------------------
class _Relogio:
    def __init__(self):
        self.agora = 0

    def monotonic(self):
        return self.agora

    def sleep(self, segundos):
        self.agora += segundos


def _site_que_responde(monkeypatch, *respostas) -> list:
    """Cada resposta é ``(código, corpo)`` ou uma exceção; a última se repete."""
    pedidos, fila = [], list(respostas)

    def abrir(endereco, timeout):
        pedidos.append(endereco)
        resposta = fila.pop(0) if len(fila) > 1 else fila[0]
        if isinstance(resposta, Exception):
            raise resposta
        codigo, corpo = resposta
        dados = io.BytesIO(json.dumps(corpo).encode() if not isinstance(corpo, bytes) else corpo)
        if codigo != 200:
            raise urllib.error.HTTPError(endereco, codigo, "", {}, dados)
        return dados

    monkeypatch.setattr(vigia.urllib.request, "urlopen", abrir)
    monkeypatch.setattr(vigia, "time", _Relogio())
    return pedidos


PRONTO = (200, {"verificacoes": {"banco": True, "fila": True}})
ACORDANDO = (503, {"verificacoes": {"banco": True, "fila": None}})


def test_vigia_espera_o_site_acordar(monkeypatch):
    pedidos = _site_que_responde(monkeypatch, urllib.error.URLError("dormindo"), ACORDANDO, PRONTO)
    assert vigia.vigiar(f"{SITE}/") == ""
    assert pedidos == [f"{SITE}/readyz"] * 3


@pytest.mark.parametrize(
    ("resposta", "problema"),
    [
        (
            (503, {"verificacoes": {"banco": True, "fila": False, "nova": False}}),
            "fila de leitura dos boletins, nova",
        ),
        ((502, b"Bad gateway"), "erro 502"),
        ((200, b"<html>"), "algo inesperado"),
        ((200, []), "algo inesperado"),
        (TimeoutError(), "não respondeu"),
    ],
)
def test_vigia_aponta_o_que_continua_ruim(monkeypatch, resposta, problema):
    pedidos = _site_que_responde(monkeypatch, resposta)
    assert problema in vigia.vigiar(SITE)
    assert len(pedidos) == vigia.PRAZO // vigia.INTERVALO + 1


def test_vigia_so_por_https():
    with pytest.raises(ValueError, match="https"):
        vigia.vigiar("http://exemplo")


# --- rotina do computador ------------------------------------------------------------------------
@pytest.fixture
def rotina_simulada(db, settings, tmp_path, monkeypatch):
    settings.BACKUP_PASTA = str(tmp_path)
    settings.ENDERECO_PUBLICO = SITE
    chamadas = []

    def etapa(nome):
        def executar():
            chamadas.append(nome)
            return {"arquivo": "a.backup", "linhas": 10}

        executar.__name__ = nome
        return executar

    monkeypatch.setattr(vigia, "vigiar", lambda endereco: "")
    monkeypatch.setattr(backup, "fazer", etapa("fazer"))
    monkeypatch.setattr(backup, "verificar_restauracao", etapa("verificar_restauracao"))
    backup._anotar(avisar=["ada.admin@ifpb.edu.br"])
    return chamadas


def _rodar(**opcoes) -> str:
    saida = StringIO()
    call_command("rotina_de_backup", stdout=saida, stderr=saida, **opcoes)
    return saida.getvalue()


def _quebrar(erro):
    def executar():
        raise erro

    return executar


def test_rotina_certa_testa_so_uma_vez_por_semana(rotina_simulada):
    assert "Site no ar e pronto." in _rodar(site=SITE)
    backup._anotar(testado_em=timezone.now().isoformat())
    _rodar()
    assert rotina_simulada == ["fazer", "verificar_restauracao", "fazer"]
    assert mail.outbox == []


def test_site_fora_do_ar_avisa_e_nao_impede_o_backup(rotina_simulada, monkeypatch):
    monkeypatch.setattr(vigia, "vigiar", lambda endereco: "O site não respondeu.")
    with pytest.raises(CommandError, match="O site não respondeu. Aviso enviado por e-mail"):
        _rodar(site=SITE)
    assert rotina_simulada == ["fazer", "verificar_restauracao"]
    assert mail.outbox[0].to == ["ada.admin@ifpb.edu.br"]


def test_backup_que_falha_vai_para_a_auditoria_e_para_o_email(rotina_simulada, monkeypatch):
    monkeypatch.setattr(backup, "fazer", _quebrar(backup.ErroDeBackup("sem disco para joao@ifpb.edu.br")))
    with pytest.raises(CommandError, match="O backup falhou: sem disco"):
        _rodar()
    assert rotina_simulada == []  # sem backup novo, não há teste
    evento = EventoAuditoria.objects.get(tipo=TipoEvento.BACKUP_FALHOU)
    assert evento.detalhes == {"motivo": "sem disco para ***@ifpb.edu.br"}
    assert "O backup falhou" in mail.outbox[0].body


def test_banco_fora_do_ar_e_sem_ninguem_para_avisar(rotina_simulada, monkeypatch):
    def sem_banco():
        raise OperationalError("sem conexão")

    monkeypatch.setattr(backup, "fazer", sem_banco)
    monkeypatch.setattr(backup, "registrar_falha", lambda erro: sem_banco())
    backup._anotar(avisar=[])
    saida = StringIO()
    with pytest.raises(CommandError, match="O aviso NÃO saiu por e-mail"):
        call_command("rotina_de_backup", stdout=saida, stderr=saida)
    assert "não foi para a auditoria" in saida.getvalue()


def test_auditoria_ainda_integra_depois_de_tudo(rotina_simulada):
    _rodar()
    assert auditoria.verificar().integra
