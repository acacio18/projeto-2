"""Arquivos guardados no banco, para servidores sem disco permanente (ver ``armazenamento.py``)."""

from django.db import models


class ArquivoGuardado(models.Model):
    """Conteúdo de um arquivo enviado (PDF de boletim ou foto do carômetro), pelo nome no armazenamento."""

    nome = models.CharField("nome no armazenamento", max_length=255, unique=True)
    conteudo = models.BinaryField("conteúdo")
    tamanho = models.PositiveIntegerField("tamanho (bytes)")
    criado_em = models.DateTimeField("criado em", auto_now_add=True)

    class Meta:
        verbose_name = "arquivo guardado no banco"
        verbose_name_plural = "arquivos guardados no banco"

    def __str__(self):
        return self.nome
