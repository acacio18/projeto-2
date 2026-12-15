"""Comparação de diários lado a lado (ID 9): turmas da mesma disciplina, disciplinas da mesma turma, anos.

Mostra os mesmos indicadores da E4 para cada grupo e a diferença da média de cada um para a média de
todos os alunos juntos. Não há teste de significância apresentado como conclusão: com turmas de 30 a 40
alunos, uma diferença de poucos pontos pode ser acaso, e grupos com menos de ``n_minimo`` alunos levam
um aviso.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from dominio.estatistica.descritiva import Resumo, resumir

Numero = int | Decimal


@dataclass(frozen=True)
class Grupo:
    rotulo: str
    notas: Sequence[Numero | None]  # nota de referência de cada aluno (MD ou média até o corte)
    medias_por_etapa: Sequence[Numero | None] = ()  # média da turma em cada bimestre, para a evolução
    corte: int = 4


@dataclass(frozen=True)
class Comparado:
    rotulo: str
    resumo: Resumo
    medias_por_etapa: tuple[Decimal | None, ...]
    corte: int
    poucos_alunos: bool
    diferenca_para_o_conjunto: Decimal | None


@dataclass(frozen=True)
class Comparacao:
    itens: tuple[Comparado, ...]
    media_do_conjunto: Decimal | None
    cortes_diferentes: bool


def comparar(
    grupos: Sequence[Grupo], *, n_minimo: int = 5, satisfatorio: int = 70, critico: int = 40
) -> Comparacao:
    todas = [Decimal(n) for g in grupos for n in g.notas if n is not None]
    media_geral = sum(todas, Decimal(0)) / len(todas) if todas else None
    itens = []
    for g in grupos:
        resumo = resumir(g.notas, satisfatorio=satisfatorio, critico=critico)
        diferenca = None if resumo.media is None or media_geral is None else resumo.media - media_geral
        itens.append(
            Comparado(
                rotulo=g.rotulo,
                resumo=resumo,
                medias_por_etapa=tuple(None if m is None else Decimal(m) for m in g.medias_por_etapa),
                corte=g.corte,
                poucos_alunos=resumo.n < n_minimo,
                diferenca_para_o_conjunto=diferenca,
            )
        )
    return Comparacao(tuple(itens), media_geral, len({g.corte for g in grupos}) > 1)
