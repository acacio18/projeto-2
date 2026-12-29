r"""Troca um limiar das regras, com vigência e registro na auditoria.

Uso: .venv\Scripts\python manage.py definir_parametro MEDIA_APROVACAO 60 --por admin@ifpb.edu.br
     --fundamento "Regimento 2027, Art. 88" --desde 2027-02-01
"""

import datetime

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management.base import BaseCommand, CommandError

from apps.notas import servicos


class Command(BaseCommand):
    help = "Define um parâmetro das regras do Regimento com uma nova vigência."

    def add_arguments(self, parser):
        parser.add_argument("chave")
        parser.add_argument("valor")
        parser.add_argument("--por", required=True, help="E-mail do administrador responsável.")
        parser.add_argument("--fundamento", required=True, help="Artigo do Regimento ou decisão.")
        parser.add_argument("--desde", type=datetime.date.fromisoformat, help="AAAA-MM-DD (padrão: hoje).")

    def handle(self, *args, **options):
        por = get_user_model().objects.filter(email__iexact=options["por"]).first()
        try:
            parametro = servicos.definir_parametro(
                por=por,
                chave=options["chave"],
                valor=options["valor"],
                fundamento=options["fundamento"],
                vigente_desde=options["desde"],
            )
        except PermissionDenied as erro:
            raise CommandError("--por precisa ser o e-mail de um administrador ativo.") from erro
        except ValidationError as erro:
            raise CommandError(" ".join(erro.messages)) from erro
        self.stdout.write(
            self.style.SUCCESS(
                f"{parametro}, a partir de {parametro.vigente_desde:%d/%m/%Y}. Registrado na auditoria."
            )
        )
