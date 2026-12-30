"""Casos de uso dos relatórios e exportações (IDs 11, 30, 31 e 32).

Todo arquivo passa por aqui: o escopo é conferido (fora dele, 404), o evento de auditoria é gravado e o
nome do arquivo não leva dado pessoal. Planilha, CSV e JSON saem na hora. O PDF também, a não ser que o
relatório seja grande: aí ele vai para a fila e a pessoa baixa quando ficar pronto.
"""

from dataclasses import dataclass
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django_q.models import Schedule
from django_q.tasks import async_task, schedule

from apps.academico.models import MatriculaDiario
from apps.auditoria.models import TipoEvento
from apps.auditoria.registro import registrar
from apps.contas import escopo
from apps.importacao.models import Importacao, StatusImportacao
from apps.ops.enderecos import numero_inteiro
from apps.relatorios import conjunto, formatos, pdf
from apps.relatorios.models import Formato, RelatorioNaFila, StatusRelatorio, Tipo

TIPOS_MIME = {
    Formato.PDF: "application/pdf",
    Formato.EXCEL: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    Formato.CSV: "text/csv; charset=utf-8",
    Formato.JSON: "application/json; charset=utf-8",
}


@dataclass(frozen=True)
class Alvo:
    """Do que é o relatório: o objeto (já dentro do escopo) e, no diário, a versão das notas."""

    tipo: Tipo
    objeto: object
    versao: Importacao | None = None


@dataclass(frozen=True)
class Arquivo:
    nome: str
    conteudo: bytes
    tipo_mime: str


def _consulta(usuario, tipo):
    return {
        Tipo.DIARIO: lambda: escopo.diarios_visiveis(usuario).select_related(
            "curso", "disciplina", "turma", "professor"
        ),
        Tipo.TURMA: lambda: escopo.turmas_visiveis(usuario).select_related("curso"),
        Tipo.ESTUDANTE: lambda: escopo.estudantes_visiveis(usuario),
    }[tipo]()


def obter_alvo(usuario, tipo, *, versao=None, **busca) -> Alvo:
    """O diário, a turma ou o estudante, se a pessoa puder ver; senão, 404.

    No diário, ``versao`` escolhe uma versão confirmada (padrão: a vigente). Notas ainda não confirmadas
    não viram relatório.
    """
    objeto = get_object_or_404(_consulta(usuario, tipo), **busca)
    if tipo != Tipo.DIARIO:
        return Alvo(tipo, objeto)
    confirmadas = Importacao.objects.filter(diario=objeto, status=StatusImportacao.CONFIRMADA)
    if versao is None:
        return Alvo(tipo, objeto, confirmadas.filter(vigente=True).first())
    return Alvo(tipo, objeto, get_object_or_404(confirmadas, pk=numero_inteiro(versao)))


def tem_notas(usuario, alvo: Alvo) -> bool:
    if alvo.tipo == Tipo.DIARIO:
        return alvo.versao is not None
    return _diarios_com_notas(usuario, alvo).exists()


def _diarios_com_notas(usuario, alvo: Alvo):
    """Os diários com notas vigentes que entram no relatório da turma ou do estudante."""
    diarios = escopo.diarios_visiveis(usuario).filter(importacoes__vigente=True)
    if alvo.tipo == Tipo.TURMA:
        return diarios.filter(turma=alvo.objeto)
    return diarios.filter(matriculas__estudante=alvo.objeto)


def tamanho(usuario, alvo: Alvo) -> int:
    """Quantas linhas de notas (estudante × disciplina) o relatório vai ter."""
    if alvo.tipo == Tipo.ESTUDANTE:
        return _diarios_com_notas(usuario, alvo).count()
    diarios = [alvo.objeto.pk] if alvo.tipo == Tipo.DIARIO else list(
        _diarios_com_notas(usuario, alvo).values_list("pk", flat=True)
    )  # fmt: skip
    return MatriculaDiario.objects.filter(diario__in=diarios).count()


def vai_para_a_fila(usuario, alvo: Alvo, formato) -> bool:
    return formato == Formato.PDF and tamanho(usuario, alvo) > settings.RELATORIOS_LINHAS_NA_HORA


def montar_conjunto(usuario, alvo: Alvo, *, em=None) -> conjunto.Conjunto:
    if alvo.tipo == Tipo.DIARIO:
        return conjunto.do_diario(usuario, alvo.objeto, alvo.versao, em=em)
    if alvo.tipo == Tipo.TURMA:
        return conjunto.da_turma(usuario, alvo.objeto, em=em)
    return conjunto.do_estudante(usuario, alvo.objeto, em=em)


def gerar(usuario, alvo: Alvo, formato, *, request=None) -> Arquivo:
    """Gera o arquivo e registra quem gerou, de quê, em que formato e com quais versões das notas."""
    em = timezone.now()
    c = montar_conjunto(usuario, alvo, em=em)
    conteudo = {
        Formato.PDF: lambda: pdf.em_pdf(c),
        Formato.EXCEL: lambda: formatos.em_excel(c.dados),
        Formato.CSV: lambda: formatos.em_csv(c.dados),
        Formato.JSON: lambda: formatos.em_json(c.dados),
    }[formato]()
    registrar(
        TipoEvento.RELATORIO_GERADO,
        request=request,
        usuario=usuario,
        objeto=alvo.objeto,
        formato=str(formato),
        tamanho=len(conteudo),
        versoes=[f"{f['diario']} v{f['versao']}" for f in c.fontes],
    )
    nome = f"{c.nome}-{timezone.localtime(em):%Y%m%d-%H%M}.{formato}"
    return Arquivo(nome, conteudo, TIPOS_MIME[formato])


# --- Fila -------------------------------------------------------------------------------------------


def pedir(usuario, alvo: Alvo, formato) -> RelatorioNaFila:
    """Põe o relatório na fila e agenda a exclusão do arquivo para quando o prazo acabar."""
    apagar_vencidos()
    pedido = RelatorioNaFila.objects.create(
        tipo=alvo.tipo,
        objeto_id=alvo.objeto.pk,
        versao=alvo.versao,
        formato=formato,
        pedido_por=usuario,
        expira_em=timezone.now() + timedelta(hours=settings.RELATORIOS_VALIDADE_HORAS),
    )
    schedule(
        "apps.relatorios.tarefas.apagar_vencidos",
        name=f"apagar-relatorio-{pedido.pk}",
        schedule_type=Schedule.ONCE,
        next_run=pedido.expira_em + timedelta(minutes=1),
    )
    transaction.on_commit(
        lambda: async_task(
            "apps.relatorios.tarefas.gerar_relatorio",
            str(pedido.pk),
            hook="apps.relatorios.tarefas.ao_terminar",
            task_name=f"relatorio-{pedido.pk}",
        )
    )
    return pedido


def pedidos_de(usuario):
    """Os pedidos que a pessoa pode acompanhar: só os dela, dentro do prazo."""
    return RelatorioNaFila.objects.filter(pedido_por=usuario, expira_em__gt=timezone.now())


def alvo_do_pedido(pedido: RelatorioNaFila) -> Alvo:
    """Confere o escopo de novo: ele pode ter mudado entre o pedido e a geração (ou o download)."""
    return obter_alvo(pedido.pedido_por, Tipo(pedido.tipo), versao=pedido.versao_id, pk=pedido.objeto_id)


def baixar(pedido: RelatorioNaFila, *, request=None) -> Arquivo:
    if pedido.status != StatusRelatorio.PRONTO:
        raise Http404
    alvo = alvo_do_pedido(pedido)
    with pedido.arquivo.open("rb") as origem:
        arquivo = Arquivo(pedido.nome_do_arquivo, origem.read(), TIPOS_MIME[Formato(pedido.formato)])
    registrar(
        TipoEvento.RELATORIO_BAIXADO,
        request=request,
        usuario=pedido.pedido_por,
        objeto=alvo.objeto,
        formato=pedido.formato,
        pedido=str(pedido.pk),
    )
    return arquivo


def apagar_vencidos() -> int:
    """Apaga os pedidos com prazo vencido e os arquivos deles (têm dados pessoais)."""
    vencidos = list(RelatorioNaFila.objects.filter(expira_em__lte=timezone.now()))
    for pedido in vencidos:
        if pedido.arquivo:
            pedido.arquivo.delete(save=False)
        pedido.delete()
    return len(vencidos)
