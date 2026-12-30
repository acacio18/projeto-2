"""Dois pedidos iguais ao mesmo tempo (clique duplo em "Salvar"): um grava, e o outro recebe um aviso.

Antes, o segundo recebia erro 500 (achado do OWASP ZAP na E10). Aqui os pedidos são simultâneos de verdade,
cada um numa conexão com o banco.
"""

import threading
from functools import partial

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, connections
from django.test import Client
from django.urls import reverse

from apps.academico import fotos, servicos
from apps.academico.models import Curso, Diario, Disciplina, Estudante, FotoEstudante, Turma
from apps.contas.models import Usuario
from apps.importacao import servicos as versoes
from apps.ops.gravacao import salvar_conferido
from tests.apoio import boletins_simulados as simulados
from tests.apoio.fabricas import (
    AdminFactory,
    CoordenadorFactory,
    CursoFactory,
    DisciplinaFactory,
    ProfessorFactory,
)

JUNTOS = 4


def _ao_mesmo_tempo(funcoes) -> list:
    """O que cada função devolveu ou o erro dela. Todas começam juntas."""
    largada = threading.Barrier(len(funcoes))
    resultados = [None] * len(funcoes)

    def correr(posicao, funcao):
        try:
            largada.wait(timeout=30)
            resultados[posicao] = funcao()
        except Exception as erro:
            resultados[posicao] = erro
        finally:
            connections.close_all()

    corredores = [threading.Thread(target=correr, args=item) for item in enumerate(funcoes)]
    for corredor in corredores:
        corredor.start()
    for corredor in corredores:
        corredor.join(timeout=60)
    return resultados


def _enviar(usuario, endereco, dados):
    cliente = Client(raise_request_exception=False)
    cliente.force_login(usuario)
    return lambda: cliente.post(endereco, dados)


@pytest.mark.django_db(transaction=True)
def test_clique_duplo_nos_cadastros():
    admin, curso = AdminFactory(), CursoFactory()
    disciplina = DisciplinaFactory(curso=curso)
    dados_do_diario = {
        "codigo": "99999",
        "curso": curso.pk,
        "disciplina": disciplina.pk,
        "ano_letivo": 2023,
        "periodo_letivo": 1,
        "aulas_previstas": 80,
        "carga_horaria_horas": 67,
    }
    casos = {
        "cadastros:curso_novo": (Curso, {"codigo": "999", "nome": "Curso novo"}),
        "cadastros:turma_nova": (
            Turma,
            {"curso": curso.pk, "ano_letivo": 2023, "serie": 1, "identificador": "2023.1.Z"},
        ),
        "cadastros:disciplina_nova": (Disciplina, {"curso": curso.pk, "codigo": "TIN.9", "nome": "Nova"}),
        "diarios:novo": (Diario, dados_do_diario),
        "usuarios:novo": (
            Usuario,
            {"nome": "Pessoa Nova", "email": "pessoa.nova@ifpb.edu.br", "perfil": "PROFESSOR"},
        ),
    }
    for rota, (modelo, dados) in casos.items():
        antes = modelo.objects.count()
        respostas = _ao_mesmo_tempo([_enviar(admin, reverse(rota), dados) for _ in range(JUNTOS)])
        assert sorted(r.status_code for r in respostas) == [200] * (JUNTOS - 1) + [302], rota
        assert modelo.objects.count() == antes + 1, rota
        for resposta in respostas:
            if resposta.status_code == 200:
                assert "existe" in str(resposta.context["form"].errors), rota


@pytest.mark.django_db(transaction=True)
def test_clique_duplo_ao_vincular_coordenador():
    admin, curso, coordenador = AdminFactory(), CursoFactory(), CoordenadorFactory()
    vincular = [lambda: servicos.vincular_coordenador(por=admin, curso=curso, usuario=coordenador)] * JUNTOS
    resultados = _ao_mesmo_tempo(vincular)
    assert curso.coordenacoes.count() == 1
    assert sum(not isinstance(r, Exception) for r in resultados) == 1
    assert not [r for r in resultados if isinstance(r, IntegrityError)]


@pytest.mark.django_db(transaction=True)
def test_boletins_da_mesma_turma_lidos_ao_mesmo_tempo():
    """Com dois processos na fila, os dois diários criariam os mesmos estudantes, e um deles falharia."""
    professor = ProfessorFactory()

    def registrar(posicao, alunos, sha):
        dados = simulados.dados_completos(simulados.DISCIPLINAS[posicao])
        dados["alunos"] = dados["alunos"][:alunos]
        return versoes.registrar_versao(por=professor, dados=dados, bimestre_corte=4, sha256=sha * 64)

    # Os diários já existem, só com o primeiro estudante; a versão nova traz os outros. (Num diário novo, a
    # auditoria da criação já põe os envios em fila.)
    for posicao in range(JUNTOS):
        registrar(posicao, 1, str(posicao))
    resultados = _ao_mesmo_tempo(
        [partial(registrar, posicao, None, "abcd"[posicao]) for posicao in range(JUNTOS)]
    )
    assert [r for r in resultados if isinstance(r, Exception)] == []
    assert Diario.objects.count() == JUNTOS
    assert Estudante.objects.count() == len(simulados.dados_completos(simulados.DISCIPLINAS[0])["alunos"])


@pytest.mark.django_db(transaction=True)
def test_mesmo_carometro_enviado_duas_vezes_juntas(settings, tmp_path):
    settings.MEDIA_ROOT = str(tmp_path)
    professor = ProfessorFactory()
    pdf = (settings.BASE_DIR / "docs/referencias/carometros/simulados").glob("*.pdf")
    conteudo = next(pdf).read_bytes()

    def enviar():
        arquivo = SimpleUploadedFile("carometro.pdf", conteudo, "application/pdf")
        return fotos.receber_carometro(por=professor, arquivo_enviado=arquivo)

    primeiro, segundo = _ao_mesmo_tempo([enviar, enviar])
    assert primeiro.fotos == segundo.fotos == FotoEstudante.objects.count() > 0


@pytest.mark.django_db
def test_recusa_do_banco_que_a_conferencia_nao_explica_continua_sendo_erro(monkeypatch):
    """Só vira aviso o que o sistema sabe explicar; o resto não pode ser escondido."""
    curso = CursoFactory.build()

    def recusar(*args, **kwargs):
        raise IntegrityError("outra regra do banco")

    monkeypatch.setattr(curso, "save", recusar)
    with pytest.raises(IntegrityError, match="outra regra"):
        salvar_conferido(curso)
