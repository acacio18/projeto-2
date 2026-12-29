"""Telas de exportação: escolher o formato, acompanhar um relatório na fila e baixar.

Gerar é sempre por POST (com CSRF): um link ou uma pré-carga do navegador não gera arquivo com dados de
estudantes nem suja a auditoria.
"""

from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import content_disposition_header
from django.views.decorators.http import require_GET, require_http_methods

from apps.relatorios import servicos
from apps.relatorios.models import Formato, StatusRelatorio, Tipo


def resposta_com_arquivo(arquivo: servicos.Arquivo) -> HttpResponse:
    resposta = HttpResponse(arquivo.conteudo, content_type=arquivo.tipo_mime)
    resposta["Content-Disposition"] = content_disposition_header(as_attachment=True, filename=arquivo.nome)
    resposta["Cache-Control"] = "private, no-store"  # dados pessoais: nada fica no cache do navegador
    return resposta


def _pagina_do_alvo(alvo: servicos.Alvo) -> tuple[str, str]:
    """Para onde o "voltar" leva e como o relatório se chama na tela."""
    objeto = alvo.objeto
    if alvo.tipo == Tipo.DIARIO:
        return reverse("diarios:detalhe", args=[objeto.pk]), f"{objeto.disciplina.nome} ({objeto.codigo})"
    if alvo.tipo == Tipo.TURMA:
        return reverse("paineis:turma", args=[objeto.pk]), f"Turma {objeto.identificador}"
    return reverse("paineis:estudante", args=[objeto.matricula]), objeto.nome


def _exportar(request, tipo, **busca):
    alvo = servicos.obter_alvo(request.user, tipo, versao=request.GET.get("importacao"), **busca)
    com_notas = servicos.tem_notas(request.user, alvo)
    if request.method == "POST":
        formato = request.POST.get("formato")
        if not com_notas or formato not in Formato.values:
            raise Http404
        formato = Formato(formato)
        if servicos.vai_para_a_fila(request.user, alvo, formato):
            return redirect("relatorios:pedido", pk=servicos.pedir(request.user, alvo, formato).pk)
        return resposta_com_arquivo(servicos.gerar(request.user, alvo, formato, request=request))
    voltar, titulo = _pagina_do_alvo(alvo)
    contexto = {
        "alvo": alvo,
        "titulo": titulo,
        "voltar": voltar,
        "com_notas": com_notas,
        "na_fila": com_notas and servicos.vai_para_a_fila(request.user, alvo, Formato.PDF),
    }
    return render(request, "relatorios/exportar.html", contexto)


@login_required
@require_http_methods(["GET", "POST"])
def diario(request, pk):
    return _exportar(request, Tipo.DIARIO, pk=pk)


@login_required
@require_http_methods(["GET", "POST"])
def turma(request, pk):
    return _exportar(request, Tipo.TURMA, pk=pk)


@login_required
@require_http_methods(["GET", "POST"])
def estudante(request, matricula):
    return _exportar(request, Tipo.ESTUDANTE, matricula=matricula)


def _pedido(request, pk):
    return get_object_or_404(servicos.pedidos_de(request.user), pk=pk)


@login_required
@require_GET
def pedido(request, pk):
    item = _pedido(request, pk)
    voltar, titulo = _pagina_do_alvo(servicos.alvo_do_pedido(item))
    contexto = {
        "pedido": item,
        "titulo": titulo,
        "voltar": voltar,
        "pronto": item.status == StatusRelatorio.PRONTO,
        "falhou": item.status == StatusRelatorio.FALHOU,
    }
    return render(request, "relatorios/pedido.html", contexto)


@login_required
@require_GET
def situacao(request, pk):
    """Para o ``acompanhar.js``: a página se recarrega quando o relatório termina."""
    item = _pedido(request, pk)
    return JsonResponse(
        {"id": str(item.pk), "rotulo": item.get_status_display(), "terminal": not item.em_andamento}
    )


@login_required
@require_GET
def baixar(request, pk):
    return resposta_com_arquivo(servicos.baixar(_pedido(request, pk), request=request))
