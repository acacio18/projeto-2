"""Telas da auditoria (ID 13): lista com filtros, evento, exportação e conferência. Só o Administrador."""

import datetime

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import content_disposition_header
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from apps.auditoria import apresentacao, servicos
from apps.auditoria.formularios import FiltroAuditoria, FormularioConferencia
from apps.auditoria.models import EventoAuditoria
from apps.contas.decoradores import perfil_exigido
from apps.contas.models import Perfil

POR_PAGINA = 50


def _inicio_do_dia(dia: datetime.date) -> datetime.datetime:
    return timezone.make_aware(datetime.datetime.combine(dia, datetime.time.min))


def _filtrar(filtro: FiltroAuditoria):
    eventos = EventoAuditoria.objects.select_related("usuario")
    if not filtro.is_valid():
        return eventos if not filtro.is_bound else eventos.none()
    dados = filtro.cleaned_data
    if dados["tipo"]:
        eventos = eventos.filter(tipo=dados["tipo"])
    if dados["quem"]:
        quem = dados["quem"]
        eventos = eventos.filter(
            Q(usuario__nome__icontains=quem)
            | Q(usuario__email__icontains=quem)
            | Q(email_informado__icontains=quem)
        )
    if dados["ip"]:
        eventos = eventos.filter(ip=dados["ip"])
    if dados["de"]:
        eventos = eventos.filter(momento__gte=_inicio_do_dia(dados["de"]))
    if dados["ate"]:
        eventos = eventos.filter(momento__lt=_inicio_do_dia(dados["ate"] + datetime.timedelta(days=1)))
    return eventos


@perfil_exigido(Perfil.ADMIN)
@require_GET
def lista(request):
    filtro = FiltroAuditoria(request.GET or None)
    pagina = Paginator(_filtrar(filtro), POR_PAGINA).get_page(request.GET.get("pagina"))
    for evento in pagina:
        apresentacao.preparar(evento)
    parametros = request.GET.copy()
    parametros.pop("pagina", None)
    ultima = servicos.ultima_verificacao()
    return render(
        request,
        "auditoria/lista.html",
        {
            "filtro": filtro,
            "filtrado": any(parametros.values()),
            "pagina": pagina,
            "parametros": parametros.urlencode(),
            "ultima": ultima,
        },
    )


@perfil_exigido(Perfil.ADMIN)
@require_GET
def evento(request, numero):
    alvo = get_object_or_404(EventoAuditoria.objects.select_related("usuario"), numero=numero)
    return render(request, "auditoria/evento.html", {"evento": apresentacao.preparar(alvo)})


@perfil_exigido(Perfil.ADMIN)
@require_POST
def exportar(request):
    filtro = FiltroAuditoria(request.POST)
    if not filtro.is_valid():
        messages.error(request, "Os filtros não são válidos. Corrija e exporte de novo.")
        return redirect("auditoria:lista")
    # Na trilha fica quais filtros foram usados, sem o texto da busca (seria o e-mail de alguém).
    usados = {
        nome: valor.isoformat() if isinstance(valor, datetime.date) else valor if nome == "tipo" else True
        for nome, valor in filtro.cleaned_data.items()
        if valor
    }
    conteudo = servicos.exportar(por=request.user, eventos=_filtrar(filtro), filtros=usados, request=request)
    resposta = HttpResponse(conteudo, content_type="text/csv; charset=utf-8")
    nome = f"auditoria-{timezone.localtime():%Y%m%d-%H%M}.csv"
    resposta["Content-Disposition"] = content_disposition_header(as_attachment=True, filename=nome)
    return resposta


@perfil_exigido(Perfil.ADMIN)
@require_http_methods(["GET", "POST"])
def integridade(request):
    form = FormularioConferencia(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        servicos.verificar(usuario=request.user, request=request, codigo_guardado=form.cleaned_data["codigo"])
        return redirect("auditoria:integridade")
    return render(
        request,
        "auditoria/integridade.html",
        {"form": form, "ultima": servicos.ultima_verificacao(), "codigo": servicos.ultimo_codigo()},
    )
