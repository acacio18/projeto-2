"""Comando preparar_admin: primeiro administrador de um servidor sem terminal (Render grátis)."""

import io

import pytest
from django.core import mail
from django.core.management import call_command

from apps.auditoria.models import EventoAuditoria, TipoEvento
from apps.contas.models import Perfil, Usuario
from tests.apoio.fabricas import AdminFactory, ProfessorFactory

pytestmark = pytest.mark.django_db
EMAIL = "Responsavel@Academico.IFPB.edu.br"


@pytest.fixture(autouse=True)
def endereco(settings):
    settings.ENDERECO_PUBLICO = "https://suap-v2.onrender.com"


def _rodar(**opcoes):
    saida, erros = io.StringIO(), io.StringIO()
    call_command("preparar_admin", stdout=saida, stderr=erros, **opcoes)
    return saida.getvalue() + erros.getvalue()


def test_cria_o_administrador_sem_senha_e_envia_o_convite(settings):
    texto = _rodar(email=EMAIL, nome="Responsável")
    admin = Usuario.objects.get(email=EMAIL.lower())
    assert (admin.perfil, admin.nome, admin.has_usable_password()) == (Perfil.ADMIN, "Responsável", False)
    assert "Convite enviado" in texto
    assert len(mail.outbox) == 1
    assert "https://suap-v2.onrender.com/senha/definir/" in mail.outbox[0].body
    assert EventoAuditoria.objects.filter(tipo=TipoEvento.USUARIO_CRIADO).count() == 1
    # No próximo início do serviço o convite ainda vale: nada é repetido.
    assert "ainda vale" in _rodar(email=EMAIL)
    assert len(mail.outbox) == 1
    # Vencido o prazo, sai um convite novo para o mesmo administrador.
    settings.PASSWORD_RESET_TIMEOUT = 0
    assert "Convite enviado" in _rodar(email=EMAIL)
    assert len(mail.outbox) == 2
    assert Usuario.objects.count() == 1


def test_nada_a_fazer():
    assert "não definido" in _rodar(email="")
    AdminFactory()  # já tem senha
    assert "nada a fazer" in _rodar(email=EMAIL)
    assert mail.outbox == []


def test_situacoes_que_nao_criam_nem_convidam(settings):
    settings.ENDERECO_PUBLICO = ""
    assert "DJANGO_ENDERECO_PUBLICO" in _rodar(email=EMAIL)
    settings.ENDERECO_PUBLICO = "https://suap-v2.onrender.com"
    assert "não criado" in _rodar(email="alguem@gmail.com")  # fora dos domínios institucionais
    ProfessorFactory(email="prof@ifpb.edu.br")
    assert "outro perfil" in _rodar(email="prof@ifpb.edu.br")
    assert mail.outbox == []
    assert not Usuario.objects.filter(perfil=Perfil.ADMIN).exists()


def test_falha_no_envio_nao_impede_o_servico(settings):
    settings.EMAIL_BACKEND = "apps.ops.email_apps_script.EmailPeloAppsScript"
    settings.EMAIL_APPS_SCRIPT_URL = ""
    texto = _rodar(email=EMAIL)
    assert "O convite não saiu" in texto
    assert Usuario.objects.filter(email=EMAIL.lower(), perfil=Perfil.ADMIN).exists()
    assert not EventoAuditoria.objects.filter(tipo=TipoEvento.CONVITE_ENVIADO).exists()
