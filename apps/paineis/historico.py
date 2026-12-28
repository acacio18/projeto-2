"""Histórico do diário (ID 19): linha do tempo dos envios, o que mudou entre duas versões e a mesma
disciplina nos outros anos que a pessoa vê."""

from django.urls import reverse

from apps.analytics.apresentacao import numero
from apps.contas import escopo
from apps.importacao.models import StatusImportacao
from apps.notas import consultas
from apps.paineis import graficos
from apps.paineis.comum import com_versao_vigente, regras_do_ano
from dominio.estatistica import descritiva

NUMERO_DE_BIMESTRES = 4


def _campos(linha) -> dict:
    """Os valores de um estudante numa versão, já em texto (os valores do boletim são os oficiais)."""
    por_bimestre = {b.bimestre: b for b in linha.bimestres.all()}
    campos = {}
    for k in range(1, NUMERO_DE_BIMESTRES + 1):
        b = por_bimestre.get(k)
        campos[f"{k}º bim. (nota)"] = numero(b.nota if b else None)
        campos[f"{k}º bim. (faltas)"] = str(b.faltas) if b else "–"
    campos |= {
        "MD": numero(linha.media_disciplina),
        "AF": numero(linha.nota_avaliacao_final),
        "MFD": numero(linha.media_final) if linha.media_final is not None else (linha.conceito or "–"),
        "Total de faltas": str(linha.total_faltas),
        "Situação no SUAP": linha.situacao,
    }
    return campos


def diferencas(antes, depois) -> list[dict]:
    """Estudante a estudante (pela matrícula), o que mudou da versão ``antes`` para a ``depois``."""
    de = {linha.matricula.estudante.matricula: linha for linha in consultas.linhas_da_versao(antes)}
    para = {linha.matricula.estudante.matricula: linha for linha in consultas.linhas_da_versao(depois)}
    saida = []
    for matricula in sorted(de.keys() | para.keys(), key=lambda m: (para.get(m) or de[m]).ordem):
        a, b = de.get(matricula), para.get(matricula)
        nome = (b or a).nome_no_boletim
        if a is None:
            saida.append({"matricula": matricula, "nome": nome, "tipo": "entrou", "mudancas": []})
            continue
        if b is None:
            saida.append({"matricula": matricula, "nome": nome, "tipo": "saiu", "mudancas": []})
            continue
        ca, cb = _campos(a), _campos(b)
        mudancas = [{"campo": c, "antes": ca[c], "depois": cb[c]} for c in ca if ca[c] != cb[c]]
        if mudancas:
            saida.append({"matricula": matricula, "nome": nome, "tipo": "mudou", "mudancas": mudancas})
    return saida


def _escolher(confirmadas, pk, padrao):
    if pk is None:
        return padrao
    return next((v for v in confirmadas if str(v.pk) == str(pk)), padrao)


def historico_do_diario(usuario, diario, *, de=None, para=None) -> dict:
    envios = (
        escopo.importacoes_visiveis(usuario)
        .filter(diario=diario)
        .select_related("enviada_por", "confirmada_por")
        .order_by("-criada_em")
    )
    confirmadas = list(consultas.versoes(diario))  # da mais nova para a mais antiga
    vigente = next((v for v in confirmadas if v.vigente), None)
    depois = _escolher(confirmadas, para, vigente or (confirmadas[0] if confirmadas else None))
    anteriores = [v for v in confirmadas if depois and v.numero_versao < depois.numero_versao]
    antes = _escolher(confirmadas, de, anteriores[0] if anteriores else None)
    comparacao = None
    if antes and depois and antes != depois:
        comparacao = {"antes": antes, "depois": depois, "diferencas": diferencas(antes, depois)}

    mesma_disciplina = (
        escopo.diarios_visiveis(usuario)
        .filter(disciplina=diario.disciplina)
        .select_related("turma", "disciplina")
        .order_by("ano_letivo", "codigo")
    )
    outros_anos = []
    for outro, _versao, dados in com_versao_vigente(mesma_disciplina):
        if dados is None:
            continue
        p = regras_do_ano(outro.ano_letivo)
        resumo = descritiva.resumir(
            [a["referencia"] for a in dados["alunos"] if a["conta"]],
            satisfatorio=p.rendimento_satisfatorio_minimo,
            critico=p.media_minima_avaliacao_final,
        )
        turma = f" · {outro.turma.identificador}" if outro.turma_id else ""
        outros_anos.append(
            {
                "rotulo": f"{outro.ano_letivo}{turma}",
                "valor": resumo.media,
                "detalhe": "MD" if dados["completo"] else f"até o {dados['corte']}º bim.",
                "href": None if outro == diario else reverse("diarios:detalhe", args=[outro.pk]),
                "atual": outro == diario,
            }
        )
    return {
        "diario": diario,
        "envios": list(envios),
        "status": StatusImportacao,
        "confirmadas": confirmadas,
        "comparacao": comparacao,
        "outros_anos": graficos.barras(
            outros_anos,
            referencia=regras_do_ano(diario.ano_letivo).rendimento_satisfatorio_minimo,
            titulo=f"{diario.disciplina.nome}: média da turma em cada ano",
            ordenar=False,
        )
        if len(outros_anos) > 1
        else None,
    }
