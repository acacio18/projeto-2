"""Geometria dos gráficos dos painéis (E6), desenhados em SVG no servidor, sem JavaScript.

Cada função devolve um dicionário pronto para um modelo em ``templates/parciais/graficos/``. As marcas
ficam num SVG que estica com a largura da tela (``preserveAspectRatio="none"``, traços que não engrossam);
os textos (eixos, rótulos e valores) ficam em HTML, para manter o tamanho de letra em qualquer tela.
Todo gráfico tem a tabela com os mesmos números logo abaixo (acessibilidade e conferência).

Escalas: a nota vai de 0 a 100, que é a própria coordenada do desenho; contagens usam um máximo
"redondo" (5, 10, 20...). Tipos de gráfico pela skill UI/UX Pro Max (domínio ``chart``): distribuição →
histograma e boxplot; comparação → barras ordenadas; evolução → linha; partes de um todo → barra
segmentada (a skill desaconselha pizza e rosca por acessibilidade).
"""

from decimal import Decimal

from apps.analytics.apresentacao import numero

NOTA_MAXIMA = 100
LARGURA_DA_FAIXA_DO_HISTOGRAMA = 10
FOLGA_ENTRE_MARCAS = Decimal("1.2")  # espaço entre colunas e entre segmentos (em % da largura)


def _decimal(valor) -> Decimal | None:
    return None if valor is None else Decimal(valor)


def _svg(valor) -> str:
    """Coordenada com 2 casas (o SVG não precisa de mais)."""
    return format(Decimal(valor).quantize(Decimal("0.01")), "f")


def maximo_redondo(maior: int) -> int:
    """O menor de 5, 10, 20, 25, 50, 100, 200... que não fique abaixo de ``maior``."""
    escala = 1
    while True:
        for passo in (5, 10, 20, 25, 50):
            if passo * escala >= max(maior, 1):
                return passo * escala
        escala *= 10


def histograma(valores, *, referencia: int, titulo: str) -> dict:
    """Quantos alunos em cada faixa de 10 pontos (0 a menos de 10, ..., 90 a 100, que inclui o 100)."""
    presentes = [Decimal(v) for v in valores if v is not None]
    faixas = []
    for inicio in range(0, NOTA_MAXIMA, LARGURA_DA_FAIXA_DO_HISTOGRAMA):
        fim = inicio + LARGURA_DA_FAIXA_DO_HISTOGRAMA
        ultima = fim == NOTA_MAXIMA
        quantidade = sum(inicio <= v < fim or (ultima and v == fim) for v in presentes)
        faixas.append({"inicio": inicio, "fim": fim, "quantidade": quantidade, "ultima": ultima})
    teto = maximo_redondo(max(f["quantidade"] for f in faixas))
    largura = Decimal(LARGURA_DA_FAIXA_DO_HISTOGRAMA) - FOLGA_ENTRE_MARCAS
    for f in faixas:
        altura = Decimal(f["quantidade"]) * NOTA_MAXIMA / teto
        f |= {
            "x": _svg(Decimal(f["inicio"]) + FOLGA_ENTRE_MARCAS / 2),
            "largura": _svg(largura),
            "y": _svg(NOTA_MAXIMA - altura),
            "altura": _svg(altura),
            "rotulo": f"{f['inicio']} a {f['fim']}"
            if f["ultima"]
            else f"{f['inicio']} a menos de {f['fim']}",
        }
    return {
        "titulo": titulo,
        "faixas": faixas,
        "n": len(presentes),
        "teto": teto,
        "marcas": [teto, teto // 2 if teto % 2 == 0 else None, 0],
        "referencia": referencia,
        "rotulos_x": list(range(0, NOTA_MAXIMA + 1, 20)),
    }


def barras(itens, *, referencia: int | None, titulo: str, ordenar: bool = True) -> dict:
    """Barras horizontais de 0 a 100. ``itens``: dicionários com ``rotulo`` e ``valor`` (e o que mais
    o modelo usar, como ``href``). Sem valor, a linha aparece com "–" e sem barra."""
    linhas = [dict(item) for item in itens]
    if ordenar:
        linhas.sort(key=lambda i: (i["valor"] is None, -(_decimal(i["valor"]) or 0), str(i["rotulo"])))
    for linha in linhas:
        valor = _decimal(linha["valor"])
        linha |= {
            "largura": None if valor is None else _svg(min(max(valor, 0), NOTA_MAXIMA)),
            "valor_formatado": numero(valor),
            "abaixo": referencia is not None and valor is not None and valor < referencia,
        }
    return {"titulo": titulo, "linhas": linhas, "referencia": referencia}


def segmentos(partes, *, titulo: str) -> dict:
    """Uma barra que é o todo, dividida nas partes (``rotulo``, ``quantidade``, ``classe``)."""
    partes = [dict(p) for p in partes]
    total = sum(p["quantidade"] for p in partes)
    x = Decimal(0)
    visiveis = [p for p in partes if p["quantidade"]]
    folga_total = FOLGA_ENTRE_MARCAS * max(len(visiveis) - 1, 0)
    for parte in partes:
        fracao = Decimal(parte["quantidade"]) / total if total else Decimal(0)
        largura = fracao * (NOTA_MAXIMA - folga_total)
        parte |= {
            "x": _svg(x),
            "largura": _svg(largura),
            "percentual": numero(fracao * 100, "-1") if total else "–",
        }
        if parte["quantidade"]:
            x += largura + FOLGA_ENTRE_MARCAS
    return {"titulo": titulo, "partes": partes, "total": total}


def linhas(series, rotulos_x, *, referencia: int | None, titulo: str) -> dict:
    """Linhas de 0 a 100 sobre categorias igualmente espaçadas (bimestres, anos). ``series``: dicionários
    com ``rotulo``, ``valores`` (um por categoria, ``None`` quando falta) e ``classe`` (cor da série)."""
    quantos = len(rotulos_x)
    centros = [Decimal(NOTA_MAXIMA) * (2 * i + 1) / (2 * quantos) for i in range(quantos)]
    saida = []
    for serie in series:
        pontos, trechos, atual = [], [], []
        for x, valor in zip(centros, serie["valores"], strict=True):
            valor = _decimal(valor)
            if valor is None:
                if atual:
                    trechos.append(atual)
                atual = []
                continue
            ponto = {"x": _svg(x), "y": _svg(NOTA_MAXIMA - valor), "valor": numero(valor)}
            pontos.append(ponto)
            atual.append(ponto)
        if atual:
            trechos.append(atual)
        caminho = " ".join("M " + " L ".join(f"{p['x']} {p['y']}" for p in trecho) for trecho in trechos)
        saida.append(
            dict(serie)
            | {
                "pontos": pontos,
                "caminho": caminho,
                "valores_formatados": [numero(_decimal(v)) for v in serie["valores"]],
            }
        )
    return {
        "titulo": titulo,
        "series": saida,
        "rotulos_x": rotulos_x,
        "referencia": referencia,
        "y_referencia": None if referencia is None else _svg(NOTA_MAXIMA - referencia),
        "legenda": len(saida) > 1,
    }


def caixa(resumo: dict) -> dict | None:
    """Boxplot de um resumo estatístico (mínimo, quartis, mediana, máximo), na escala de 0 a 100."""
    if not resumo.get("n"):
        return None
    valores = {chave: Decimal(resumo[chave]) for chave in ("minimo", "q1", "mediana", "q3", "maximo")}
    return {chave: _svg(valor) for chave, valor in valores.items()} | {
        "largura": _svg(valores["q3"] - valores["q1"]),
        "descricao": f"Mínima {numero(valores['minimo'])}, 1º quartil {numero(valores['q1'])}, "
        f"mediana {numero(valores['mediana'])}, 3º quartil {numero(valores['q3'])}, "
        f"máxima {numero(valores['maximo'])}",
        "formatados": {chave: numero(valor) for chave, valor in valores.items()},
    }


def caixas(itens, *, referencia: int, titulo: str) -> dict:
    """Vários boxplots, um por linha (``rotulo`` e ``resumo``)."""
    return {
        "titulo": titulo,
        "linhas": [{"rotulo": i["rotulo"], "caixa": caixa(i["resumo"])} for i in itens],
        "referencia": referencia,
    }
