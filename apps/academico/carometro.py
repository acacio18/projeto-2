"""Leitura do carômetro da turma exportado pelo SUAP (PDF com a foto, a matrícula e o nome de cada aluno).

Formato do SUAP: A4 em pé, grade de 5 colunas por 4 linhas. Em cada célula vêm a foto (150 × 200 px), a
matrícula de 12 dígitos em negrito logo abaixo e o nome em letra menor embaixo dela. Aluno sem foto
aparece com uma silhueta cinza, que não é guardada.

A foto é ligada ao aluno **pela matrícula**, a mesma do boletim; o nome só serve para conferência.
"""

import io
import re
from dataclasses import dataclass

import numpy as np
import pdfplumber
import pypdfium2 as pdfium
from PIL import Image

from apps.importacao.leitura.leitor import verificar_pdf
from apps.importacao.leitura.modelo import ErroDeLeitura

MATRICULA = re.compile(r"^\d{12}$")
ESCALA = 200 / 72  # renderiza a página a 200 dpi para recortar as fotos
TAMANHO_DA_FOTO = (300, 400)  # largura × altura máximas guardadas
DISTANCIA_MAXIMA_FOTO = 30  # pontos entre a base da foto e o topo da matrícula
LARGURA_DO_NOME = 56  # meia largura da célula onde o nome é procurado, em pontos
ALTURA_DO_NOME = 24  # até duas linhas de nome abaixo da matrícula


@dataclass(frozen=True)
class FotoLida:
    matricula: str
    nome: str
    jpeg: bytes | None  # None: o SUAP mostrou a silhueta de "sem foto"


def e_silhueta(imagem: Image.Image) -> bool:
    """A silhueta do SUAP é cinza pura: quase nenhuma diferença entre os canais de cor."""
    pixels = np.asarray(imagem.convert("RGB").resize((40, 40)), dtype=np.int16)
    cor = float((pixels.max(axis=2) - pixels.min(axis=2)).mean())
    return cor < 6


def _jpeg(imagem: Image.Image) -> bytes:
    imagem = imagem.convert("RGB")
    imagem.thumbnail(TAMANHO_DA_FOTO)
    saida = io.BytesIO()
    imagem.save(saida, "JPEG", quality=85, optimize=True)
    return saida.getvalue()


def _foto_acima(palavra: dict, imagens: list[dict]) -> dict | None:
    centro = (palavra["x0"] + palavra["x1"]) / 2
    candidatas = [
        img
        for img in imagens
        if img["x0"] <= centro <= img["x1"] and 0 <= palavra["top"] - img["bottom"] <= DISTANCIA_MAXIMA_FOTO
    ]
    return max(candidatas, key=lambda img: img["bottom"], default=None)


def _nome_abaixo(palavra: dict, palavras: list[dict]) -> str:
    centro = (palavra["x0"] + palavra["x1"]) / 2
    abaixo = [
        p
        for p in palavras
        if abs((p["x0"] + p["x1"]) / 2 - centro) <= LARGURA_DO_NOME
        and palavra["bottom"] <= p["top"] <= palavra["bottom"] + ALTURA_DO_NOME
        and not MATRICULA.match(p["text"])
    ]
    abaixo.sort(key=lambda p: (round(p["top"]), p["x0"]))
    return " ".join(p["text"] for p in abaixo)


def ler_carometro(caminho) -> list[FotoLida]:
    """Todas as células do carômetro, na ordem do PDF. Recusa PDF sem matrícula legível."""
    verificar_pdf(caminho)
    lidas: list[FotoLida] = []
    vistas: set[str] = set()
    com_imagem = 0
    documento = pdfium.PdfDocument(caminho)
    try:
        with pdfplumber.open(caminho) as pdf:
            for indice, pagina in enumerate(pdf.pages):
                palavras = pagina.extract_words()
                matriculas = [p for p in palavras if MATRICULA.match(p["text"])]
                if not matriculas:
                    continue
                renderizada = documento[indice].render(scale=ESCALA).to_pil()
                for palavra in matriculas:
                    if palavra["text"] in vistas:
                        continue
                    vistas.add(palavra["text"])
                    foto = _foto_acima(palavra, pagina.images)
                    jpeg = None
                    if foto is not None:
                        com_imagem += 1
                        recorte = renderizada.crop(
                            tuple(
                                round(v * ESCALA)
                                for v in (foto["x0"], foto["top"], foto["x1"], foto["bottom"])
                            )
                        )
                        jpeg = None if e_silhueta(recorte) else _jpeg(recorte)
                    lidas.append(FotoLida(palavra["text"], _nome_abaixo(palavra, palavras), jpeg))
    finally:
        documento.close()
    if not com_imagem:
        raise ErroDeLeitura(
            "Não encontrei matrículas neste PDF. Confira se é o carômetro da turma exportado pelo SUAP."
        )
    return lidas
