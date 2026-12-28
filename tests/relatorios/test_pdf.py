"""O PDF: aparência (comparação com imagens guardadas), textos longos, muitas disciplinas e bordas.

Para atualizar as imagens depois de uma mudança intencional (e olhar cada uma antes do commit):
    $env:SUAP_ATUALIZAR_IMAGENS='1'; .venv\\Scripts\\python -m pytest tests/relatorios/test_pdf.py
"""

import copy
import io
import os
import time
from pathlib import Path

import numpy as np
import pypdfium2 as pdfium
import pytest
from PIL import Image
from reportlab.platypus import Spacer

from apps.paineis import graficos
from apps.relatorios import conjunto, pdf, pdf_base
from apps.relatorios.conjunto import Conjunto
from tests.relatorios.conftest import MOMENTO

IMAGENS = Path(__file__).resolve().parents[1] / "fixtures" / "relatorios"
CONFIRMADA = "2026-12-28T10:00:00-03:00"  # as versões do teste são confirmadas na hora; a imagem, não
DIFERENCA_MAXIMA = 0.004  # fração dos pixels (o desenho das letras muda um pouco entre máquinas)


def _fixar_datas(c: Conjunto) -> Conjunto:
    dados = copy.deepcopy(c.dados)
    for fonte in dados["fontes"]:
        fonte["confirmada_em"] = CONFIRMADA
    return Conjunto(dados=dados, nome=c.nome, graficos=c.graficos)


def _paginas(bruto: bytes, escala=1.0) -> list[Image.Image]:
    documento = pdfium.PdfDocument(bruto)
    return [documento[i].render(scale=escala).to_pil().convert("RGB") for i in range(len(documento))]


def _texto(bruto: bytes) -> str:
    documento = pdfium.PdfDocument(bruto)
    return "\n".join(documento[i].get_textpage().get_text_range() for i in range(len(documento)))


@pytest.fixture
def do_diario(escola):
    return conjunto.do_diario(escola["coordenador"], escola["diarios"][3], escola["vigentes"][3], em=MOMENTO)


@pytest.fixture
def da_turma(escola):
    return conjunto.da_turma(escola["coordenador"], escola["turma"], em=MOMENTO)


@pytest.mark.parametrize("nome", ["diario", "turma", "estudante"])
def test_aparencia_do_pdf(escola, do_diario, da_turma, nome):
    c = {
        "diario": do_diario,
        "turma": da_turma,
        "estudante": conjunto.do_estudante(escola["coordenador"], escola["estudante"], em=MOMENTO),
    }[nome]
    paginas = _paginas(pdf.em_pdf(_fixar_datas(c)))
    if os.environ.get("SUAP_ATUALIZAR_IMAGENS"):
        IMAGENS.mkdir(parents=True, exist_ok=True)
        for antiga in IMAGENS.glob(f"{nome}-*.png"):
            antiga.unlink()
        for i, pagina in enumerate(paginas, start=1):
            pagina.save(IMAGENS / f"{nome}-{i}.png", optimize=True)
    guardadas = sorted(IMAGENS.glob(f"{nome}-*.png"))
    assert len(paginas) == len(guardadas)
    for pagina, arquivo in zip(paginas, guardadas, strict=True):
        esperada = Image.open(arquivo).convert("RGB")
        assert pagina.size == esperada.size
        distancia = np.abs(np.asarray(pagina, dtype=int) - np.asarray(esperada, dtype=int)).max(axis=2)
        assert (distancia > 64).mean() <= DIFERENCA_MAXIMA, arquivo.name


def test_paginas_numeradas_aviso_e_autor(do_diario):
    bruto = pdf.em_pdf(do_diario)
    texto = _texto(bruto)
    total = len(pdfium.PdfDocument(bruto))
    assert all(f"Página {i} de {total}" in texto for i in range(1, total + 1))
    assert texto.count("estimativas de apoio pedagógico") == total
    assert "gerado em 28/12/2026 14:30 por Carlos Drummond de Andrade" in texto
    dados = pdfium.PdfDocument(bruto).get_metadata_dict()
    assert dados["Title"] == "Relatório do diário"
    assert dados["Author"] == "SUAP V2"


def test_nada_sai_da_folha(do_diario, da_turma):
    """Nenhuma marca nas margens laterais (fora a faixa da marca, no alto)."""
    for c in (do_diario, da_turma):
        for pagina in _paginas(pdf.em_pdf(c), escala=2):
            pixels = np.asarray(pagina.convert("L"))[30:]
            margem = int(pdf_base.MARGEM * 2) - 4
            assert (pixels[:, -margem:] > 250).all()
            assert (pixels[:, : margem - 2] > 250).all()


def test_marcacao_e_letras_fora_da_fonte(do_diario):
    dados = copy.deepcopy(do_diario.dados)
    dados["estudantes"][0]["nome"] = "<b>Ana & Luís</b> Petrović 山"
    texto = _texto(pdf.em_pdf(Conjunto(dados, "x", do_diario.graficos)))
    assert "<b>Ana & Luís</b>" in texto
    assert "Petrovic ?" in " ".join(texto.split())
    assert pdf_base.legivel("a\u2003b") == "a b"


def test_diario_sem_risco_sem_media_e_sem_sugestoes(do_diario):
    dados = copy.deepcopy(do_diario.dados)
    dados["sugestoes_da_turma"] = []
    dados["estatisticas"] = [e | {"alerta_do_conselho": None} for e in dados["estatisticas"]]
    dados["diario"] |= {"turma": None, "professor": None, "versao_vigente": False}
    for e in dados["estudantes"]:
        e |= {"risco_estimado": None, "media": None, "faixa": None}
    texto = " ".join(_texto(pdf.em_pdf(Conjunto(dados, "x", do_diario.graficos))).split())
    assert "Nenhum estudante em risco" in texto
    assert "Sem nota (29)" in texto
    assert "anterior à vigente" in texto
    assert "Sugestões para a turma" not in texto
    assert "Alerta para o Conselho" not in texto


def test_mapa_da_turma_com_disciplina_sem_media(da_turma):
    dados = copy.deepcopy(da_turma.dados)
    for item in dados["estudantes"][0]["disciplinas"]:
        item |= {"media": None, "faixa": None}
    dados["estudantes"] = dados["estudantes"][:1]
    texto = _texto(pdf.em_pdf(Conjunto(dados, "x", da_turma.graficos)))
    linha = next(x for x in texto.splitlines() if x.startswith(dados["estudantes"][0]["nome"]))
    assert linha.count("–") == 4


def test_turma_com_muitas_disciplinas_divide_o_mapa_e_e_rapida(da_turma):
    """45 estudantes × 20 disciplinas: mais do que um curso integrado tem num ano."""
    dados = copy.deepcopy(da_turma.dados)
    base = dados["disciplinas"]
    dados["disciplinas"] = [
        base[i % 4] | {"diario": f"D{i}", "disciplina": f"Língua Portuguesa e Literatura Brasileira {i}"}
        for i in range(20)
    ]
    aluno = dados["estudantes"][0]
    medias = [aluno["disciplinas"][i % 4] | {"diario": f"D{i}"} for i in range(20)]
    dados["estudantes"] = [aluno | {"disciplinas": medias, "nome": f"Estudante {i}"} for i in range(45)]
    medias_por_disciplina = graficos.barras(
        [{"rotulo": d["disciplina"], "valor": d["media"]} for d in dados["disciplinas"]],
        referencia=70,
        titulo="Média da turma em cada disciplina",
    )
    inicio = time.perf_counter()
    bruto = pdf.em_pdf(Conjunto(dados, "x", {"medias": medias_por_disciplina}))
    duracao = time.perf_counter() - inicio
    texto = _texto(bruto)
    assert "Estudante 44" in texto
    assert "Língua Portuguesa e Literatura Brasileira 19" in " ".join(texto.split())
    assert duracao < 5, f"{duracao:.1f} s"


def test_estudante_com_mais_de_um_ano_e_visao_parcial(escola):
    c = conjunto.do_estudante(escola["coordenador"], escola["estudante"], em=MOMENTO)
    dados = copy.deepcopy(c.dados)
    dados["estudante"] |= {"visao_parcial": True, "turmas": []}
    dados["anos"].append(
        dados["anos"][0]
        | {"ano_letivo": 2022, "disciplinas": [], "sugestoes": [], "disciplinas_sem_notas": []}
    )
    dados["regras"].append(dados["regras"][0] | {"ano_letivo": 2022})
    por_ano = graficos.linhas(
        [{"rotulo": "Média do estudante", "valores": [70, None, 71], "classe": "1"}],
        ["2021", "2022", "2023"],
        referencia=70,
        titulo="Média do estudante em cada ano",
    )
    figuras = {"por_ano": por_ano, "anos": c.graficos["anos"] | {2022: None}}
    texto = " ".join(_texto(pdf.em_pdf(Conjunto(dados, "x", figuras))).split())
    assert "Média do estudante em cada ano" in texto
    assert "Ano letivo de 2022" in texto
    assert "só as disciplinas que quem gerou o relatório pode ver" in texto


def test_graficos_sem_notas():
    vazio = {"n": 0}
    partes = [
        pdf_base.Segmentos(
            graficos.segmentos(
                [{"rotulo": "Boa", "detalhe": "70 a 86", "quantidade": 0, "classe": "faixa-3"}], titulo="F"
            ),
            200,
        ),
        pdf_base.Caixas(
            graficos.caixas([{"rotulo": "1º bim.", "resumo": vazio}], referencia=70, titulo="C"), 200
        ),
        pdf_base.Barras(graficos.barras([{"rotulo": "x", "valor": None}], referencia=70, titulo="B"), 200),
        Spacer(1, 1),
    ]
    destino = io.BytesIO()
    documento = pdf_base.Documento(destino, titulo="t", aviso="a", origem="o", paisagem=False)
    documento.montar(partes)
    texto = _texto(destino.getvalue())
    assert "Ainda não há notas." in texto
    assert "sem notas" in texto


def test_grafico_base_exige_o_desenho():
    with pytest.raises(NotImplementedError):
        pdf_base.Grafico({"titulo": "x"}, 100)

    class SoAltura(pdf_base.Grafico):
        def altura_do_desenho(self):
            return 10

    with pytest.raises(NotImplementedError):
        SoAltura({"titulo": "x"}, 100).desenhar()
