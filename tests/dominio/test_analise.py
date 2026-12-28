"""Learning analytics (E5): risco, projeção, recomendações, comparação e modelo opcional."""

import random
from decimal import Decimal as D

import pytest

from dominio.analise import comparacao, modelo, projecao, recomendacoes, risco
from dominio.analise.risco import Nivel
from dominio.regras.frequencia import situacao_de_frequencia
from dominio.regras.parametros import Parametros

P = Parametros()


# --- Risco (ID 8) -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("nota", "nivel"),
    [
        (100, Nivel.ADEQUADO),  # ótimo
        (80, Nivel.ADEQUADO),  # bom
        (D("79.99"), Nivel.ATENCAO),
        (70, Nivel.ATENCAO),  # "mais ou menos"
        (D("69.99"), Nivel.MODERADO),  # "algo está acontecendo"
        (40, Nivel.MODERADO),
        (D("39.99"), Nivel.ALTO),  # "indo mal"
        (30, Nivel.ALTO),
        (D("29.99"), Nivel.CRITICO),  # "péssimo"
        (0, Nivel.CRITICO),
    ],
)
def test_nivel_pela_qualidade_da_nota(nota, nivel):
    assert risco.nivel_da_nota(nota, P) == nivel


def test_risco_pela_media_e_pela_ultima_nota():
    r = risco.avaliar([90, 85, None, None], D("87.5"), P, corte=2)
    assert (r.nivel, r.rotulo) == (Nivel.ADEQUADO, "Adequado")
    assert r.motivos[0].texto == "Média 87,5: bom a ótimo."
    pior = risco.avaliar([90, 50, None, None], 70, P, corte=2)  # média 70, mas a última nota foi 50
    assert pior.nivel == Nivel.MODERADO
    assert "Nota do 2º bimestre: 50" in pior.motivos[0].texto
    assert {m.tipo for m in pior.motivos} >= {"ULTIMA_NOTA", "MEDIA", "QUEDA"}  # caiu 40 pontos


def test_motivo_mostra_a_media_com_ate_2_casas():
    """A média de 3 bimestres pode ser uma dízima (145 / 3): na tela aparecia "48,333333..."."""
    r = risco.avaliar([50, 20, 75, None], D(145) / 3, P, corte=3)
    assert any(m.texto.startswith("Média 48,33:") for m in r.motivos)


def test_queda_brusca_sobe_para_atencao():
    r = risco.avaliar([100, 85, None, None], D("92.5"), P, corte=2)  # caiu 15
    assert r.nivel == Nivel.ATENCAO
    assert r.motivos[0].texto == "Caiu 15 pontos do 1º para o 2º bimestre."
    assert risco.avaliar([100, 86, None, None], 93, P, corte=2).nivel == Nivel.ADEQUADO  # caiu 14


def test_nota_que_falta_rendimento_nulo_e_faltas():
    sem_nota = risco.avaliar([90, None, None, None], 90, P, corte=2)
    assert sem_nota.nivel == Nivel.ATENCAO
    assert sem_nota.motivos[0].fundamento == "Regimento, Arts. 59 a 61"
    assert risco.avaliar([None, 90, 90, None], 90, P).motivos[0].tipo == "SEM_NOTA"  # sem corte: pela vizinha
    nulo = risco.avaliar([0, 0, None, None], 0, P, corte=2)
    assert nulo.nivel == Nivel.CRITICO
    assert any(m.fundamento == "Regimento, Art. 95" for m in nulo.motivos)
    alerta = situacao_de_frequencia(40, 80, 12, P)  # 12 de 20 faltas permitidas
    assert risco.avaliar([90, 90, None, None], 90, P, alerta, corte=2).nivel == Nivel.MODERADO
    acima = situacao_de_frequencia(80, 80, 21, P)
    r = risco.avaliar([90, 90, 90, 90], 90, P, acima, corte=4)
    assert (r.nivel, r.motivos[0].tipo) == (Nivel.CRITICO, "FALTAS")
    assert risco.avaliar([None] * 4, None, P) is None


# --- Projeção (ID 25) -------------------------------------------------------------------------


def test_projecao_alcancavel_com_a_conta_a_mostra():
    p = projecao.projetar([60, 70, None, None], P)
    assert (p.caso, p.lancadas, p.restantes) == (projecao.Caso.ALCANCAVEL, 2, 2)
    assert p.media_necessaria == 75  # (280 − 130) / 2
    assert p.media_anual_maxima == D("82.5")
    assert p.af_se_mantiver == 28  # média atual 65 → ⌈(500 − 390)/4⌉ = ⌈27,5⌉
    assert "Precisa de média 75 nos 2 bimestres restantes" in p.texto
    assert "vai precisar de 28 na Avaliação Final" in p.texto


def test_projecao_garantida_no_ritmo_e_dependente_da_af():
    garantida = projecao.projetar([100, 100, 90, None], P)
    assert garantida.caso == projecao.Caso.GARANTIDA  # precisa de −10
    assert "já está garantida" in garantida.texto
    assert "No ritmo atual" in projecao.projetar([80, 80, None, None], P).texto
    af = projecao.projetar([20, 20, 30, None], P)
    assert af.caso == projecao.Caso.DEPENDE_DA_AF
    assert af.media_anual_maxima == D("42.5")
    assert "Com a média atual, precisaria de 90 nela." in af.texto  # média 23,33 → ⌈(500 − 140)/4⌉
    sem_saida = projecao.projetar([10, 10, 10, None], P)  # média 10: nem 100 na AF basta
    assert "Conselho de Classe" in sem_saida.texto
    um_bimestre = projecao.projetar([60, 60, 60, None], P)
    assert "no bimestre restante" in um_bimestre.texto
    assert "nem a nota máxima na Avaliação Final" in projecao.projetar([10, None, None, None], P).texto


def test_projecao_sem_notas_ou_ano_completo():
    assert projecao.projetar([None] * 4, P) is None
    assert projecao.projetar([70, 70, 70, 70], P) is None
    sem_nota = projecao.projetar([60, None, 70, None], P)  # o 2º sem nota conta como ainda por fazer
    assert (sem_nota.lancadas, sem_nota.restantes) == (2, 2)


# --- Recomendações (ID 26) --------------------------------------------------------------------


def _codigos(lista):
    return [r.codigo for r in lista]


def test_recomendacoes_so_disparam_nas_condicoes():
    abaixo = risco.avaliar([90, 60, None, None], 75, P, corte=2)
    codigos = _codigos(recomendacoes.para_o_estudante(abaixo, [90, 60, None, None], P, corte=2))
    assert codigos == [
        "AVALIACAO_DE_RECUPERACAO",
        "ESTUDOS_DE_RECUPERACAO",
        "ESCUTA",
        "DEVOLUTIVA",
        "ESTUDO_ATIVO",
    ]
    bom = risco.avaliar([90, 92, None, None], 91, P, corte=2)
    assert _codigos(recomendacoes.para_o_estudante(bom, [90, 92, None, None], P, corte=2)) == ["MONITORIA"]
    medio = risco.avaliar([80, 80, None, None], 80, P, corte=2)
    assert recomendacoes.para_o_estudante(medio, [80, 80, None, None], P, corte=2) == []


def test_recomendacoes_de_situacao_frequencia_e_nota_ausente():
    freq = situacao_de_frequencia(80, 80, 15, P)
    r = risco.avaliar([50, 60, None, 55], 55, P, freq, corte=4)
    codigos = _codigos(
        recomendacoes.para_o_estudante(
            r, [50, 60, None, 55], P, corte=4, codigo_da_situacao="CONSELHO_FINAL", frequencia=freq
        )
    )
    assert codigos[:3] == ["FREQUENCIA", "CONSELHO_DE_CLASSE", "NOTA_AUSENTE"]
    assert "AVALIACAO_DE_RECUPERACAO" not in codigos  # ano encerrado
    proj = projecao.projetar([20, 20, None, None], P)
    af = recomendacoes.para_o_estudante(
        risco.avaliar([20, 20, None, None], 20, P, corte=2), [20, 20, None, None], P, corte=2, projecao=proj
    )
    assert "PREPARAR_AVALIACAO_FINAL" in _codigos(af)
    todas = recomendacoes.CATALOGO.values()
    assert all(r.fundamento and r.texto and r.titulo for r in todas)


def test_recomendacoes_para_a_turma():
    def turma(**k):
        base = {"alerta_do_conselho": False, "media_da_turma": 80, "coeficiente_de_variacao": 10}
        base |= {"recuperacao_casos": 0, "recuperacao_percentual": None, "p": P}
        return _codigos(recomendacoes.para_a_turma(**(base | k)))

    assert turma() == []
    assert turma(alerta_do_conselho=True) == ["TURMA_CONSELHO", "TURMA_DIAGNOSTICO"]
    assert turma(media_da_turma=65) == ["TURMA_DIAGNOSTICO"]
    assert turma(coeficiente_de_variacao=31) == ["TURMA_HETEROGENEA"]
    assert turma(recuperacao_casos=5, recuperacao_percentual=40) == ["TURMA_RECUPERACAO"]
    assert turma(recuperacao_casos=4, recuperacao_percentual=0) == []  # poucos casos


# --- Comparação (ID 9) ------------------------------------------------------------------------


def test_comparacao_lado_a_lado_com_aviso_de_grupo_pequeno():
    c = comparacao.comparar(
        [
            comparacao.Grupo("3º A", [60, 70, 80, 90, 100], [70, 80], corte=4),
            comparacao.Grupo("3º B", [50, 60, None], [55, 60], corte=2),
        ]
    )
    a, b = c.itens
    assert c.media_do_conjunto == D(510) / 7
    assert (a.resumo.media, a.poucos_alunos, b.poucos_alunos) == (80, False, True)
    assert a.diferenca_para_o_conjunto == 80 - D(510) / 7
    assert b.resumo.ausentes == 1
    assert c.cortes_diferentes
    vazio = comparacao.comparar([comparacao.Grupo("sem notas", [None])])
    assert (vazio.media_do_conjunto, vazio.itens[0].diferenca_para_o_conjunto) == (None, None)


# --- Modelo opcional (ID 25, camada b) --------------------------------------------------------


def _exemplos(anos=(2022, 2023), por_ano=40, semente=7):
    rng = random.Random(semente)
    saida = []
    for ano in anos:
        for _ in range(por_ano):
            media = rng.uniform(30, 100)
            ultima = max(0, min(100, media + rng.uniform(-15, 15)))
            faltas = rng.uniform(0, 0.3)
            final = media * 0.8 + ultima * 0.2 - faltas * 40 + rng.uniform(-8, 8)
            saida.append(modelo.Exemplo(ano, media, ultima, faltas, final < 70))
    return saida


def test_modelo_aprende_com_dados_sinteticos_e_e_validado_no_ano_mais_recente():
    validado = modelo.treinar_e_validar(_exemplos())
    assert validado is not None
    assert (validado.anos_de_treino, validado.ano_de_teste) == ((2022,), 2023)
    assert validado.metricas.auc >= 0.9
    assert validado.metricas.brier < 0.15
    assert validado.metricas.sensibilidade > 0.5  # no limiar de 50%
    assert validado.metricas.especificidade > 0.5
    baixa = validado.modelo.probabilidade([0.35, 0.3, 0.2])
    alta = validado.modelo.probabilidade([0.95, 0.95, 0.0])
    assert baixa > 0.9  # nota baixa → muita chance de ficar abaixo de 70
    assert alta < 0.2


def test_modelo_so_aparece_com_historico_suficiente_e_qualidade():
    assert modelo.treinar_e_validar(_exemplos(anos=(2023,))) is None  # um ano só
    assert modelo.treinar_e_validar(_exemplos(por_ano=10)) is None  # poucos exemplos
    todos_bons = [modelo.Exemplo(a, 90, 90, 0, False) for a in (2022, 2023) for _ in range(20)]
    assert modelo.treinar_e_validar(todos_bons) is None  # um desfecho só
    rng = random.Random(1)
    aleatorio = [
        modelo.Exemplo(a, rng.uniform(0, 100), 50, 0, rng.random() < 0.5)
        for a in (2022, 2023)
        for _ in range(40)
    ]
    assert modelo.treinar_e_validar(aleatorio) is None  # sem relação: AUC baixa
    so_no_teste = [modelo.Exemplo(2022, 90, 90, 0, False)] * 20 + [modelo.Exemplo(2023, 40, 40, 0, True)] * 20
    assert modelo.treinar_e_validar(so_no_teste) is None  # o treino tem um desfecho só


def test_metricas_de_bordas():
    assert modelo.auc([True, True], [0.9, 0.8]) is None
    assert modelo.auc([True, False], [0.5, 0.5]) == 0.5
    m = modelo.avaliar(modelo.Modelo((0.0, 0.0, 0.0, 0.0)), [modelo.Exemplo(2023, 50, 50, 0, True)])
    assert (m.n, m.especificidade, m.brier) == (1, None, 0.25)


def test_frequencia_tranquila_nao_vira_motivo_e_treino_com_poucas_iteracoes():
    tranquila = situacao_de_frequencia(40, 80, 2, P)
    r = risco.avaliar([90, 90, None, None], 90, P, tranquila, corte=2)
    assert all(m.tipo != "FALTAS" for m in r.motivos)
    curto = modelo.treinar(_exemplos(por_ano=20), iteracoes=1)  # para pelo limite, sem convergir
    assert len(curto.pesos) == 4
