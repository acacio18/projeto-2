"""Exportadores de dados: JSON (ID 32), CSV (ID 31) e Excel (ID 30). O PDF (ID 11) fica em ``pdf.py``.

Os textos vêm de boletins e cadastros, então um nome poderia começar com ``=`` e virar fórmula na
planilha de quem abre (*CSV/Excel injection*). No CSV, esses textos ganham um apóstrofo na frente; no
Excel, a célula é gravada como texto e marcada como tal, sem mudar o conteúdo.
"""

import csv
import io
import json
import re

from openpyxl import Workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from apps.relatorios import tabelas
from apps.relatorios.cores import CORES

INICIO_PERIGOSO = ("=", "+", "-", "@", "\t", "\r", "\n")
CONTROLE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")  # proibidos dentro de um .xlsx


def em_json(dados: dict) -> bytes:
    return (json.dumps(dados, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


# --- CSV --------------------------------------------------------------------------------------------


def celula_do_csv(valor) -> str:
    """Número com vírgula decimal (Excel em português), vazio para ausente, texto sem risco de fórmula."""
    if valor is None:
        return ""
    if isinstance(valor, int | float):
        return str(valor).replace(".", ",")
    texto = CONTROLE.sub("", str(valor))
    return f"'{texto}" if texto.startswith(INICIO_PERIGOSO) else texto


def em_csv(dados: dict) -> bytes:
    """UTF-8 com BOM e ``;``: o Excel em português abre com acentos e colunas certas."""
    tabela = tabelas.principal(dados)
    saida = io.StringIO()
    escritor = csv.writer(saida, delimiter=";", lineterminator="\r\n")
    escritor.writerow([c.chave for c in tabela.colunas])
    for linha in tabela.valores():
        escritor.writerow([celula_do_csv(v) for v in linha])
    return saida.getvalue().encode("utf-8-sig")


# --- Excel ------------------------------------------------------------------------------------------

FONTE = "Open Sans"  # do design system; sem ela instalada, o Excel usa a fonte padrão
BORDA = Border(bottom=Side(style="thin", color=CORES["borda"].lstrip("#")))
LARGURA_MAXIMA = 60


def _cor(nome: str) -> PatternFill:
    return PatternFill("solid", start_color=CORES[nome].lstrip("#"), end_color=CORES[nome].lstrip("#"))


def _escrever(celula, valor):
    if isinstance(valor, str):
        celula.value = CONTROLE.sub("", valor)
        celula.data_type = "s"  # texto, mesmo se começar com "="
        celula.quotePrefix = valor.startswith(INICIO_PERIGOSO)  # continua texto se a célula for editada
    else:
        celula.value = valor


def _titulos(aba, linha: int, titulos):
    for j, titulo in enumerate(titulos, start=1):
        celula = aba.cell(row=linha, column=j)
        _escrever(celula, titulo)
        celula.font = Font(name=FONTE, bold=True, color="FFFFFF")
        celula.fill = _cor("primaria")
        celula.alignment = Alignment(vertical="center", wrap_text=True)


def _aba_de_tabela(livro, titulo: str, tabela: tabelas.Tabela, limites):
    """Cabeçalho parado, filtro automático, números de verdade e as notas pintadas pela faixa."""
    aba = livro.create_sheet(titulo)
    _titulos(aba, 1, [c.titulo for c in tabela.colunas])
    aba.row_dimensions[1].height = 34
    ultima = 1
    for ultima, linha in enumerate(tabela.valores(), start=2):  # noqa: B007 - usada depois do laço
        for j, valor in enumerate(linha, start=1):
            celula = aba.cell(row=ultima, column=j)
            _escrever(celula, valor)
            celula.font = Font(name=FONTE)
            celula.border = BORDA
            celula.alignment = Alignment(vertical="top", wrap_text=tabela.colunas[j - 1].largura >= 34)
    fim = get_column_letter(len(tabela.colunas))
    aba.auto_filter.ref = f"A1:{fim}{ultima}"
    coluna_do_nome = [c.chave for c in tabela.colunas].index("nome") + 1
    aba.freeze_panes = aba.cell(row=2, column=coluna_do_nome + 1)
    for j, coluna in enumerate(tabela.colunas, start=1):
        letra = get_column_letter(j)
        aba.column_dimensions[letra].width = coluna.largura
        if coluna.nota and ultima > 1:
            _pintar_pela_faixa(aba, letra, ultima, limites)
    _para_imprimir(aba, paisagem=True)
    aba.print_title_rows = "1:1"
    return aba


def _pintar_pela_faixa(aba, letra: str, ultima: int, limites):
    """Formatação condicional (acompanha a nota se alguém a editar na planilha)."""
    a1, a2, a3 = limites[:3]
    condicoes = [
        ("celula-critica", f"{letra}2<{a1}"),
        ("celula-mediana", f"{letra}2<{a2}"),
        ("celula-boa", f"{letra}2<{a3}"),
        ("celula-excelente", f"{letra}2>={a3}"),
    ]
    for cor, condicao in condicoes:
        regra = FormulaRule(
            formula=[f"AND(ISNUMBER({letra}2),{condicao})"],
            fill=PatternFill("solid", bgColor=CORES[cor].lstrip("#")),
            stopIfTrue=True,
        )
        aba.conditional_formatting.add(f"{letra}2:{letra}{ultima}", regra)


def _para_imprimir(aba, *, paisagem: bool):
    aba.page_setup.paperSize = aba.PAPERSIZE_A4
    aba.page_setup.orientation = "landscape" if paisagem else "portrait"
    aba.page_setup.fitToWidth, aba.page_setup.fitToHeight = 1, 0
    aba.sheet_properties.pageSetUpPr.fitToPage = True


def _aba_livre(livro, titulo: str, blocos, larguras=(38, 18)):
    """Blocos ``(título, linhas, com_cabeçalho)`` um embaixo do outro (Resumo, Estatísticas, Metadados)."""
    aba = livro.create_sheet(titulo)
    i = 1
    for nome, linhas, com_cabecalho in blocos:
        celula = aba.cell(row=i, column=1)
        _escrever(celula, nome)
        celula.font = Font(name=FONTE, bold=True, size=13, color=CORES["primaria"].lstrip("#"))
        i += 1
        for k, linha in enumerate(linhas):
            if com_cabecalho and k == 0:
                _titulos(aba, i, linha)
            else:
                for j, valor in enumerate(linha, start=1):
                    celula = aba.cell(row=i, column=j)
                    _escrever(celula, valor)
                    celula.font = Font(name=FONTE, bold=j == 1 and not com_cabecalho)
                    celula.border = BORDA
                    celula.alignment = Alignment(vertical="top", horizontal="left" if j == 1 else None)
            i += 1
        i += 1
    colunas = aba.max_column
    for j in range(1, colunas + 1):
        aba.column_dimensions[get_column_letter(j)].width = larguras[min(j - 1, len(larguras) - 1)]
    _para_imprimir(aba, paisagem=colunas > 5)
    return aba


def _sim(valor: bool) -> str:
    return "sim" if valor else "não"


def _resumo_do_diario(dados: dict):
    d = dados["diario"]
    geral = [
        ["Diário", d["codigo"]],
        ["Disciplina", d["disciplina"]],
        ["Curso", d["curso"]],
        ["Turma", d["turma"]],
        ["Professor", d["professor"]],
        ["Ano letivo", d["ano_letivo"]],
        ["Notas até o bimestre", d["bimestre_corte"]],
        ["Média usada na análise", d["media_usada"]],
        ["Aulas dadas", d["aulas_dadas"]],
        ["Aulas previstas", d["aulas_previstas"]],
    ]
    faixas = [["Faixa", "De", "Até", "Estudantes", "%"]] + [
        [f["rotulo"], f["inicio"], f["fim"], f["quantidade"], f["percentual"]] for f in dados["faixas"]
    ]
    situacoes = [["Situação", "Estudantes"]] + [[s["rotulo"], s["quantidade"]] for s in dados["situacoes"]]
    riscos = [["Nível", "Estudantes"]] + [[r["rotulo"], r["quantidade"]] for r in dados["riscos"]]
    sugestoes = [["Sugestão", "Fundamento", "Texto"]] + [
        [s["titulo"], s["fundamento"], s["texto"]] for s in dados["sugestoes_da_turma"]
    ]
    return [
        ("Diário", geral, False),
        ("Faixas de desempenho", faixas, True),
        ("Situação (estimativa)", situacoes, True),
        ("Risco (estimativa)", riscos, True),
        *([("Sugestões para a turma", sugestoes, True)] if dados["sugestoes_da_turma"] else []),
    ]


def _resumo_da_turma(dados: dict):
    t, r = dados["turma"], dados["resumo"]
    geral = [
        ["Turma", t["identificador"]],
        ["Curso", t["curso"]],
        ["Série", t["serie"]],
        ["Ano letivo", t["ano_letivo"]],
        ["Só as disciplinas de quem gerou", _sim(t["visao_parcial"])],
        ["Estudantes", r["estudantes"]],
        ["Disciplinas", r["disciplinas"]],
        ["Disciplinas com notas", r["disciplinas_com_notas"]],
        ["Disciplinas com alerta do Conselho (Art. 64)", r["disciplinas_com_alerta_do_conselho"]],
        ["Estudantes com alguma média abaixo do mínimo", r["estudantes_com_media_abaixo"]],
        ["Estudantes em risco alto ou crítico", r["estudantes_em_risco"]],
    ]
    return [("Turma", geral, False)]


def _estatisticas_da_turma(dados: dict):
    titulos = [
        "Disciplina",
        "Diário",
        "Professor",
        "Notas até o bimestre",
        "Estudantes com média",
        "Média",
        "% com rendimento satisfatório",
        "Em risco alto ou crítico",
        "Alertas do Conselho (Art. 64)",
    ]
    linhas = [
        [
            d["disciplina"],
            d["diario"],
            d["professor"],
            d["bimestre_corte"],
            d["estudantes_com_media"],
            d["media"],
            d["percentual_satisfatorio"],
            d["em_risco"],
            tabelas.SEPARADOR.join(d["alertas_do_conselho"]) if d["com_notas"] else "sem notas",
        ]
        for d in dados["disciplinas"]
    ]
    return [("Por disciplina", [titulos, *linhas], True)]


def _resumo_do_estudante(dados: dict):
    e = dados["estudante"]
    geral = [
        ["Estudante", e["nome"]],
        ["Matrícula", e["matricula"]],
        ["Turmas", tabelas.SEPARADOR.join(f"{t['identificador']} ({t['ano_letivo']})" for t in e["turmas"])],
        ["Só as disciplinas que quem gerou pode ver", _sim(e["visao_parcial"])],
    ]
    anos = [["Ano letivo", "Média das disciplinas", "Disciplinas abaixo", "Situação do ano (estimativa)"]] + [
        [
            a["ano_letivo"],
            a["media"],
            a["disciplinas_abaixo"],
            a["situacao_do_ano_estimada"]["rotulo"],
        ]
        for a in dados["anos"]
    ]
    sugestoes = [["Sugestão", "Fundamento", "Disciplinas", "Texto"]] + [
        [s["titulo"], s["fundamento"], tabelas.SEPARADOR.join(s["disciplinas"]), s["texto"]]
        for a in dados["anos"]
        for s in a["sugestoes"]
    ]
    return [
        ("Estudante", geral, False),
        ("Por ano", anos, True),
        *([("Sugestões de acompanhamento", sugestoes, True)] if len(sugestoes) > 1 else []),
    ]


def _estatisticas_do_estudante(dados: dict):
    titulos = ["Média das disciplinas", *(f"{k}º bimestre" for k in tabelas.BIMESTRES)]
    return [
        (
            f"Evolução em {a['ano_letivo']}",
            [
                titulos,
                ["Estudante", *a["evolucao"]["estudante"]],
                ["Turmas", *a["evolucao"]["turmas"]],
            ],
            True,
        )
        for a in dados["anos"]
    ]


def _metadados(dados: dict):
    geral = [
        ["Aviso", dados["aviso"]],
        ["Gerado em", dados["gerado_em"]],
        ["Gerado por", dados["gerado_por"]],
        ["Esquema", f"{dados['esquema']} v{dados['versao_do_esquema']}"],
    ]
    fontes = [
        ["Disciplina", "Diário", "Ano letivo", "Versão", "Notas até o bimestre", "Confirmada em", "SHA-256"]
    ] + [
        [
            f["disciplina"],
            f["diario"],
            f["ano_letivo"],
            f["versao"],
            f["bimestre_corte"],
            f["confirmada_em"],
            f["sha256_do_boletim"],
        ]
        for f in dados["fontes"]
    ]
    regras = [
        [
            "Ano letivo",
            "Rendimento satisfatório",
            "Mínimo para a Avaliação Final",
            "Frequência mínima (%)",
            "Alerta do Conselho (%)",
            "Faixas de desempenho",
            "Versão do cálculo",
            "Assinatura",
        ]
    ] + [
        [
            r["ano_letivo"],
            r["rendimento_satisfatorio_minimo"],
            r["media_minima_avaliacao_final"],
            r["frequencia_minima_percentual"],
            r["alerta_do_conselho_percentual"],
            tabelas.SEPARADOR.join(map(str, r["faixas_de_desempenho"])),
            r["versao_do_calculo"],
            r["assinatura"],
        ]
        for r in dados["regras"]
    ]
    return [
        ("Sobre este arquivo", geral, False),
        ("Boletins usados", fontes, True),
        ("Regras usadas", regras, True),
    ]


def em_excel(dados: dict) -> bytes:
    """Abas Resumo, Alunos (ou Notas, no estudante), Estatísticas e Metadados."""
    resumo, principal, estatisticas = {
        "diario": (
            _resumo_do_diario,
            lambda d: ("Alunos", tabelas.estudantes_do_diario(d, com_origem=False)),
            lambda d: [("Por etapa", tabelas.estatisticas_do_diario(d), True)],
        ),
        "turma": (
            _resumo_da_turma,
            lambda d: ("Alunos", tabelas.mapa_da_turma(d)),
            _estatisticas_da_turma,
        ),
        "estudante": (
            _resumo_do_estudante,
            lambda d: ("Notas", tabelas.notas_do_estudante(d)),
            _estatisticas_do_estudante,
        ),
    }[dados["tipo"]]
    livro = Workbook()
    livro.remove(livro.active)
    livro.properties.title = "Relatório do SUAP V2"
    livro.properties.creator = "SUAP V2"
    _aba_livre(livro, "Resumo", resumo(dados), larguras=(46, 28, 28, 30, 12))
    titulo, tabela = principal(dados)
    _aba_de_tabela(livro, titulo, tabela, dados["regras"][-1]["faixas_de_desempenho"])
    _aba_livre(livro, "Estatísticas", estatisticas(dados), larguras=(38, 14))
    _aba_livre(livro, "Metadados", _metadados(dados), larguras=(34, 26))
    saida = io.BytesIO()
    livro.save(saida)
    return saida.getvalue()
