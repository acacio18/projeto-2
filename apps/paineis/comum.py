"""Peças comuns aos painéis (E6): versões vigentes, regras do ano e etiquetas.

Os painéis só leem os indicadores guardados de cada versão vigente (``indicadores_da_versao``, E4/E5);
nada aqui recalcula nota, situação ou risco por conta própria.
"""

import datetime
import unicodedata
from decimal import Decimal

from apps.analytics import parametros
from apps.analytics.apresentacao import ESTILOS, ESTILOS_DO_RISCO
from apps.analytics.servicos import indicadores_da_versao
from apps.importacao.models import Importacao
from dominio.regras.situacao import Codigo, Situacao

NIVEIS_DE_RISCO_ALTO = {"ALTO", "CRITICO"}


def ordem_alfabetica(nome: str) -> str:
    """Chave para ordenar nomes em português: "Érica" fica entre "Eduardo" e "Felipe", não no fim."""
    letras = unicodedata.normalize("NFKD", nome)
    return "".join(c for c in letras if not unicodedata.combining(c)).casefold()


def regras_do_ano(ano: int):
    """Regras vigentes no fim do ano letivo (as mesmas que os indicadores da versão usaram)."""
    return parametros.carregar(em=datetime.date(ano, 12, 31))


def com_versao_vigente(diarios) -> list[tuple]:
    """``(diário, versão vigente ou None, indicadores ou None)`` para cada diário, na ordem dada."""
    diarios = list(diarios)
    vigentes = {
        i.diario_id: i
        for i in Importacao.objects.filter(diario__in=[d.pk for d in diarios], vigente=True).select_related(
            "confirmada_por"
        )
    }
    saida = []
    for diario in diarios:
        vigente = vigentes.get(diario.pk)
        saida.append((diario, vigente, indicadores_da_versao(vigente) if vigente else None))
    return saida


def situacao(dados_da_situacao: dict) -> Situacao:
    """A situação guardada no snapshot, de volta ao tipo do domínio (para juntar os componentes do ano)."""
    return Situacao(
        Codigo(dados_da_situacao["codigo"]),
        dados_da_situacao["motivo"],
        tuple(dados_da_situacao["artigos"]),
        dados_da_situacao.get("pendente", False),
        dados_da_situacao.get("nota_minima_af"),
    )


def etiqueta_da_situacao(s: Situacao | dict) -> dict:
    codigo = s.codigo.value if isinstance(s, Situacao) else s["codigo"]
    rotulo = s.rotulo if isinstance(s, Situacao) else s["rotulo"]
    motivo = s.motivo if isinstance(s, Situacao) else s["motivo"]
    artigos = s.artigos if isinstance(s, Situacao) else s["artigos"]
    estilo, icone = ESTILOS[codigo]
    return {
        "codigo": codigo,
        "rotulo": rotulo,
        "motivo": motivo,
        "artigos": list(artigos),
        "estilo": estilo,
        "icone": icone,
    }


def etiqueta_do_risco(risco: dict | None) -> dict | None:
    if risco is None:
        return None
    estilo, icone = ESTILOS_DO_RISCO[risco["codigo"]]
    return risco | {"estilo": estilo, "icone": icone}


def classe_da_nota(valor, limites) -> str | None:
    """Faixa de desempenho da nota (PRC-06: crítica, mediana, boa, excelente), para colorir células."""
    if valor is None:
        return None
    valor = Decimal(valor)
    indice = sum(valor >= limite for limite in limites)
    return ("critica", "mediana", "boa", "excelente")[min(indice, 3)]


def atualizado_em(vigentes) -> datetime.datetime | None:
    """Momento da confirmação mais recente entre as versões mostradas (carimbo "dados de...")."""
    momentos = [v.confirmada_em for v in vigentes if v is not None and v.confirmada_em]
    return max(momentos) if momentos else None


def legenda_das_faixas(limites, maximo: int = 100) -> list[dict]:
    """Legenda das cores das células (mesmos limites do parâmetro PRC-06)."""
    nomes = ("Crítica", "Mediana", "Boa", "Excelente")
    classes = ("critica", "mediana", "boa", "excelente")
    bordas = [0, *limites, maximo]
    saida = []
    for i, (inicio, fim) in enumerate(zip(bordas, bordas[1:], strict=False)):
        intervalo = f"{inicio} a {fim}" if fim == maximo else f"{inicio} a menos de {fim}"
        saida.append({"classe": classes[min(i, 3)], "rotulo": nomes[min(i, 3)], "intervalo": intervalo})
    return saida
