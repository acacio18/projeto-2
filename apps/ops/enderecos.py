"""Leitura do que vem no endereço da página: qualquer pessoa pode escrever qualquer coisa ali.

Valor que não serve vira ``None`` (ou 404, no caminho), nunca erro 500 (achado do OWASP ZAP na E10).
"""

MAIOR_NUMERO = 18  # algarismos: cabe no bigint do PostgreSQL


def numero_inteiro(texto) -> int | None:
    """O número inteiro escrito em ``texto``, ou ``None``.

    ``str.isdigit`` sozinho não basta: aceita "²", que o ``int`` recusa, e textos longos demais para ele.
    """
    texto = str(texto or "")
    valido = texto.isascii() and texto.isdigit() and len(texto) <= MAIOR_NUMERO
    return int(texto) if valido else None


class Matricula:
    """``<matricula:...>`` nas rotas: só letras e números, até o tamanho do campo no banco.

    O ``<str:...>`` deixaria passar até o caractere nulo, que o PostgreSQL recusa com erro.
    """

    regex = "[0-9A-Za-z]{1,20}"

    def to_python(self, value: str) -> str:
        return value

    def to_url(self, value) -> str:
        return str(value)
