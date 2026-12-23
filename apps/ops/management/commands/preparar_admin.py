"""Comando ``python manage.py preparar_admin``: primeiro administrador de um servidor novo.

Servidores sem terminal (como o plano grátis do Render) não permitem o ``createsuperuser``. Este
comando roda a cada início do serviço e só age enquanto nenhum administrador tiver senha definida:
cria o administrador do e-mail informado (``SUAP_ADMIN_EMAIL``), sem senha, e envia o convite para
ele definir a própria senha, como acontece com qualquer usuário convidado. Enquanto o último convite
ainda vale, não envia outro. Nada aqui impede o serviço de subir: falhas só aparecem no log.
"""

import os
from datetime import timedelta
from smtplib import SMTPException

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import UNUSABLE_PASSWORD_PREFIX
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.auditoria.models import EventoAuditoria, TipoEvento
from apps.auditoria.registro import registrar
from apps.contas import servicos
from apps.contas.models import Perfil


class Command(BaseCommand):
    help = "Cria o primeiro administrador (sem senha) e envia o convite, se ainda não houver um com senha."

    def add_arguments(self, parser):
        parser.add_argument("--email", default=os.environ.get("SUAP_ADMIN_EMAIL", ""))
        parser.add_argument("--nome", default=os.environ.get("SUAP_ADMIN_NOME", "Administrador"))

    def handle(self, *args, **options):
        email = options["email"].strip().lower()
        if not email:
            self.stdout.write("SUAP_ADMIN_EMAIL não definido: nenhum administrador a preparar.")
            return
        modelo = get_user_model()
        com_senha = modelo.objects.filter(perfil=Perfil.ADMIN, is_active=True).exclude(
            password__startswith=UNUSABLE_PASSWORD_PREFIX
        )
        if com_senha.exists():
            self.stdout.write("Já há administrador com senha definida: nada a fazer.")
            return
        if not settings.ENDERECO_PUBLICO:
            self.stderr.write("Defina DJANGO_ENDERECO_PUBLICO: o convite precisa do endereço do site.")
            return
        usuario = modelo.objects.filter(email__iexact=email).first()
        if usuario is None:
            usuario = modelo(nome=options["nome"].strip(), email=email, perfil=Perfil.ADMIN)
            usuario.set_unusable_password()
            try:
                usuario.full_clean()
            except ValidationError as erro:
                self.stderr.write(f"Administrador não criado: {' '.join(erro.messages)}")
                return
            usuario.save()
            registrar(
                TipoEvento.USUARIO_CRIADO, objeto=usuario, perfil=usuario.perfil, origem="preparar_admin"
            )
            self.stdout.write(f"Administrador criado: {email}.")
        elif usuario.perfil != Perfil.ADMIN or not usuario.is_active:
            self.stderr.write(f"{email} já existe com outro perfil ou desativado: nada foi alterado.")
            return
        if self._convite_ainda_vale(usuario):
            self.stdout.write(
                "O convite enviado antes ainda vale: aguardando o administrador definir a senha."
            )
            return
        try:
            servicos.enviar_convite(por=usuario, alvo=usuario, request=None)
        except (SMTPException, OSError) as erro:
            self.stderr.write(f"O convite não saiu ({erro}). Ele será tentado de novo no próximo início.")
            return
        self.stdout.write(f"Convite enviado para {email}.")

    @staticmethod
    def _convite_ainda_vale(usuario) -> bool:
        desde = timezone.now() - timedelta(seconds=settings.PASSWORD_RESET_TIMEOUT)
        return EventoAuditoria.objects.filter(
            tipo=TipoEvento.CONVITE_ENVIADO,
            objeto_tipo=usuario._meta.label,
            objeto_id=str(usuario.pk),
            momento__gte=desde,
        ).exists()
