"""Tela de comparação entre diários (ID 9)."""

from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.views.decorators.http import require_GET

from apps.analytics import comparacoes
from apps.analytics.apresentacao import numero
from apps.contas import escopo
from apps.ops.enderecos import numero_inteiro


def _svg(valor) -> str:
    """Coordenada do boxplot: a escala de 0 a 100 da nota é a própria largura do desenho."""
    return "0" if valor is None else format(Decimal(valor).quantize(Decimal("0.01")), "f")


def _linha(diario, item) -> dict:
    r = item.resumo
    caixa = None
    if r.n:
        caixa = {
            "minimo": _svg(r.minimo),
            "q1": _svg(r.q1),
            "mediana": _svg(r.mediana),
            "q3": _svg(r.q3),
            "maximo": _svg(r.maximo),
            "largura": _svg(r.q3 - r.q1),
            "descricao": f"Mínima {numero(r.minimo)}, 1º quartil {numero(r.q1)}, "
            f"mediana {numero(r.mediana)}, 3º quartil {numero(r.q3)}, máxima {numero(r.maximo)}",
        }
    diferenca = item.diferenca_para_o_conjunto
    return {
        "diario": diario,
        "rotulo": item.rotulo,
        "corte": item.corte,
        "n": r.n,
        "poucos_alunos": item.poucos_alunos,
        "media": numero(r.media),
        "diferenca": None if diferenca is None else ("+" if diferenca > 0 else "") + numero(diferenca, "-1"),
        "mediana": numero(r.mediana),
        "desvio": numero(r.desvio_padrao),
        "satisfatorio": numero(r.percentual_satisfatorio, "-1"),
        "critico": numero(r.percentual_critico, "-1"),
        "medias_por_etapa": [numero(m) for m in item.medias_por_etapa]
        + ["–"] * (4 - len(item.medias_por_etapa)),
        "caixa": caixa,
    }


@login_required
@require_GET
def comparar(request):
    visiveis = escopo.diarios_visiveis(request.user)
    escolhidos = visiveis.none()
    atalho = None
    if request.GET.get("base"):
        base = escopo.obter_visivel(visiveis, numero_inteiro(request.GET["base"]))
        modo = request.GET.get("modo", "")
        escolhidos = comparacoes.diarios_do_atalho(request.user, base, modo)
        atalho = {"base": base, "titulo": comparacoes.ATALHOS.get(modo, "")}
    elif request.GET.getlist("diarios"):
        ids = [numero_inteiro(i) for i in request.GET.getlist("diarios")]
        escolhidos = visiveis.filter(pk__in=[i for i in ids if i is not None])
    marcados = set(escolhidos.values_list("pk", flat=True))
    resultado = comparacoes.comparar_diarios(escolhidos) if marcados else None
    com_vigente = visiveis.filter(importacoes__vigente=True).select_related("disciplina", "turma").distinct()
    opcoes = [
        {"diario": d, "rotulo": comparacoes.rotulo(d), "marcado": d.pk in marcados}
        for d in com_vigente.order_by("-ano_letivo", "disciplina__nome", "codigo")
    ]
    contexto = {"opcoes": opcoes, "atalho": atalho, "resultado": None}
    if resultado is not None:
        contexto["resultado"] = resultado | {
            "linhas": [_linha(d, item) for d, item in resultado["itens"]],
            "media_do_conjunto": numero(resultado["media_do_conjunto"]),
        }
    return render(request, "analytics/comparar.html", contexto)
