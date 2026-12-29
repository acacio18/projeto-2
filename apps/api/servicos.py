"""Emitir e revogar credenciais da API (só o Administrador)."""

from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.api.models import ClienteApi, Permissao
from apps.auditoria.models import TipoEvento
from apps.auditoria.registro import registrar
from apps.contas import escopo
from apps.contas.models import Perfil


def clientes_ativos():
    return ClienteApi.objects.filter(
        revogado_em__isnull=True, expira_em__gt=timezone.now(), usuario__is_active=True
    )


@transaction.atomic
def criar_cliente(*, por, nome, usuario, permissoes, validade_dias, request=None) -> tuple[ClienteApi, str]:
    """Cria a credencial e devolve também o token, que não pode ser recuperado depois."""
    escopo.exigir_perfil(por, Perfil.ADMIN)
    if not escopo.esta_ativo(usuario):
        raise ValidationError({"usuario": "Escolha um usuário ativo."})
    if not permissoes or set(permissoes) - set(Permissao.values):
        raise ValidationError({"permissoes": "Escolha pelo menos uma permissão da lista."})
    token, identificador, resumo = ClienteApi.novo_token()
    cliente = ClienteApi(
        nome=nome.strip(),
        usuario=usuario,
        permissoes=[p for p in Permissao.values if p in permissoes],
        identificador=identificador,
        resumo=resumo,
        criado_por=por,
        expira_em=timezone.now() + timedelta(days=validade_dias),
    )
    cliente.full_clean()
    cliente.save()
    registrar(
        TipoEvento.CLIENTE_API_CRIADO,
        request=request,
        usuario=por,
        objeto=cliente,
        nome=cliente.nome,
        em_nome_de=usuario.pk,
        permissoes=cliente.permissoes,
        vale_ate=cliente.expira_em.isoformat(timespec="seconds"),
    )
    return cliente, token


@transaction.atomic
def revogar_cliente(*, por, cliente, request=None) -> ClienteApi:
    """O token deixa de valer na hora e para sempre. O registro fica, por causa da auditoria."""
    escopo.exigir_perfil(por, Perfil.ADMIN)
    cliente = ClienteApi.objects.select_for_update().get(pk=cliente.pk)
    if cliente.revogado_em is None:
        cliente.revogado_em = timezone.now()
        cliente.save(update_fields=["revogado_em"])
        registrar(
            TipoEvento.CLIENTE_API_REVOGADO, request=request, usuario=por, objeto=cliente, nome=cliente.nome
        )
    return cliente
