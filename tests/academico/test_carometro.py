"""Carômetro da turma: leitura do PDF do SUAP, fotos pela matrícula, escopo e exibição no diário."""

import io

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image

from apps.academico import carometro, fotos
from apps.academico.models import FotoEstudante
from apps.auditoria.models import EventoAuditoria, TipoEvento
from apps.importacao import servicos as versoes
from apps.importacao.leitura.modelo import ErroDeLeitura
from tests.apoio import carometro_simulado as simulado
from tests.apoio.boletim_sintetico import gerar as gerar_boletim
from tests.apoio.fabricas import AdminFactory, ProfessorFactory

pytestmark = pytest.mark.django_db
ALINE = "201927621032"  # do boletim de exemplo, com foto no carômetro simulado
PEDRO = "202027621030"  # silhueta de "sem foto"


@pytest.fixture(autouse=True)
def midia(settings, tmp_path):
    settings.MEDIA_ROOT = str(tmp_path / "midia")


@pytest.fixture(scope="module")
def pdf_carometro(tmp_path_factory):
    return simulado.gerar_pdf(tmp_path_factory.mktemp("carometro") / "carometro.pdf")


def _enviado(caminho, nome="carometro.pdf"):
    return SimpleUploadedFile(nome, caminho.read_bytes(), content_type="application/pdf")


# --- Leitura do PDF ---------------------------------------------------------------------------


def test_le_matricula_nome_e_foto_de_cada_celula(pdf_carometro):
    lidas = carometro.ler_carometro(pdf_carometro)
    esperados = dict(simulado.alunos())
    assert len(lidas) == len(esperados) == 34
    assert {lida.matricula: lida.nome for lida in lidas} == esperados  # nomes de duas linhas inclusive
    sem_foto = {lida.matricula for lida in lidas if lida.jpeg is None}
    assert sem_foto == simulado.SEM_FOTO
    foto = Image.open(io.BytesIO(next(lida.jpeg for lida in lidas if lida.matricula == ALINE)))
    assert foto.format == "JPEG"
    assert foto.size[0] <= 300
    assert foto.size[1] <= 400


def test_silhueta_e_desenho():
    assert carometro.e_silhueta(simulado.silhueta())
    assert not carometro.e_silhueta(simulado.avatar(ALINE))


def test_pdf_sem_matriculas_e_recusado(tmp_path, gabarito_exemplo):
    caminho = tmp_path / "sem_carometro.pdf"
    dados = gabarito_exemplo | {"alunos": [a | {"matricula": "123"} for a in gabarito_exemplo["alunos"]]}
    caminho.write_bytes(gerar_boletim(dados))
    with pytest.raises(ErroDeLeitura, match="Não encontrei matrículas"):
        carometro.ler_carometro(caminho)


def test_celula_sem_imagem_e_matricula_repetida(tmp_path, monkeypatch):
    ana, bia = ("202127621024", "Ana Paula Lima Santos"), ("202127621021", "Bianca Cardoso Figueiredo")
    caminho = simulado.gerar_pdf(tmp_path / "repetido.pdf", [ana, ana, bia])  # repetida: vale a primeira
    assert [lida.matricula for lida in carometro.ler_carometro(caminho)] == [ana[0], bia[0]]
    original = carometro._foto_acima

    def sem_imagem_para_ana(palavra, imagens):
        return None if palavra["text"] == ana[0] else original(palavra, imagens)

    monkeypatch.setattr(carometro, "_foto_acima", sem_imagem_para_ana)
    lidas = carometro.ler_carometro(caminho)
    assert lidas[0].jpeg is None  # célula sem imagem: fica sem foto
    assert lidas[1].jpeg is not None


# --- Gravação das fotos -----------------------------------------------------------------------


def test_receber_guarda_as_fotos_pela_matricula(
    pdf_carometro, gabarito_exemplo, django_capture_on_commit_callbacks
):
    professor = ProfessorFactory()
    versoes.registrar_versao(por=professor, dados=gabarito_exemplo, bimestre_corte=4, sha256="a" * 64)
    resultado = fotos.receber_carometro(por=professor, arquivo_enviado=_enviado(pdf_carometro))
    assert (resultado.fotos, len(resultado.sem_foto), resultado.ja_no_sistema) == (31, 3, 30)
    assert resultado.mensagem == (
        "Carômetro lido: 31 fotos guardadas; 3 sem foto no SUAP. "
        "1 ainda não está em nenhum diário: a foto aparece quando o boletim chegar."
    )
    assert not FotoEstudante.objects.filter(matricula=PEDRO).exists()
    evento = EventoAuditoria.objects.get(tipo=TipoEvento.CAROMETRO_RECEBIDO)
    assert evento.usuario == professor
    antiga = FotoEstudante.objects.get(matricula=ALINE).arquivo.name
    with django_capture_on_commit_callbacks(execute=True):
        fotos.receber_carometro(por=professor, arquivo_enviado=_enviado(pdf_carometro))  # substitui
    nova = FotoEstudante.objects.get(matricula=ALINE)
    assert nova.arquivo.name != antiga
    assert not nova.arquivo.storage.exists(antiga)  # a foto antiga sai do disco
    assert FotoEstudante.objects.count() == 31


def test_mensagem_no_singular_e_sem_fotos():
    assert fotos.ResultadoDoCarometro(fotos=1, ja_no_sistema=1).mensagem == "Carômetro lido: 1 foto guardada."
    assert fotos.ResultadoDoCarometro(fotos=3, ja_no_sistema=1).mensagem == (
        "Carômetro lido: 3 fotos guardadas. "
        "2 ainda não estão em nenhum diário: a foto aparece quando o boletim chegar."
    )
    assert (
        fotos.ResultadoDoCarometro(sem_foto=["x"]).mensagem
        == "Carômetro lido: 0 fotos guardadas; 1 sem foto no SUAP."
    )


def test_recusas(pdf_carometro, tmp_path, boletim_exemplo):
    professor = ProfessorFactory()
    with pytest.raises(ValidationError, match="não é um PDF"):
        fotos.receber_carometro(por=professor, arquivo_enviado=SimpleUploadedFile("a.pdf", b"\x89PNG"))
    with pytest.raises(ValidationError, match="Não encontrei matrículas"):
        fotos.receber_carometro(por=professor, arquivo_enviado=_enviado(boletim_exemplo, "boletim.pdf"))
    professor.is_active = False
    with pytest.raises(PermissionDenied):
        fotos.receber_carometro(por=professor, arquivo_enviado=_enviado(pdf_carometro))


# --- Quem vê a foto ---------------------------------------------------------------------------


def test_foto_so_para_quem_ve_algum_diario_do_estudante(client, pdf_carometro, gabarito_exemplo):
    dono = ProfessorFactory()
    versoes.registrar_versao(por=dono, dados=gabarito_exemplo, bimestre_corte=4, sha256="a" * 64)
    quem_enviou = ProfessorFactory()
    fotos.receber_carometro(por=quem_enviou, arquivo_enviado=_enviado(pdf_carometro))
    url = reverse("foto_do_estudante", args=[ALINE])
    for usuario, status in [
        (dono, 200),
        (quem_enviou, 200),
        (AdminFactory(), 200),
        (ProfessorFactory(), 404),
    ]:
        client.force_login(usuario)
        resposta = client.get(url)
        assert resposta.status_code == status, usuario
        if status == 200:
            assert resposta["Content-Type"] == "image/jpeg"
            assert resposta["Cache-Control"] == "private, max-age=600"
            b"".join(resposta.streaming_content)
    client.force_login(dono)
    assert client.get(reverse("foto_do_estudante", args=["999999999999"])).status_code == 404
    client.logout()
    assert client.get(url).status_code == 302  # sem login, vai para a entrada


# --- Envio e exibição -------------------------------------------------------------------------


def test_enviar_carometro_sozinho_ou_com_boletins(
    client, pdf_carometro, boletim_exemplo, django_capture_on_commit_callbacks
):
    professor = ProfessorFactory()
    client.force_login(professor)
    url = reverse("importacoes:enviar")
    assert "Carômetro da turma (PDF, opcional)" in client.get(url).content.decode()
    sozinho = client.post(url, {"carometro": _enviado(pdf_carometro), "bimestre_corte": 4}, follow=True)
    assert "Carômetro lido: 31 fotos guardadas" in sozinho.content.decode()
    with django_capture_on_commit_callbacks(execute=True):
        junto = client.post(
            url,
            {
                "arquivos": [_enviado(boletim_exemplo, "b.pdf")],
                "carometro": _enviado(pdf_carometro),
                "bimestre_corte": 4,
            },
            follow=True,
        )
    html = junto.content.decode()
    assert "31 ainda não estão em nenhum diário" in html  # o carômetro é lido antes do boletim
    from apps.importacao.models import Importacao, StatusImportacao

    assert Importacao.objects.get().status == StatusImportacao.AGUARDANDO_CONFIRMACAO  # o boletim seguiu
    nada = client.post(url, {"bimestre_corte": 4})
    assert "Envie pelo menos um boletim ou o carômetro da turma." in nada.content.decode()
    ruim = client.post(url, {"carometro": SimpleUploadedFile("c.pdf", b"lixo"), "bimestre_corte": 4})
    assert "O carômetro não foi recebido" in ruim.content.decode()


def test_nome_vira_botao_com_a_foto_nas_tres_abas(client, pdf_carometro, gabarito_exemplo):
    professor = ProfessorFactory()
    importacao = versoes.registrar_versao(
        por=professor, dados=gabarito_exemplo, bimestre_corte=4, sha256="a" * 64
    )
    url = reverse("diarios:detalhe", args=[importacao.diario_id])
    client.force_login(professor)
    assert "aluno-com-foto" not in client.get(url).content.decode()  # ainda sem carômetro
    fotos.receber_carometro(por=professor, arquivo_enviado=_enviado(pdf_carometro))
    for aba in ["", "?aba=indicadores", "?aba=riscos"]:
        html = client.get(url + aba).content.decode()
        assert (
            f'popovertarget="foto-{ALINE}" aria-label="Ver foto de Aline Santana Ramos de Jesus"' in html
        ), aba
        assert f'src="/estudantes/{ALINE}/foto/"' in html, aba
        assert f'popovertarget="foto-{PEDRO}"' not in html, aba  # sem foto: só o nome


def test_usuario_inativo_nao_ve_foto_e_texto_do_registro(pdf_carometro):
    from apps.contas import escopo

    professor = ProfessorFactory()
    fotos.receber_carometro(por=professor, arquivo_enviado=_enviado(pdf_carometro))
    foto = FotoEstudante.objects.get(matricula=ALINE)
    assert escopo.pode_ver_foto(professor, foto)  # quem enviou
    professor.is_active = False
    assert not escopo.pode_ver_foto(professor, foto)
    assert str(foto) == f"Foto da matrícula {ALINE}"
