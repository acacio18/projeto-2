"""Verificações de saúde do ambiente, usadas pelo /healthz e pelo comando verificar_saude."""

import subprocess  # nosec B404 # usado só para consultar o Tesseract, com comando fixo

from django.conf import settings
from django.core.cache import cache
from django.db import DatabaseError, connection

VALIDADE_DO_TESSERACT = 60  # segundos


def banco_responde():
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except DatabaseError:
        return False
    return True


def tesseract_tem_portugues():
    try:
        # Executável vem da configuração do servidor; sem shell e sem entrada do usuário.
        resultado = subprocess.run(  # nosec B603
            [settings.TESSERACT_CMD, "--list-langs"],
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    # Conforme a versão, o Tesseract lista os idiomas no stdout ou no stderr.
    linhas = (resultado.stdout + resultado.stderr).splitlines()
    return "por" in {linha.strip() for linha in linhas}


def _tesseract_ha_pouco():
    """O /healthz é público: sem guardar a resposta, cada visita abriria um processo no servidor."""
    return cache.get_or_set("saude:tesseract", tesseract_tem_portugues, VALIDADE_DO_TESSERACT)


def verificar():
    """Executa todas as verificações e devolve ``{nome: passou}``."""
    return {
        "banco": banco_responde(),
        "tesseract_por": _tesseract_ha_pouco(),
    }
