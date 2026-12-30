"""Painel inicial de cada perfil (ID 10).

- Professor: os seus diários do ano escolhido e o que pede atenção neles.
- Coordenador: o mesmo para os seus diários, mais as turmas dos cursos que coordena.
- Administrador: as turmas de todos os cursos, o uso do sistema, as leituras de boletim e a saúde.
"""

import datetime

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import UNUSABLE_PASSWORD_PREFIX
from django.db.models import Count, Q
from django.urls import reverse
from django.utils import timezone
from django_q.models import Failure, OrmQ

from apps.analytics.apresentacao import numero
from apps.auditoria.models import EventoAuditoria, TipoEvento
from apps.auditoria.servicos import ultima_verificacao
from apps.contas import escopo
from apps.contas.models import Perfil
from apps.importacao.models import Importacao, StatusImportacao
from apps.ops import alertas, prontidao
from apps.paineis.comum import NIVEIS_DE_RISCO_ALTO, atualizado_em, com_versao_vigente
from dominio.estatistica import descritiva

EM_ANDAMENTO = [StatusImportacao.RECEBIDA, StatusImportacao.PROCESSANDO]
DIAS_DE_FALHAS_RECENTES = 30
FALHAS_LISTADAS = 5


def anos_disponiveis(usuario) -> list[int]:
    anos = escopo.diarios_visiveis(usuario).order_by("-ano_letivo").values_list("ano_letivo", flat=True)
    return list(dict.fromkeys(anos))


def _cartao_do_diario(diario, vigente, dados) -> dict:
    cartao = {"diario": diario, "vigente": vigente, "tem_notas": dados is not None}
    if dados is None:
        return cartao
    resumo = descritiva.resumir([a["referencia"] for a in dados["alunos"] if a["conta"]])
    return cartao | {
        "corte": dados["corte"],
        "completo": dados["completo"],
        "media": numero(resumo.media),
        "em_risco": sum(
            1 for a in dados["alunos"] if a["risco"] and a["risco"]["codigo"] in NIVEIS_DE_RISCO_ALTO
        ),
        "alertas": [c["titulo"] for c in dados["colunas"] if c["conselho"] and c["conselho"]["dispara"]],
    }


def _alertas(cartoes, aguardando, falhas) -> list[dict]:
    """O que pede uma ação, do mais urgente para o menos: leituras que falharam, versões para conferir,
    alertas do Art. 64 e estudantes em risco alto ou crítico."""
    alertas = [
        {
            "estilo": "erro",
            "icone": "circle-alert",
            "rotulo": "Leitura falhou",
            "texto": f"A leitura de “{i.nome_arquivo_original or 'boletim'}” falhou.",
            "href": reverse("importacoes:detalhe", args=[i.pk]),
            "acao": "Ver o motivo",
        }
        for i in falhas
    ]
    alertas += [
        {
            "estilo": "aviso",
            "icone": "file-text",
            "rotulo": "Para conferir",
            "texto": f"{i.diario.disciplina.nome} ({i.diario.codigo}): notas aguardando a sua confirmação.",
            "href": reverse("diarios:detalhe", args=[i.diario_id]) + f"?importacao={i.pk}",
            "acao": "Conferir",
        }
        for i in aguardando
    ]
    for c in cartoes:
        if not c["tem_notas"]:
            continue
        nome = f"{c['diario'].disciplina.nome} ({c['diario'].codigo})"
        if c["alertas"]:
            alertas.append(
                {
                    "estilo": "aviso",
                    "icone": "triangle-alert",
                    "rotulo": "Art. 64",
                    "texto": f"{nome}: alerta de Conselho de Classe em {', '.join(c['alertas'])} (Art. 64).",
                    "href": reverse("diarios:detalhe", args=[c["diario"].pk]) + "?aba=indicadores#abas",
                    "acao": "Ver indicadores",
                }
            )
        if c["em_risco"]:
            plural = "s" if c["em_risco"] > 1 else ""
            alertas.append(
                {
                    "estilo": "neutra",
                    "icone": "users",
                    "rotulo": "Risco",
                    "texto": f"{nome}: {c['em_risco']} estudante{plural} em risco alto ou crítico.",
                    "href": reverse("diarios:detalhe", args=[c["diario"].pk]) + "?aba=riscos#abas",
                    "acao": "Ver riscos",
                }
            )
    return alertas


def _turmas(usuario, ano) -> list[dict]:
    turmas = (
        escopo.turmas_visiveis(usuario)
        .filter(ano_letivo=ano, curso__in=escopo.cursos_gerenciaveis(usuario))
        .select_related("curso")
        .order_by("curso__nome", "serie", "identificador")
    )
    saida = []
    for turma in turmas:
        trios = com_versao_vigente(turma.diarios.all())
        com_notas = [(d, v, dados) for d, v, dados in trios if dados is not None]
        saida.append(
            {
                "turma": turma,
                "disciplinas": len(trios),
                "com_notas": len(com_notas),
                "com_alerta": sum(
                    1
                    for _, _, dados in com_notas
                    if any(c["conselho"] and c["conselho"]["dispara"] for c in dados["colunas"])
                ),
                "em_risco": len(
                    {
                        a["matricula"]
                        for _, _, dados in com_notas
                        for a in dados["alunos"]
                        if a["risco"] and a["risco"]["codigo"] in NIVEIS_DE_RISCO_ALTO
                    }
                ),
            }
        )
    return saida


def _administracao() -> dict:
    agora = timezone.now()
    desde = agora - datetime.timedelta(days=DIAS_DE_FALHAS_RECENTES)
    recentes = Importacao.objects.filter(criada_em__gte=desde)
    usuarios = get_user_model().objects.aggregate(
        ativos=Count("pk", filter=Q(is_active=True)),
        professores=Count("pk", filter=Q(is_active=True, perfil=Perfil.PROFESSOR)),
        coordenadores=Count("pk", filter=Q(is_active=True, perfil=Perfil.COORDENADOR)),
        convites=Count("pk", filter=Q(is_active=True, password__startswith=UNUSABLE_PASSWORD_PREFIX)),
    )
    verificacoes = prontidao.verificar()
    ultima_conferencia = ultima_verificacao()
    return {
        "usuarios": usuarios,
        "acessos": EventoAuditoria.objects.filter(tipo=TipoEvento.LOGIN_SUCESSO, momento__gte=desde)
        .values("usuario")
        .distinct()
        .count(),
        "dias": DIAS_DE_FALHAS_RECENTES,
        "importacoes": {
            "total": recentes.count(),
            "confirmadas": recentes.filter(status=StatusImportacao.CONFIRMADA).count(),
            "aguardando": Importacao.objects.filter(status=StatusImportacao.AGUARDANDO_CONFIRMACAO).count(),
            "falhas": recentes.filter(status=StatusImportacao.FALHOU).count(),
            "na_fila": Importacao.objects.filter(status__in=EM_ANDAMENTO).count(),
        },
        "fila": {
            "pendentes": OrmQ.objects.count(),
            "falhas": Failure.objects.filter(stopped__gte=desde).count(),
        },
        "saude": [
            {"nome": "Banco de dados", "ok": verificacoes["banco"]},
            {"nome": "Tesseract (OCR em português)", "ok": verificacoes["tesseract_por"]},
            {"nome": "Fila de leitura dos boletins", "ok": verificacoes["fila"]},
            {"nome": "Espaço para dados", "ok": verificacoes["espaco"]},
        ],
        "backup": {"momento": alertas.ultimo_backup(), "em_dia": alertas.backup_em_dia()},
        "auditoria": ultima_conferencia.detalhes.get("integra", False) if ultima_conferencia else None,
    }


def painel(usuario, ano: int | None) -> dict:
    anos = anos_disponiveis(usuario)
    ano = ano if ano in anos else (anos[0] if anos else timezone.localdate().year)
    meus = (
        escopo.diarios_visiveis(usuario)
        .filter(professor=usuario, ano_letivo=ano)
        .select_related("disciplina", "turma")
        .order_by("disciplina__nome", "codigo")
    )
    trios = com_versao_vigente(meus)
    cartoes = [_cartao_do_diario(d, v, dados) for d, v, dados in trios]
    importacoes = escopo.importacoes_visiveis(usuario)
    aguardando = (
        importacoes.filter(status=StatusImportacao.AGUARDANDO_CONFIRMACAO, diario__professor=usuario)
        .select_related("diario__disciplina")
        .order_by("criada_em")
    )
    falhas = importacoes.filter(
        status=StatusImportacao.FALHOU,
        enviada_por=usuario,
        criada_em__gte=timezone.now() - datetime.timedelta(days=DIAS_DE_FALHAS_RECENTES),
    ).order_by("-criada_em")[:FALHAS_LISTADAS]
    contexto = {
        "ano": ano,
        "anos": anos,
        "cartoes": cartoes,
        "alertas": _alertas(cartoes, aguardando, falhas),
        "em_andamento": importacoes.filter(status__in=EM_ANDAMENTO).count(),
        "atualizado_em": atualizado_em(v for _, v, _ in trios),
        "turmas": _turmas(usuario, ano) if escopo.cursos_gerenciaveis(usuario).exists() else None,
        "administracao": _administracao() if escopo.pode_gerenciar_usuarios(usuario) else None,
    }
    return contexto
