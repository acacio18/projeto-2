"""Relatórios grandes, gerados na fila (ID 11). Os pequenos saem na hora e não ficam guardados."""

import uuid

from django.conf import settings
from django.db import models


class Tipo(models.TextChoices):
    DIARIO = "diario", "Diário"
    TURMA = "turma", "Turma"
    ESTUDANTE = "estudante", "Estudante"


class Formato(models.TextChoices):
    PDF = "pdf", "PDF"
    EXCEL = "xlsx", "Excel"
    CSV = "csv", "CSV"
    JSON = "json", "JSON"


class StatusRelatorio(models.TextChoices):
    NA_FILA = "NA_FILA", "Na fila"
    GERANDO = "GERANDO", "Gerando o arquivo"
    PRONTO = "PRONTO", "Pronto para baixar"
    FALHOU = "FALHOU", "Não foi possível gerar"


def caminho_do_relatorio(relatorio, nome) -> str:
    return f"relatorios/{relatorio.pk}.{relatorio.formato}"


class RelatorioNaFila(models.Model):
    """Um pedido de relatório: só quem pediu baixa, e o arquivo é apagado quando o prazo acaba (LGPD)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tipo = models.CharField("tipo", max_length=10, choices=Tipo.choices)
    objeto_id = models.PositiveBigIntegerField("id do diário, da turma ou do estudante")
    versao = models.ForeignKey(
        "importacao.Importacao",
        verbose_name="versão das notas (só no diário)",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="+",
    )
    formato = models.CharField("formato", max_length=4, choices=Formato.choices)
    status = models.CharField(
        "situação", max_length=10, choices=StatusRelatorio.choices, default=StatusRelatorio.NA_FILA
    )
    pedido_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="relatorios_pedidos"
    )
    pedido_em = models.DateTimeField("pedido em", auto_now_add=True)
    arquivo = models.FileField("arquivo", upload_to=caminho_do_relatorio, blank=True)
    nome_do_arquivo = models.CharField("nome do arquivo", max_length=120, blank=True)
    expira_em = models.DateTimeField("apagado em", db_index=True)

    class Meta:
        verbose_name = "relatório na fila"
        verbose_name_plural = "relatórios na fila"
        ordering = ["-pedido_em"]

    def __str__(self):
        return f"{self.get_tipo_display()} em {self.get_formato_display()} ({self.get_status_display()})"

    @property
    def em_andamento(self) -> bool:
        return self.status in (StatusRelatorio.NA_FILA, StatusRelatorio.GERANDO)
