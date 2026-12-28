"""Uma turma com as 4 disciplinas simuladas, para os testes dos relatórios (E7)."""

import copy
import datetime

import pytest

from apps.academico.models import CoordenacaoCurso, Diario
from apps.importacao import servicos as versoes
from tests.apoio import boletins_simulados as simulados
from tests.apoio.cenario import banco_do_arquivo
from tests.apoio.fabricas import CoordenadorFactory, ProfessorFactory, TurmaFactory

MOMENTO = datetime.datetime(2026, 12, 28, 17, 30, tzinfo=datetime.UTC)  # 14h30 em Fortaleza


def montar_escola() -> dict:
    """3 disciplinas do professor (a 1ª até o 3º bimestre) e Matemática III de um colega."""
    professor, colega = ProfessorFactory(nome="Cecília Meireles"), ProfessorFactory(nome="Graciliano Ramos")
    vigentes = []
    for i, disciplina in enumerate(simulados.DISCIPLINAS):
        dados, corte = simulados.dados_completos(disciplina), 4
        if i == 0:
            dados, corte = simulados.ate_o_bimestre(dados, 3), 3
        dono = colega if i == 3 else professor
        v = versoes.registrar_versao(por=dono, dados=dados, bimestre_corte=corte, sha256=str(i) * 64)
        vigentes.append(versoes.confirmar_versao(por=dono, importacao=v))
    diarios = [v.diario for v in vigentes]
    turma = TurmaFactory(curso=diarios[0].curso, ano_letivo=diarios[0].ano_letivo, identificador="2023.1.A")
    Diario.objects.filter(pk__in=[d.pk for d in diarios]).update(turma=turma)
    coordenador = CoordenadorFactory(nome="Carlos Drummond de Andrade")
    CoordenacaoCurso.objects.create(curso=turma.curso, usuario=coordenador)
    diarios = list(Diario.objects.filter(pk__in=[d.pk for d in diarios]).order_by("codigo"))
    return {
        "professor": professor,
        "colega": colega,
        "coordenador": coordenador,
        "turma": turma,
        "diarios": diarios,
        "vigentes": vigentes,
        "estudante": vigentes[0].resultados.order_by("ordem").first().matricula.estudante,
    }


@pytest.fixture(scope="module")
def _escola_pronta(django_db_setup, django_db_blocker):
    with banco_do_arquivo(django_db_blocker):
        yield montar_escola()


@pytest.fixture
def escola(_escola_pronta, db):
    return copy.deepcopy(_escola_pronta)
