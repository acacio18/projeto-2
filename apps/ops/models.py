"""Arquivos guardados no banco (ver ``armazenamento.py``) e sinal de vida da fila (``prontidao.py``)."""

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


class SinalDeVida(models.Model):
    """Última vez que a fila rodou uma tarefa: gravado por uma tarefa agendada a cada poucos minutos."""

    nome = models.CharField("nome", max_length=40, primary_key=True)
    momento = models.DateTimeField("momento")

    class Meta:
        verbose_name = "sinal de vida"
        verbose_name_plural = "sinais de vida"

    def __str__(self):
        return self.nome
