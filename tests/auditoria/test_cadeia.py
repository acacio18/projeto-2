"""Integridade da trilha: cada jeito de adulterar o banco é percebido."""

import datetime
from io import StringIO

import pytest
from django.core.management import CommandError, call_command
from django.db import connection, transaction
from django.utils import timezone

from apps.auditoria import cadeia, servicos
from apps.auditoria.models import EventoAuditoria, EventoImutavelError, TipoEvento
from apps.auditoria.registro import registrar
from tests.apoio.fabricas import AdminFactory

pytestmark = pytest.mark.django_db
TABELA = "auditoria_eventoauditoria"


@pytest.fixture
def trilha():
    """Oito eventos variados: com e sem pessoa, IP, números, acentos e listas nos detalhes."""
    admin = AdminFactory()
    registrar(TipoEvento.LOGIN_SUCESSO, usuario=admin)
    registrar(TipoEvento.LOGIN_FALHA, email_informado="ação@ifpb.edu.br", conta_bloqueada=False)
    registrar(TipoEvento.RELATORIO_GERADO, usuario=admin, tamanho=1234567, media=7.0, taxa=0.1, grande=1e20)
    registrar(TipoEvento.CADASTRO_ALTERADO, usuario=admin, mudancas={"nome": {"de": "Á", "para": None}})
    for i in range(4):
        registrar(TipoEvento.LOGOUT, usuario=admin, lista=[i, "x", {"y": True}])
    return list(EventoAuditoria.objects.order_by("numero"))


def _direto_no_banco(sql, *valores):
    """Como quem tem a senha do banco e desliga o gatilho."""
    with connection.cursor() as cursor:
        cursor.execute("SET CONSTRAINTS ALL IMMEDIATE")
        cursor.execute(f"ALTER TABLE {TABELA} DISABLE TRIGGER auditoria_somente_insercao")
        cursor.execute(sql.replace("EVENTOS", TABELA), valores)
        cursor.execute(f"ALTER TABLE {TABELA} ENABLE TRIGGER auditoria_somente_insercao")


def test_trilha_do_sistema_e_integra(trilha):
    resultado = cadeia.verificar()
    assert resultado.integra, resultado.problemas
    assert resultado.total == len(trilha) == 8
    assert [e.numero for e in trilha] == list(range(1, 9))
    assert resultado.ultimo_codigo == servicos.ultimo_codigo() == f"8-{trilha[-1].assinatura[:16]}"
    assert len({e.assinatura for e in trilha}) == 8


def test_trilha_vazia():
    resultado = cadeia.verificar()
    assert (resultado.integra, resultado.total, resultado.ultimo_codigo) == (True, 0, "")
    assert servicos.ultimo_codigo() == ""


@pytest.mark.parametrize(
    ("coluna", "valor"),
    [
        ("tipo", "LOGOUT"),
        ("momento", datetime.datetime(2020, 1, 1, tzinfo=datetime.UTC)),
        ("usuario_id", None),
        ("email_informado", "outra@ifpb.edu.br"),
        ("objeto_tipo", "contas.Usuario"),
        ("objeto_id", "99"),
        ("ip", "203.0.113.9"),
        ("agente", "Outro navegador"),
        ("detalhes", '{"tamanho": 1}'),
        ("assinatura", "0" * 64),
    ],
)
def test_alterar_qualquer_campo_e_percebido(trilha, coluna, valor):
    _direto_no_banco(f"UPDATE EVENTOS SET {coluna} = %s WHERE numero = 3", valor)
    resultado = cadeia.verificar()
    assert not resultado.integra
    assert "O evento 3 foi alterado" in resultado.problemas[0]


def test_apagar_no_meio_e_percebido(trilha):
    _direto_no_banco("DELETE FROM EVENTOS WHERE numero = 4")
    assert cadeia.verificar().problemas == ["Falta o evento 4."]
    _direto_no_banco("DELETE FROM EVENTOS WHERE numero IN (5, 6)")
    assert cadeia.verificar().problemas == ["Faltam os eventos de 4 a 6."]


def test_apagar_e_renumerar_e_percebido(trilha):
    _direto_no_banco("DELETE FROM EVENTOS WHERE numero = 4")
    for numero in range(5, 9):
        _direto_no_banco("UPDATE EVENTOS SET numero = numero - 1 WHERE numero = %s", numero)
    assert cadeia.verificar().quantidade_de_problemas == 4


def test_apagar_o_comeco_e_percebido(trilha):
    _direto_no_banco("DELETE FROM EVENTOS WHERE numero <= 2")
    assert cadeia.verificar().problemas == ["Faltam os eventos de 1 a 2, sem registro de expurgo."]


def test_inserir_e_trocar_de_ordem_sao_percebidos(trilha):
    _direto_no_banco(
        "INSERT INTO EVENTOS (numero, momento, tipo, email_informado, objeto_tipo, objeto_id, agente,"
        " detalhes, assinatura) SELECT 9, momento, tipo, '', '', '', '', '{}', assinatura"
        " FROM EVENTOS WHERE numero = 8"
    )
    assert "O evento 9 " in cadeia.verificar().problemas[0]
    _direto_no_banco("DELETE FROM EVENTOS WHERE numero = 9")
    assert cadeia.verificar().integra
    for de, para in ((6, 60), (7, 6), (60, 7)):
        _direto_no_banco("UPDATE EVENTOS SET numero = %s WHERE numero = %s", para, de)
    assert not cadeia.verificar().integra


def test_apagar_o_fim_so_aparece_com_um_codigo_anotado(trilha):
    codigo = servicos.ultimo_codigo()
    assert cadeia.verificar(codigo).integra
    _direto_no_banco("DELETE FROM EVENTOS WHERE numero >= 7")
    assert cadeia.verificar().integra  # limite conhecido: sem o código, o fim apagado não deixa marca
    assert cadeia.verificar(codigo.upper()).problemas == ["O evento 8, do código anotado, não existe mais."]
    # Continuar a trilha por cima não engana: o número volta a existir com outra assinatura.
    registrar(TipoEvento.LOGOUT)
    registrar(TipoEvento.LOGOUT)
    assert cadeia.verificar().integra
    assert "não é o mesmo de quando o código foi anotado" in cadeia.verificar(codigo).problemas[0]


def test_codigo_fora_do_formato():
    assert "formato" in cadeia.verificar("qualquer coisa").problemas[0]


def test_sem_a_chave_ninguem_refaz_a_sequencia(trilha, settings):
    settings.AUDITORIA_CHAVE = "palpite do invasor"
    evento = trilha[7]
    evento.detalhes = {"forjado": True}
    forjada = cadeia.assinar(evento, trilha[6].assinatura)
    _direto_no_banco(
        "UPDATE EVENTOS SET detalhes = %s, assinatura = %s WHERE numero = 8", '{"forjado": true}', forjada
    )
    settings.AUDITORIA_CHAVE = settings.SECRET_KEY
    assert cadeia.verificar().problemas == ["O evento 8 foi alterado ou não foi gravado pelo sistema."]


def test_muitos_problemas_ficam_resumidos_e_em_lotes(trilha, monkeypatch):
    monkeypatch.setattr(cadeia, "LOTE", 3)
    monkeypatch.setattr(cadeia, "MAXIMO_DE_PROBLEMAS", 2)
    assert cadeia.verificar().total == 8
    _direto_no_banco("UPDATE EVENTOS SET agente = 'x'")
    resultado = cadeia.verificar()
    assert (len(resultado.problemas), resultado.quantidade_de_problemas) == (2, 8)


def test_gravacao_em_lote_e_recusada():
    with pytest.raises(EventoImutavelError):
        EventoAuditoria.objects.bulk_create([EventoAuditoria(tipo=TipoEvento.LOGOUT)])
    with pytest.raises(EventoImutavelError):
        EventoAuditoria.objects.bulk_update([], ["tipo"])


def test_evento_de_operacao_desfeita_nao_deixa_buraco(trilha):
    with transaction.atomic():
        registrar(TipoEvento.LOGOUT)
        transaction.set_rollback(True)
    assert registrar(TipoEvento.LOGOUT).numero == 9
    assert cadeia.verificar().integra


def test_comando_do_terminal(trilha):
    saida = StringIO()
    call_command("verificar_auditoria", stdout=saida)
    assert "Auditoria íntegra: 8 eventos. Código: 8-" in saida.getvalue()
    evento = servicos.ultima_verificacao()
    assert evento.detalhes["integra"] is True
    assert evento.usuario is None
    _direto_no_banco("UPDATE EVENTOS SET ip = '203.0.113.9' WHERE numero = 1")
    with pytest.raises(CommandError, match="1 problema"):
        call_command("verificar_auditoria", stdout=saida)
    assert "O evento 1 foi alterado" in saida.getvalue()
    assert servicos.ultima_verificacao().detalhes["problemas"]


def test_momento_e_gravado_com_o_mesmo_valor_assinado():
    evento = registrar(TipoEvento.LOGOUT)
    assert evento.momento <= timezone.now()
    evento.refresh_from_db()
    assert cadeia.assinar(evento, "") == evento.assinatura
