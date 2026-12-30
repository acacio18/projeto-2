"""Criptografia dos arquivos de backup: AES-256-GCM em blocos.

O arquivo é cifrado aos poucos, para não caber inteiro na memória. Cada bloco é autenticado com a posição
dele e com a informação de ser ou não o último: bloco trocado de lugar, alterado, repetido ou arquivo
cortado no meio falham na hora de abrir, em vez de devolver dados errados.

Formato: ``MARCA`` (8 bytes), prefixo aleatório (8 bytes) e os blocos, cada um com 16 bytes a mais (a
etiqueta do GCM). O nonce de cada bloco é o prefixo seguido do número do bloco (4 bytes). A chave de cada
arquivo é derivada da chave guardada e do prefixo, então dois arquivos nunca repetem chave e nonce.
"""

import os
import secrets
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.hashes import SHA256
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

MARCA = b"SUAPBKP1"
TAMANHO_DO_PREFIXO = 8
TAMANHO_DO_BLOCO = 1024 * 1024
ETIQUETA = 16


class ErroDeCifra(Exception):
    """O arquivo não é um backup, foi alterado ou a chave é outra."""


def criar_chave(caminho: Path) -> None:
    """Grava uma chave nova (32 bytes em hexadecimal). Nunca troca uma que já existe."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with caminho.open("x", encoding="ascii") as arquivo:
        arquivo.write(secrets.token_hex(32) + "\n")


def ler_chave(caminho: Path) -> bytes:
    try:
        chave = bytes.fromhex(caminho.read_text(encoding="ascii").strip())
    except FileNotFoundError:
        raise ErroDeCifra(f"Chave do backup não encontrada em {caminho}.") from None
    except ValueError:
        raise ErroDeCifra(f"O arquivo {caminho} não tem uma chave válida.") from None
    if len(chave) != 32:
        raise ErroDeCifra(f"O arquivo {caminho} não tem uma chave válida.")
    return chave


def _cifrador(chave: bytes, prefixo: bytes) -> AESGCM:
    derivada = HKDF(algorithm=SHA256(), length=32, salt=prefixo, info=b"suap_v2.backup").derive(chave)
    return AESGCM(derivada)


def _nonce(prefixo: bytes, numero: int) -> bytes:
    return prefixo + numero.to_bytes(4, "big")


def _blocos(arquivo, tamanho: int):
    """Os blocos do arquivo, cada um com a informação de ser o último (sempre há pelo menos um)."""
    atual = arquivo.read(tamanho)
    while True:
        seguinte = arquivo.read(tamanho)
        yield atual, not seguinte
        if not seguinte:
            return
        atual = seguinte


def cifrar(origem: Path, destino: Path, chave: bytes) -> None:
    prefixo = os.urandom(TAMANHO_DO_PREFIXO)
    cifrador = _cifrador(chave, prefixo)
    with origem.open("rb") as entrada, destino.open("wb") as saida:
        saida.write(MARCA + prefixo)
        for numero, (bloco, ultimo) in enumerate(_blocos(entrada, TAMANHO_DO_BLOCO)):
            saida.write(cifrador.encrypt(_nonce(prefixo, numero), bloco, b"fim" if ultimo else b"meio"))


def decifrar(origem: Path, destino: Path, chave: bytes) -> None:
    with origem.open("rb") as entrada, destino.open("wb") as saida:
        if entrada.read(len(MARCA)) != MARCA:
            raise ErroDeCifra(f"{origem.name} não é um backup do SUAP V2.")
        prefixo = entrada.read(TAMANHO_DO_PREFIXO)
        cifrador = _cifrador(chave, prefixo)
        try:
            for numero, (bloco, ultimo) in enumerate(_blocos(entrada, TAMANHO_DO_BLOCO + ETIQUETA)):
                saida.write(cifrador.decrypt(_nonce(prefixo, numero), bloco, b"fim" if ultimo else b"meio"))
        except InvalidTag:
            raise ErroDeCifra(f"{origem.name} foi alterado, está incompleto ou a chave é outra.") from None
