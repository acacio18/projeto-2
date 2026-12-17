"""Carômetro simulado no formato do SUAP, com avatares desenhados pelo programa (nenhuma foto real).

Formato copiado do carômetro do SUAP: A4 em pé, grade de 5 colunas por 4 linhas, em cada célula a foto
(3 × 4), a matrícula de 12 dígitos em negrito e o nome em letra menor; sem foto, uma silhueta cinza.

Os alunos são os do boletim de exemplo (as mesmas matrículas dos boletins simulados), mais dois que não
estão nos boletins, e três aparecem com a silhueta de "sem foto". Os rostos são desenhos gerados aqui,
sem direito de imagem de ninguém: cada matrícula gera sempre o mesmo avatar.

Uso:
    .venv\\Scripts\\python -m tests.apoio.carometro_simulado --saida docs\\referencias\\carometros\\simulados
"""

import argparse
import io
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

from tests.apoio.boletins import carregar_gabarito

LARGURA_FOTO, ALTURA_FOTO = 225, 300  # pixels do avatar (3 × 4)
COLUNAS, LINHAS = 5, 4
ESQUERDA, TOPO = 30, 32  # pontos
LARGURA_CELULA, ALTURA_CELULA = 107, 171
FOTO_PT = (90, 120)
EXTRAS = [("202327621050", "Clara Monteiro Azevedo"), ("202327621051", "Davi Nogueira Prado")]
SEM_FOTO = {"202027621030", "202127621003", "202327621051"}  # silhueta, como no SUAP

PELES = [(255, 224, 196), (241, 194, 158), (224, 172, 125), (198, 134, 90), (160, 102, 64), (112, 72, 46)]
CABELOS = [(30, 24, 20), (58, 40, 28), (92, 62, 38), (140, 96, 56), (122, 52, 32), (205, 165, 98)]
VERDE_IF, BRANCO = (47, 158, 65), (246, 246, 244)


def alunos() -> list[tuple[str, str]]:
    """(matrícula, nome) em ordem alfabética, como o SUAP organiza o carômetro."""
    lista = [(a["matricula"], a["nome"]) for a in carregar_gabarito()["alunos"]] + EXTRAS
    return sorted(lista, key=lambda a: a[1])


def silhueta() -> Image.Image:
    imagem = Image.new("RGB", (LARGURA_FOTO, ALTURA_FOTO), (226, 226, 226))
    d = ImageDraw.Draw(imagem)
    d.ellipse((62, 62, 162, 172), fill=(165, 165, 165))
    d.rounded_rectangle((22, 190, 202, 330), radius=70, fill=(165, 165, 165))
    return imagem


def avatar(semente: str) -> Image.Image:
    """Rosto em estilo de desenho, com uniforme verde e branco. A mesma semente dá sempre o mesmo rosto."""
    rng = random.Random(semente)  # nosec B311 - desenho de teste, não é segurança
    w, h = LARGURA_FOTO, ALTURA_FOTO
    imagem = Image.new("RGB", (w, h), (236, 234, 228))
    d = ImageDraw.Draw(imagem)
    d.rectangle((0, int(h * 0.62), w, int(h * 0.64)), fill=(190, 190, 186))  # faixa da parede, como nas fotos
    pele, cabelo = rng.choice(PELES), rng.choice(CABELOS)
    estilo = rng.choice(["curto", "longo", "cacheado", "coque", "raspado", "longo"])
    cx, cy, rx, ry = w // 2, 128, 52, 64

    if estilo == "longo":  # cabelo atrás da cabeça, até os ombros
        d.rounded_rectangle((cx - rx - 12, cy - 40, cx + rx + 12, cy + 110), radius=40, fill=cabelo)
    if estilo == "cacheado":
        for _ in range(26):
            ang_x, ang_y = rng.uniform(-1, 1), rng.uniform(-1.1, 0.4)
            px, py = cx + ang_x * (rx + 8), cy + ang_y * (ry + 6)
            r = rng.randint(16, 24)
            d.ellipse((px - r, py - r, px + r, py + r), fill=cabelo)

    # uniforme: polo branca com mangas, gola e listra verdes
    d.rounded_rectangle((18, 228, w - 18, h + 40), radius=48, fill=BRANCO)
    d.pieslice((-10, 232, 70, 340), 180, 300, fill=VERDE_IF)
    d.pieslice((w - 70, 232, w + 10, 340), 240, 360, fill=VERDE_IF)
    d.rectangle((cx - 5, 238, cx + 5, h), fill=VERDE_IF)
    d.rectangle((cx + 28, 262, cx + 44, 270), fill=VERDE_IF)  # emblema no peito
    d.rectangle((cx - 20, 206, cx + 20, 240), fill=pele)  # pescoço
    d.polygon(
        [(cx - 34, 232), (cx, 262), (cx + 34, 232), (cx + 22, 226), (cx, 244), (cx - 22, 226)], fill=VERDE_IF
    )

    d.ellipse((cx - rx - 8, cy - 4, cx - rx + 12, cy + 26), fill=pele)  # orelhas
    d.ellipse((cx + rx - 12, cy - 4, cx + rx + 8, cy + 26), fill=pele)
    d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=pele)  # rosto

    if estilo in {"curto", "longo", "coque"}:
        d.chord((cx - rx - 4, cy - ry - 8, cx + rx + 4, cy + 18), 180, 360, fill=cabelo)
        d.ellipse((cx - rx + 2, cy - ry + 6, cx + 6, cy - ry + 40), fill=cabelo)  # franja
    elif estilo == "raspado":
        d.chord((cx - rx, cy - ry - 2, cx + rx, cy + 4), 180, 360, fill=cabelo)
    if estilo == "coque":
        d.ellipse((cx - 22, cy - ry - 40, cx + 22, cy - ry + 4), fill=cabelo)

    olho_y = cy + 6
    for lado in (-1, 1):
        ox = cx + lado * 20
        d.ellipse((ox - 9, olho_y - 7, ox + 9, olho_y + 7), fill=(255, 255, 255))
        d.ellipse((ox - 5, olho_y - 6, ox + 5, olho_y + 5), fill=(52, 38, 30))
        d.ellipse((ox - 1, olho_y - 4, ox + 2, olho_y - 1), fill=(255, 255, 255))
        d.arc(
            (ox - 12, olho_y - 22, ox + 12, olho_y - 6),
            200,
            340,
            fill=tuple(max(0, c - 20) for c in cabelo),
            width=4,
        )
    d.arc(
        (cx - 6, cy + 14, cx + 6, cy + 30), 20, 160, fill=tuple(max(0, c - 40) for c in pele), width=3
    )  # nariz
    largura_sorriso = rng.randint(14, 22)
    d.arc(
        (cx - largura_sorriso, cy + 26, cx + largura_sorriso, cy + 48), 20, 160, fill=(150, 60, 60), width=4
    )
    if rng.random() < 0.3:  # óculos
        for lado in (-1, 1):
            ox = cx + lado * 20
            d.rounded_rectangle(
                (ox - 15, olho_y - 12, ox + 15, olho_y + 12), radius=6, outline=(40, 40, 40), width=3
            )
        d.line((cx - 5, olho_y - 2, cx + 5, olho_y - 2), fill=(40, 40, 40), width=3)
    return imagem


def _png(imagem: Image.Image) -> ImageReader:
    saida = io.BytesIO()
    imagem.save(saida, "PNG")
    saida.seek(0)
    return ImageReader(saida)


def _linhas_do_nome(nome: str, largura: float) -> list[str]:
    linhas, atual = [], ""
    for palavra in nome.split():
        tentativa = f"{atual} {palavra}".strip()
        if stringWidth(tentativa, "Helvetica", 8) <= largura:
            atual = tentativa
        else:
            linhas.append(atual)
            atual = palavra
    return [*linhas, atual]


def gerar_pdf(destino: Path, lista: list[tuple[str, str]] | None = None) -> Path:
    lista = alunos() if lista is None else lista
    destino.parent.mkdir(parents=True, exist_ok=True)
    pdf = canvas.Canvas(str(destino), pagesize=A4)
    pdf.setTitle("Carômetro da turma (simulado)")
    _, altura = A4
    por_pagina = COLUNAS * LINHAS
    for inicio in range(0, len(lista), por_pagina):
        pagina = lista[inicio : inicio + por_pagina]
        linhas_usadas = (len(pagina) + COLUNAS - 1) // COLUNAS
        pdf.setLineWidth(1)
        for linha in range(linhas_usadas + 1):  # grade: linhas horizontais e verticais
            y = altura - TOPO - linha * ALTURA_CELULA
            pdf.line(ESQUERDA, y, ESQUERDA + COLUNAS * LARGURA_CELULA, y)
        for coluna in range(COLUNAS + 1):
            x = ESQUERDA + coluna * LARGURA_CELULA
            pdf.line(x, altura - TOPO, x, altura - TOPO - linhas_usadas * ALTURA_CELULA)
        for posicao, (matricula, nome) in enumerate(pagina):
            linha, coluna = divmod(posicao, COLUNAS)
            x0 = ESQUERDA + coluna * LARGURA_CELULA
            topo = altura - TOPO - linha * ALTURA_CELULA
            centro = x0 + LARGURA_CELULA / 2
            foto = silhueta() if matricula in SEM_FOTO else avatar(matricula)
            pdf.drawImage(_png(foto), centro - FOTO_PT[0] / 2, topo - 8 - FOTO_PT[1], *FOTO_PT)
            base = topo - 8 - FOTO_PT[1] - 15
            pdf.setFont("Helvetica-Bold", 11.2)
            pdf.drawCentredString(centro, base, matricula)
            pdf.setFont("Helvetica", 8)
            for i, texto in enumerate(_linhas_do_nome(nome, LARGURA_CELULA - 10)):
                pdf.drawCentredString(centro, base - 11 - i * 9, texto)
        pdf.showPage()
    pdf.save()
    return destino


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--saida", type=Path, required=True)
    argumentos = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    print(gerar_pdf(argumentos.saida / "carometro-simulado-informatica-2023.pdf"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
