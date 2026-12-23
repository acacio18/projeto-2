"""E-mail pelo Apps Script do Google (servidor que bloqueia SMTP, como o Render grátis)."""

import io
import json

import pytest
from django.core.mail import EmailMultiAlternatives, get_connection, send_mail

from apps.ops import email_apps_script
from apps.ops.email_apps_script import ErroDoAppsScript

BACKEND = "apps.ops.email_apps_script.EmailPeloAppsScript"
URL = "https://script.google.com/macros/s/teste/exec"


class RespostaFalsa(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *erro):
        self.close()


@pytest.fixture
def configurado(settings):
    settings.EMAIL_BACKEND = BACKEND
    settings.EMAIL_APPS_SCRIPT_URL = URL
    settings.EMAIL_APPS_SCRIPT_CHAVE = "chave-de-teste"
    settings.DEFAULT_FROM_EMAIL = "SUAP V2 <conta@academico.ifpb.edu.br>"


@pytest.fixture
def google(monkeypatch):
    """Substitui a chamada HTTPS: guarda os pedidos e devolve a resposta escolhida pelo teste."""
    estado = {"pedidos": [], "resposta": b'{"ok": true}'}

    def abrir(pedido, timeout):
        estado["pedidos"].append((pedido, timeout))
        return RespostaFalsa(estado["resposta"])

    monkeypatch.setattr(email_apps_script.urllib.request, "urlopen", abrir)
    return estado


def test_envia_texto_e_html_com_a_chave(configurado, google, settings):
    mensagem = EmailMultiAlternatives("Convite", "Texto do convite", None, ["prof@ifpb.edu.br"])
    mensagem.attach_alternative("<p>Convite</p>", "text/html")
    assert mensagem.send() == 1
    pedido, timeout = google["pedidos"][0]
    assert (pedido.full_url, pedido.get_method(), timeout) == (URL, "POST", settings.EMAIL_TIMEOUT)
    assert json.loads(pedido.data) == {
        "chave": "chave-de-teste",
        "para": ["prof@ifpb.edu.br"],
        "assunto": "Convite",
        "texto": "Texto do convite",
        "html": "<p>Convite</p>",
        "nome": "SUAP V2",
    }


def test_sem_nome_no_remetente_usa_suap_v2(configurado, google, settings):
    settings.DEFAULT_FROM_EMAIL = "conta@academico.ifpb.edu.br"
    send_mail("Assunto", "Corpo", None, ["a@ifpb.edu.br"])
    dados = json.loads(google["pedidos"][0][0].data)
    assert (dados["nome"], dados["html"]) == ("SUAP V2", "")


@pytest.mark.parametrize(
    ("resposta", "trecho"),
    [
        (b'{"ok": false, "erro": "chave recusada"}', "chave recusada"),
        (b"[]", "sem detalhe"),
        (b"<html>entrar na conta Google</html>", "não é JSON"),
    ],
)
def test_recusa_do_script_vira_erro_de_envio(configurado, google, resposta, trecho):
    google["resposta"] = resposta
    with pytest.raises(ErroDoAppsScript, match=trecho):
        send_mail("Assunto", "Corpo", None, ["a@ifpb.edu.br"])
    assert send_mail("Assunto", "Corpo", None, ["a@ifpb.edu.br"], fail_silently=True) == 0


def test_sem_configuracao_nao_envia(configurado, google, settings):
    settings.EMAIL_APPS_SCRIPT_URL = "http://script.google.com/inseguro"
    with pytest.raises(ErroDoAppsScript, match="DJANGO_EMAIL_APPS_SCRIPT_URL"):
        get_connection().send_messages([EmailMultiAlternatives("A", "B", None, ["a@ifpb.edu.br"])])
    settings.EMAIL_APPS_SCRIPT_URL = URL
    settings.EMAIL_APPS_SCRIPT_CHAVE = ""
    with pytest.raises(ErroDoAppsScript):
        send_mail("A", "B", None, ["a@ifpb.edu.br"])
    assert google["pedidos"] == []
