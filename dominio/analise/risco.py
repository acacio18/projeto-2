"""Nível de risco de um estudante num componente (ID 8). Estimativa de apoio, nunca resultado oficial.

O critério principal é a qualidade da nota, como definido pelo usuário em 14/11/2026: 100 é ótimo, 80 é
bom, 70 é "mais ou menos", abaixo de 70 "algo está acontecendo", 40 "está indo mal" e 30 "péssimo". Os
limites ficam em ``Parametros.risco_limites`` (30, 40, 70 e 80). Frequência, queda brusca entre
bimestres, nota que falta e rendimento nulo só podem **aumentar** o nível, sempre com o motivo.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from enum import IntEnum

from dominio.regras.frequencia import SituacaoDeFrequencia
from dominio.regras.medias import Numero, como_decimal
from dominio.regras.parametros import Parametros


class Nivel(IntEnum):
    ADEQUADO = 0
    ATENCAO = 1
    MODERADO = 2
    ALTO = 3
    CRITICO = 4


ROTULOS = {
    Nivel.ADEQUADO: "Adequado",
    Nivel.ATENCAO: "Atenção",
    Nivel.MODERADO: "Risco moderado",
    Nivel.ALTO: "Risco alto",
    Nivel.CRITICO: "Risco crítico",
}
# Leitura de cada faixa de nota, nas palavras usadas pelo usuário.
LEITURAS = {
    Nivel.ADEQUADO: "bom a ótimo",
    Nivel.ATENCAO: "na média, mas sem folga",
    Nivel.MODERADO: "abaixo de 70: algo está acontecendo",
    Nivel.ALTO: "abaixo de 40: está indo mal",
    Nivel.CRITICO: "muito abaixo: situação péssima",
}


@dataclass(frozen=True)
class Motivo:
    nivel: Nivel
    texto: str
    fundamento: str = ""
    tipo: str = ""  # MEDIA, ULTIMA_NOTA, NULO, QUEDA, SEM_NOTA, FALTAS


@dataclass(frozen=True)
class Risco:
    nivel: Nivel
    motivos: tuple[Motivo, ...]

    @property
    def rotulo(self) -> str:
        return ROTULOS[self.nivel]


def nivel_da_nota(nota: Numero, p: Parametros) -> Nivel:
    """Faixas semiabertas: ≥ 80 adequado, [70, 80) atenção, [40, 70) moderado, [30, 40) alto, < 30 crítico."""
    critico, alto, moderado, atencao = p.risco_limites
    valor = como_decimal(nota)
    if valor < critico:
        return Nivel.CRITICO
    if valor < alto:
        return Nivel.ALTO
    if valor < moderado:
        return Nivel.MODERADO
    if valor < atencao:
        return Nivel.ATENCAO
    return Nivel.ADEQUADO


def _br(valor: Decimal) -> str:
    """Até 2 casas, como as notas na tela ("48,33"): a média de 3 bimestres pode ser uma dízima."""
    curto = valor.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP).normalize()
    return format(curto, "f").replace(".", ",")


def avaliar(
    notas: Sequence[Numero | None],
    referencia: Numero | None,
    p: Parametros,
    frequencia: SituacaoDeFrequencia | None = None,
    corte: int | None = None,
) -> Risco | None:
    """Risco pelas notas lançadas até o corte (``None`` = sem nota), pela média de referência e pelas faltas.

    ``referencia`` é a MD do boletim (ano completo) ou a média das notas até o corte. Sem nenhuma nota e
    sem faltas preocupantes, não há o que avaliar (``None``). ``corte`` é o último bimestre já fechado:
    uma etapa até ele sem nota é apontada.
    """
    motivos: list[Motivo] = []
    lancadas = [(k, como_decimal(n)) for k, n in enumerate(notas, start=1) if n is not None]
    if referencia is not None:
        media = como_decimal(referencia)
        nivel = nivel_da_nota(media, p)
        motivos.append(Motivo(nivel, f"Média {_br(media)}: {LEITURAS[nivel]}.", tipo="MEDIA"))
    if lancadas:
        etapa, ultima = lancadas[-1]
        nivel = nivel_da_nota(ultima, p)
        if not motivos or nivel > motivos[0].nivel:
            texto = f"Nota do {etapa}º bimestre: {_br(ultima)} ({LEITURAS[nivel]})."
            motivos.append(Motivo(nivel, texto, tipo="ULTIMA_NOTA"))
        if all(n == 0 for _, n in lancadas):
            motivos.append(
                Motivo(
                    Nivel.CRITICO,
                    "Rendimento nulo em todas as etapas lançadas.",
                    "Regimento, Art. 95",
                    "NULO",
                )
            )
        for (k, antes), (_, depois) in zip(lancadas, lancadas[1:], strict=False):
            if antes - depois >= p.risco_queda_pontos:
                motivos.append(
                    Motivo(
                        Nivel.ATENCAO,
                        f"Caiu {_br(antes - depois)} pontos do {k}º para o {k + 1}º bimestre.",
                        tipo="QUEDA",
                    )
                )
    for etapa, nota in enumerate(notas, start=1):
        fechada = etapa <= corte if corte is not None else any(k > etapa for k, _ in lancadas)
        if nota is None and fechada:
            motivos.append(
                Motivo(
                    Nivel.ATENCAO,
                    f"Sem nota no {etapa}º bimestre: verificar se houve reposição da avaliação.",
                    "Regimento, Arts. 59 a 61",
                    "SEM_NOTA",
                )
            )
    if frequencia is not None:
        if frequencia.abaixo_do_minimo:
            motivos.append(
                Motivo(
                    Nivel.CRITICO,
                    f"{frequencia.faltas} faltas: acima do limite de 25% das aulas previstas.",
                    "Regimento, Arts. 77, 94 I e 95",
                    "FALTAS",
                )
            )
        elif frequencia.em_alerta:
            motivos.append(
                Motivo(
                    Nivel.MODERADO,
                    f"{frequencia.faltas} faltas: já usou mais da metade das permitidas "
                    f"(restam {frequencia.faltas_restantes}).",
                    "Regimento, Art. 77",
                    "FALTAS",
                )
            )
    if not motivos:
        return None
    motivos.sort(key=lambda m: m.nivel, reverse=True)
    return Risco(max(m.nivel for m in motivos), tuple(motivos))
