"""Comando ``python manage.py testar_backup [arquivo]``: restaura num servidor temporário e compara."""

from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.ops.backup import servicos


class Command(BaseCommand):
    help = "Restaura um backup (o último, se nenhum for informado) num PostgreSQL temporário e compara."

    def add_arguments(self, parser):
        parser.add_argument("arquivo", nargs="?", type=Path)

    def handle(self, *args, **options):
        try:
            testado = servicos.verificar_restauracao(options["arquivo"])
        except servicos.ERROS as erro:
            raise CommandError(str(erro)) from None
        self.stdout.write(
            self.style.SUCCESS(
                f"{testado['arquivo']} restaurado e igual ao original: "
                f"{testado['tabelas']} tabelas, {testado['linhas']} linhas."
            )
        )
