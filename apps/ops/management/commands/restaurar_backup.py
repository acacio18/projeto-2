"""Comando ``python manage.py restaurar_backup <arquivo> --para-arquivo <txt> [--midia <pasta>]``.

A conexão do banco de destino vem de um arquivo de texto, e não da linha de comando, porque ela tem a
senha. O destino precisa estar vazio: o comando nunca escreve por cima de dados.
"""

from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.ops.backup import servicos


class Command(BaseCommand):
    help = "Restaura um backup num banco vazio e confere se ficou igual ao original."

    def add_arguments(self, parser):
        parser.add_argument("arquivo", type=Path)
        parser.add_argument(
            "--para-arquivo", type=Path, required=True, help="Arquivo com a conexão (postgresql://...)."
        )
        parser.add_argument("--midia", type=Path, help="Pasta vazia para os PDFs e fotos, se houver.")

    def handle(self, *args, **options):
        try:
            para = options["para_arquivo"].read_text(encoding="utf-8").strip()
            feito = servicos.restaurar(options["arquivo"], para=para, midia=options["midia"])
        except servicos.ERROS as erro:
            raise CommandError(str(erro)) from None
        self.stdout.write(
            self.style.SUCCESS(f"Restaurado e conferido. O backup é de {feito['criado_em']} (UTC).")
        )
