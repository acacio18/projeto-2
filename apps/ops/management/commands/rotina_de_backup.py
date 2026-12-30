"""Comando ``python manage.py rotina_de_backup --site https://...``: a tarefa diária do computador.

Confere se o site está no ar, faz o backup e, uma vez por semana, testa a restauração. Uma etapa que
falha não impede as outras. Se algo der errado, avisa os administradores por e-mail e termina com código 1.
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import Error as ErroDoBanco

from apps.ops import alertas, vigia
from apps.ops.backup import servicos

ERROS = (*servicos.ERROS, ErroDoBanco)


class Command(BaseCommand):
    help = "Confere o site, faz o backup, testa a restauração toda semana e avisa se algo falhar."

    def add_arguments(self, parser):
        parser.add_argument("--site", default="", help="Endereço do site a conferir (https).")

    def handle(self, *args, **options):
        falhas = []
        if options["site"]:
            problema = vigia.vigiar(options["site"])
            falhas += [problema] if problema else []
            self.stdout.write(problema or "Site no ar e pronto.")
        do_backup = self._etapa("O backup falhou", servicos.fazer)
        if not do_backup and servicos.teste_vencido():
            do_backup = self._etapa("O teste de restauração falhou", servicos.verificar_restauracao)
        falhas += do_backup
        if falhas:
            # Endereços anotados no último backup: servem mesmo se o banco estiver fora do ar.
            avisou = alertas.enviar(falhas, servicos.ler_estado().get("avisar", []))
            aviso = "Aviso enviado por e-mail." if avisou else "O aviso NÃO saiu por e-mail."
            raise CommandError(" ".join([*falhas, aviso]))

    def _etapa(self, titulo, funcao) -> list[str]:
        try:
            resultado = funcao()
        except ERROS as erro:
            try:
                servicos.registrar_falha(erro)
            except ErroDoBanco:
                self.stderr.write("A falha não foi para a auditoria: o banco não respondeu.")
            return [f"{titulo}: {erro}"]
        self.stdout.write(f"{funcao.__name__}: {resultado['arquivo']}, {resultado['linhas']} linhas.")
        return []
