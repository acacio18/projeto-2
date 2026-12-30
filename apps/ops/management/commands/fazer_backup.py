"""Comando ``python manage.py fazer_backup [--testar]``: um backup agora, do banco configurado."""

from django.core.management.base import BaseCommand, CommandError

from apps.ops.backup import servicos


class Command(BaseCommand):
    help = "Faz um backup criptografado do banco e dos arquivos, e apaga os que a retenção dispensa."

    def add_arguments(self, parser):
        parser.add_argument("--testar", action="store_true", help="Também restaura e compara.")

    def handle(self, *args, **options):
        try:
            feito = servicos.fazer()
            self.stdout.write(
                f"Backup {feito['arquivo']}: {feito['tabelas']} tabelas, {feito['linhas']} linhas, "
                f"{feito['bytes'] / 1024:.0f} KB. Antigos apagados: {len(feito['apagados'])}."
            )
            if options["testar"]:
                servicos.verificar_restauracao()
                self.stdout.write(self.style.SUCCESS("Restauração testada: igual ao original."))
        except servicos.ERROS as erro:
            raise CommandError(str(erro)) from None
