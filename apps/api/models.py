"""Clientes da API: credenciais de integração (ID 12, PRC-11).

O "Desenvolvedor" da tabela de funcionalidades é um cliente de API, não um perfil: não entra nas telas.
O Administrador emite a credencial, que age **em nome de um usuário**: a API mostra e grava só o que esse
usuário poderia (mesma política de escopo das telas) e, dentro disso, só o que as permissões da credencial
liberam. O token aparece uma única vez; o banco guarda só o hash dele.
"""

import hashlib
import secrets

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

PREFIXO_DO_TOKEN = "suapv2"  # nosec B105 - rótulo público do token, não é segredo


class Permissao(models.TextChoices):
    CADASTROS_LER = "cadastros:ler", "Consultar cursos, turmas, disciplinas e diários"
    ESTUDANTES_LER = "estudantes:ler", "Consultar estudantes, notas, indicadores e riscos (dados pessoais)"
    RELATORIOS_GERAR = "relatorios:gerar", "Gerar e baixar relatórios (dados pessoais)"
    BOLETINS_ENVIAR = "boletins:enviar", "Enviar boletins e acompanhar a leitura"
    CADASTROS_ESCREVER = "cadastros:escrever", "Criar e alterar cursos, turmas, disciplinas e diários"


def resumo_do_segredo(segredo: str) -> str:
    """SHA-256 basta: o segredo é aleatório e longo (256 bits), não uma senha escolhida por alguém."""
    return hashlib.sha256(segredo.encode()).hexdigest()


class ClienteApi(models.Model):
    nome = models.CharField(
        "nome do sistema", max_length=80, help_text="Quem vai usar, por exemplo “Painel do campus”."
    )
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="age em nome de",
        on_delete=models.PROTECT,
        related_name="clientes_api",
        help_text="O sistema vê e altera só o que esta pessoa pode ver e alterar.",
    )
    permissoes = models.JSONField("permissões", default=list)
    identificador = models.CharField("identificador do token", max_length=16, unique=True, editable=False)
    resumo = models.CharField("SHA-256 do segredo", max_length=64, editable=False)
    criado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+", editable=False
    )
    criado_em = models.DateTimeField("criado em", auto_now_add=True)
    expira_em = models.DateTimeField("vale até")
    revogado_em = models.DateTimeField("revogado em", null=True, blank=True, editable=False)
    ultimo_uso = models.DateTimeField("último uso", null=True, blank=True, editable=False)

    class Meta:
        verbose_name = "cliente da API"
        verbose_name_plural = "clientes da API"
        ordering = ["-criado_em"]
        constraints = [
            models.UniqueConstraint(
                fields=["nome"],
                condition=Q(revogado_em__isnull=True),
                name="cliente_api_nome_unico",
                violation_error_message="Já existe uma integração com este nome. Revogue-a ou mude o nome.",
            )
        ]

    def __str__(self):
        return self.nome

    @staticmethod
    def novo_token() -> tuple[str, str, str]:
        """``(token completo, identificador, resumo)``. Só o identificador e o resumo vão para o banco."""
        identificador, segredo = secrets.token_hex(6), secrets.token_urlsafe(32)
        return f"{PREFIXO_DO_TOKEN}_{identificador}_{segredo}", identificador, resumo_do_segredo(segredo)

    def confere(self, segredo: str) -> bool:
        return secrets.compare_digest(self.resumo, resumo_do_segredo(segredo))

    @property
    def situacao(self) -> str:
        if self.revogado_em:
            return "revogado"
        if self.expira_em <= timezone.now():
            return "expirado"
        return "ativo" if self.usuario.is_active else "suspenso"

    @property
    def rotulos_das_permissoes(self) -> list[str]:
        return [Permissao(p).label for p in self.permissoes]
