"""As tabelas de um relatório, comuns ao CSV e ao Excel: colunas com nome estável, título e tipo.

``chave`` é o cabeçalho do CSV: não muda sem subir ``conjunto.VERSAO_DO_ESQUEMA``, porque há quem ligue
planilhas e programas a ele (documentado em ``docs/design/formatos-de-exportacao.md``). ``titulo`` é o
texto mostrado no Excel.
"""

from collections.abc import Callable
from dataclasses import dataclass

from apps.analytics.apresentacao import MODAS_LISTADAS, numero
from apps.analytics.indicadores import ROTULOS_DO_RESUMO

BIMESTRES = (1, 2, 3, 4)
SEPARADOR = " | "  # entre vários textos numa célula só


@dataclass(frozen=True)
class Coluna:
    chave: str
    titulo: str
    valor: Callable
    largura: int = 14
    nota: bool = False  # nota de 0 a 100: o Excel pinta pela faixa de desempenho


@dataclass(frozen=True)
class Tabela:
    colunas: list[Coluna]
    linhas: list

    def valores(self):
        """As linhas já com os valores, na ordem das colunas."""
        for linha in self.linhas:
            yield [coluna.valor(linha) for coluna in self.colunas]


def _campo(*caminho):
    """Lê ``linha[a][b]...``; se algo no caminho falta, a célula fica vazia."""

    def ler(linha):
        for chave in caminho:
            if linha is None:
                return None
            linha = linha[chave]
        return linha

    return ler


def _juntar(*caminho):
    ler = _campo(*caminho)
    return lambda linha: SEPARADOR.join(ler(linha) or [])


def _fixo(valor):
    return lambda linha: valor


def _nota(k: int):
    return lambda linha: linha["notas"][k - 1]


def _colunas_das_notas() -> list[Coluna]:
    return [
        Coluna(f"nota_{k}_bimestre", f"{k}º bimestre", _nota(k), largura=11, nota=True) for k in BIMESTRES
    ]


def _colunas_da_frequencia() -> list[Coluna]:
    return [
        Coluna("presenca_percentual", "Presença (%)", _campo("frequencia", "presenca_percentual"), 13),
        Coluna("faltas", "Faltas", _campo("frequencia", "faltas"), 9),
        Coluna("faltas_ate_o_limite", "Faltas até o limite", _campo("frequencia", "faltas_ate_o_limite"), 17),
    ]


def _colunas_da_analise() -> list[Coluna]:
    return [
        Coluna("situacao_estimada", "Situação (estimativa)", _campo("situacao_estimada", "rotulo"), 34),
        Coluna("motivo_da_situacao", "Motivo da situação", _campo("situacao_estimada", "motivo"), 50),
        Coluna("risco_estimado", "Risco (estimativa)", _campo("risco_estimado", "rotulo"), 18),
        Coluna("motivos_do_risco", "Motivos do risco", _juntar("risco_estimado", "motivos"), 50),
        Coluna("projecao", "Projeção", _campo("projecao"), 50),
    ]


def estudantes_do_diario(dados: dict, *, com_origem: bool = True) -> Tabela:
    """Uma linha por estudante. ``com_origem``: repete diário, versão e corte (para o CSV, que não tem
    outro lugar para dizer de onde vieram as notas)."""
    d, fonte = dados["diario"], dados["fontes"][0]
    origem = [
        Coluna("ano_letivo", "Ano letivo", _fixo(d["ano_letivo"])),
        Coluna("turma", "Turma", _fixo(d["turma"])),
        Coluna("diario", "Diário", _fixo(d["codigo"])),
        Coluna("disciplina", "Disciplina", _fixo(d["disciplina"])),
        Coluna("versao", "Versão", _fixo(fonte["versao"])),
        Coluna("bimestre_corte", "Notas até o bimestre", _fixo(d["bimestre_corte"])),
    ]
    colunas = [
        Coluna("matricula", "Matrícula", _campo("matricula"), 16),
        Coluna("nome", "Estudante", _campo("nome"), 38),
        *_colunas_das_notas(),
        Coluna("media", "Média", _campo("media"), 9, nota=True),
        *_colunas_da_frequencia(),
        Coluna("posicao", "Posição", _campo("posicao"), 9),
        *_colunas_da_analise(),
        Coluna(
            "sugestoes",
            "Sugestões",
            lambda linha: SEPARADOR.join(s["titulo"] for s in linha["sugestoes"]),
            50,
        ),
    ]
    return Tabela([*(origem if com_origem else []), *colunas], dados["estudantes"])


def notas_da_turma(dados: dict) -> Tabela:
    """Uma linha por estudante e disciplina (o CSV tem sempre as mesmas colunas)."""
    linhas = [{"estudante": e} | d for e in dados["estudantes"] for d in e["disciplinas"]]
    cortes = {d["diario"]: d["bimestre_corte"] for d in dados["disciplinas"]}
    return Tabela(
        [
            Coluna("ano_letivo", "Ano letivo", _fixo(dados["turma"]["ano_letivo"])),
            Coluna("turma", "Turma", _fixo(dados["turma"]["identificador"])),
            Coluna("matricula", "Matrícula", _campo("estudante", "matricula"), 16),
            Coluna("nome", "Estudante", _campo("estudante", "nome"), 38),
            Coluna("diario", "Diário", _campo("diario")),
            Coluna("disciplina", "Disciplina", _campo("disciplina"), 34),
            Coluna("bimestre_corte", "Notas até o bimestre", lambda linha: cortes[linha["diario"]]),
            Coluna("media", "Média", _campo("media"), 9, nota=True),
            Coluna("situacao_estimada", "Situação (estimativa)", _campo("situacao_estimada"), 34),
            Coluna("risco_estimado", "Risco (estimativa)", _campo("risco_estimado"), 18),
            Coluna(
                "situacao_do_ano_estimada",
                "Situação do ano (estimativa)",
                _campo("estudante", "situacao_do_ano_estimada", "rotulo"),
                34,
            ),
        ],
        linhas,
    )


def mapa_da_turma(dados: dict) -> Tabela:
    """Estudante × disciplina, como na tela (aba "Alunos" do Excel)."""

    def media_em(codigo):
        return lambda linha: next((d["media"] for d in linha["disciplinas"] if d["diario"] == codigo), None)

    return Tabela(
        [
            Coluna("matricula", "Matrícula", _campo("matricula"), 16),
            Coluna("nome", "Estudante", _campo("nome"), 38),
            *(
                Coluna(d["diario"], d["disciplina"], media_em(d["diario"]), 16, nota=True)
                for d in dados["disciplinas"]
                if d["com_notas"]
            ),
            Coluna("medias_abaixo", "Médias abaixo do mínimo", _campo("medias_abaixo"), 16),
            Coluna("disciplinas_em_risco", "Disciplinas em risco", _campo("disciplinas_em_risco"), 14),
            Coluna(
                "situacao_do_ano_estimada",
                "Situação do ano (estimativa)",
                _campo("situacao_do_ano_estimada", "rotulo"),
                34,
            ),
            Coluna(
                "motivo_da_situacao", "Motivo da situação", _campo("situacao_do_ano_estimada", "motivo"), 60
            ),
        ],
        dados["estudantes"],
    )


def notas_do_estudante(dados: dict) -> Tabela:
    """Uma linha por ano e disciplina."""
    e = dados["estudante"]
    linhas = [{"ano_letivo": a["ano_letivo"]} | d for a in dados["anos"] for d in a["disciplinas"]]
    return Tabela(
        [
            Coluna("matricula", "Matrícula", _fixo(e["matricula"]), 16),
            Coluna("nome", "Estudante", _fixo(e["nome"]), 38),
            Coluna("ano_letivo", "Ano letivo", _campo("ano_letivo"), 11),
            Coluna("diario", "Diário", _campo("diario"), 11),
            Coluna("disciplina", "Disciplina", _campo("disciplina"), 34),
            Coluna("versao", "Versão", _campo("versao"), 9),
            Coluna("bimestre_corte", "Notas até o bimestre", _campo("bimestre_corte"), 12),
            *_colunas_das_notas(),
            Coluna("media", "Média", _campo("media"), 9, nota=True),
            *_colunas_da_frequencia(),
            Coluna(
                "a_frente_de_percentual", "À frente de (% da turma)", _campo("a_frente_de_percentual"), 15
            ),
            *_colunas_da_analise(),
        ],
        linhas,
    )


PRINCIPAL = {
    "diario": estudantes_do_diario,
    "turma": notas_da_turma,
    "estudante": notas_do_estudante,
}


def principal(dados: dict) -> Tabela:
    """A tabela do CSV: uma por arquivo, sempre com as mesmas colunas em cada tipo de relatório."""
    return PRINCIPAL[dados["tipo"]](dados)


def texto_das_modas(modas: list) -> str:
    """Como na tela: até 3 modas, a lista; acima disso, só quantas são (o JSON leva todas)."""
    if len(modas) > MODAS_LISTADAS:
        return f"{len(modas)} notas empatadas"
    return ", ".join(numero(str(m)) for m in modas) or "não há"


def estatisticas_do_diario(dados: dict) -> list[list]:
    """Indicador × etapa (a mesma tabela da tela), com a linha de títulos."""
    etapas = dados["estatisticas"]
    linhas = [["Indicador", *(e["etapa"] for e in etapas)]]
    for chave, rotulo in ROTULOS_DO_RESUMO:
        valores = [texto_das_modas(e[chave]) if chave == "modas" else e[chave] for e in etapas]
        linhas.append([rotulo, *valores])
    alertas = [e["alerta_do_conselho"] for e in etapas]
    linhas.append(["% abaixo do satisfatório (Art. 64)", *(a["percentual"] if a else None for a in alertas)])
    linhas.append(
        [
            "Alerta de Conselho de Classe",
            *(("sim" if a["dispara"] else "não") if a else None for a in alertas),
        ]
    )
    return linhas
