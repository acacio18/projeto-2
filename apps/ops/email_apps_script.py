"""Envio de e-mail por um Apps Script do Google, por HTTPS, para servidores que bloqueiam o SMTP.

O plano grátis do Render bloqueia as portas de SMTP (25, 465 e 587). Por isso, lá, o convite e a
redefinição de senha são entregues a um pequeno script publicado na conta Google do responsável pelo
sistema (modelo em ``docs/implantacao/enviar-email.gs``), que envia a mensagem com o Gmail dessa conta.

Configuração (variáveis de ambiente, nunca no repositório):
- ``DJANGO_EMAIL_APPS_SCRIPT_URL``: endereço do aplicativo da Web publicado (``https://script.google.com/...``);
- ``DJANGO_EMAIL_APPS_SCRIPT_CHAVE``: chave secreta que o script confere antes de enviar.
"""

import json
import urllib.request
from email.utils import parseaddr

from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend


class ErroDoAppsScript(OSError):
    """O e-mail não saiu: falta configuração ou o script recusou (as telas tratam OSError como falha)."""


class EmailPeloAppsScript(BaseEmailBackend):
    def __init__(self, fail_silently=False, **kwargs):
        super().__init__(fail_silently=fail_silently, **kwargs)
        self.url = settings.EMAIL_APPS_SCRIPT_URL
        self.chave = settings.EMAIL_APPS_SCRIPT_CHAVE

    def send_messages(self, email_messages):
        enviadas = 0
        for mensagem in email_messages:
            try:
                self._enviar(mensagem)
            except OSError:
                if not self.fail_silently:
                    raise
            else:
                enviadas += 1
        return enviadas

    def _enviar(self, mensagem):
        if not self.url.startswith("https://") or not self.chave:
            raise ErroDoAppsScript(
                "Configure DJANGO_EMAIL_APPS_SCRIPT_URL (https) e DJANGO_EMAIL_APPS_SCRIPT_CHAVE."
            )
        html = next(
            (conteudo for conteudo, tipo in getattr(mensagem, "alternatives", []) if tipo == "text/html"), ""
        )
        nome, _ = parseaddr(mensagem.from_email)
        pedido = urllib.request.Request(
            self.url,
            data=json.dumps(
                {
                    "chave": self.chave,
                    "para": mensagem.recipients(),
                    "assunto": mensagem.subject,
                    "texto": mensagem.body,
                    "html": html,
                    "nome": nome or "SUAP V2",
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        # Endereço fixo da configuração, só https (conferido acima); o Google responde com um
        # redirecionamento para o resultado, que o urllib segue com GET, como o Apps Script espera.
        with urllib.request.urlopen(pedido, timeout=settings.EMAIL_TIMEOUT) as resposta:  # nosec B310
            texto = resposta.read().decode("utf-8", errors="replace")
        try:
            retorno = json.loads(texto)
        except ValueError:
            # Uma página em vez de JSON: em geral, o script não foi publicado para "Qualquer pessoa".
            raise ErroDoAppsScript("O Apps Script respondeu com algo que não é JSON.") from None
        if not isinstance(retorno, dict):
            retorno = {}
        if not retorno.get("ok"):
            raise ErroDoAppsScript(
                f"O Apps Script não enviou o e-mail: {retorno.get('erro', 'sem detalhe')}."
            )
