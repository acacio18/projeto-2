"""Peças do PDF: fontes, estilos, página (cabeçalho, rodapé, "página X de Y") e os gráficos.

Os gráficos são desenhados em vetor com a mesma geometria dos da tela (``apps.paineis.graficos``), então
mostram os mesmos números, sem depender de matplotlib. Cores e fonte são as do design system.
"""

import unicodedata
from functools import cache
from pathlib import Path

from reportlab.lib.colors import HexColor, white
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import BaseDocTemplate, Flowable, Frame, PageTemplate, Paragraph

from apps.relatorios.cores import CORES

FONTE, NEGRITO = "OpenSans", "OpenSans-Bold"
PASTA_DAS_FONTES = Path(__file__).resolve().parent / "fontes"
MARGEM = 15 * mm
RODAPE = 16 * mm  # altura da linha do rodapé: o aviso (até 2 linhas) e, embaixo, quem gerou e a página
ULTIMA_LINHA = 5.5 * mm


def cor(nome: str):
    return HexColor(CORES[nome])


@cache
def registrar_fontes() -> frozenset[int]:
    """Registra a Open Sans (OFL, embutida no PDF) e devolve os caracteres que ela tem."""
    pdfmetrics.registerFont(TTFont(FONTE, str(PASTA_DAS_FONTES / "OpenSans-Regular.ttf")))
    pdfmetrics.registerFont(TTFont(NEGRITO, str(PASTA_DAS_FONTES / "OpenSans-Bold.ttf")))
    pdfmetrics.registerFontFamily(FONTE, normal=FONTE, bold=NEGRITO, italic=FONTE, boldItalic=NEGRITO)
    return frozenset(pdfmetrics.getFont(FONTE).face.charToGlyph)


def legivel(texto) -> str:
    """Troca o que a fonte não tem pela letra sem acento ("ć" → "c") ou por "?", para nada sumir."""
    tem = registrar_fontes()
    saida = []
    for letra in str(texto):
        if ord(letra) in tem:
            saida.append(letra)
        elif letra.isspace():
            saida.append(" ")
        else:
            base = unicodedata.normalize("NFKD", letra)[0]
            saida.append(base if ord(base) in tem else "?")
    return "".join(saida)


def p(texto, estilo: ParagraphStyle) -> Paragraph:
    """Parágrafo de texto puro: nada do que vem do boletim é lido como marcação."""
    return Paragraph(escapar(texto), estilo)


def marcado(html: str, estilo: str) -> Paragraph:
    """Parágrafo com marcação nossa; o que vem do boletim já entra por ``escapar``."""
    return Paragraph(html, estilos()[estilo])


def escapar(texto) -> str:
    return legivel(texto).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


@cache
def estilos() -> dict[str, ParagraphStyle]:
    registrar_fontes()
    base = ParagraphStyle(
        "texto", fontName=FONTE, fontSize=9, leading=12.5, textColor=cor("texto"), splitLongWords=1
    )
    celula = ParagraphStyle("celula", base, fontSize=7.5, leading=9.6)
    return {
        "texto": base,
        "nota": ParagraphStyle("nota", base, fontSize=8, leading=11, textColor=cor("texto-secundario")),
        "titulo": ParagraphStyle("titulo", base, fontName=NEGRITO, fontSize=18, leading=22),
        "subtitulo": ParagraphStyle(
            "subtitulo", base, fontSize=11, leading=14, textColor=cor("texto-secundario")
        ),
        "item": ParagraphStyle("item", base, leftIndent=10, spaceAfter=3),
        "secao": ParagraphStyle(
            "secao", base, fontName=NEGRITO, fontSize=12, leading=15, spaceBefore=12, spaceAfter=5
        ),
        "grupo": ParagraphStyle("grupo", base, fontName=NEGRITO, fontSize=9.5, leading=12.5, spaceBefore=6),
        "celula": celula,
        "celula-forte": ParagraphStyle("celula-forte", celula, fontName=NEGRITO),
        "celula-titulo": ParagraphStyle("celula-titulo", celula, fontName=NEGRITO, textColor=white),
        "celula-titulo-numero": ParagraphStyle(
            "celula-titulo-numero", celula, fontName=NEGRITO, textColor=white, alignment=TA_RIGHT
        ),
        "celula-nota": ParagraphStyle("celula-nota", celula, textColor=cor("texto-secundario")),
        "numero": ParagraphStyle("numero", celula, alignment=TA_RIGHT),
        "numero-forte": ParagraphStyle("numero-forte", celula, fontName=NEGRITO, alignment=TA_RIGHT),
    }


# --- Página -----------------------------------------------------------------------------------------


class TelaNumerada(Canvas):
    """Guarda as páginas para escrever "Página X de Y" só no fim, quando se sabe o total."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._paginas = []

    def showPage(self):
        self._paginas.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._paginas)
        for pagina in self._paginas:
            self.__dict__.update(pagina)
            self.setFont(FONTE, 7.5)
            self.setFillColor(cor("texto-secundario"))
            self.drawRightString(
                self._pagesize[0] - MARGEM, ULTIMA_LINHA, f"Página {self._pageNumber} de {total}"
            )
            super().showPage()
        super().save()


class Documento(BaseDocTemplate):
    """A4 com a faixa da marca no alto e, no pé de cada página, o aviso e quem gerou."""

    def __init__(self, destino, *, titulo: str, aviso: str, origem: str, paisagem: bool):
        tamanho = landscape(A4) if paisagem else A4
        super().__init__(
            destino,
            pagesize=tamanho,
            leftMargin=MARGEM,
            rightMargin=MARGEM,
            topMargin=11 * mm,
            bottomMargin=RODAPE + 4 * mm,
            title=titulo,
            author="SUAP V2",
            creator="SUAP V2",
            subject="Relatório de apoio pedagógico",
            lang="pt-BR",
        )
        self.aviso, self.origem = legivel(aviso), legivel(origem)
        quadro = Frame(
            self.leftMargin,
            self.bottomMargin,
            self.width,
            self.height,
            leftPadding=0,
            rightPadding=0,
            topPadding=0,
            bottomPadding=0,
        )
        self.addPageTemplates(PageTemplate(id="pagina", frames=[quadro], onPage=self._moldura))

    def _moldura(self, tela, _):
        largura, altura = self.pagesize
        tela.saveState()
        tela.setFillColor(cor("marca"))
        tela.rect(0, altura - 2.2 * mm, largura, 2.2 * mm, stroke=0, fill=1)
        tela.setFillColor(cor("marca-destaque"))
        tela.rect(0, altura - 2.2 * mm, 12 * mm, 2.2 * mm, stroke=0, fill=1)
        tela.setStrokeColor(cor("borda"))
        tela.setLineWidth(0.6)
        tela.line(MARGEM, RODAPE, largura - MARGEM, RODAPE)
        tela.setFillColor(cor("texto-secundario"))
        tela.setFont(FONTE, 7)
        y = RODAPE - 3.4 * mm
        for linha in simpleSplit(self.aviso, FONTE, 7, largura - 2 * MARGEM)[:2]:
            tela.drawString(MARGEM, y, linha)
            y -= 3 * mm
        tela.setFont(FONTE, 7.5)
        tela.drawString(MARGEM, ULTIMA_LINHA, cortar(self.origem, 7.5, largura * 0.7))
        tela.restoreState()

    def montar(self, partes):
        self.build(partes, canvasmaker=TelaNumerada)


def cortar(texto: str, tamanho: float, largura: float, fonte: str = FONTE) -> str:
    """O texto numa linha só, com reticências se não couber."""
    registrar_fontes()
    if pdfmetrics.stringWidth(texto, fonte, tamanho) <= largura:
        return texto
    while texto and pdfmetrics.stringWidth(texto + "…", fonte, tamanho) > largura:
        texto = texto[:-1]
    return texto.rstrip() + "…"


# --- Gráficos ---------------------------------------------------------------------------------------


class Grafico(Flowable):
    """Base: ocupa a largura dada, com o título em cima e a área do desenho embaixo."""

    ALTURA_DO_TITULO = 16

    def __init__(self, g: dict, largura: float):
        super().__init__()
        self.g, self.width = g, largura
        self.height = self.ALTURA_DO_TITULO + self.altura_do_desenho()

    def wrap(self, *_):
        return self.width, self.height

    def altura_do_desenho(self) -> float:
        raise NotImplementedError

    def draw(self):
        self.texto(0, self.height - 10, self.g["titulo"], tamanho=9, fonte=NEGRITO, cor_="texto")
        self.desenhar()

    def desenhar(self):
        raise NotImplementedError

    def texto(self, x, y, texto, *, tamanho=7, fonte=FONTE, cor_="texto-secundario", alinhar="esquerda"):
        self.canv.setFont(fonte, tamanho)
        self.canv.setFillColor(cor(cor_))
        escrever = {
            "esquerda": self.canv.drawString,
            "centro": self.canv.drawCentredString,
            "direita": self.canv.drawRightString,
        }[alinhar]
        escrever(x, y, legivel(texto))

    def linha(self, x1, y1, x2, y2, *, cor_="borda", espessura=0.5, tracejada=False):
        self.canv.saveState()
        self.canv.setStrokeColor(cor(cor_))
        self.canv.setLineWidth(espessura)
        if tracejada:
            self.canv.setDash(3, 2)
        self.canv.line(x1, y1, x2, y2)
        self.canv.restoreState()

    def barra(self, x, y, largura, altura, cor_):
        self.canv.setFillColor(cor(cor_))
        self.canv.rect(x, y, largura, altura, stroke=0, fill=1)


class Histograma(Grafico):
    AREA = 70

    def altura_do_desenho(self):
        return self.AREA + 34

    def desenhar(self):
        g, base, u = self.g, 22, self.width / 100
        for faixa in g["faixas"]:
            altura = float(faixa["altura"]) * self.AREA / 100
            if faixa["quantidade"]:
                x, largura = float(faixa["x"]) * u, float(faixa["largura"]) * u
                self.barra(x, base, largura, altura, "serie-1")
                self.texto(
                    x + largura / 2,
                    base + altura + 2.5,
                    faixa["quantidade"],
                    alinhar="centro",
                    fonte=NEGRITO,
                    cor_="texto",
                )
        self.linha(0, base, self.width, base, cor_="borda-campo")
        x = g["referencia"] * u
        self.linha(x, base, x, base + self.AREA + 8, cor_="texto-secundario", tracejada=True, espessura=0.8)
        for valor in g["rotulos_x"]:
            alinhar = "esquerda" if valor == 0 else "direita" if valor == 100 else "centro"
            self.texto(valor * u, base - 9, valor, alinhar=alinhar)
        self.texto(
            0, 2, f"Estudantes em cada faixa de 10 pontos ({g['n']} com nota). Tracejado: {g['referencia']}."
        )


class Segmentos(Grafico):
    LINHA = 13

    def altura_do_desenho(self):
        return 26 + self.LINHA * len(self.g["partes"])

    def desenhar(self):
        g, u = self.g, self.width / 100
        y = self.height - self.ALTURA_DO_TITULO - 18
        for parte in g["partes"]:
            if parte["quantidade"]:
                self.barra(float(parte["x"]) * u, y, float(parte["largura"]) * u, 14, parte["classe"])
        if not g["total"]:
            self.texto(0, y + 4, "Ainda não há notas.")
        y -= 16
        for parte in g["partes"]:
            self.barra(0, y, 7, 7, parte["classe"])
            self.texto(11, y + 0.5, parte["rotulo"], tamanho=8, cor_="texto")
            self.texto(self.width * 0.36, y + 0.5, parte["detalhe"], tamanho=8)
            self.texto(
                self.width * 0.8, y + 0.5, parte["quantidade"], tamanho=8, fonte=NEGRITO, cor_="texto",
                alinhar="direita",
            )  # fmt: skip
            percentual = parte["percentual"]
            self.texto(
                self.width, y + 0.5, percentual if percentual == "–" else f"{percentual}%", tamanho=8,
                alinhar="direita",
            )  # fmt: skip
            y -= self.LINHA


class Linhas(Grafico):
    AREA = 70
    ESQUERDA = 20

    def altura_do_desenho(self):
        return self.AREA + 34

    def desenhar(self):
        g, base = self.g, 24
        u, v = (self.width - self.ESQUERDA) / 100, self.AREA / 100
        for valor in (0, 50, 100):
            y = base + valor * v
            self.linha(self.ESQUERDA, y, self.width, y)
            self.texto(self.ESQUERDA - 4, y - 2.5, valor, alinhar="direita")
        y = base + g["referencia"] * v
        self.linha(self.ESQUERDA, y, self.width, y, cor_="texto-secundario", tracejada=True, espessura=0.8)
        self.texto(self.ESQUERDA - 4, y - 2.5, g["referencia"], alinhar="direita", fonte=NEGRITO)
        for serie in reversed(g["series"]):  # a 1ª por cima
            self._serie(serie, u, v, base)
        self._valores(u, v, base)
        passo = 100 / len(g["rotulos_x"])
        for i, rotulo in enumerate(g["rotulos_x"]):
            self.texto(self.ESQUERDA + (i + 0.5) * passo * u, base - 10, rotulo, alinhar="centro")
        self._legenda()

    def _ponto(self, x, y, u, v, base):
        return self.ESQUERDA + float(x) * u, base + (100 - float(y)) * v

    def _valores(self, u, v, base):
        """Só a 1ª série leva os números; embaixo do ponto quando a outra passa por cima dele."""
        principal, *outras = self.g["series"]
        alturas = {m["x"]: float(m["y"]) for serie in outras for m in serie["pontos"]}
        for marca in principal["pontos"]:
            x, y = self._ponto(marca["x"], marca["y"], u, v, base)
            embaixo = float(marca["y"]) > alturas.get(marca["x"], 100)  # no SVG, y cresce para baixo
            y += -10.5 if embaixo else 5
            meia = pdfmetrics.stringWidth(marca["valor"], NEGRITO, 7) / 2 + 1
            self.canv.setFillColor(white)
            self.canv.rect(x - meia, y - 1.2, 2 * meia, 7.4, stroke=0, fill=1)
            self.texto(x, y, marca["valor"], alinhar="centro", fonte=NEGRITO, cor_="texto")

    def _serie(self, serie, u, v, base):
        cor_ = f"serie-{serie['classe']}"

        self.canv.saveState()
        self.canv.setStrokeColor(cor(cor_))
        self.canv.setLineWidth(1.6)
        self.canv.setLineJoin(1)
        if serie["classe"] != "1":
            self.canv.setDash(5, 2)  # a cor não é o único sinal (impressão em preto e branco)
        for trecho in filter(None, serie["caminho"].split("M ")):
            caminho = self.canv.beginPath()
            for i, par in enumerate(trecho.strip().split(" L ")):
                (caminho.moveTo if i == 0 else caminho.lineTo)(*self._ponto(*par.split(), u, v, base))
            self.canv.drawPath(caminho)
        self.canv.restoreState()
        for marca in serie["pontos"]:
            x, y = self._ponto(marca["x"], marca["y"], u, v, base)
            self.canv.setStrokeColor(white)
            self.canv.setFillColor(cor(cor_))
            self.canv.circle(x, y, 2.8, stroke=1, fill=1)

    def _legenda(self):
        x = self.ESQUERDA
        for serie in self.g["series"]:
            tracejada = serie["classe"] != "1"
            self.linha(
                x, 4.5, x + 14, 4.5, cor_=f"serie-{serie['classe']}", espessura=1.6, tracejada=tracejada
            )
            self.texto(x + 18, 2, serie["rotulo"], tamanho=7.5)
            x += 30 + pdfmetrics.stringWidth(legivel(serie["rotulo"]), FONTE, 7.5)


class Caixas(Grafico):
    LINHA = 17
    ESQUERDA = 38

    def altura_do_desenho(self):
        return self.LINHA * len(self.g["linhas"]) + 32

    def desenhar(self):
        g, base = self.g, 24
        u = (self.width - self.ESQUERDA) / 100
        topo = base + self.LINHA * len(g["linhas"])

        def x(valor):
            return self.ESQUERDA + float(valor) * u

        for valor in range(0, 101, 20):
            alinhar = "direita" if valor == 100 else "centro"
            self.texto(x(valor), base - 10, valor, alinhar=alinhar)
            self.linha(x(valor), base, x(valor), topo)
        self.linha(
            x(g["referencia"]), base, x(g["referencia"]), topo, cor_="texto-secundario", tracejada=True,
            espessura=0.8,
        )  # fmt: skip
        for i, linha in enumerate(g["linhas"], start=1):
            meio = topo - self.LINHA * (i - 0.5)
            self.texto(0, meio - 2.5, linha["rotulo"], tamanho=7.5, cor_="texto")
            caixa = linha["caixa"]
            if caixa is None:
                self.texto(x(2), meio - 2.5, "sem notas")
                continue
            self.linha(x(caixa["minimo"]), meio, x(caixa["maximo"]), meio, cor_="serie-1", espessura=1)
            for ponta in ("minimo", "maximo"):
                self.linha(x(caixa[ponta]), meio - 3, x(caixa[ponta]), meio + 3, cor_="serie-1", espessura=1)
            self.canv.setFillColor(cor("sucesso-fundo"))
            self.canv.setStrokeColor(cor("serie-1"))
            self.canv.setLineWidth(1)
            self.canv.rect(x(caixa["q1"]), meio - 5, float(caixa["largura"]) * u, 10, stroke=1, fill=1)
            self.linha(
                x(caixa["mediana"]), meio - 5, x(caixa["mediana"]), meio + 5, cor_="texto", espessura=1.8
            )
        self.texto(0, 2, "Caixa: metade central. Traço: mediana. Pontas: mínima e máxima.")


class Barras(Grafico):
    LINHA = 14

    def altura_do_desenho(self):
        return self.LINHA * len(self.g["linhas"]) + 14

    def desenhar(self):
        g = self.g
        esquerda, direita = self.width * 0.4, 30
        u = (self.width - esquerda - direita) / 100
        base = 12
        topo = base + self.LINHA * len(g["linhas"])
        for i, linha in enumerate(g["linhas"], start=1):
            y = topo - self.LINHA * i + 3
            self.texto(0, y + 1, cortar(legivel(linha["rotulo"]), 8, esquerda - 6), tamanho=8, cor_="texto")
            self.barra(esquerda, y, 100 * u, 8, "superficie-alternativa")
            if linha["largura"] is not None:
                self.barra(esquerda, y, float(linha["largura"]) * u, 8, "serie-1")
            self.texto(
                self.width, y + 1, linha["valor_formatado"], tamanho=8, fonte=NEGRITO, cor_="texto",
                alinhar="direita",
            )  # fmt: skip
        x = esquerda + g["referencia"] * u
        self.linha(x, base, x, topo, cor_="texto-secundario", tracejada=True, espessura=0.8)
        self.texto(x, 2, g["referencia"], alinhar="centro")


class TextoEmPe(Flowable):
    """Nome da disciplina na vertical, para caber no cabeçalho do mapa da turma."""

    def __init__(self, texto: str, altura: float):
        super().__init__()
        self.texto = cortar(legivel(texto), 7.5, altura - 4, NEGRITO)
        self.width, self.height = 9, altura

    def wrap(self, *_):
        return self.width, self.height

    def draw(self):
        self.canv.saveState()
        self.canv.setFillColor(white)
        self.canv.setFont(NEGRITO, 7.5)
        self.canv.rotate(90)
        self.canv.drawString(2, -7, self.texto)
        self.canv.restoreState()
