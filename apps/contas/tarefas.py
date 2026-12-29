"""Tarefas da fila (Django-Q2) das contas."""

from django.conf import settings
from django.contrib.auth.forms import PasswordResetForm


def enviar_redefinicao(email: str, dominio: str, https: bool) -> None:
    """Manda o link de nova senha, se houver uma conta ativa com esse e-mail.

    Roda na fila para a página responder no mesmo tempo com e sem conta: com o envio na hora, bastaria
    medir a demora para descobrir quem tem cadastro. O link é criado aqui e não fica guardado na fila.
    """
    formulario = PasswordResetForm({"email": email})
    if formulario.is_valid():
        formulario.save(
            domain_override=dominio,
            use_https=https,
            email_template_name="contas/emails/redefinicao.txt",
            subject_template_name="contas/emails/redefinicao_assunto.txt",
            extra_email_context={"endereco_publico": settings.ENDERECO_PUBLICO},
        )
