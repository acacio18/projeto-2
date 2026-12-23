"""Arquivos guardados no banco (servidor sem disco permanente, como o Render grátis)."""

import pytest
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from apps.academico import fotos
from apps.importacao import envio
from apps.importacao.models import StatusImportacao
from apps.ops.armazenamento import ArmazenamentoNoBanco
from apps.ops.models import ArquivoGuardado
from tests.apoio import carometro_simulado
from tests.apoio.fabricas import ProfessorFactory

pytestmark = pytest.mark.django_db

NO_BANCO = {
    "default": {"BACKEND": "apps.ops.armazenamento.ArmazenamentoNoBanco"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}


@pytest.fixture
def no_banco(settings, tmp_path):
    settings.MEDIA_ROOT = str(tmp_path / "nao-deve-ser-usada")
    settings.STORAGES = NO_BANCO


def test_guarda_le_mede_e_apaga():
    armazenamento = ArmazenamentoNoBanco()
    nome = armazenamento.save("boletins/a.pdf", ContentFile(b"%PDF-teste"))
    assert nome == "boletins/a.pdf"
    assert armazenamento.exists(nome)
    assert armazenamento.size(nome) == 10
    with armazenamento.open(nome) as arquivo:
        assert arquivo.read() == b"%PDF-teste"
    outro = armazenamento.save("boletins/a.pdf", ContentFile(b"outro"))  # nome repetido ganha sufixo
    assert outro != nome
    assert str(ArquivoGuardado.objects.get(nome=outro)) == outro
    armazenamento.delete(nome)
    assert not armazenamento.exists(nome)
    with pytest.raises(FileNotFoundError):
        armazenamento.open(nome)
    with pytest.raises(FileNotFoundError):
        armazenamento.size(nome)
    with pytest.raises(ValueError, match="leitura"):
        armazenamento.open(outro, "wb")
    with pytest.raises(NotImplementedError):
        armazenamento.path(outro)  # quem precisa de caminho copia o conteúdo para uma pasta temporária


def test_boletim_guardado_no_banco_e_lido_pela_fila(
    no_banco, boletim_exemplo, django_capture_on_commit_callbacks
):
    enviado = SimpleUploadedFile("Boletim.pdf", boletim_exemplo.read_bytes())
    with django_capture_on_commit_callbacks(execute=True):
        lote = envio.receber_envio(por=ProfessorFactory(), arquivos_enviados=[enviado], bimestre_corte=4)
    importacao = lote.importacoes.get()
    assert importacao.status == StatusImportacao.AGUARDANDO_CONFIRMACAO
    guardado = ArquivoGuardado.objects.get(nome=importacao.arquivo.name)
    assert bytes(guardado.conteudo) == boletim_exemplo.read_bytes()


def test_foto_guardada_no_banco_sai_pela_view(no_banco, client, tmp_path):
    pdf_carometro = carometro_simulado.gerar_pdf(tmp_path / "carometro.pdf")
    professor = ProfessorFactory()
    fotos.receber_carometro(
        por=professor, arquivo_enviado=SimpleUploadedFile("carometro.pdf", pdf_carometro.read_bytes())
    )
    assert ArquivoGuardado.objects.filter(nome__startswith="fotos/").count() == 31
    client.force_login(professor)
    resposta = client.get(reverse("foto_do_estudante", args=["201927621032"]))
    assert resposta.status_code == 200
    assert b"".join(resposta.streaming_content).startswith(b"\xff\xd8")  # JPEG
