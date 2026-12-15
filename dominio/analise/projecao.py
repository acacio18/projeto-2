"""Projeção determinística do resultado anual (ID 25, camada a do plano). Estimativa, com a conta à mostra.

Com as notas lançadas até agora, diz quanto o estudante precisa nos bimestres que faltam para a média
anual chegar a 70 (Arts. 55 e 88) e, se nem a nota máxima basta, que o resultado dependerá da Avaliação
Final (Arts. 89 a 91 e Anexo 01). Uma etapa já passada sem nota conta como "ainda por fazer", porque a
avaliação pode ser reposta (Arts. 59 a 61).
"""

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

from dominio.regras.medias import Numero, como_decimal, nota_minima_na_avaliacao_final
from dominio.regras.parametros import Parametros


class Caso(StrEnum):
    GARANTIDA = "GARANTIDA"  # a média 70 já está garantida
    ALCANCAVEL = "ALCANCAVEL"  # dá para chegar a 70 nos bimestres que faltam
    DEPENDE_DA_AF = "DEPENDE_DA_AF"  # nem com 100 nos que faltam: vai depender da Avaliação Final


@dataclass(frozen=True)
class Projecao:
    caso: Caso
    lancadas: int
    restantes: int
    media_atual: Decimal
    media_necessaria: Decimal  # nos bimestres restantes, para MA = 70
    media_anual_maxima: Decimal  # com nota máxima em todos os restantes
    af_se_mantiver: int | None  # nota mínima na AF se a média atual se mantiver abaixo de 70
    texto: str


def _br(valor: Decimal) -> str:
    texto = format(valor.quantize(Decimal("0.01")).normalize(), "f")
    return texto.replace(".", ",")


def projetar(notas: Sequence[Numero | None], p: Parametros) -> Projecao | None:
    """``None`` quando não há nota lançada ou quando o ano já está completo (a situação da E4 já diz tudo)."""
    lancadas = [como_decimal(n) for n in notas if n is not None]
    restantes = p.numero_de_bimestres - len(lancadas)
    if not lancadas or restantes <= 0:
        return None
    soma = sum(lancadas, Decimal(0))
    media_atual = soma / len(lancadas)
    alvo = Decimal(p.media_aprovacao * p.numero_de_bimestres)
    necessaria = (alvo - soma) / restantes
    maxima = (soma + p.nota_maxima * restantes) / p.numero_de_bimestres
    af = None if media_atual >= p.media_aprovacao else nota_minima_na_avaliacao_final(media_atual, p)
    faltam = "no bimestre restante" if restantes == 1 else f"nos {restantes} bimestres restantes"
    if necessaria <= p.nota_minima:
        caso = Caso.GARANTIDA
        texto = f"A média anual 70 já está garantida, mesmo com nota zero {faltam}."
    elif necessaria <= p.nota_maxima:
        caso = Caso.ALCANCAVEL
        texto = f"Precisa de média {_br(necessaria)} {faltam} para a média anual chegar a 70."
        if media_atual >= necessaria:
            texto += f" No ritmo atual (média {_br(media_atual)}), chega lá."
        elif af is not None:
            texto += (
                f" Se mantiver a média atual ({_br(media_atual)}), vai precisar de {af} na Avaliação Final."
            )
        else:
            texto += " Se mantiver a média atual, nem a nota máxima na Avaliação Final bastaria."
    else:
        caso = Caso.DEPENDE_DA_AF
        texto = (
            f"Mesmo com {p.nota_maxima} {faltam}, a média anual fica em {_br(maxima)}, abaixo de 70: "
            "o resultado vai depender da Avaliação Final."
        )
        texto += (
            f" Com a média atual, precisaria de {af} nela."
            if af is not None
            else " Com a média atual, nem a nota máxima nela bastaria: a situação iria ao Conselho de Classe."
        )
    return Projecao(caso, len(lancadas), restantes, media_atual, necessaria, maxima, af, texto)
