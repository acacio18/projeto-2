"""OpenAPI 3.1 da API (ID 28), gerado do código pelo drf-spectacular.

O que se repete em toda view (textos dos cadastros, permissão exigida, respostas de erro) é acrescentado
aqui, para não depender de alguém lembrar em cada endpoint. Os indicadores usam o esquema publicado dos
relatórios (``relatorio-v1.schema.json``), copiado para dentro do documento.
"""

import json
from functools import cache
from pathlib import Path

from drf_spectacular.openapi import AutoSchema
from drf_spectacular.types import OpenApiTypes

from apps.relatorios.models import Formato
from apps.relatorios.servicos import TIPOS_MIME

DESCRICAO = """Consulta de cadastros, notas, indicadores e riscos, envio de boletins e geração de relatórios.

**Acesso.** Integrações usam `Authorization: Bearer <token>`, com um token emitido por um administrador em
Cadastros → Integrações. Nesta página, vale o seu login. Cada um vê só o que veria nas telas: o que está
fora do seu alcance responde 404.

**Notas oficiais.** Valem as do SUAP. Situação, risco, posição, projeção e sugestões são estimativas de
apoio pedagógico. Um boletim enviado pela API só passa a valer depois que o professor confere e confirma
na tela.

**Números.** `null` é ausente, não zero."""

ESQUEMA_DO_RELATORIO = (
    Path(__file__).resolve().parent.parent / "relatorios" / "esquemas" / "relatorio-v1.schema.json"
)


def _referencia(nome: str) -> dict:
    return {"$ref": f"#/components/schemas/{nome}"}


DO_DIARIO, DA_TURMA, DO_ESTUDANTE = (
    _referencia(f"Relatorio{tipo}") for tipo in ("DoDiario", "DaTurma", "DoEstudante")
)


def respostas_do_relatorio(na_fila, em_json) -> dict:
    """O arquivo na hora (200) ou, se for grande, o pedido para acompanhar (202)."""
    arquivos = {
        (200, TIPOS_MIME[f].split(";")[0]): em_json if f == Formato.JSON else OpenApiTypes.BINARY
        for f in Formato
    }
    return arquivos | {202: na_fila}


class EsquemaDaApi(AutoSchema):
    def _acao(self) -> str:
        return getattr(self.view, "action", "")

    def get_tags(self):
        return [self.view.etiqueta]

    def get_summary(self):
        um, varios = getattr(self.view, "nomes", ("", ""))
        return {
            "list": f"Listar {varios}",
            "retrieve": f"Ver {um}",
            "create": f"Criar {um}",
            "partial_update": f"Alterar {um}",
        }.get(self._acao())

    def get_description(self):
        permissao = self.view.permissoes[self.method]
        partes = [super().get_description()]
        if self._acao() in ("create", "partial_update"):
            partes.append(getattr(self.view, "quem_cadastra", ""))
        if self._acao() == "partial_update":
            partes.append("Envie só os campos que mudam.")
        partes.append(
            f"Permissão da credencial: `{permissao.value}`." if permissao else "Aceita qualquer credencial."
        )
        return "\n\n".join(p for p in partes if p)

    def get_override_parameters(self):
        filtro = getattr(self.view, "filtro", None)
        return [filtro] if filtro and self._acao() == "list" else []

    def get_request_serializer(self):
        return self.view.serializador_de_escrita  # as outras gravações declaram o seu no extend_schema

    def get_response_serializers(self):
        return self.view.serializer_class


def so_a_api(endpoints):
    """Fora do documento: tudo o que não é ``/api/v1/`` (a página e o próprio arquivo OpenAPI).

    O DRF entrega os métodos de cada endereço num conjunto, sem ordem: aqui eles ganham uma fixa, para o
    documento sair sempre igual. Os endereços ficam na ordem de ``urls.py``.
    """
    da_api = [e for e in endpoints if e[0].startswith("/api/v1/")]
    ordem = {caminho: i for i, caminho in enumerate(dict.fromkeys(e[0] for e in da_api))}
    return sorted(da_api, key=lambda e: (ordem[e[0]], ("GET", "POST", "PATCH").index(e[2])))


def _nome_do_componente(nome: str) -> str:
    return "Relatorio" + "".join(parte.capitalize() for parte in nome.split("_"))


@cache
def _esquema_publicado() -> str:
    return ESQUEMA_DO_RELATORIO.read_text(encoding="utf-8")


def _componentes_do_relatorio() -> dict:
    texto = _esquema_publicado()
    for nome in json.loads(texto)["$defs"]:
        texto = texto.replace(f'"#/$defs/{nome}"', f'"#/components/schemas/{_nome_do_componente(nome)}"')
    esquema = json.loads(texto)
    componentes = {_nome_do_componente(nome): valor for nome, valor in esquema["$defs"].items()}
    componentes["RelatorioComum"] = {
        chave: esquema[chave] for chave in ("type", "description", "required", "properties")
    }
    for nome, dados in (
        ("DoDiario", "DadosDoDiario"),
        ("DaTurma", "DadosDaTurma"),
        ("DoEstudante", "DadosDoEstudante"),
    ):
        partes = [_referencia("RelatorioComum"), _referencia(f"Relatorio{dados}")]
        componentes[f"Relatorio{nome}"] = {"allOf": partes, "unevaluatedProperties": False}
    return componentes


ERROS = {
    "400": "Dados ou filtros inválidos: a resposta diz o que corrigir em cada campo.",
    "401": "Sem credencial, ou com token inválido, expirado ou revogado.",
    "403": "A credencial não tem a permissão, ou o perfil não pode fazer isto.",
    "404": "Não existe ou está fora do seu alcance.",
    "429": "Muitas requisições: espere o tempo do cabeçalho `Retry-After`, em segundos.",
}


def completar(result, generator, request, public):
    """Acrescenta a descrição, os esquemas dos relatórios e as respostas de erro de cada operação."""
    result["info"]["description"] = DESCRICAO
    esquemas = result["components"].setdefault("schemas", {})
    esquemas.update(_componentes_do_relatorio())
    esquemas["Erro"] = {
        "type": "object",
        "description": "`detail` para um erro geral; nos dados inválidos, uma lista de textos por campo.",
        "properties": {"detail": {"type": "string"}},
        "additionalProperties": True,
    }
    for caminho, operacoes in result["paths"].items():
        for operacao in operacoes.values():
            na_query = {p["name"] for p in operacao.get("parameters", []) if p["in"] == "query"}
            codigos = ["401", "403", "429"]
            codigos += ["400"] if na_query or "requestBody" in operacao else []
            codigos += ["404"] if "{" in caminho or "pagina" in na_query else []
            for codigo in sorted(codigos):
                operacao["responses"][codigo] = {
                    "description": ERROS[codigo],
                    "content": {"application/json": {"schema": _referencia("Erro")}},
                }
    result["components"]["schemas"] = dict(sorted(esquemas.items()))
    return result
