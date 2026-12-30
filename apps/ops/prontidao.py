"""O sistema está pronto para uso? (``/readyz``, painel do administrador e alertas)

O ``/healthz`` diz se o site responde; aqui entram também a fila (sem ela nenhum boletim é lido), as
migrações e o espaço. ``None`` quer dizer "ainda iniciando": no plano grátis o servidor dorme, e a fila
leva alguns segundos para dar o primeiro sinal depois que ele acorda.
"""

import shutil
import time
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.core.cache import cache
from django.db import DatabaseError, connection
from django.db.migrations.executor import MigrationExecutor
from django.utils import timezone

from apps.ops import saude
from apps.ops.models import SinalDeVida

FILA = "fila"
INTERVALO_DO_SINAL = 5  # minutos
SILENCIO_MAXIMO = timedelta(minutes=15)
TEMPO_PARA_INICIAR = 180  # segundos
USO_MAXIMO_DO_BANCO = 0.8
MEGA = 1024 * 1024

_inicio_do_processo = time.monotonic()


def dar_sinal() -> None:
    """Tarefa agendada: se ela roda, o agendador e o trabalhador da fila estão vivos."""
    SinalDeVida.objects.update_or_create(nome=FILA, defaults={"momento": timezone.now()})


def fila_viva() -> bool | None:
    sinal = SinalDeVida.objects.filter(nome=FILA).values_list("momento", flat=True).first()
    if sinal is not None and timezone.now() - sinal < SILENCIO_MAXIMO:
        return True
    return None if time.monotonic() - _inicio_do_processo < TEMPO_PARA_INICIAR else False


def migracoes_em_dia() -> bool:
    executor = MigrationExecutor(connection)
    return not executor.migration_plan(executor.loader.graph.leaf_nodes())


def tamanho_do_banco_mb() -> float:
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_database_size(current_database())")
        return cursor.fetchone()[0] / MEGA


def _pasta_existente(caminho: Path) -> Path:
    return next(pasta for pasta in (caminho, *caminho.parents) if pasta.exists())


def tem_espaco() -> bool:
    if settings.BANCO_LIMITE_MB:
        return tamanho_do_banco_mb() < settings.BANCO_LIMITE_MB * USO_MAXIMO_DO_BANCO
    livre = shutil.disk_usage(_pasta_existente(Path(settings.MEDIA_ROOT).resolve())).free
    return livre / MEGA >= settings.DISCO_MINIMO_MB


def verificar() -> dict[str, bool | None]:
    verificacoes = saude.verificar()
    if not verificacoes["banco"]:
        return verificacoes | {"migracoes": False, "fila": False, "espaco": False}
    try:
        return verificacoes | {
            # Endereço público: o que é caro fica guardado por um minuto, como o Tesseract.
            "migracoes": cache.get_or_set("prontidao:migracoes", migracoes_em_dia, 60),
            "fila": fila_viva(),
            "espaco": cache.get_or_set("prontidao:espaco", tem_espaco, 60),
        }
    except DatabaseError:  # tabela que ainda não existe: o servidor está sem as migrações
        return verificacoes | {"migracoes": False, "fila": False, "espaco": False}
