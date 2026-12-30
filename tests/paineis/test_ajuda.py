"""Ajuda (E10): cada pessoa vê a sua parte, e o texto acompanha o sistema."""

import re
from pathlib import Path

import pytest
from django.conf import settings
from django.urls import reverse

from apps.academico.models import CoordenacaoCurso
from tests.apoio.fabricas import AdminFactory, CoordenadorFactory, CursoFactory, ProfessorFactory

pytestmark = pytest.mark.django_db


def _pagina(client, pessoa) -> str:
    client.force_login(pessoa)
    return client.get(reverse("ajuda")).content.decode()


def test_cada_perfil_ve_a_sua_parte(client):
    coordenador = CoordenadorFactory()
    CoordenacaoCurso.objects.create(curso=CursoFactory(), usuario=coordenador)
    partes = [
        ("coordenacao" in ids, "administracao" in ids)
        for pessoa in (ProfessorFactory(), coordenador, AdminFactory())
        for ids in [re.findall(r'<section[^>]* id="(\w+)"', _pagina(client, pessoa))]
    ]
    assert partes == [(False, False), (True, False), (True, True)]


def test_sumario_leva_a_todas_as_partes(client):
    pagina = _pagina(client, AdminFactory())
    assert re.findall(r'href="#(\w+)"', pagina)[1:] == re.findall(r'<section[^>]* id="(\w+)"', pagina)
    assert "30 minutos" in pagina
    assert "72 horas" in pagina


def test_botoes_citados_existem_nas_telas():
    """Se um botão mudar de nome, o manual precisa mudar junto."""
    raiz = Path(settings.BASE_DIR) / "templates"
    telas = "\n".join(p.read_text(encoding="utf-8") for p in raiz.rglob("*.html") if p.name != "ajuda.html")
    for botao in (
        "Confirmar notas",
        "Descartar",
        "Exportar",
        "Histórico",
        "Editar diário",
        "Reenviar convite",
        "Desbloquear login",
        "Esqueci minha senha",
        "Sair",
        "Análise e indicadores",
    ):
        assert re.search(rf">\s*{botao}<", telas), botao
