"""Modelo estatístico opcional de projeção (ID 25, camada b do plano). **Desligado por padrão.**

Regressão logística que estima a chance de a média da disciplina ficar abaixo de 70 a partir do que se
sabe num bimestre de corte. É treinada com anos anteriores (boletins completos) e só é mostrada quando:

- há pelo menos 2 anos letivos de histórico e ``MINIMO_DE_EXEMPLOS`` alunos, com os dois desfechos;
- a validação temporal (treina nos anos antigos e testa no mais recente) alcança AUC ≥ ``AUC_MINIMA``.

Variáveis: média até o corte, nota do último bimestre lançado e proporção de faltas sobre as aulas dadas.
As métricas (AUC, Brier, sensibilidade, especificidade) acompanham o resultado, como pede o TCC (§5.5).
"""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

MINIMO_DE_EXEMPLOS = 30
MINIMO_DE_ANOS = 2
AUC_MINIMA = 0.7


@dataclass(frozen=True)
class Exemplo:
    ano: int
    media_ate_o_corte: float
    ultima_nota: float
    proporcao_de_faltas: float
    abaixo_de_70: bool  # desfecho: MD final < 70

    @property
    def variaveis(self) -> list[float]:
        return [self.media_ate_o_corte / 100, self.ultima_nota / 100, self.proporcao_de_faltas]


@dataclass(frozen=True)
class Modelo:
    pesos: tuple[float, ...]  # intercepto primeiro

    def probabilidade(self, variaveis: Sequence[float]) -> float:
        z = self.pesos[0] + sum(p * x for p, x in zip(self.pesos[1:], variaveis, strict=True))
        return float(1 / (1 + np.exp(-z)))


@dataclass(frozen=True)
class Metricas:
    n: int
    auc: float | None
    brier: float
    sensibilidade: float | None
    especificidade: float | None


def treinar(exemplos: Sequence[Exemplo], *, regularizacao: float = 0.1, iteracoes: int = 50) -> Modelo:
    """Mínimos quadrados reponderados (Newton) com penalidade L2 pequena, que evita pesos infinitos."""
    x = np.array([[1.0, *e.variaveis] for e in exemplos])
    y = np.array([1.0 if e.abaixo_de_70 else 0.0 for e in exemplos])
    pesos = np.zeros(x.shape[1])
    penalidade = regularizacao * np.eye(x.shape[1])
    penalidade[0, 0] = 0.0  # o intercepto não é penalizado
    for _ in range(iteracoes):
        p = 1 / (1 + np.exp(-x @ pesos))
        gradiente = x.T @ (p - y) + penalidade @ pesos
        hessiana = x.T @ (x * (p * (1 - p))[:, None]) + penalidade
        passo = np.linalg.solve(hessiana, gradiente)
        pesos -= passo
        if np.max(np.abs(passo)) < 1e-8:
            break
    return Modelo(tuple(float(w) for w in pesos))


def auc(desfechos: Sequence[bool], probabilidades: Sequence[float]) -> float | None:
    """Área sob a curva ROC pela estatística de Mann-Whitney (empates contam meio)."""
    positivos = [p for d, p in zip(desfechos, probabilidades, strict=True) if d]
    negativos = [p for d, p in zip(desfechos, probabilidades, strict=True) if not d]
    if not positivos or not negativos:
        return None
    vitorias = sum((p > n) + 0.5 * (p == n) for p in positivos for n in negativos)
    return vitorias / (len(positivos) * len(negativos))


def avaliar(modelo: Modelo, exemplos: Sequence[Exemplo], limiar: float = 0.5) -> Metricas:
    desfechos = [e.abaixo_de_70 for e in exemplos]
    probabilidades = [modelo.probabilidade(e.variaveis) for e in exemplos]
    brier = sum((p - d) ** 2 for p, d in zip(probabilidades, desfechos, strict=True)) / len(exemplos)
    verdadeiros_pos = sum(d and p >= limiar for d, p in zip(desfechos, probabilidades, strict=True))
    verdadeiros_neg = sum(not d and p < limiar for d, p in zip(desfechos, probabilidades, strict=True))
    positivos, negativos = sum(desfechos), len(desfechos) - sum(desfechos)
    return Metricas(
        n=len(exemplos),
        auc=auc(desfechos, probabilidades),
        brier=brier,
        sensibilidade=verdadeiros_pos / positivos if positivos else None,
        especificidade=verdadeiros_neg / negativos if negativos else None,
    )


@dataclass(frozen=True)
class ModeloValidado:
    modelo: Modelo
    metricas: Metricas  # no ano mais recente, que o treino não viu
    anos_de_treino: tuple[int, ...]
    ano_de_teste: int


def treinar_e_validar(exemplos: Sequence[Exemplo]) -> ModeloValidado | None:
    """Valida no ano mais recente e, se o modelo for bom o bastante, retreina com todos os anos."""
    anos = sorted({e.ano for e in exemplos})
    desfechos = {e.abaixo_de_70 for e in exemplos}
    if len(anos) < MINIMO_DE_ANOS or len(exemplos) < MINIMO_DE_EXEMPLOS or len(desfechos) < 2:
        return None
    treino = [e for e in exemplos if e.ano != anos[-1]]
    teste = [e for e in exemplos if e.ano == anos[-1]]
    if len({e.abaixo_de_70 for e in treino}) < 2:
        return None
    metricas = avaliar(treinar(treino), teste)
    if metricas.auc is None or metricas.auc < AUC_MINIMA:
        return None
    return ModeloValidado(treinar(exemplos), metricas, tuple(anos[:-1]), anos[-1])
