"""Credenciais da API (ID 12): só o Administrador emite, vê e revoga."""

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods

from apps.api import servicos
from apps.api.formularios import FormularioCliente
from apps.api.models import ClienteApi
from apps.contas.decoradores import perfil_exigido
from apps.contas.models import Perfil


@perfil_exigido(Perfil.ADMIN)
@require_GET
def lista(request):
    clientes = ClienteApi.objects.select_related("usuario")
    return render(request, "api/integracoes/lista.html", {"clientes": clientes})


@perfil_exigido(Perfil.ADMIN)
@require_http_methods(["GET", "POST"])
def nova(request):
    form = FormularioCliente(request.POST if request.method == "POST" else None)
    if form.is_valid():
        try:
            cliente, token = servicos.criar_cliente(por=request.user, request=request, **form.cleaned_data)
        except ValidationError as erro:
            form.add_error(None, erro)
        else:
            # Sem redirecionar: o token só existe nesta resposta (nem na sessão ele é guardado).
            resposta = render(request, "api/integracoes/criada.html", {"cliente": cliente, "token": token})
            resposta["Cache-Control"] = "private, no-store"
            return resposta
    return render(request, "api/integracoes/formulario.html", {"form": form})


@perfil_exigido(Perfil.ADMIN)
@require_http_methods(["GET", "POST"])
def revogar(request, pk):
    cliente = get_object_or_404(ClienteApi, pk=pk, revogado_em__isnull=True)
    if request.method == "POST":
        servicos.revogar_cliente(por=request.user, cliente=cliente, request=request)
        messages.success(request, f"O acesso de “{cliente.nome}” foi revogado.")
        return redirect("integracoes:lista")
    return render(request, "api/integracoes/revogar.html", {"cliente": cliente})
