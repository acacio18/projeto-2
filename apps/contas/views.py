"""Telas de acesso: entrar, sair, alterar senha, esqueci a senha e definir senha (convite)."""

from axes.utils import reset as zerar_tentativas
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django_q.tasks import async_task

from apps.auditoria.models import TipoEvento
from apps.auditoria.registro import registrar
from apps.contas import formularios, limites


class EntrarView(auth_views.LoginView):
    template_name = "contas/entrar.html"
    form_class = formularios.FormularioEntrar
    redirect_authenticated_user = True

    def post(self, request, *args, **kwargs):
        if limites.login_limitado(request):
            contexto = {"minutos": settings.CONTAS_LIMITE_IP_MINUTOS}
            return render(request, "contas/limitado.html", contexto, status=429)
        return super().post(request, *args, **kwargs)


class SairView(auth_views.LogoutView):
    """Só aceita POST (o botão "Sair" envia um formulário com token CSRF)."""

    def post(self, request, *args, **kwargs):
        resposta = super().post(request, *args, **kwargs)
        messages.info(request, "Você saiu do SUAP V2.")
        return resposta


class AlterarSenhaView(LoginRequiredMixin, auth_views.PasswordChangeView):
    template_name = "contas/alterar_senha.html"
    form_class = formularios.FormularioAlterarSenha
    success_url = reverse_lazy("painel")

    def form_valid(self, form):
        resposta = super().form_valid(form)  # mantém a sessão atual e encerra as outras
        registrar(TipoEvento.SENHA_ALTERADA, request=self.request, usuario=self.request.user)
        messages.success(self.request, "Senha alterada.")
        return resposta


class EsqueciSenhaView(auth_views.PasswordResetView):
    """Responde igual para e-mail cadastrado ou não, e também quando o limite de pedidos foi atingido."""

    template_name = "contas/esqueci_senha.html"
    form_class = formularios.FormularioEsqueciSenha
    success_url = reverse_lazy("contas:esqueci_senha_enviado")

    def form_valid(self, form):
        email = form.cleaned_data["email"]
        if not limites.pedido_de_senha_limitado(self.request, email):
            registrar(TipoEvento.SENHA_REDEFINICAO_PEDIDA, request=self.request, email_informado=email)
            async_task(
                "apps.contas.tarefas.enviar_redefinicao",
                email,
                self.request.get_host(),
                self.request.is_secure(),
            )
        return redirect(self.success_url)


class EsqueciSenhaEnviadoView(auth_views.PasswordResetDoneView):
    template_name = "contas/esqueci_senha_enviado.html"

    def get_context_data(self, **kwargs):
        return {
            **super().get_context_data(**kwargs),
            "validade_horas": settings.PASSWORD_RESET_TIMEOUT // 3600,
        }


class DefinirSenhaView(auth_views.PasswordResetConfirmView):
    """Usada pelo convite e pela redefinição. O link vale uma vez só."""

    template_name = "contas/definir_senha.html"
    form_class = formularios.FormularioDefinirSenha
    success_url = reverse_lazy("contas:senha_definida")

    def form_valid(self, form):
        resposta = super().form_valid(form)
        zerar_tentativas(username=form.user.email)  # quem redefiniu a senha não fica bloqueado
        registrar(TipoEvento.SENHA_DEFINIDA, request=self.request, usuario=form.user, objeto=form.user)
        return resposta


class SenhaDefinidaView(auth_views.PasswordResetCompleteView):
    template_name = "contas/senha_definida.html"
