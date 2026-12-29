"""Ponto único para gravar eventos de auditoria."""

from django.core.cache import cache

from apps.auditoria.models import EventoAuditoria
from apps.contas.rede import agente_do_cliente, ip_do_cliente


def registrar(
    tipo,
    *,
    request=None,
    usuario=None,
    objeto=None,
    objeto_tipo="",
    objeto_id="",
    email_informado="",
    **detalhes,
):
    """Grava um evento. `objeto` é o registro afetado (ex.: o usuário criado), se houver.

    Para um registro já apagado (sem pk), informe `objeto_tipo` e `objeto_id` diretamente.
    """
    if usuario is not None and not getattr(usuario, "is_authenticated", False):
        usuario = None
    # Ação feita por uma integração (E8): o usuário é aquele em nome de quem ela age; o evento diz qual foi.
    cliente = getattr(request, "cliente_api", None)
    if cliente is not None:
        detalhes["cliente_api"] = {"id": cliente.pk, "nome": cliente.nome}
    if objeto is not None:
        objeto_tipo, objeto_id = objeto._meta.label, objeto.pk
    return EventoAuditoria.objects.create(
        tipo=tipo,
        usuario=usuario,
        email_informado=(email_informado or "")[:254],
        objeto_tipo=objeto_tipo,
        objeto_id=str(objeto_id) if objeto_id not in (None, "") else "",
        ip=ip_do_cliente(request) if request is not None else None,
        agente=agente_do_cliente(request) if request is not None else "",
        detalhes=detalhes,
    )


def registrar_uma_vez(segundos: int, chave: str, tipo, **dados):
    """Grava só o primeiro evento de cada ``chave`` no intervalo.

    Serve para o que pode se repetir centenas de vezes (tentativas recusadas, uso da API): a trilha mostra
    que aconteceu sem que alguém consiga enchê-la de propósito.
    """
    if cache.add(f"auditoria:{tipo}:{chave}", True, segundos):
        return registrar(tipo, **dados)
    return None
