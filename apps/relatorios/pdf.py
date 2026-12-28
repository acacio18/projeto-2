"""Relatório em PDF (ID 11): do diário, da turma e do estudante, com ReportLab (Platypus).

Lê só o ``Conjunto`` (os números já arredondados como na tela) e a geometria dos gráficos.
"""

import io
from datetime import datetime

from reportlab.lib.units import mm
from reportlab.platypus import CondPageBreak, KeepTogether, Paragraph, Spacer, Table, TableStyle

from apps.analytics.apresentacao import ESTILOS, ESTILOS_DO_RISCO, SUGESTOES_POR_ESTUDANTE, numero
from apps.paineis.comum import ordem_alfabetica
from apps.relatorios import tabelas
from apps.relatorios.conjunto import Conjunto
from apps.relatorios.pdf_base import (
    NEGRITO,
    Barras,
    Caixas,
    Documento,
    Histograma,
    Linhas,
    Segmentos,
    TextoEmPe,
    cor,
    escapar,
    estilos,
    marcado,
    p,
)

TITULOS = {
    "diario": "Relatório do diário",
    "turma": "Relatório da turma",
    "estudante": "Relatório do estudante",
}
DISCIPLINAS_POR_MAPA = 18  # mais que isso não cabe na largura da folha: o mapa se divide
NOMES_DAS_FAIXAS = {"critica": "Crítica", "mediana": "Mediana", "boa": "Boa", "excelente": "Excelente"}
LARGURA_DO_NOME_DEITADO = 20 * mm  # abaixo disso, o nome da disciplina fica em pé no mapa da turma
VAZIO = "–"


def valor(v, sufixo: str = "") -> str:
    """O número já arredondado do conjunto, no formato da tela ("82,75", "70", "–")."""
    return VAZIO if v is None else f"{numero(str(v))}{sufixo}"


def _data(iso: str) -> str:
    return datetime.fromisoformat(iso).strftime("%d/%m/%Y %H:%M")


# --- Peças comuns -----------------------------------------------------------------------------------


def _titulo(texto: str, subtitulo: str) -> list:
    e = estilos()
    return [p(texto, e["titulo"]), p(subtitulo, e["subtitulo"]), Spacer(1, 6)]


def _ficha(pares, largura: float) -> Table:
    """Rótulo e valor em duas colunas de pares (os dados do cabeçalho)."""
    e = estilos()
    pares = [(r, VAZIO if v is None else v) for r, v in pares]
    pares += [("", "")] * (len(pares) % 2)
    metade = len(pares) // 2
    linhas = [
        [p(a[0], e["celula-nota"]), p(a[1], e["celula-forte"]), p(b[0], e["celula-nota"]),
         p(b[1], e["celula-forte"])]
        for a, b in zip(pares[:metade], pares[metade:], strict=True)
    ]  # fmt: skip
    tabela = Table(linhas, colWidths=[largura * f for f in (0.13, 0.37, 0.15, 0.35)])
    tabela.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 1.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
            ]
        )
    )
    return tabela


def _indicadores(itens, largura: float) -> Table:
    """Cartões com um número grande e o que ele é."""
    e = estilos()
    grande = e["titulo"].clone("indicador", fontSize=16, leading=19)
    tabela = Table(
        [[[p(numero_, grande), p(rotulo, e["celula-nota"])] for numero_, rotulo in itens]],
        colWidths=[largura / len(itens)] * len(itens),
    )
    tabela.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.6, cor("borda")),
                ("INNERGRID", (0, 0), (-1, -1), 0.6, cor("borda")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    return tabela


def _quadro(texto_html: str, tipo: str, largura: float) -> Table:
    """Aviso com fundo colorido e barra lateral (o texto diz o que é; a cor só reforça)."""
    quadro = Table([[marcado(texto_html, "texto")]], colWidths=[largura])
    quadro.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), cor(f"{tipo}-fundo")),
                ("LINEBEFORE", (0, 0), (0, -1), 3, cor(tipo)),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return quadro


def _tabela(titulos, linhas, larguras, *, numericas=(), extras=()) -> Table:
    """Tabela com o cabeçalho repetido em cada página e linhas que não se partem no meio."""
    e = estilos()
    cabecalho = [
        t
        if not isinstance(t, str)
        else p(t, e["celula-titulo-numero" if j in numericas else "celula-titulo"])
        for j, t in enumerate(titulos)
    ]
    tabela = Table([cabecalho, *linhas], colWidths=larguras, repeatRows=1, splitInRow=0)
    tabela.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), cor("primaria")),
                ("VALIGN", (0, 0), (-1, 0), "BOTTOM"),
                ("VALIGN", (0, 1), (-1, -1), "TOP"),
                ("LINEBELOW", (0, 1), (-1, -1), 0.4, cor("borda")),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
                *extras,
            ]
        )
    )
    return tabela


def _lado_a_lado(esquerda, direita, largura: float) -> Table:
    tabela = Table([[esquerda, direita]], colWidths=[largura / 2] * 2)
    tabela.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (0, 0), 0),
                ("RIGHTPADDING", (0, 0), (0, 0), 8),
                ("LEFTPADDING", (1, 0), (1, 0), 8),
                ("RIGHTPADDING", (1, 0), (1, 0), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return tabela


def _coluna(largura: float) -> float:
    return largura / 2 - 8


COR_DO_ESTILO = {"sucesso": "sucesso", "aviso": "aviso", "erro": "erro", "neutra": "texto-secundario"}


def _rotulo(codigo: str, rotulo: str, mapa) -> str:
    """O rótulo em negrito na cor da etiqueta da tela (o texto basta em preto e branco)."""
    estilo = COR_DO_ESTILO[mapa[codigo][0]]
    return (
        f'<font name="{NEGRITO}" color="{cor(estilo).hexval().replace("0x", "#")}">{escapar(rotulo)}</font>'
    )


def _situacao(s: dict, *, com_motivo: bool = True):
    html = _rotulo(s["codigo"], s["rotulo"], ESTILOS)
    if com_motivo:
        artigos = f" ({', '.join(s['artigos'])})" if s["artigos"] else ""
        html += f"<br/>{escapar(s['motivo'] + artigos)}"
    return marcado(html, "celula")


def _risco(r: dict | None, *, com_motivos: bool = False):
    if r is None:
        return p(VAZIO, estilos()["celula"])
    html = _rotulo(r["codigo"], r["rotulo"], ESTILOS_DO_RISCO)
    if com_motivos:
        html += "".join(f"<br/>{escapar(m)}" for m in r["motivos"])
    return marcado(html, "celula")


def _faixa_no_fundo(faixas, coluna: int) -> list:
    """Pinta a célula da nota com a cor da faixa de desempenho (o número continua escrito)."""
    return [
        ("BACKGROUND", (coluna, i), (coluna, i), cor(f"celula-{faixa}"))
        for i, faixa in enumerate(faixas, start=1)
        if faixa
    ]


def _legenda_das_faixas(limites) -> str:
    a, b, c = limites[:3]
    return (
        f"Cores das médias: crítica (abaixo de {a}), mediana ({a} a menos de {b}), boa ({b} a menos de {c}) "
        f"e excelente ({c} ou mais)."
    )


def _lista_de_sugestoes(sugestoes, *, com_disciplinas: bool = False) -> list:
    e = estilos()
    saida = []
    for s in sugestoes:
        em = f" Em: {escapar(', '.join(s['disciplinas']))}." if com_disciplinas else ""
        saida.append(
            Paragraph(
                f"<b>{escapar(s['titulo'])}.</b> {escapar(s['texto'])}{em} "
                f'<font color="{cor("texto-secundario").hexval().replace("0x", "#")}">'
                f"[{escapar(s['fundamento'])}]</font>",
                e["item"],
                bulletText="•",
            )
        )
    return saida


def _sobre_o_relatorio(dados: dict, largura: float) -> list:
    """De onde vêm os números: versão de cada boletim, regras usadas e como ler."""
    e = estilos()
    linhas = [
        [
            p(f["disciplina"], e["celula"]),
            p(f["diario"], e["celula"]),
            p(f["ano_letivo"], e["celula"]),
            p(f"versão {f['versao']}, até o {f['bimestre_corte']}º bimestre", e["celula"]),
            p(_data(f["confirmada_em"]), e["celula"]),
        ]
        for f in dados["fontes"]
    ]
    partes = [
        CondPageBreak(60 * mm),
        p("De onde vêm os números", e["secao"]),
        _tabela(
            ["Disciplina", "Diário", "Ano", "Boletim usado", "Confirmado em"],
            linhas,
            [largura * f for f in (0.36, 0.11, 0.09, 0.27, 0.17)],
        ),
        Spacer(1, 6),
    ]
    for r in dados["regras"]:
        partes.append(
            p(
                f"Regras de {r['ano_letivo']} (Regimento Didático): rendimento satisfatório a partir de "
                f"{r['rendimento_satisfatorio_minimo']}; Avaliação Final a partir de "
                f"{r['media_minima_avaliacao_final']}; frequência mínima de "
                f"{r['frequencia_minima_percentual']}%; "
                f"alerta do Conselho acima de {r['alerta_do_conselho_percentual']}% da turma. Cálculo "
                f"{r['versao_do_calculo']}, regras {r['assinatura']}.",
                e["nota"],
            )
        )
    partes.append(
        p(
            "“–” é nota ausente, não zero. Os números aparecem arredondados como na tela; as regras "
            "usam o valor exato. Este arquivo tem dados pessoais de estudantes: guarde e compartilhe só com "
            "quem precisa deles.",
            e["nota"],
        )
    )
    return partes


# --- Diário -----------------------------------------------------------------------------------------


def _diario(c: Conjunto, largura: float) -> list:
    e, dados = estilos(), c.dados
    d, fonte, regras = dados["diario"], dados["fontes"][0], dados["regras"][0]
    geral = dados["resumo_da_media"]
    riscos = {r["codigo"]: r["quantidade"] for r in dados["riscos"]}
    satisfatorio = regras["rendimento_satisfatorio_minimo"]
    partes = [
        *_titulo(TITULOS["diario"], d["disciplina"]),
        _ficha(
            [
                ("Curso", d["curso"]),
                ("Turma", d["turma"] or "sem turma"),
                ("Professor", d["professor"] or "sem professor"),
                ("Diário", f"{d['codigo']} · {d['codigo_da_disciplina']}"),
                ("Ano letivo", f"{d['ano_letivo']}/{d['periodo_letivo']}"),
                ("Notas", "ano completo" if d["ano_completo"] else f"até o {d['bimestre_corte']}º bimestre"),
                (
                    "Versão",
                    f"{fonte['versao']}{' (vigente)' if d['versao_vigente'] else ' (anterior à vigente)'}, "
                    f"confirmada em {_data(fonte['confirmada_em'])}",
                ),
                ("Aulas", f"{d['aulas_dadas']} dadas de {d['aulas_previstas']} previstas"),
            ],
            largura,
        ),
        Spacer(1, 8),
        _indicadores(
            [
                (valor(geral["n"]), "estudantes com média"),
                (valor(geral["media"]), "média da turma"),
                (valor(geral["mediana"]), "mediana"),
                (valor(geral["percentual_satisfatorio"], "%"), f"com {satisfatorio} ou mais"),
                (valor(riscos["ALTO"] + riscos["CRITICO"]), "em risco alto ou crítico"),
            ],
            largura,
        ),
        Spacer(1, 6),
    ]
    alertas = [
        x for x in dados["estatisticas"] if x["alerta_do_conselho"] and x["alerta_do_conselho"]["dispara"]
    ]
    if alertas:
        etapas = "; ".join(
            f"{x['etapa']} ({valor(x['alerta_do_conselho']['percentual'], '%')} da turma)" for x in alertas
        )
        partes.append(
            _quadro(
                f"<b>Alerta para o Conselho de Classe (Art. 64):</b> mais de "
                f"{regras['alerta_do_conselho_percentual']}% da turma ficou abaixo de {satisfatorio} em "
                f"{escapar(etapas)}.",
                "aviso",
                largura,
            )
        )
    meia = _coluna(largura)
    g = c.graficos
    partes += [
        Spacer(1, 6),
        _lado_a_lado(Histograma(g["histograma"], meia), Segmentos(g["faixas"], meia), largura),
        _lado_a_lado(Linhas(g["evolucao"], meia), Caixas(g["caixas"], meia), largura),
        *_estatisticas_do_diario(dados, largura),
        *_estudantes_em_atencao(dados, largura),
        *_listas_por_faixa(dados),
        *_todos_os_estudantes(dados, largura),
    ]
    if dados["sugestoes_da_turma"]:
        partes += [
            CondPageBreak(35 * mm),
            p("Sugestões para a turma", e["secao"]),
            *_lista_de_sugestoes(dados["sugestoes_da_turma"]),
        ]
    return partes + _sobre_o_relatorio(dados, largura)


def _estatisticas_do_diario(dados: dict, largura: float) -> list:
    e = estilos()
    titulos, *linhas = tabelas.estatisticas_do_diario(dados)
    corpo = [
        [p(rotulo, e["celula"]), *(p(v if isinstance(v, str) else valor(v), e["numero"]) for v in valores)]
        for rotulo, *valores in linhas
    ]
    etapas = len(titulos) - 1
    primeira = largura * 0.28
    tabela = _tabela(
        titulos,
        corpo,
        [primeira] + [(largura - primeira) / etapas] * etapas,
        numericas=range(1, etapas + 1),
        extras=[("TOPPADDING", (0, 1), (-1, -1), 1.5), ("BOTTOMPADDING", (0, 1), (-1, -1), 2.5)],
    )
    return [KeepTogether([p("Estatísticas por etapa", e["secao"]), tabela])]


def _estudantes_em_atencao(dados: dict, largura: float) -> list:
    """A lista por risco: quem está em risco crítico, alto ou moderado, com os motivos e as sugestões."""
    e = estilos()
    ordem = {"CRITICO": 0, "ALTO": 1, "MODERADO": 2}
    alunos = [
        a for a in dados["estudantes"] if a["risco_estimado"] and a["risco_estimado"]["codigo"] in ordem
    ]
    alunos.sort(key=lambda a: (ordem[a["risco_estimado"]["codigo"]], a["media"] or 0, a["ordem"]))
    titulo = p(f"Estudantes em risco ({len(alunos)})", e["secao"])
    if not alunos:
        return [titulo, p("Nenhum estudante em risco moderado, alto ou crítico.", e["texto"])]
    completo = dados["diario"]["ano_completo"]
    linhas = [
        [
            p(a["nome"], e["celula-forte"]),
            p(valor(a["media"]), e["numero-forte"]),
            _risco(a["risco_estimado"], com_motivos=True),
            _situacao(a["situacao_estimada"]) if completo else p(a["projecao"] or VAZIO, e["celula"]),
            p(
                "; ".join(s["titulo"] for s in a["sugestoes"][:SUGESTOES_POR_ESTUDANTE]) or VAZIO,
                e["celula"],
            ),
        ]
        for a in alunos
    ]
    tabela = _tabela(
        ["Estudante", "Média", "Risco e motivos", "Situação" if completo else "Projeção", "Sugestões"],
        linhas,
        [largura * f for f in (0.2, 0.08, 0.24, 0.24, 0.24)],
        numericas={1},
        extras=_faixa_no_fundo([a["faixa"] for a in alunos], 1),
    )
    return [CondPageBreak(45 * mm), titulo, tabela]


def _listas_por_faixa(dados: dict) -> list:
    e = estilos()
    partes = [CondPageBreak(35 * mm), p("Estudantes por faixa de desempenho", e["secao"])]
    for faixa, nome in NOMES_DAS_FAIXAS.items():
        alunos = [a for a in dados["estudantes"] if a["faixa"] == faixa]
        alunos.sort(key=lambda a: (-a["media"], ordem_alfabetica(a["nome"])))
        nomes = "; ".join(f"{a['nome']} ({valor(a['media'])})" for a in alunos) or "ninguém"
        partes.append(marcado(f"<b>{nome} ({len(alunos)}):</b> {escapar(nomes)}", "texto"))
    sem_media = [a["nome"] for a in dados["estudantes"] if a["faixa"] is None and not a["cancelado"]]
    if sem_media:
        partes.append(p(f"Sem nota ({len(sem_media)}): {'; '.join(sem_media)}", e["texto"]))
    return partes


def _todos_os_estudantes(dados: dict, largura: float) -> list:
    e = estilos()
    linhas = []
    for a in dados["estudantes"]:
        f = a["frequencia"]
        linhas.append(
            [
                p(a["ordem"], e["numero"]),
                [p(a["nome"], e["celula-forte"]), p(a["matricula"], e["celula-nota"])],
                *(p(valor(n), e["numero"]) for n in a["notas"]),
                p(valor(a["media"]), e["numero-forte"]),
                p(valor(f["presenca_percentual"], "%") if f else VAZIO, e["numero"]),
                _situacao(a["situacao_estimada"], com_motivo=False),
                _risco(a["risco_estimado"]),
                p(f"{a['posicao']}º" if a["posicao"] else VAZIO, e["numero"]),
            ]
        )
    fracoes = (0.045, 0.265, 0.06, 0.06, 0.06, 0.06, 0.07, 0.08, 0.14, 0.105, 0.055)
    tabela = _tabela(
        ["#", "Estudante", "1º", "2º", "3º", "4º", "Média", "Pres.", "Situação", "Risco", "Pos."],
        linhas,
        [largura * f for f in fracoes],
        numericas={0, 2, 3, 4, 5, 6, 7, 10},
        extras=_faixa_no_fundo([a["faixa"] for a in dados["estudantes"]], 6),
    )
    return [
        CondPageBreak(45 * mm),
        p("Notas e situação de cada estudante", e["secao"]),
        tabela,
        Spacer(1, 4),
        p(
            f"{_legenda_das_faixas(dados['regras'][0]['faixas_de_desempenho'])} Situação, risco e posição "
            "são estimativas. Pres.: presença até agora neste diário. Pos.: posição na turma, com empates no "
            "mesmo lugar (só para professores e coordenação).",
            e["nota"],
        ),
    ]


# --- Turma ------------------------------------------------------------------------------------------


def _turma(c: Conjunto, largura: float) -> list:
    e, dados = estilos(), c.dados
    t, r, regras = dados["turma"], dados["resumo"], dados["regras"][0]
    satisfatorio = regras["rendimento_satisfatorio_minimo"]
    partes = [
        *_titulo(
            f"{TITULOS['turma']} {t['identificador']}",
            f"{t['curso']} · {t['serie']}º ano · {t['ano_letivo']}",
        ),
        _indicadores(
            [
                (valor(r["estudantes"]), "estudantes com notas"),
                (f"{r['disciplinas_com_notas']} de {r['disciplinas']}", "disciplinas com notas"),
                (valor(r["disciplinas_com_alerta_do_conselho"]), "com alerta do Conselho (Art. 64)"),
                (valor(r["estudantes_com_media_abaixo"]), f"com alguma média abaixo de {satisfatorio}"),
                (valor(r["estudantes_em_risco"]), "em risco alto ou crítico em alguma disciplina"),
            ],
            largura,
        ),
        Spacer(1, 6),
    ]
    if t["visao_parcial"]:
        partes.append(
            _quadro(
                "Este relatório tem só as disciplinas de quem o gerou. A situação do ano de cada estudante "
                "considera só essas disciplinas.",
                "info",
                largura,
            )
        )
    linhas = [
        [
            [p(d["disciplina"], e["celula-forte"]), p(d["professor"] or "sem professor", e["celula-nota"])],
            p(_ate_onde(d), e["celula"]),
            p(valor(d["media"]), e["numero-forte"]),
            p(valor(d["percentual_satisfatorio"], "%"), e["numero"]),
            p(valor(d["em_risco"]), e["numero"]),
            p("; ".join(d["alertas_do_conselho"]) or VAZIO, e["celula"]),
        ]
        for d in dados["disciplinas"]
    ]
    meia = _coluna(largura)
    tabela = _tabela(
        ["Disciplina", "Notas", "Média", f"{satisfatorio}+", "Em risco", "Alerta (Art. 64)"],
        linhas,
        [meia * f for f in (0.36, 0.16, 0.11, 0.12, 0.1, 0.15)],
        numericas={2, 3, 4},
    )
    # Lado a lado só com até 10 disciplinas: uma célula de tabela não se divide entre páginas.
    if len(dados["disciplinas"]) <= 10:
        partes.append(_lado_a_lado(Barras(c.graficos["medias"], meia), tabela, largura))
    else:
        partes += [Barras(c.graficos["medias"], largura), Spacer(1, 6), tabela]
    com_notas = [d for d in dados["disciplinas"] if d["com_notas"]]
    partes.append(CondPageBreak(70 * mm))
    partes.append(p("Estudantes × disciplinas", e["secao"]))
    for inicio in range(0, len(com_notas), DISCIPLINAS_POR_MAPA):
        partes += [_mapa(dados, com_notas[inicio : inicio + DISCIPLINAS_POR_MAPA], largura), Spacer(1, 6)]
    partes.append(
        p(
            f"{_legenda_das_faixas(regras['faixas_de_desempenho'])} Primeiro, quem tem mais médias abaixo de "
            f"{satisfatorio}. A situação do ano junta as disciplinas pelas regras dos Arts. 89, 92 a 94 do "
            "Regimento e é uma estimativa: quem decide é o Conselho de Classe.",
            e["nota"],
        )
    )
    return partes + _sobre_o_relatorio(dados, largura)


def _ate_onde(d: dict) -> str:
    if not d["com_notas"]:
        return "sem notas"
    return "ano completo" if d["ano_completo"] else f"até o {d['bimestre_corte']}º bim."


def _mapa(dados: dict, disciplinas, largura: float) -> Table:
    e = estilos()
    nome, abaixo, situacao = 58 * mm, 14 * mm, 58 * mm
    por_disciplina = min((largura - nome - abaixo - situacao) / len(disciplinas), 24 * mm)
    situacao = largura - nome - abaixo - por_disciplina * len(disciplinas)
    linhas, extras = [], []
    for i, aluno in enumerate(dados["estudantes"], start=1):
        medias = {d["diario"]: d for d in aluno["disciplinas"]}
        celulas = []
        for j, d in enumerate(disciplinas, start=1):
            item = medias.get(d["diario"])
            celulas.append(p(valor(item["media"]) if item else VAZIO, e["numero"]))
            if item and item["faixa"]:
                extras.append(("BACKGROUND", (j, i), (j, i), cor(f"celula-{item['faixa']}")))
        linhas.append(
            [
                p(aluno["nome"], e["celula-forte"]),
                *celulas,
                p(aluno["medias_abaixo"], e["numero-forte"]),
                _situacao(aluno["situacao_do_ano_estimada"], com_motivo=situacao > 80 * mm),
            ]
        )
    satisfatorio = dados["regras"][0]["rendimento_satisfatorio_minimo"]
    return _tabela(
        [
            "Estudante",
            *(
                p(d["disciplina"], e["celula-titulo-numero"])
                if por_disciplina >= LARGURA_DO_NOME_DEITADO
                else TextoEmPe(d["disciplina"], 38 * mm)
                for d in disciplinas
            ),
            f"Abaixo de {satisfatorio}",
            "Situação do ano (estimativa)",
        ],
        linhas,
        [nome, *[por_disciplina] * len(disciplinas), abaixo, situacao],
        numericas={len(disciplinas) + 1},
        extras=extras,
    )


# --- Estudante --------------------------------------------------------------------------------------


def _estudante(c: Conjunto, largura: float) -> list:
    e, dados = estilos(), c.dados
    aluno = dados["estudante"]
    turmas = ", ".join(f"{t['identificador']} ({t['ano_letivo']})" for t in aluno["turmas"])
    partes = _titulo(
        aluno["nome"],
        f"{TITULOS['estudante']} · matrícula {aluno['matricula']}" + (f" · turma {turmas}" if turmas else ""),
    )
    if aluno["visao_parcial"]:
        partes.append(
            _quadro("Aqui estão só as disciplinas que quem gerou o relatório pode ver.", "info", largura)
        )
    if c.graficos["por_ano"]:
        partes += [Spacer(1, 6), Linhas(c.graficos["por_ano"], largura)]
    for ano in dados["anos"]:
        partes += _ano_do_estudante(ano, c.graficos["anos"][ano["ano_letivo"]], dados, largura)
    partes.append(
        p(
            f"{_legenda_das_faixas(dados['regras'][0]['faixas_de_desempenho'])} “À frente de” é a parte dos "
            "colegas com média menor. Situação, risco e posição são estimativas.",
            e["nota"],
        )
    )
    return partes + _sobre_o_relatorio(dados, largura)


def _ano_do_estudante(ano: dict, graficos: dict, dados: dict, largura: float) -> list:
    e = estilos()
    regras = next(r for r in dados["regras"] if r["ano_letivo"] == ano["ano_letivo"])
    partes = [CondPageBreak(70 * mm), p(f"Ano letivo de {ano['ano_letivo']}", e["secao"])]
    if ano["disciplinas"]:
        do_ano = ano["situacao_do_ano_estimada"]
        artigos = f" ({', '.join(do_ano['artigos'])})" if do_ano["artigos"] else ""
        partes += [
            _indicadores(
                [
                    (valor(ano["media"]), "média das disciplinas"),
                    (
                        valor(ano["disciplinas_abaixo"]),
                        f"disciplinas abaixo de {regras['rendimento_satisfatorio_minimo']}",
                    ),
                    (valor(len(ano["disciplinas"])), "disciplinas com notas"),
                ],
                largura,
            ),
            Spacer(1, 5),
            marcado(
                "<b>Situação do ano (estimativa):</b> "
                f"{_rotulo(do_ano['codigo'], do_ano['rotulo'], ESTILOS)}. "
                f"{escapar(do_ano['motivo'] + artigos)}",
                "texto",
            ),
            Spacer(1, 6),
            _tabela_do_ano(ano, largura),
            Spacer(1, 4),
            _lado_a_lado(
                Linhas(graficos["evolucao"], _coluna(largura)),
                Barras(graficos["por_disciplina"], _coluna(largura)),
                largura,
            ),
        ]
    if ano["sugestoes"]:
        partes += [
            CondPageBreak(30 * mm),
            p("Sugestões de acompanhamento", e["grupo"]),
            Spacer(1, 3),
            *_lista_de_sugestoes(ano["sugestoes"], com_disciplinas=True),
        ]
    if ano["disciplinas_sem_notas"]:
        nomes = ", ".join(f"{d['disciplina']} ({d['diario']})" for d in ano["disciplinas_sem_notas"])
        partes.append(p(f"Sem notas confirmadas ainda: {nomes}.", e["nota"]))
    return partes


def _tabela_do_ano(ano: dict, largura: float) -> Table:
    e = estilos()
    linhas = []
    for d in ano["disciplinas"]:
        f = d["frequencia"]
        a_frente = d["a_frente_de_percentual"]
        linhas.append(
            [
                [
                    p(d["disciplina"], e["celula-forte"]),
                    p("ano completo" if d["ano_completo"] else f"até o {d['bimestre_corte']}º bim.",
                      e["celula-nota"]),
                ],
                *(p(valor(n), e["numero"]) for n in d["notas"]),
                p(valor(d["media"]), e["numero-forte"]),
                p(valor(f["presenca_percentual"], "%") if f else VAZIO, e["numero"]),
                _situacao(d["situacao_estimada"]),
                _risco(d["risco_estimado"]),
                p(valor(a_frente, "%"), e["numero"]),
            ]
        )  # fmt: skip
    return _tabela(
        ["Disciplina", "1º", "2º", "3º", "4º", "Média", "Pres.", "Situação e motivo", "Risco", "À frente de"],
        linhas,
        [largura * f for f in (0.19, 0.06, 0.06, 0.06, 0.06, 0.07, 0.08, 0.24, 0.1, 0.08)],
        numericas={1, 2, 3, 4, 5, 6, 9},
        extras=_faixa_no_fundo([d["faixa"] for d in ano["disciplinas"]], 5),
    )


CORPOS = {"diario": _diario, "turma": _turma, "estudante": _estudante}


def em_pdf(c: Conjunto) -> bytes:
    saida = io.BytesIO()
    documento = Documento(
        saida,
        titulo=TITULOS[c.tipo],  # sem o nome do estudante: o título aparece fora do arquivo
        aviso=c.dados["aviso"],
        origem=f"SUAP V2 · IFPB · gerado em {_data(c.dados['gerado_em'])} por {c.dados['gerado_por']}",
        paisagem=c.tipo == "turma",
    )
    documento.montar(CORPOS[c.tipo](c, documento.width))
    return saida.getvalue()
