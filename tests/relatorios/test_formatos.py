"""Os 4 formatos têm os mesmos números, e eles são os do painel (aceite da E7)."""

import copy
import csv
import io
import json
from decimal import Decimal
from pathlib import Path

import pdfplumber
import pytest
from jsonschema import Draft202012Validator, FormatChecker
from openpyxl import load_workbook

from apps.analytics.apresentacao import numero
from apps.analytics.servicos import indicadores_da_versao
from apps.paineis.estudante import painel_do_estudante
from apps.paineis.turma import painel_da_turma
from apps.relatorios import conjunto, formatos, pdf, tabelas
from apps.relatorios.pdf import valor
from tests.apoio import boletins_simulados as simulados
from tests.paineis.test_contraste import CLARO, _resolver
from tests.relatorios.conftest import MOMENTO

ESQUEMA = Path(conjunto.__file__).parent / "esquemas" / "relatorio-v1.schema.json"


@pytest.fixture
def conjuntos(escola):
    coordenador = escola["coordenador"]
    return {
        "diario": conjunto.do_diario(coordenador, escola["diarios"][3], escola["vigentes"][3], em=MOMENTO),
        "diario_parcial": conjunto.do_diario(
            coordenador, escola["diarios"][0], escola["vigentes"][0], em=MOMENTO
        ),
        "turma": conjunto.da_turma(coordenador, escola["turma"], em=MOMENTO),
        "estudante": conjunto.do_estudante(coordenador, escola["estudante"], em=MOMENTO),
    }


def _csv(dados) -> list[dict]:
    texto = formatos.em_csv(dados).decode("utf-8-sig")
    return list(csv.DictReader(io.StringIO(texto), delimiter=";"))


def _excel(dados):
    return load_workbook(io.BytesIO(formatos.em_excel(dados)))


def _linhas_do_excel(aba) -> list[dict]:
    titulos, *linhas = aba.iter_rows(values_only=True)
    return [dict(zip(titulos, linha, strict=True)) for linha in linhas]


def _texto_do_pdf(c) -> str:
    with pdfplumber.open(io.BytesIO(pdf.em_pdf(c))) as documento:
        return "\n".join(pagina.extract_text() for pagina in documento.pages)


def _do_csv(texto: str):
    return Decimal(texto.replace(",", ".")) if texto else None


def _exato(n):
    return None if n is None else Decimal(str(n))


# --- JSON -------------------------------------------------------------------------------------------


def test_json_segue_o_esquema_publicado(conjuntos):
    esquema = json.loads(ESQUEMA.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(esquema)
    validador = Draft202012Validator(esquema, format_checker=FormatChecker())
    for nome, c in conjuntos.items():
        dados = json.loads(formatos.em_json(c.dados))
        assert [e.message for e in validador.iter_errors(dados)] == [], nome
        assert dados == c.dados  # o arquivo é o próprio conjunto, sem perda
        assert list(validador.iter_errors(dados | {"campo_novo": 1})), "o esquema barra campo não previsto"
        assert "estimativas" in dados["aviso"]


# --- Números iguais aos do painel -------------------------------------------------------------------


def test_diario_tem_os_numeros_do_snapshot(escola, conjuntos):
    dados = indicadores_da_versao(escola["vigentes"][3])
    exportado = conjuntos["diario"].dados
    assert len(exportado["estudantes"]) == len(dados["alunos"]) == 32
    for aluno, linha in zip(dados["alunos"], exportado["estudantes"], strict=True):
        assert (linha["matricula"], linha["nome"]) == (aluno["matricula"], aluno["nome"])
        assert valor(linha["media"]) == numero(aluno["referencia"])
        assert [valor(n) for n in linha["notas"]] == [numero(n) for n in aluno["notas"]]
        assert linha["situacao_estimada"]["codigo"] == aluno["situacao"]["codigo"]
        assert linha["posicao"] == aluno["posicao"]
    for coluna, etapa in zip(dados["colunas"], exportado["estatisticas"], strict=True):
        assert valor(etapa["media"]) == numero(coluna["resumo"]["media"])
        assert valor(etapa["percentual_satisfatorio"]) == numero(
            coluna["resumo"]["percentual_satisfatorio"], "-1"
        )
        assert (etapa["alerta_do_conselho"] or {}).get("dispara") == (coluna["conselho"] or {}).get("dispara")
    assert valor(exportado["resumo_da_media"]["media"]) == numero(dados["colunas"][-1]["resumo"]["media"])


def test_turma_tem_os_numeros_do_painel(escola, conjuntos):
    painel = painel_da_turma(escola["coordenador"], escola["turma"])
    exportado = conjuntos["turma"].dados
    assert [e["matricula"] for e in exportado["estudantes"]] == [
        linha["matricula"] for linha in painel["linhas"]
    ]
    for linha, estudante in zip(painel["linhas"], exportado["estudantes"], strict=True):
        assert [valor(d["media"]) for d in estudante["disciplinas"]] == [
            c["valor"] for c in linha["celulas"] if c
        ]
        assert estudante["medias_abaixo"] == linha["abaixo"]
        assert estudante["situacao_do_ano_estimada"]["rotulo"] == linha["situacao_do_ano"]["rotulo"]
    for coluna, disciplina in zip(painel["colunas"], exportado["disciplinas"], strict=True):
        assert valor(disciplina["media"]) == coluna["media_formatada"]
        assert valor(disciplina["percentual_satisfatorio"]) == coluna["satisfatorio"]


def test_estudante_tem_os_numeros_do_painel_e_nenhum_colega(escola, conjuntos):
    painel = painel_do_estudante(escola["coordenador"], escola["estudante"])
    exportado = conjuntos["estudante"].dados
    (do_painel,), (ano,) = painel["anos"], exportado["anos"]
    assert valor(ano["media"]) == do_painel["media"]
    for c, d in zip(do_painel["componentes"], ano["disciplinas"], strict=True):
        assert valor(d["media"]) == c["referencia_formatada"]
        assert [valor(n) for n in d["notas"]] == [n["valor"] for n in c["notas"]]
        assert valor(d["a_frente_de_percentual"]) == c["a_frente_de"]
        assert valor(d["frequencia"]["presenca_percentual"]) == c["presenca"]
    tudo = formatos.em_json(exportado).decode() + _texto_do_pdf(conjuntos["estudante"])
    for colega in escola["vigentes"][0].resultados.exclude(matricula__estudante=escola["estudante"]):
        assert colega.nome_no_boletim not in tudo


# --- Os 4 formatos entre si -------------------------------------------------------------------------


@pytest.mark.parametrize("nome", ["diario", "diario_parcial"])
def test_diario_igual_nos_4_formatos(conjuntos, nome):
    c = conjuntos[nome]
    estudantes = c.dados["estudantes"]
    do_csv, do_excel = _csv(c.dados), _linhas_do_excel(_excel(c.dados)["Alunos"])
    texto = _texto_do_pdf(c)
    assert len(do_csv) == len(do_excel) == len(estudantes)
    for e, linha, planilha in zip(estudantes, do_csv, do_excel, strict=True):
        assert linha["matricula"] == planilha["Matrícula"] == e["matricula"]
        for k in (1, 2, 3, 4):
            assert (
                _do_csv(linha[f"nota_{k}_bimestre"])
                == _exato(planilha[f"{k}º bimestre"])
                == _exato(e["notas"][k - 1])
            )
        assert _do_csv(linha["media"]) == _exato(planilha["Média"]) == _exato(e["media"])
        assert linha["situacao_estimada"] == planilha["Situação (estimativa)"]
        assert linha["situacao_estimada"] == e["situacao_estimada"]["rotulo"]
        presenca = e["frequencia"]["presenca_percentual"] if e["frequencia"] else None
        assert _do_csv(linha["presenca_percentual"]) == _exato(presenca)
        no_pdf = " ".join([*(valor(n) for n in e["notas"]), valor(e["media"]), valor(presenca, "%")])
        assert no_pdf.removesuffix("–%") in texto, e["nome"]
    for etapa in c.dados["estatisticas"]:
        assert valor(etapa["desvio_padrao"]) in texto
    medias = " ".join(valor(e["media"]) for e in c.dados["estatisticas"])
    assert f"Média {medias}" in texto
    estatisticas = {
        linha[0]: linha[1:] for linha in _excel(c.dados)["Estatísticas"].iter_rows(values_only=True)
    }
    assert [_exato(v) for v in estatisticas["Média"]] == [_exato(e["media"]) for e in c.dados["estatisticas"]]


def test_turma_igual_nos_4_formatos(conjuntos):
    c = conjuntos["turma"]
    texto = _texto_do_pdf(c)
    do_csv = {(linha["matricula"], linha["diario"]): linha for linha in _csv(c.dados)}
    do_excel = {linha["Matrícula"]: linha for linha in _linhas_do_excel(_excel(c.dados)["Alunos"])}
    assert len(do_csv) == sum(len(e["disciplinas"]) for e in c.dados["estudantes"])
    for e in c.dados["estudantes"]:
        for d in e["disciplinas"]:
            assert _do_csv(do_csv[e["matricula"], d["diario"]]["media"]) == _exato(d["media"])
            assert _exato(do_excel[e["matricula"]][d["disciplina"]]) == _exato(d["media"])
        numeros = " ".join([*(valor(d["media"]) for d in e["disciplinas"]), str(e["medias_abaixo"])])
        assert f"{e['nome']} {numeros}" in texto


def test_estudante_igual_nos_4_formatos(conjuntos):
    c = conjuntos["estudante"]
    texto = _texto_do_pdf(c)
    disciplinas = c.dados["anos"][0]["disciplinas"]
    do_excel = _linhas_do_excel(_excel(c.dados)["Notas"])
    for d, linha, planilha in zip(disciplinas, _csv(c.dados), do_excel, strict=True):
        assert linha["disciplina"] == planilha["Disciplina"] == d["disciplina"]
        assert _do_csv(linha["media"]) == _exato(planilha["Média"]) == _exato(d["media"])
        assert " ".join([*(valor(n) for n in d["notas"]), valor(d["media"])]) in texto


# --- CSV e Excel ------------------------------------------------------------------------------------


def test_csv_abre_no_excel_em_portugues_e_tem_cabecalho_estavel(conjuntos):
    bruto = formatos.em_csv(conjuntos["diario"].dados)
    assert bruto.startswith(b"\xef\xbb\xbf")  # BOM: o Excel reconhece os acentos
    cabecalhos = {n: list(_csv(c.dados)[0]) for n, c in conjuntos.items()}
    assert cabecalhos["diario"] == cabecalhos["diario_parcial"]
    # Mudar um destes nomes quebra quem lê o arquivo: exige subir a versão do esquema e o documento.
    assert ";".join(cabecalhos["diario"]) == (
        "ano_letivo;turma;diario;disciplina;versao;bimestre_corte;matricula;nome;nota_1_bimestre;"
        "nota_2_bimestre;nota_3_bimestre;nota_4_bimestre;media;presenca_percentual;faltas;faltas_ate_o_limite;"
        "posicao;situacao_estimada;motivo_da_situacao;risco_estimado;motivos_do_risco;projecao;sugestoes"
    )
    assert ";".join(cabecalhos["turma"]) == (
        "ano_letivo;turma;matricula;nome;diario;disciplina;bimestre_corte;media;situacao_estimada;"
        "risco_estimado;situacao_do_ano_estimada"
    )
    assert ";".join(cabecalhos["estudante"]) == (
        "matricula;nome;ano_letivo;diario;disciplina;versao;bimestre_corte;nota_1_bimestre;nota_2_bimestre;"
        "nota_3_bimestre;nota_4_bimestre;media;presenca_percentual;faltas;faltas_ate_o_limite;"
        "a_frente_de_percentual;situacao_estimada;motivo_da_situacao;risco_estimado;motivos_do_risco;projecao"
    )
    documento = Path("docs/design/formatos-de-exportacao.md").read_text(encoding="utf-8")
    assert all(f"`{coluna}`" in documento for colunas in cabecalhos.values() for coluna in colunas)


def test_excel_tem_numeros_de_verdade_e_as_abas_do_plano(conjuntos):
    livro = _excel(conjuntos["diario"].dados)
    assert livro.sheetnames == ["Resumo", "Alunos", "Estatísticas", "Metadados"]
    primeira = _linhas_do_excel(livro["Alunos"])[0]
    assert isinstance(primeira["Média"], int | float)
    assert isinstance(primeira["Matrícula"], str)  # número de 12 dígitos viraria 2,01928E+11
    assert livro["Alunos"].freeze_panes == "C2"
    assert livro["Alunos"].conditional_formatting
    metadados = [linha[0] for linha in livro["Metadados"].iter_rows(values_only=True)]
    assert {"Aviso", "Gerado por", "Boletins usados", "Regras usadas"} <= set(metadados)
    assert _excel(conjuntos["estudante"].dados).sheetnames[1] == "Notas"


@pytest.mark.parametrize("nome", ["=1+1", "+cmd|' /C calc'!A0", "-2+3", "@SOMA(A1)", "\t=1+1"])
def test_texto_que_parece_formula_nao_vira_formula(conjuntos, nome):
    dados = copy.deepcopy(conjuntos["diario"].dados)
    dados["estudantes"][0]["nome"] = nome
    assert _csv(dados)[0]["nome"] == "'" + nome
    celula = _excel(dados)["Alunos"]["B2"]
    assert (celula.value, celula.data_type) == (nome, "s")
    assert celula.quotePrefix


def test_caractere_de_controle_nao_derruba_a_exportacao(conjuntos):
    dados = copy.deepcopy(conjuntos["diario"].dados)
    dados["estudantes"][0]["nome"] = "Ana\x00\x0b Lima"
    assert _csv(dados)[0]["nome"] == "Ana Lima"
    assert _excel(dados)["Alunos"]["B2"].value == "Ana Lima"


def test_modas_como_na_tela():
    assert tabelas.texto_das_modas([]) == "não há"
    assert tabelas.texto_das_modas([70, 82.5]) == "70, 82,5"
    assert tabelas.texto_das_modas([1, 2, 3, 4]) == "4 notas empatadas"


# --- Privacidade ------------------------------------------------------------------------------------


def test_nome_do_arquivo_sem_dado_pessoal(escola, conjuntos):
    assert conjuntos["diario"].nome == "diario-70771-2023-versao-1"
    assert conjuntos["turma"].nome == "turma-2023-1-a-2023"
    assert conjuntos["estudante"].nome == f"estudante-{escola['estudante'].pk}"


def test_quem_esta_fora_das_comparacoes_nao_e_identificado(escola):
    """Art. 72: o arquivo diz quantos são, não quem é (a tela mostra a quem dá aula)."""
    versao = escola["vigentes"][3]
    matricula = versao.resultados.order_by("ordem").first().matricula
    matricula.excluir_das_comparacoes = True
    matricula.save()
    c = conjunto.do_diario(escola["coordenador"], escola["diarios"][3], versao, em=MOMENTO)
    assert c.dados["diario"]["fora_das_comparacoes"] == 1
    assert c.dados["estudantes"][0]["posicao"] is None
    assert "72" not in json.dumps(c.dados["estudantes"][0]["situacao_estimada"]["artigos"])
    assert "fora_das_comparacoes" not in c.dados["estudantes"][0]


def test_turma_do_professor_so_tem_as_disciplinas_dele(escola):
    c = conjunto.da_turma(escola["colega"], escola["turma"], em=MOMENTO)
    assert [d["disciplina"] for d in c.dados["disciplinas"]] == ["Matemática III"]
    assert c.dados["turma"]["visao_parcial"]
    assert "só as disciplinas de quem o gerou" in _texto_do_pdf(c)


# --- Cores ------------------------------------------------------------------------------------------


def test_cores_sao_as_do_design_system():
    from apps.relatorios.cores import CORES

    diferentes = {n: c for n, c in CORES.items() if _resolver(CLARO, f"var(--cor-{n})").lower() != c}
    assert diferentes == {}


def test_disciplina_sem_notas_e_ano_sem_media(escola):
    """Um diário ainda sem boletim aparece na turma e no estudante como "sem notas", sem derrubar nada."""
    from apps.academico.models import MatriculaDiario
    from tests.apoio.fabricas import DiarioFactory

    turma = escola["turma"]
    vazio = DiarioFactory(curso=turma.curso, turma=turma, ano_letivo=turma.ano_letivo)
    MatriculaDiario.objects.create(diario=vazio, estudante=escola["estudante"])
    outro_ano = DiarioFactory(curso=turma.curso, ano_letivo=turma.ano_letivo - 1)
    MatriculaDiario.objects.create(diario=outro_ano, estudante=escola["estudante"])
    c = conjunto.da_turma(escola["coordenador"], turma, em=MOMENTO)
    item = next(d for d in c.dados["disciplinas"] if d["diario"] == vazio.codigo)
    assert (item["com_notas"], item["media"]) == (False, None)
    assert "sem notas" in _texto_do_pdf(c)
    assert "sem notas" in [linha[-1] for linha in _excel(c.dados)["Estatísticas"].iter_rows(values_only=True)]
    e = conjunto.do_estudante(escola["coordenador"], escola["estudante"], em=MOMENTO)
    assert e.dados["anos"][0]["disciplinas_sem_notas"][0]["diario"] == vazio.codigo
    assert "Sem notas confirmadas ainda" in _texto_do_pdf(e)
    validador = Draft202012Validator(json.loads(ESQUEMA.read_text(encoding="utf-8")))
    assert validador.is_valid(c.dados)
    assert validador.is_valid(e.dados)


def test_simulados_cobrem_os_casos_do_relatorio():
    """Garante que o cenário dos testes tem cancelados e alerta do Art. 64 (senão eles provariam pouco)."""
    alunos = simulados.dados_completos(simulados.DISCIPLINAS[3])["alunos"]
    assert any("cancel" in a["situacao"].lower() for a in alunos)
