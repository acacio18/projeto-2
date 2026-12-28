"""Monta o ``dominio.regras.parametros.Parametros`` a partir de ``notas.ParametroRegra``."""

import hashlib
import json
from dataclasses import asdict

from django.utils import timezone

from apps.notas.models import ParametroRegra
from dominio.regras.parametros import CHAVES, Parametros


def carregar(em=None) -> Parametros:
    """Os limiares vigentes na data ``em``. Uma chave sem linha no banco fica com o valor da norma.

    Uma consulta só para todas as chaves (o mesmo que ``ParametroRegra.vigente`` chave a chave): os
    painéis montam os parâmetros de cada diário, e o banco pode estar longe do servidor.
    """
    data = em or timezone.localdate()
    vigentes = {}
    for parametro in ParametroRegra.objects.filter(
        chave__in=CHAVES.values(), vigente_desde__lte=data
    ).order_by("chave", "vigente_desde"):
        vigentes[parametro.chave] = parametro  # em ordem de data: fica a mais recente
    valores, pendentes = {}, set()
    for campo, chave in CHAVES.items():
        parametro = vigentes.get(chave)
        if parametro is None:
            continue
        valor = parametro.valor_convertido
        if campo in {"faixas_desempenho", "risco_limites"}:
            valor = tuple(int(limite) for limite in valor.split(";"))
        valores[campo] = valor
        if not parametro.confirmada:
            pendentes.add(chave)
    return Parametros(**valores, pendentes=frozenset(pendentes))


def assinatura(parametros: Parametros) -> str:
    """Identifica o conjunto de limiares: muda quando um valor ou uma confirmação muda."""
    dados = asdict(parametros) | {"pendentes": sorted(parametros.pendentes)}
    return hashlib.sha256(json.dumps(dados, sort_keys=True, default=str).encode()).hexdigest()[:16]
