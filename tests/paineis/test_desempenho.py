"""Aceite da E6: a página da turma com 45 estudantes abre em menos de 2 s, mesmo calculando os
indicadores pela primeira vez (sem snapshot), e não faz uma consulta por estudante."""

import copy
import time

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.academico.models import CoordenacaoCurso, Diario
from apps.analytics.models import SnapshotIndicadores
from apps.importacao import servicos as versoes
from tests.apoio import boletins_simulados as simulados
from tests.apoio.fabricas import CoordenadorFactory, ProfessorFactory, TurmaFactory

pytestmark = pytest.mark.django_db

ESTUDANTES = 45
LIMITE_EM_SEGUNDOS = 2


def _com_45_estudantes(dados: dict) -> dict:
    dados = copy.deepcopy(dados)
    originais = dados["alunos"]
    for i in range(ESTUDANTES - len(originais)):
        extra = copy.deepcopy(originais[i % len(originais)])
        extra |= {
            "ordem": len(dados["alunos"]) + 1,
            "matricula": f"2099{i:08d}",
            "nome": f"Estudante Extra {i + 1:02d}",
        }
        dados["alunos"].append(extra)
    return dados


def test_turma_com_45_estudantes_abre_em_menos_de_2_segundos(client):
    professor = ProfessorFactory()
    diarios = []
    for i, disciplina in enumerate(simulados.DISCIPLINAS):
        dados = _com_45_estudantes(simulados.dados_completos(disciplina))
        v = versoes.registrar_versao(por=professor, dados=dados, bimestre_corte=4, sha256=str(i) * 64)
        diarios.append(versoes.confirmar_versao(por=professor, importacao=v).diario)
    turma = TurmaFactory(curso=diarios[0].curso, ano_letivo=diarios[0].ano_letivo)
    Diario.objects.filter(pk__in=[d.pk for d in diarios]).update(turma=turma)
    coordenador = CoordenadorFactory()
    CoordenacaoCurso.objects.create(curso=turma.curso, usuario=coordenador)
    client.force_login(coordenador)
    url = reverse("paineis:turma", args=[turma.pk])
    assert not SnapshotIndicadores.objects.exists()

    inicio = time.perf_counter()
    primeira = client.get(url)
    fria = time.perf_counter() - inicio
    assert primeira.status_code == 200
    assert len(primeira.context["linhas"]) == ESTUDANTES - 3  # os 3 cancelados do boletim ficam fora
    assert fria < LIMITE_EM_SEGUNDOS, f"{fria:.2f} s calculando os indicadores"

    with CaptureQueriesContext(connection) as consultas:
        inicio = time.perf_counter()
        client.get(url)
        quente = time.perf_counter() - inicio
    assert quente < LIMITE_EM_SEGUNDOS, f"{quente:.2f} s com os snapshots"
    assert len(consultas) <= 30  # constante: não cresce com o número de estudantes
