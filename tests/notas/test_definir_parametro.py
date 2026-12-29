"""Troca de parâmetro das regras: só o administrador, com vigência, valor plausível e auditoria."""

from datetime import timedelta
from io import StringIO

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management import CommandError, call_command
from django.utils import timezone

from apps.analytics import parametros
from apps.auditoria.models import EventoAuditoria, TipoEvento
from apps.notas.models import ParametroRegra
from apps.notas.servicos import definir_parametro
from tests.apoio.fabricas import AdminFactory, CoordenadorFactory, ProfessorFactory

pytestmark = pytest.mark.django_db


def _definir(**dados):
    padrao = {"por": AdminFactory(), "chave": "MEDIA_APROVACAO", "valor": "65", "fundamento": "Art. X"}
    return definir_parametro(**padrao | dados)


def test_vale_a_partir_da_data_e_o_anterior_continua_no_passado():
    amanha = timezone.localdate() + timedelta(days=1)
    novo = _definir(chave=" media_aprovacao ", vigente_desde=amanha)
    assert parametros.carregar().media_aprovacao == 70
    assert parametros.carregar(em=amanha).media_aprovacao == 65
    evento = EventoAuditoria.objects.get(tipo=TipoEvento.PARAMETRO_DEFINIDO)
    assert evento.objeto_id == str(novo.pk)
    assert evento.detalhes == {
        "chave": "MEDIA_APROVACAO",
        "de": "70",
        "para": "65",
        "vigente_desde": amanha.isoformat(),
        "fundamento": "Art. X",
    }


def test_listas_de_limites():
    assert _definir(chave="RISCO_LIMITES", valor=" 20; 40;70 ;90").valor == "20;40;70;90"
    assert parametros.carregar().risco_limites == (20, 40, 70, 90)


@pytest.mark.parametrize(
    ("dados", "mensagem"),
    [
        ({"chave": "INVENTADO"}, "não é um parâmetro"),
        ({"valor": "abc"}, "0 a 100"),
        ({"valor": "-1"}, "0 a 100"),
        ({"valor": "700"}, "0 a 100"),
        ({"valor": "69,5"}, "0 a 100"),
        ({"valor": "²"}, "0 a 100"),
        ({"chave": "PESO_MA_MEDIA_FINAL", "valor": "0"}, "1 a 100"),
        ({"chave": "NUMERO_DE_BIMESTRES", "valor": "5"}, "1 a 4"),
        ({"chave": "RISCO_LIMITES", "valor": "10;20;30"}, "4 números"),
        ({"chave": "FAIXAS_DESEMPENHO", "valor": "70;40;86"}, "ordem crescente"),
        ({"fundamento": "  "}, "fundamento"),
        ({"vigente_desde": timezone.localdate() - timedelta(days=1)}, "passado"),
    ],
)
def test_valor_sem_sentido_e_recusado(dados, mensagem):
    antes = ParametroRegra.objects.count()
    with pytest.raises(ValidationError, match=mensagem):
        _definir(**dados)
    assert ParametroRegra.objects.count() == antes
    assert not EventoAuditoria.objects.filter(tipo=TipoEvento.PARAMETRO_DEFINIDO).exists()


def test_duas_vezes_na_mesma_data_e_recusado():
    _definir()
    with pytest.raises(ValidationError):
        _definir(valor="60")


def test_sem_linha_anterior_no_banco():
    ParametroRegra.objects.all().delete()
    assert _definir().tipo == "INTEIRO"
    assert _definir(chave="RISCO_LIMITES", valor="1;2;3;4").tipo == "TEXTO"


def test_so_o_administrador():
    for pessoa in (ProfessorFactory(), CoordenadorFactory(), AdminFactory(is_active=False), None):
        with pytest.raises(PermissionDenied):
            _definir(por=pessoa)


def test_comando():
    admin, saida = AdminFactory(), StringIO()
    opcoes = {"por": admin.email, "fundamento": "Art. X", "stdout": saida}
    call_command("definir_parametro", "MEDIA_APROVACAO", "65", **opcoes)
    assert "MEDIA_APROVACAO = 65, a partir de" in saida.getvalue()
    with pytest.raises(CommandError, match="0 a 100"):
        call_command("definir_parametro", "MEDIA_APROVACAO", "x", **opcoes)
    with pytest.raises(CommandError, match="administrador ativo"):
        call_command("definir_parametro", "MEDIA_APROVACAO", "60", **opcoes | {"por": "x@ifpb.edu.br"})
