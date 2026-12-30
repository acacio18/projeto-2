"""Integridade da trilha de auditoria: eventos numerados e encadeados por assinatura (ID 13).

Cada evento guarda um HMAC-SHA256 do próprio conteúdo junto com a assinatura do evento anterior. Quem
alterar, apagar, inserir ou trocar de ordem um evento direto no banco quebra a sequência, e não consegue
refazê-la sem a chave (``AUDITORIA_CHAVE``), que fica fora do banco.

O que a sequência sozinha não mostra: os últimos eventos apagados de uma vez. Para isso existe o código
do último evento (``12-ab34…``), que sai na tela, no arquivo exportado e no log do servidor todo dia.
"""

import hashlib
import hmac
import ipaddress
import json
import re
from dataclasses import dataclass, field
from datetime import UTC
from decimal import Decimal

from django.conf import settings
from django.db import connection

TRAVA = 0x5355_4150  # número fixo ("SUAP") da trava do PostgreSQL que põe os eventos em fila
CARACTERES_DO_CODIGO = 16
FORMATO_DO_CODIGO = re.compile(r"(\d{1,18})-([0-9a-f]{16})", re.IGNORECASE)
MAXIMO_DE_PROBLEMAS = 20
LOTE = 2000


def _chave() -> bytes:
    return hashlib.sha256(b"suap_v2.auditoria:" + settings.AUDITORIA_CHAVE.encode()).digest()


def _uniforme(valor):
    """O mesmo valor antes de gravar e depois de lido do PostgreSQL (o jsonb reescreve os números)."""
    if isinstance(valor, dict):
        return {str(chave): _uniforme(v) for chave, v in valor.items()}
    if isinstance(valor, list | tuple):
        return [_uniforme(v) for v in valor]
    if isinstance(valor, int | float) and not isinstance(valor, bool):
        return f"nº {Decimal(repr(valor)).normalize():f}"
    return valor


def _conteudo(evento) -> bytes:
    dados = {
        "numero": evento.numero,
        "momento": evento.momento.astimezone(UTC).isoformat(timespec="microseconds"),
        "tipo": str(evento.tipo),
        "usuario": evento.usuario_id,
        "email_informado": evento.email_informado,
        "objeto_tipo": evento.objeto_tipo,
        "objeto_id": evento.objeto_id,
        "ip": str(ipaddress.ip_address(evento.ip)) if evento.ip else None,
        "agente": evento.agente,
        "detalhes": _uniforme(evento.detalhes),
    }
    return json.dumps(dados, sort_keys=True, separators=(",", ":")).encode()


def assinar(evento, anterior: str) -> str:
    return hmac.new(_chave(), anterior.encode() + b"\n" + _conteudo(evento), hashlib.sha256).hexdigest()


def travar() -> None:
    """Um evento por vez: a trava vale até o fim da transação."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [TRAVA])


def encadear(evento) -> None:
    """Numera e assina um evento novo, dentro da transação que vai gravá-lo."""
    travar()
    # Consulta separada da trava: só assim ela enxerga o evento que outra transação acabou de gravar.
    ultimo = type(evento).objects.order_by("-numero").values_list("numero", "assinatura").first()
    numero, anterior = ultimo or (0, "")
    evento.numero = numero + 1
    evento.assinatura = assinar(evento, anterior)


def chave_confere() -> bool:
    """A chave configurada é a que assinou o último evento? Com outra, gravar quebraria a sequência.

    Serve a quem usa o banco de fora do servidor (o backup, por exemplo). O primeiro evento guardado não
    tem o anterior para conferir, e então vale a conferência completa.
    """
    from apps.auditoria.models import EventoAuditoria

    ultimos = list(EventoAuditoria.objects.order_by("-numero")[:2])
    if len(ultimos) < 2:
        return verificar().integra
    ultimo, anterior = ultimos
    return hmac.compare_digest(assinar(ultimo, anterior.assinatura), ultimo.assinatura)


def codigo(numero: int, assinatura: str) -> str:
    return f"{numero}-{assinatura[:CARACTERES_DO_CODIGO]}"


@dataclass
class Resultado:
    total: int = 0
    ultimo_codigo: str = ""
    problemas: list[str] = field(default_factory=list)  # só os primeiros
    quantidade_de_problemas: int = 0

    @property
    def integra(self) -> bool:
        return self.quantidade_de_problemas == 0

    def apontar(self, problema: str) -> None:
        self.quantidade_de_problemas += 1
        if len(self.problemas) < MAXIMO_DE_PROBLEMAS:
            self.problemas.append(problema)


def _em_ordem(eventos):
    """Os eventos por número, em lotes (sem cursor do servidor, que o banco do Render pode não aceitar)."""
    ultimo = None
    while lote := list((eventos.filter(numero__gt=ultimo) if ultimo is not None else eventos)[:LOTE]):
        yield from lote
        ultimo = lote[-1].numero


def _antes_do_primeiro(eventos, primeiro, resultado: Resultado) -> str | None:
    """Assinatura anterior ao primeiro evento guardado: vazia, ou a do último evento expurgado."""
    if primeiro.numero == 1:
        return ""
    expurgo = eventos.filter(
        tipo="AUDITORIA_EXPURGADA", detalhes__ate_numero=primeiro.numero - 1, numero__gte=primeiro.numero
    ).first()
    if expurgo:
        return str(expurgo.detalhes.get("assinatura", ""))
    resultado.apontar(f"Faltam os eventos de 1 a {primeiro.numero - 1}, sem registro de expurgo.")
    return None


def _falta(de: int, ate: int) -> str:
    return f"Falta o evento {de}." if de == ate else f"Faltam os eventos de {de} a {ate}."


def verificar(codigo_guardado: str = "") -> Resultado:
    """Confere a sequência inteira e, se houver, um código anotado antes (``número-assinatura``)."""
    from apps.auditoria.models import EventoAuditoria

    eventos = EventoAuditoria.objects.order_by("numero")
    resultado = Resultado()
    guardado = FORMATO_DO_CODIGO.fullmatch(codigo_guardado.strip())
    numero_guardado = int(guardado[1]) if guardado else None
    if codigo_guardado.strip() and guardado is None:
        resultado.apontar("O código informado não está no formato número-assinatura.")
    primeiro, esperado, anterior, encontrado = None, None, None, False
    for evento in _em_ordem(eventos):
        if primeiro is None:
            primeiro = evento.numero
            anterior = _antes_do_primeiro(eventos, evento, resultado)
        elif evento.numero != esperado:
            resultado.apontar(_falta(esperado, evento.numero - 1))
            anterior = None  # sem o anterior, este não pode ser conferido; os seguintes podem
        if anterior is not None and not hmac.compare_digest(assinar(evento, anterior), evento.assinatura):
            resultado.apontar(f"O evento {evento.numero} foi alterado ou não foi gravado pelo sistema.")
        if evento.numero == numero_guardado:
            encontrado = True
            if not evento.assinatura.startswith(guardado[2].lower()):
                resultado.apontar(f"O evento {evento.numero} não é o mesmo de quando o código foi anotado.")
        esperado, anterior = evento.numero + 1, evento.assinatura
        resultado.total += 1
        resultado.ultimo_codigo = codigo(evento.numero, evento.assinatura)
    # Um código anterior ao primeiro evento guardado saiu no expurgo por prazo: não há o que conferir.
    if guardado and not encontrado and numero_guardado >= (primeiro or 0):
        resultado.apontar(f"O evento {numero_guardado}, do código anotado, não existe mais.")
    return resultado
