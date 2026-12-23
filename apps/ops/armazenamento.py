"""Armazenamento de arquivos dentro do PostgreSQL.

No plano grátis do Render o disco do servidor é apagado a cada reinício (e o serviço reinicia sempre
que fica 15 minutos sem uso). Lá, os PDFs dos boletins e as fotos do carômetro ficam numa tabela do
banco (``ArquivoGuardado``), ligada por ``STORAGES["default"]`` em ``config/settings/render.py``.
No computador local continua valendo a pasta privada ``media/``.

Os arquivos nunca têm endereço público: ``url()`` não existe (as fotos saem só pela view com controle
de escopo) e ``path()`` também não (quem precisa de um caminho, como o leitor de boletins, copia o
conteúdo para uma pasta temporária).
"""

from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.utils.deconstruct import deconstructible

from apps.ops.models import ArquivoGuardado


@deconstructible
class ArmazenamentoNoBanco(Storage):
    def _open(self, name, mode="rb"):
        if any(letra in mode for letra in "wa+"):
            raise ValueError("Arquivos guardados no banco só abrem para leitura.")
        conteudo = ArquivoGuardado.objects.filter(nome=name).values_list("conteudo", flat=True).first()
        if conteudo is None:
            raise FileNotFoundError(name)
        return ContentFile(bytes(conteudo), name=name)

    def _save(self, name, content):
        dados = b"".join(content.chunks())  # chunks() já volta ao início do arquivo
        ArquivoGuardado.objects.create(nome=name, conteudo=dados, tamanho=len(dados))
        return name

    def exists(self, name):
        return ArquivoGuardado.objects.filter(nome=name).exists()

    def delete(self, name):
        ArquivoGuardado.objects.filter(nome=name).delete()

    def size(self, name):
        tamanho = ArquivoGuardado.objects.filter(nome=name).values_list("tamanho", flat=True).first()
        if tamanho is None:
            raise FileNotFoundError(name)
        return tamanho
