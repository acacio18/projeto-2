"""Olha o site de fora, como um visitante: pergunta ao ``/readyz`` até ele responder que está pronto.

O servidor grátis dorme sem visitas e leva cerca de um minuto para acordar; por isso a primeira resposta
ruim não é problema, e sim a que continua ruim depois do prazo.
"""

import json
import time
import urllib.error
import urllib.request

PRAZO = 300  # segundos
INTERVALO = 15
NOMES = {
    "banco": "banco de dados",
    "tesseract_por": "leitura de PDF escaneado (Tesseract)",
    "migracoes": "atualização do banco (migrações)",
    "fila": "fila de leitura dos boletins",
    "espaco": "espaço para dados",
}


def _perguntar(endereco: str) -> str:
    """Vazio se o site estiver pronto; senão, o que há de errado."""
    try:
        # Endereço dado por quem roda o comando, só https (conferido em ``vigiar``).
        with urllib.request.urlopen(f"{endereco}/readyz", timeout=90) as resposta:  # nosec B310
            corpo = resposta.read()
    except urllib.error.HTTPError as erro:
        corpo = erro.read()
        if erro.code != 503:
            return f"O site respondeu com o erro {erro.code}."
    except OSError:
        return "O site não respondeu."
    try:
        verificacoes = json.loads(corpo)["verificacoes"]
    except (ValueError, KeyError, TypeError):
        return "O site respondeu com algo inesperado."
    ruins = [NOMES.get(nome, nome) for nome, passou in verificacoes.items() if passou is not True]
    return f"O site está com problema em: {', '.join(ruins)}." if ruins else ""


def vigiar(endereco: str) -> str:
    endereco = endereco.rstrip("/")
    if not endereco.startswith("https://"):
        raise ValueError("O endereço do site precisa começar com https://")
    limite = time.monotonic() + PRAZO
    while (problema := _perguntar(endereco)) and time.monotonic() < limite:
        time.sleep(INTERVALO)
    return problema
