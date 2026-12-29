"""Comando ``python manage.py verificar_auditoria [--codigo 120-ab12…]``: confere a trilha no terminal."""

from django.core.management.base import BaseCommand, CommandError

from apps.auditoria import servicos


class Command(BaseCommand):
    help = "Confere a sequência de assinaturas da auditoria (código de saída 1 se houver adulteração)."

    def add_arguments(self, parser):
        parser.add_argument("--codigo", default="", help="Código anotado antes (número-assinatura).")

    def handle(self, *args, **options):
        resultado = servicos.verificar(codigo_guardado=options["codigo"])
        for problema in resultado.problemas:
            self.stdout.write(self.style.ERROR(problema))
        if not resultado.integra:
            raise CommandError(f"Auditoria com {resultado.quantidade_de_problemas} problema(s).")
        self.stdout.write(
            self.style.SUCCESS(
                f"Auditoria íntegra: {resultado.total} eventos. Código: {resultado.ultimo_codigo}"
            )
        )
