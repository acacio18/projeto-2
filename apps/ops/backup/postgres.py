"""Programas do PostgreSQL usados no backup: pg_dump, pg_restore e um servidor temporário para o teste.

O ``pg_dump`` precisa ser da mesma versão do servidor ou mais novo; por isso a pasta dos programas é
configurável (``BACKUP_POSTGRES_BIN``). Os comandos são listas fixas, sem shell, e a senha vai pela
variável de ambiente do processo, nunca na linha de comando (que outros programas conseguem ler).
"""

import os
import re
import socket
import subprocess  # nosec B404 # programas do PostgreSQL, com comandos fixos
from contextlib import contextmanager
from pathlib import Path

import psycopg
from django.conf import settings
from psycopg.conninfo import conninfo_to_dict, make_conninfo

LIMITE_EM_SEGUNDOS = 1800
# Nomes de campos e de variáveis, não senhas.
VARIAVEIS = {"host": "PGHOST", "port": "PGPORT", "user": "PGUSER", "password": "PGPASSWORD"}  # nosec B105
VARIAVEIS |= {"dbname": "PGDATABASE", "sslmode": "PGSSLMODE", "channel_binding": "PGCHANNELBINDING"}


class ErroDoPostgres(Exception):
    """Um programa do PostgreSQL não existe ou terminou com erro."""


def direta(conexao: str) -> str:
    """A mesma conexão sem o "pooler" do Neon, que não aceita as transações longas do backup."""
    partes = conninfo_to_dict(conexao)
    if partes.get("host"):
        partes["host"] = re.sub(r"^([^.]+)-pooler\.", r"\1.", partes["host"])
    return make_conninfo("", **partes)


def do_django(banco: dict) -> str:
    """Texto de conexão a partir de ``settings.DATABASES["default"]``."""
    # Nomes de campos, não senhas.
    campos = {"HOST": "host", "PORT": "port", "USER": "user", "NAME": "dbname"}
    campos["PASSWORD"] = "password"  # nosec B105
    partes = {novo: str(banco[velho]) for velho, novo in campos.items() if banco.get(velho)}
    extras = {k: v for k, v in banco.get("OPTIONS", {}).items() if k in ("sslmode", "channel_binding")}
    return make_conninfo("", **partes | extras)


def programa(nome: str) -> str:
    pasta = Path(settings.BACKUP_POSTGRES_BIN)
    achado = next((c for c in (pasta / f"{nome}.exe", pasta / nome) if c.is_file()), None)
    if achado is None:
        raise ErroDoPostgres(f"O programa {nome} não está em {pasta} (configure BACKUP_POSTGRES_BIN).")
    return str(achado)


def _ambiente(conexao: str = "") -> dict:
    partes = conninfo_to_dict(conexao) if conexao else {}
    return os.environ | {v: str(partes[k]) for k, v in VARIAVEIS.items() if partes.get(k)}


def executar(nome: str, *argumentos: str, conexao: str = "", saida=subprocess.PIPE) -> None:
    try:
        # Programa da pasta configurada pelo servidor; sem shell e sem entrada de usuário do site.
        subprocess.run(  # nosec B603
            [programa(nome), *argumentos],
            env=_ambiente(conexao),
            stdin=subprocess.DEVNULL,
            stdout=saida,
            stderr=saida,
            timeout=LIMITE_EM_SEGUNDOS,
            check=True,
        )
    except subprocess.CalledProcessError as erro:
        texto = (erro.stderr or b"").decode("utf-8", errors="replace").strip()
        raise ErroDoPostgres(f"{nome} terminou com erro {erro.returncode}: {texto[-600:]}") from None
    except subprocess.TimeoutExpired:
        raise ErroDoPostgres(f"{nome} passou de {LIMITE_EM_SEGUNDOS // 60} minutos.") from None


def copiar(conexao: str, destino: Path, instantaneo: str) -> None:
    """``pg_dump`` no formato próprio (compactado), do mesmo instante da impressão digital."""
    executar(
        "pg_dump",
        "--format=custom",
        "--compress=6",
        "--no-owner",
        "--no-privileges",
        "--no-password",
        f"--snapshot={instantaneo}",
        f"--file={destino}",
        conexao=conexao,
    )


def restaurar(origem: Path, conexao: str) -> None:
    """Tudo ou nada: um erro no meio desfaz a restauração inteira."""
    executar(
        "pg_restore",
        "--no-owner",
        "--no-privileges",
        "--no-password",
        "--exit-on-error",
        "--single-transaction",
        f"--dbname={conninfo_to_dict(conexao)['dbname']}",
        str(origem),
        conexao=conexao,
    )


def _porta_livre() -> int:
    with socket.socket() as tomada:
        tomada.bind(("127.0.0.1", 0))
        return tomada.getsockname()[1]


@contextmanager
def servidor_temporario(pasta: Path):
    """Um PostgreSQL vazio, só neste computador, que some no fim: o "ambiente limpo" do teste."""
    dados, porta = pasta / "servidor", _porta_livre()
    executar("initdb", "-D", str(dados), "-U", "teste", "-A", "trust", "-E", "UTF8", "--no-locale", "-N")
    opcoes = f"-p {porta} -c listen_addresses=127.0.0.1 -c fsync=off -c unix_socket_directories="
    registro = pasta / "servidor.log"
    # O servidor herdaria a saída do comando e a manteria aberta: por isso ela vai para o nada.
    executar(
        "pg_ctl", "start", "-w", "-D", str(dados), "-l", str(registro), "-o", opcoes, saida=subprocess.DEVNULL
    )
    try:
        conexao = make_conninfo("", host="127.0.0.1", port=porta, user="teste", dbname="postgres")
        with psycopg.connect(conexao, autocommit=True) as banco:
            banco.execute("CREATE DATABASE restaurado")
        yield make_conninfo(conexao, dbname="restaurado")
    finally:
        executar("pg_ctl", "stop", "-w", "-m", "immediate", "-D", str(dados), saida=subprocess.DEVNULL)
