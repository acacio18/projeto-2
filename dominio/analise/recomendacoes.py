"""Recomendações pedagógicas (ID 26): sugestões ao professor, ligadas a uma situação e a um fundamento.

O catálogo foi escrito pelo projeto (decisão do usuário em 14/11/2026, PRC-15) a partir de dois tipos de
base: os mecanismos do próprio Regimento (estudos de recuperação, reposição, Avaliação Final, Conselho
de Classe) e práticas com evidência na pesquisa educacional. As referências:

- Black, P.; Wiliam, D. (1998). Assessment and classroom learning. *Assessment in Education*, 5(1).
- Hattie, J.; Timperley, H. (2007). The power of feedback. *Review of Educational Research*, 77(1).
- Roediger, H. L.; Karpicke, J. D. (2006). Test-enhanced learning. *Psychological Science*, 17(3).
- Dunlosky, J. et al. (2013). Improving students' learning with effective learning techniques.
  *Psychological Science in the Public Interest*, 14(1).
- Topping, K. J. (2005). Trends in peer learning. *Educational Psychology*, 25(6).

Tudo aqui é **sugestão**: a decisão pedagógica é do professor e da equipe.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from dominio.analise.projecao import Caso, Projecao
from dominio.analise.risco import Nivel, Risco
from dominio.regras.frequencia import SituacaoDeFrequencia
from dominio.regras.medias import Numero
from dominio.regras.parametros import Parametros


@dataclass(frozen=True)
class Recomendacao:
    codigo: str
    titulo: str
    texto: str
    fundamento: str


CATALOGO = {
    r.codigo: r
    for r in [
        # --- Para o estudante ---
        Recomendacao(
            "ESTUDOS_DE_RECUPERACAO",
            "Encaminhar aos estudos de recuperação",
            "Orientar o estudante a frequentar o Núcleo de Aprendizagem e o Programa de Monitoria da "
            "disciplina, com um roteiro dos conteúdos em que ficou abaixo da média.",
            "Regimento, Art. 62",
        ),
        Recomendacao(
            "AVALIACAO_DE_RECUPERACAO",
            "Lembrar a avaliação de recuperação do bimestre",
            "Quem fica abaixo de 70 no bimestre faz a avaliação de recuperação, e vale a maior nota. Perde o "
            "direito quem faltou sem justificativa a alguma avaliação do bimestre.",
            "Regimento, Art. 63",
        ),
        Recomendacao(
            "DEVOLUTIVA",
            "Dar uma devolutiva individual",
            "Conversar com o estudante sobre os erros mais frequentes nas avaliações e combinar uma meta "
            "concreta para o próximo bimestre. Devolutivas específicas, ligadas a metas claras, estão entre "
            "as práticas de maior efeito na aprendizagem.",
            "Hattie e Timperley (2007); Black e Wiliam (1998)",
        ),
        Recomendacao(
            "ESTUDO_ATIVO",
            "Sugerir estudo com exercícios e revisão espaçada",
            "Em vez de só reler o material, estudar resolvendo questões e explicando o conteúdo com as "
            "próprias palavras, em sessões curtas distribuídas ao longo das semanas.",
            "Roediger e Karpicke (2006); Dunlosky et al. (2013)",
        ),
        Recomendacao(
            "ESCUTA",
            "Conversar para entender a queda",
            "Uma queda brusca de rendimento pode ter causas fora da sala de aula. Ouvir o estudante e, se "
            "for o caso, acionar a coordenação do curso e a equipe multiprofissional do campus.",
            "Regimento, Art. 64 (diagnóstico de causas com a equipe multiprofissional)",
        ),
        Recomendacao(
            "FREQUENCIA",
            "Acompanhar a frequência",
            "Avisar o estudante e a família sobre as faltas e procurar a assistência estudantil. Frequência "
            "abaixo de 75% no ano leva à retenção, e ausência acima de 25% caracteriza evasão.",
            "Regimento, Arts. 88, 94 I e 95",
        ),
        Recomendacao(
            "NOTA_AUSENTE",
            "Verificar a nota que falta",
            "Há bimestre sem nota. Se a ausência na avaliação foi justificada, o estudante tem direito à "
            "reposição, preferencialmente no horário do Núcleo de Aprendizagem.",
            "Regimento, Arts. 59 a 61",
        ),
        Recomendacao(
            "PREPARAR_AVALIACAO_FINAL",
            "Preparar para a Avaliação Final",
            "Informar ao estudante a nota mínima de que ele precisa na Avaliação Final e montar com ele um "
            "plano de revisão dos conteúdos do ano.",
            "Regimento, Arts. 89 a 91 e Anexo 01",
        ),
        Recomendacao(
            "CONSELHO_DE_CLASSE",
            "Preparar o caso para o Conselho de Classe",
            "Reunir o histórico do estudante (notas, frequência e ações já feitas) para a deliberação do "
            "Conselho de Classe.",
            "Regimento, Arts. 89 §2 e 92",
        ),
        Recomendacao(
            "MONITORIA",
            "Convidar para a monitoria",
            "Com desempenho alto, o estudante pode ajudar colegas como monitor, o que também consolida o que "
            "ele aprendeu.",
            "Regimento, Art. 62 (Programa de Monitoria); Topping (2005)",
        ),
        # --- Para a turma ---
        Recomendacao(
            "TURMA_CONSELHO",
            "Levar a turma ao Conselho de Classe",
            "Mais de 30% da turma ficou abaixo de 70 em algum bimestre. As causas devem ser diagnosticadas "
            "no Conselho de Classe e em reunião pedagógica com os docentes e a equipe multiprofissional.",
            "Regimento, Art. 64",
        ),
        Recomendacao(
            "TURMA_DIAGNOSTICO",
            "Retomar conteúdos a partir de uma avaliação diagnóstica",
            "Aplicar uma atividade curta, sem nota, para identificar os conteúdos com mais erros e "
            "retomá-los antes de avançar.",
            "Black e Wiliam (1998)",
        ),
        Recomendacao(
            "TURMA_HETEROGENEA",
            "Turma com notas muito dispersas: diferenciar as atividades",
            "Atividades em grupos com papéis definidos e monitoria entre colegas ajudam a atender "
            "estudantes em níveis diferentes.",
            "Regimento, Art. 62 (monitoria); Topping (2005)",
        ),
        Recomendacao(
            "TURMA_RECUPERACAO",
            "Rever os estudos de recuperação",
            "Menos da metade dos estudantes que ficaram abaixo de 70 se recuperou no bimestre seguinte. Vale "
            "rever como os estudos de recuperação estão sendo feitos.",
            "Regimento, Art. 62",
        ),
    ]
}


def para_o_estudante(
    risco: Risco | None,
    notas: Sequence[Numero | None],
    p: Parametros,
    *,
    corte: int,
    projecao: Projecao | None = None,
    codigo_da_situacao: str = "",
    frequencia: SituacaoDeFrequencia | None = None,
) -> list[Recomendacao]:
    """Sugestões para um estudante, da mais urgente à menos urgente, sem repetir."""
    codigos: list[str] = []
    lancadas = [(k, Decimal(n)) for k, n in enumerate(notas, start=1) if n is not None]
    ultima = lancadas[-1][1] if lancadas else None
    em_curso = corte < p.numero_de_bimestres
    if frequencia is not None and (frequencia.em_alerta or frequencia.abaixo_do_minimo):
        codigos.append("FREQUENCIA")
    if codigo_da_situacao in {"CONSELHO_4O_BIMESTRE", "CONSELHO_FINAL", "RISCO_DE_RETENCAO"}:
        codigos.append("CONSELHO_DE_CLASSE")
    precisa_de_af = codigo_da_situacao in {"AVALIACAO_FINAL", "AVALIACAO_FINAL_ABAIXO_DE_40"}
    if precisa_de_af or (projecao is not None and projecao.caso == Caso.DEPENDE_DA_AF):
        codigos.append("PREPARAR_AVALIACAO_FINAL")
    if any(n is None and k <= corte for k, n in enumerate(notas, start=1)):
        codigos.append("NOTA_AUSENTE")
    if em_curso and ultima is not None and ultima < p.media_recuperacao_bimestral:
        codigos += ["AVALIACAO_DE_RECUPERACAO", "ESTUDOS_DE_RECUPERACAO"]
    if risco is not None and any(m.tipo == "QUEDA" for m in risco.motivos):
        codigos.append("ESCUTA")
    if risco is not None and risco.nivel >= Nivel.MODERADO:
        codigos += ["DEVOLUTIVA", "ESTUDO_ATIVO"]
    if (
        risco is not None
        and risco.nivel == Nivel.ADEQUADO
        and ultima is not None
        and ultima >= p.faixas_desempenho[-1]
    ):
        codigos.append("MONITORIA")
    return [CATALOGO[c] for c in dict.fromkeys(codigos)]


def para_a_turma(
    *,
    alerta_do_conselho: bool,
    media_da_turma: Numero | None,
    coeficiente_de_variacao: Numero | None,
    recuperacao_casos: int,
    recuperacao_percentual: Numero | None,
    p: Parametros,
) -> list[Recomendacao]:
    codigos = []
    if alerta_do_conselho:
        codigos.append("TURMA_CONSELHO")
    if alerta_do_conselho or (media_da_turma is not None and Decimal(media_da_turma) < p.media_aprovacao):
        codigos.append("TURMA_DIAGNOSTICO")
    if coeficiente_de_variacao is not None and Decimal(coeficiente_de_variacao) > 30:
        codigos.append("TURMA_HETEROGENEA")
    if recuperacao_casos >= 5 and recuperacao_percentual is not None and Decimal(recuperacao_percentual) < 50:
        codigos.append("TURMA_RECUPERACAO")
    return [CATALOGO[c] for c in codigos]
