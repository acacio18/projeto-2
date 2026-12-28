"""Verificações das cores dos gráficos (as mesmas contas do validador da skill de visualização de dados).

Distância de cor em OKLab ×100; daltonismo simulado por Machado, Oliveira e Fernandes (2009), severidade
1,0; contraste pela fórmula do WCAG. Usado por ``tests/paineis/test_paleta_graficos.py``.
"""

import math

FAIXA_DE_LUMINOSIDADE = {"claro": (0.43, 0.78), "escuro": (0.48, 0.70)}  # OKLCH L das séries
CROMA_MINIMO = 0.10
DALTONISMO_ALVO, DALTONISMO_PISO = 8.0, 6.0  # ΔE entre vizinhos, pior caso entre protan e deutan
VISAO_NORMAL_PISO = 15.0
CONTRASTE_MINIMO = 3.0

MACHADO = {
    "protan": (
        (0.152286, 1.052583, -0.204868),
        (0.114503, 0.786281, 0.099216),
        (-0.003882, -0.048116, 1.051998),
    ),
    "deutan": (
        (0.367322, 0.860646, -0.227968),
        (0.280085, 0.672501, 0.047413),
        (-0.011820, 0.042940, 0.968881),
    ),
}


def _linear(hexa: str) -> tuple[float, float, float]:
    hexa = hexa.lstrip("#")
    canais = [int(hexa[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in canais)


def _oklab(rgb) -> tuple[float, float, float]:
    r, g, b = rgb
    l_ = math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b)
    m_ = math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b)
    s_ = math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)
    return (
        0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_,
        1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_,
        0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_,
    )


def _simular(hexa: str, tipo: str):
    r, g, b = _linear(hexa)
    return tuple(max(0.0, min(1.0, m[0] * r + m[1] * g + m[2] * b)) for m in MACHADO[tipo])


def luminosidade(hexa: str) -> float:
    return _oklab(_linear(hexa))[0]


def croma(hexa: str) -> float:
    _, a, b = _oklab(_linear(hexa))
    return math.hypot(a, b)


def distancia(c1: str, c2: str, tipo: str | None = None) -> float:
    a = _oklab(_simular(c1, tipo) if tipo else _linear(c1))
    b = _oklab(_simular(c2, tipo) if tipo else _linear(c2))
    return 100 * math.dist(a, b)


def contraste(c1: str, c2: str) -> float:
    def lum(hexa):
        r, g, b = _linear(hexa)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    alto, baixo = sorted((lum(c1), lum(c2)), reverse=True)
    return (alto + 0.05) / (baixo + 0.05)


def problemas_das_series(cores: list[str], *, modo: str, superficie: str) -> list[str]:
    """Paleta categórica (uma cor por série): o que falha, em texto (lista vazia = passa)."""
    baixo, alto = FAIXA_DE_LUMINOSIDADE[modo]
    falhas = [
        f"{c}: luminosidade {luminosidade(c):.3f} fora de {baixo}–{alto}"
        for c in cores
        if not baixo <= luminosidade(c) <= alto
    ]
    falhas += [
        f"{c}: croma {croma(c):.3f} abaixo de {CROMA_MINIMO}" for c in cores if croma(c) < CROMA_MINIMO
    ]
    for c1, c2 in zip(cores, cores[1:], strict=False):
        pior = min(distancia(c1, c2, "protan"), distancia(c1, c2, "deutan"))
        if pior < DALTONISMO_PISO:
            falhas.append(f"{c1}↔{c2}: ΔE {pior:.1f} com daltonismo (piso {DALTONISMO_PISO})")
        if distancia(c1, c2) < VISAO_NORMAL_PISO:
            falhas.append(
                f"{c1}↔{c2}: ΔE {distancia(c1, c2):.1f} com visão normal (piso {VISAO_NORMAL_PISO})"
            )
    falhas += [
        f"{c}: contraste {contraste(c, superficie):.2f} com a superfície"
        for c in cores
        if contraste(c, superficie) < CONTRASTE_MINIMO
    ]
    return falhas
