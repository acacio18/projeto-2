"""Quais backups ficam: os 7 últimos dias, 4 semanas e 12 meses (a quantidade é configurável).

Função pura: recebe os momentos dos backups e devolve os que ficam. Em cada dia, semana e mês vale o
backup mais novo. Contam os períodos que TÊM backup, e não os do calendário: um computador desligado por
um mês não faz os backups antigos sumirem.
"""

from collections.abc import Iterable
from datetime import datetime


def _dia(m: datetime):
    return m.date()


def _semana(m: datetime):
    return m.isocalendar()[:2]


def _mes(m: datetime):
    return m.year, m.month


def que_ficam(momentos: Iterable[datetime], *, dias: int, semanas: int, meses: int) -> set[datetime]:
    ordenados = sorted(set(momentos), reverse=True)
    ficam = set(ordenados[:1])  # o mais novo nunca sai, seja qual for a configuração
    for periodo, quantos in ((_dia, dias), (_semana, semanas), (_mes, meses)):
        mais_novo_de_cada = {}
        for momento in ordenados:
            mais_novo_de_cada.setdefault(periodo(momento), momento)
        ficam.update(list(mais_novo_de_cada.values())[:quantos])
    return ficam
