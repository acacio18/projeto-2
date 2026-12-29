"""O log do servidor sai sem e-mails, matrículas, tokens, senhas nem links de senha."""

import logging
import logging.config
import sys

import pytest
from django.conf import settings
from django.db import IntegrityError, transaction

from apps.ops.logs import FormatadorSemDadosPessoais, mascarar
from tests.apoio.fabricas import CursoFactory, ProfessorFactory


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("login de maria.silva@ifpb.edu.br falhou", "login de ***@ifpb.edu.br falhou"),
        ("GET /estudantes/202327620001/foto/ 200", "GET /estudantes/***/foto/ 200"),
        ("GET /senha/definir/MTI/c8x-a1b2c3/ 302", "GET /senha/definir/***/***/ 302"),
        ("Authorization: Bearer suapv2_ab12_Xy-z_9", "Authorization: Bearer ***"),
        ("token suapv2_ab12_Xy-z_9 recusado", "token suapv2_*** recusado"),
        ("postgres://suap:s3nh4@banco:5432/x", "postgres://suap:***@banco:5432/x"),
        ("Key (nome, turma_id)=(Ana (2), 3) already exists.", "Key (nome, turma_id)=(***) already exists."),
        ("Chave (email)=(ana@x.br) já existe.", "Chave (email)=(***) já existe."),
        ("DETALHE:  Registro que falhou contém (1, Ana).", "DETALHE:  Registro que falhou contém (***)"),
        ("DETAIL:  Failing row contains (1, Ana, 45.00).", "DETAIL:  Failing row contains (***)"),
        ("Auditoria íntegra: 120 eventos, código 120-9f3a51c07be24d68", None),
        ("GET /diarios/70764/?aba=notas 200 1234567", None),
    ],
)
def test_mascarar(texto, esperado):
    assert mascarar(texto) == (esperado or texto)


@pytest.mark.django_db
def test_erro_do_banco_com_dados_de_uma_pessoa_sai_mascarado():
    ProfessorFactory(email="repetida@ifpb.edu.br")
    CursoFactory(codigo="77", nome="Nome que não pode sair")
    formatador = FormatadorSemDadosPessoais("{message}", style="{")
    for repetir in (
        lambda: ProfessorFactory(email="repetida@ifpb.edu.br"),
        lambda: CursoFactory(codigo="77", nome="Nome que não pode sair"),
    ):
        try:
            with transaction.atomic():
                repetir()
        except IntegrityError:
            registro = logging.LogRecord("x", logging.ERROR, "", 0, "falhou", None, sys.exc_info())
            texto = formatador.format(registro)
        assert "IntegrityError" in texto
        assert "=(***)" in texto
        assert "repetida" not in texto
        assert "(77)" not in texto


def test_todo_log_passa_pelo_formatador():
    """As saídas próprias do Django e da fila escapariam das trocas."""
    logging.config.dictConfig(settings.LOGGING)
    raiz = [h for h in logging.getLogger().handlers if type(h) is logging.StreamHandler]
    assert [type(h.formatter) for h in raiz] == [FormatadorSemDadosPessoais]
    for nome in ("django", "django.server", "django.request", "django-q", "axes", "waitress"):
        registrador = logging.getLogger(nome)
        assert not [h for h in registrador.handlers if type(h) is logging.StreamHandler], nome
        assert registrador.propagate, nome
