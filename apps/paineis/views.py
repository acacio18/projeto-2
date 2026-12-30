"""Painéis (E6): o inicial de cada perfil, o da turma, o do estudante e o histórico do diário.

As views só verificam o escopo (``apps.contas.escopo``) e entregam o que os módulos de montagem
prepararam; fora do escopo, 404.
"""

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET

from apps.contas import escopo
from apps.ops.enderecos import numero_inteiro
from apps.paineis import estudante, historico, perfil, turma


def inicio(request):
    return redirect("painel")


@login_required
@require_GET
def painel(request):
    contexto = perfil.painel(request.user, numero_inteiro(request.GET.get("ano")))
    return render(request, "paineis/painel.html", contexto)


@login_required
@require_GET
def ajuda(request):
    """Manual de uso. Cada pessoa vê também a parte do próprio perfil."""
    contexto = {
        "coordena": request.user.eh_admin or escopo.cursos_gerenciaveis(request.user).exists(),
        "sessao_minutos": settings.SESSION_COOKIE_AGE // 60,
        "convite_horas": settings.PASSWORD_RESET_TIMEOUT // 3600,
    }
    return render(request, "paineis/ajuda.html", contexto)


@login_required
@require_GET
def em_andamento(request):
    """Boletins visíveis ainda na fila: a página consulta isto e se recarrega quando acabar."""
    quantos = escopo.importacoes_visiveis(request.user).filter(status__in=perfil.EM_ANDAMENTO).count()
    return JsonResponse({"itens": [], "pendentes": quantos, "terminal": quantos == 0})


@login_required
@require_GET
def painel_da_turma(request, pk):
    alvo = escopo.obter_visivel(escopo.turmas_visiveis(request.user).select_related("curso"), pk)
    return render(request, "paineis/turma.html", turma.painel_da_turma(request.user, alvo))


@login_required
@require_GET
def painel_do_estudante(request, matricula):
    alvo = get_object_or_404(escopo.estudantes_visiveis(request.user), matricula=matricula)
    return render(request, "paineis/estudante.html", estudante.painel_do_estudante(request.user, alvo))


@login_required
@require_GET
def historico_do_diario(request, pk):
    diario = escopo.obter_visivel(
        escopo.diarios_visiveis(request.user).select_related("disciplina", "turma", "curso"), pk
    )
    contexto = historico.historico_do_diario(
        request.user, diario, de=request.GET.get("de"), para=request.GET.get("para")
    )
    return render(request, "paineis/historico.html", contexto)
