"""Parâmetros da E5 (learning analytics): níveis de risco, queda entre bimestres e tamanho mínimo de grupo.

Os limites de risco seguem a escala dada pelo usuário em 14/11/2026 (100 ótimo, 80 bom, 70 "mais ou
menos", abaixo de 70 "algo está acontecendo", 40 "indo mal", 30 "péssimo"). A queda de 15 pontos e o
grupo mínimo de 5 alunos são propostas iniciais do projeto, ajustáveis como qualquer parâmetro.
"""

import datetime

from django.db import migrations

DESDE = datetime.date(2000, 1, 1)
PARAMETROS = [
    (
        "RISCO_LIMITES",
        "30;40;70;80",
        "TEXTO",
        "Limites dos níveis de risco pela nota: crítico < 30, alto [30, 40), moderado [40, 70), "
        "atenção [70, 80), adequado ≥ 80.",
        "PRC-07: escala definida pelo usuário em 14/11/2026 (critério exploratório)",
    ),
    (
        "RISCO_QUEDA_PONTOS",
        "15",
        "INTEIRO",
        "Queda entre dois bimestres seguidos, em pontos, que coloca o estudante pelo menos em atenção.",
        "PRC-07: proposta inicial do projeto (E5), ajustável",
    ),
    (
        "COMPARACAO_N_MINIMO",
        "5",
        "INTEIRO",
        "Grupos com menos alunos que isto levam aviso nas comparações (o resultado pode ser acaso).",
        "Plano, E5 (comparações): proposta inicial, ajustável",
    ),
]


def criar(apps, schema_editor):
    ParametroRegra = apps.get_model("notas", "ParametroRegra")
    for chave, valor, tipo, descricao, fundamento in PARAMETROS:
        ParametroRegra.objects.create(
            chave=chave,
            valor=valor,
            tipo=tipo,
            descricao=descricao,
            fundamento=fundamento,
            confirmada=True,
            vigente_desde=DESDE,
        )


def remover(apps, schema_editor):
    ParametroRegra = apps.get_model("notas", "ParametroRegra")
    ParametroRegra.objects.filter(chave__in=[p[0] for p in PARAMETROS], vigente_desde=DESDE).delete()


class Migration(migrations.Migration):
    dependencies = [("notas", "0004_confirma_interpretacoes")]

    operations = [migrations.RunPython(criar, remover)]
