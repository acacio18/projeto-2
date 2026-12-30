"""Gravação segura quando dois pedidos iguais chegam juntos (clique duplo, dois envios ao mesmo tempo).

Conferir e depois gravar não basta: os dois pedidos podem conferir antes de um deles gravar. O banco recusa
o segundo, e sem estes cuidados a pessoa via erro 500 (achado do OWASP ZAP na E10).
"""

from django.db import IntegrityError, connection, transaction

# Números escolhidos para não coincidir com o da trilha de auditoria (apps/auditoria/cadeia.py).
TRAVA_DOS_BOLETINS = 732_001
TRAVA_DAS_FOTOS = 732_002


def salvar_conferido(instancia) -> None:
    """Confere e grava. Se outro pedido gravou o mesmo no meio, recusa com a mensagem normal do campo."""
    instancia.full_clean()
    try:
        with transaction.atomic():
            instancia.save()
    except IntegrityError:
        instancia.full_clean()  # agora enxerga o registro do outro pedido e explica o que se repetiu
        raise


def um_de_cada_vez(trava: int) -> None:
    """Daqui até o fim da transação, só um pedido por vez; os outros esperam."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [trava])
