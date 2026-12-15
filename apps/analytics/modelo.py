"""Modelo estatístico opcional (ID 25, camada b): treina com os anos anteriores do mesmo curso.

Só roda com ``ANALYTICS_MODELO_ESTATISTICO`` ligado e só mostra resultado quando o modelo passa na
validação temporal (``dominio.analise.modelo.treinar_e_validar``). O resultado é uma estimativa a mais,
ao lado do nível de risco, e nunca o substitui.
"""

from decimal import Decimal

from django.conf import settings

from apps.importacao.models import Importacao
from apps.notas import consultas
from dominio.analise import modelo


def _exemplo(linha, corte: int, aulas: int, ano: int, desfecho: bool | None):
    por_bimestre = {b.bimestre: b for b in linha.bimestres.all()}
    notas = [
        (k, por_bimestre[k].nota)
        for k in range(1, corte + 1)
        if k in por_bimestre and por_bimestre[k].nota is not None
    ]
    if not notas:
        return None
    faltas = sum(b.faltas for k, b in por_bimestre.items() if k <= corte)
    media = sum((n for _, n in notas), Decimal(0)) / len(notas)
    return modelo.Exemplo(
        ano=ano,
        media_ate_o_corte=float(media),
        ultima_nota=float(notas[-1][1]),
        proporcao_de_faltas=faltas / aulas if aulas else 0.0,
        abaixo_de_70=bool(desfecho),
    )


def exemplos_historicos(diario, corte: int) -> list[modelo.Exemplo]:
    """Alunos de anos anteriores do mesmo curso, no mesmo bimestre de corte, com o desfecho real."""
    exemplos = []
    anteriores = Importacao.objects.filter(
        vigente=True, bimestre_corte=4, diario__curso=diario.curso, diario__ano_letivo__lt=diario.ano_letivo
    ).select_related("diario")
    for importacao in anteriores:
        aulas = (importacao.diario.aulas_previstas or importacao.aulas_ministradas or 0) * corte // 4
        for linha in consultas.linhas_da_versao(importacao):
            if linha.cancelado or linha.media_disciplina is None:
                continue
            exemplo = _exemplo(linha, corte, aulas, importacao.diario.ano_letivo, linha.media_disciplina < 70)
            if exemplo is not None:
                exemplos.append(exemplo)
    return exemplos


def probabilidades(importacao, dados: dict) -> dict | None:
    """``None`` com o modelo desligado ou no ano completo; senão, o modelo validado e a chance de cada um."""
    corte = importacao.bimestre_corte
    if not settings.ANALYTICS_MODELO_ESTATISTICO or corte >= 4:
        return None
    validado = modelo.treinar_e_validar(exemplos_historicos(importacao.diario, corte))
    if validado is None:
        return {"disponivel": False}
    dadas = dados["aulas"]["dadas"]
    chances = {}
    for linha in consultas.linhas_da_versao(importacao):
        if linha.cancelado:
            continue
        exemplo = _exemplo(linha, corte, dadas, importacao.diario.ano_letivo, None)
        if exemplo is not None:
            chances[linha.ordem] = round(100 * validado.modelo.probabilidade(exemplo.variaveis))
    m = validado.metricas
    return {
        "disponivel": True,
        "chances": chances,
        "auc": f"{m.auc:.2f}".replace(".", ","),
        "n_teste": m.n,
        "ano_de_teste": validado.ano_de_teste,
        "anos_de_treino": ", ".join(map(str, validado.anos_de_treino)),
    }
