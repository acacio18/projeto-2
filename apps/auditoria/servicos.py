"""Conferência e exportação da auditoria (ID 13)."""

import csv
import io
import json

from apps.auditoria import cadeia
from apps.auditoria.models import EventoAuditoria, TipoEvento
from apps.auditoria.registro import registrar
from apps.contas import escopo
from apps.relatorios.formatos import celula_do_csv

COLUNAS = [
    "numero",
    "momento",
    "tipo",
    "descricao",
    "quem_nome",
    "quem_email",
    "email_informado",
    "objeto_tipo",
    "objeto_id",
    "ip",
    "navegador",
    "detalhes",
    "codigo",
]


def verificar(*, usuario=None, request=None, codigo_guardado: str = "") -> cadeia.Resultado:
    """Confere a sequência e deixa o resultado na própria trilha (sem ``usuario``: a rotina diária)."""
    resultado = cadeia.verificar(codigo_guardado)
    registrar(
        TipoEvento.AUDITORIA_VERIFICADA,
        request=request,
        usuario=usuario,
        integra=resultado.integra,
        total=resultado.total,
        codigo=resultado.ultimo_codigo,
        codigo_conferido=codigo_guardado.strip()[:60],
        problemas=resultado.problemas,
        quantidade_de_problemas=resultado.quantidade_de_problemas,
    )
    return resultado


def ultima_verificacao() -> EventoAuditoria | None:
    return EventoAuditoria.objects.filter(tipo=TipoEvento.AUDITORIA_VERIFICADA).first()


def ultimo_codigo() -> str:
    ultimo = EventoAuditoria.objects.values_list("numero", "assinatura").first()
    return cadeia.codigo(*ultimo) if ultimo else ""


def exportar(*, por, eventos, filtros: dict, request=None) -> bytes:
    """CSV (UTF-8 com BOM e ``;``, como os relatórios) dos eventos filtrados, do mais novo ao mais antigo."""
    escopo.exigir_auditoria(por)
    saida = io.StringIO()
    escritor = csv.writer(saida, delimiter=";", lineterminator="\r\n")
    escritor.writerow(COLUNAS)
    total = 0
    for e in eventos.select_related("usuario"):
        linha = [
            e.numero,
            e.momento.isoformat(timespec="seconds"),
            e.tipo,
            e.get_tipo_display(),
            e.usuario.nome if e.usuario else "",
            e.usuario.email if e.usuario else "",
            e.email_informado,
            e.objeto_tipo,
            e.objeto_id,
            e.ip,
            e.agente,
            json.dumps(e.detalhes, ensure_ascii=False, sort_keys=True) if e.detalhes else "",
            cadeia.codigo(e.numero, e.assinatura),
        ]
        escritor.writerow([celula_do_csv(v) for v in linha])
        total += 1
    registrar(TipoEvento.AUDITORIA_EXPORTADA, request=request, usuario=por, quantidade=total, filtros=filtros)
    return saida.getvalue().encode("utf-8-sig")
