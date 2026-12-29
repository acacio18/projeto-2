"""Troca de um parâmetro das regras (ParametroRegra): só o Administrador, com vigência e auditoria."""

import datetime

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.auditoria.models import TipoEvento
from apps.auditoria.registro import registrar
from apps.contas import escopo
from apps.contas.models import Perfil
from apps.notas.models import ParametroRegra, TipoParametro
from dominio.regras.parametros import CHAVES

LISTAS = {"FAIXAS_DESEMPENHO": 3, "RISCO_LIMITES": 4}  # quantos limites cada uma tem
MINIMO = {"NUMERO_DE_BIMESTRES": 1, "PESO_MA_MEDIA_FINAL": 1, "PESO_AF_MEDIA_FINAL": 1, "NOTA_MAXIMA": 1}
MAXIMO = {"NUMERO_DE_BIMESTRES": 4}  # o boletim do SUAP tem 4 etapas


def _inteiro(chave: str, texto: str) -> int:
    minimo, maximo = MINIMO.get(chave, 0), MAXIMO.get(chave, 100)
    if not texto.isascii() or not texto.isdecimal() or not minimo <= int(texto) <= maximo:
        raise ValidationError(f"{chave}: use um número inteiro de {minimo} a {maximo}.", code="valor")
    return int(texto)


def _validar(chave: str, valor: str) -> str:
    """O valor no formato gravado. Um limiar errado mudaria a situação de turmas inteiras."""
    if chave not in LISTAS:
        return str(_inteiro(chave, valor))
    limites = [_inteiro(chave, parte.strip()) for parte in valor.split(";")]
    if len(limites) != LISTAS[chave] or limites != sorted(set(limites)):
        raise ValidationError(
            f"{chave}: use {LISTAS[chave]} números em ordem crescente, separados por ponto e vírgula.",
            code="valor",
        )
    return ";".join(map(str, limites))


@transaction.atomic
def definir_parametro(
    *, por, chave: str, valor: str, fundamento: str, vigente_desde: datetime.date | None = None, request=None
) -> ParametroRegra:
    """Grava uma linha nova com a vigência nova; a anterior continua valendo para as datas dela."""
    escopo.exigir_perfil(por, Perfil.ADMIN)
    chave, fundamento = chave.strip().upper(), fundamento.strip()
    if chave not in CHAVES.values():
        raise ValidationError(f"“{chave}” não é um parâmetro usado pelas regras.", code="chave")
    if not fundamento:
        raise ValidationError("Diga o fundamento: o artigo do Regimento ou a decisão.", code="fundamento")
    desde = vigente_desde or timezone.localdate()
    if desde < timezone.localdate():
        raise ValidationError(
            "A vigência não pode começar no passado: mudaria resultados de períodos já encerrados.",
            code="vigencia",
        )
    anterior = ParametroRegra.objects.filter(chave=chave).order_by("vigente_desde").last()
    novo = ParametroRegra(
        chave=chave,
        valor=_validar(chave, valor.strip()),
        tipo=anterior.tipo if anterior else TipoParametro.TEXTO if chave in LISTAS else TipoParametro.INTEIRO,
        descricao=anterior.descricao if anterior else chave,
        fundamento=fundamento,
        confirmada=True,
        vigente_desde=desde,
    )
    novo.full_clean()  # recusa uma segunda linha com a mesma data
    novo.save()
    registrar(
        TipoEvento.PARAMETRO_DEFINIDO,
        request=request,
        usuario=por,
        objeto=novo,
        chave=chave,
        de=anterior.valor if anterior else "",
        para=novo.valor,
        vigente_desde=desde.isoformat(),
        fundamento=fundamento,
    )
    return novo
