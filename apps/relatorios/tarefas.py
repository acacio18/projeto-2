"""Tarefas da fila (Django-Q2): gerar um relatório grande e apagar os que venceram."""

import logging

from django.core.files.base import ContentFile
from django.http import Http404

from apps.auditoria.models import TipoEvento
from apps.auditoria.registro import registrar
from apps.relatorios import servicos
from apps.relatorios.models import Formato, RelatorioNaFila, StatusRelatorio

registro = logging.getLogger(__name__)


def _falhar(pedido: RelatorioNaFila, motivo: str) -> str:
    pedido.status = StatusRelatorio.FALHOU
    pedido.save(update_fields=["status"])
    registrar(TipoEvento.RELATORIO_FALHOU, usuario=pedido.pedido_por, objeto=pedido, motivo=motivo)
    return "falhou"


def gerar_relatorio(pedido_id: str) -> str:
    atualizados = RelatorioNaFila.objects.filter(pk=pedido_id, status=StatusRelatorio.NA_FILA).update(
        status=StatusRelatorio.GERANDO
    )
    if not atualizados:
        return "ignorado"  # já gerado ou apagado: a tarefa pode ser repetida sem efeito
    pedido = RelatorioNaFila.objects.select_related("pedido_por", "versao").get(pk=pedido_id)
    try:
        alvo = servicos.alvo_do_pedido(pedido)
        arquivo = servicos.gerar(pedido.pedido_por, alvo, Formato(pedido.formato))
    except Http404:
        return _falhar(pedido, "quem pediu não tem mais acesso a estes dados")
    except Exception:
        registro.exception("Falha inesperada ao gerar o relatório %s", pedido_id)
        return _falhar(pedido, "erro inesperado")
    pedido.nome_do_arquivo = arquivo.nome
    pedido.arquivo.save(arquivo.nome, ContentFile(arquivo.conteudo), save=False)
    pedido.status = StatusRelatorio.PRONTO
    pedido.save(update_fields=["nome_do_arquivo", "arquivo", "status"])
    return "pronto"


def ao_terminar(tarefa) -> None:
    """Gancho do Django-Q2: se a tarefa morreu (tempo esgotado, processo parado), marca a falha."""
    if tarefa.success:
        return
    pedido = RelatorioNaFila.objects.filter(
        pk=tarefa.args[0], status__in=[StatusRelatorio.NA_FILA, StatusRelatorio.GERANDO]
    ).first()
    if pedido:
        _falhar(pedido, "a geração demorou demais ou foi interrompida")


def apagar_vencidos() -> int:
    return servicos.apagar_vencidos()
