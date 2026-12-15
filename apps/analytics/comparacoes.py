"""Comparações entre diários (ID 9), sempre dentro do escopo de quem pede e pela versão vigente de cada um."""

import datetime
from decimal import Decimal

from apps.analytics import parametros
from apps.analytics.servicos import indicadores_da_versao
from apps.contas import escopo
from apps.notas import consultas
from dominio.analise.comparacao import Grupo, comparar

ATALHOS = {
    "turma": "Outras disciplinas da mesma turma",
    "disciplina": "Outras turmas da mesma disciplina, no mesmo ano",
    "anos": "A mesma disciplina em outros anos",
}


def diarios_do_atalho(usuario, base, modo: str):
    """Os diários visíveis que se comparam com ``base`` pelo atalho escolhido (``base`` sempre incluído)."""
    visiveis = escopo.diarios_visiveis(usuario)
    if modo == "turma" and base.turma_id:
        return visiveis.filter(turma_id=base.turma_id)
    if modo == "disciplina":
        return visiveis.filter(disciplina_id=base.disciplina_id, ano_letivo=base.ano_letivo)
    if modo == "anos":
        return visiveis.filter(disciplina_id=base.disciplina_id)
    return visiveis.filter(pk=base.pk)


def rotulo(diario) -> str:
    turma = f" · {diario.turma.identificador}" if diario.turma_id else ""
    return f"{diario.disciplina.nome}{turma} · {diario.ano_letivo} (diário {diario.codigo})"


def comparar_diarios(diarios) -> dict:
    """Indicadores da versão vigente de cada diário, lado a lado. Diários sem versão vigente ficam de fora."""
    regras = parametros.carregar(em=datetime.date.today())
    com_versao, sem_versao, grupos = [], [], []
    for diario in diarios.select_related("disciplina", "turma").order_by(
        "-ano_letivo", "disciplina__nome", "codigo"
    ):
        vigente = consultas.versao_vigente(diario)
        if vigente is None:
            sem_versao.append(diario)
            continue
        dados = indicadores_da_versao(vigente)
        notas = [
            Decimal(a["referencia"]) if a["referencia"] is not None else None
            for a in dados["alunos"]
            if a["conta"]
        ]
        medias = [
            None if c["resumo"]["media"] is None else Decimal(c["resumo"]["media"])
            for c in dados["colunas"]
            if c["titulo"] != "MD"
        ]
        com_versao.append(diario)
        grupos.append(Grupo(rotulo(diario), notas, medias, dados["corte"]))
    resultado = comparar(
        grupos,
        n_minimo=regras.comparacao_n_minimo,
        satisfatorio=regras.rendimento_satisfatorio_minimo,
        critico=regras.media_minima_avaliacao_final,
    )
    return {
        "itens": list(zip(com_versao, resultado.itens, strict=True)),
        "media_do_conjunto": resultado.media_do_conjunto,
        "cortes_diferentes": resultado.cortes_diferentes,
        "sem_versao": sem_versao,
        "n_minimo": regras.comparacao_n_minimo,
    }
