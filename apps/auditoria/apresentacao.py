"""Eventos em linguagem de gente: resultado, objeto afetado e detalhes."""

from django.apps import apps

from apps.auditoria.models import TipoEvento
from apps.contas.models import Perfil

# Tipos que pedem atenção de quem lê a lista (etiqueta amarela); os de falha ficam em vermelho.
ATENCAO = {
    TipoEvento.LOGIN_FALHA,
    TipoEvento.CONTA_BLOQUEADA,
    TipoEvento.LIMITE_ATINGIDO,
    TipoEvento.ACESSO_NEGADO,
    TipoEvento.TOKEN_API_RECUSADO,
    TipoEvento.IMPORTACAO_FALHOU,
    TipoEvento.RELATORIO_FALHOU,
    TipoEvento.AUDITORIA_EXPURGADA,
    TipoEvento.BACKUP_FALHOU,
}
ROTULOS = {
    "ate_numero": "Apagados até o nº",
    "apagados": "Backups antigos apagados",
    "assinatura": "Assinatura do último apagado",
    "bytes": "Tamanho (bytes)",
    "cliente_api": "Integração",
    "codigo": "Código do último evento",
    "codigo_conferido": "Código conferido",
    "conta_bloqueada": "Conta já estava bloqueada",
    "de": "Antes",
    "em_nome_de": "Em nome de",
    "integra": "Trilha íntegra",
    "metodo": "Método",
    "mudancas": "Mudanças",
    "onde": "Onde",
    "para": "Depois",
    "permissoes": "Permissões",
    "prazo_dias": "Prazo de guarda (dias)",
    "rota": "Endereço pedido",
    "total": "Eventos conferidos",
    "versao": "Versão",
    "versoes": "Versões",
    "vigente_desde": "Vale a partir de",
}
VALORES = {"redefinicao_de_senha": "pedido de nova senha", **dict(Perfil.choices)}


def rotulo(chave: str) -> str:
    return ROTULOS.get(chave) or chave.replace("_", " ").capitalize()


def texto(valor) -> str:
    if valor is None or valor in ("", [], {}):
        return "–"
    if isinstance(valor, bool):
        return "sim" if valor else "não"
    if isinstance(valor, dict):
        if set(valor) == {"de", "para"}:
            return f"{texto(valor['de'])} → {texto(valor['para'])}"
        return "; ".join(f"{rotulo(k)}: {texto(v)}" for k, v in valor.items())
    if isinstance(valor, list):
        return ", ".join(texto(v) for v in valor)
    return VALORES.get(valor, str(valor))


def detalhes(evento) -> list[tuple[str, str]]:
    return [(rotulo(chave), texto(valor)) for chave, valor in evento.detalhes.items()]


def objeto(evento) -> str:
    """Tipo e número do registro afetado (``diário nº 12``); o tipo cru, se o modelo não existir mais."""
    if not evento.objeto_tipo:
        return ""
    try:
        nome = apps.get_model(evento.objeto_tipo)._meta.verbose_name
    except (LookupError, ValueError):
        nome = evento.objeto_tipo
    return f"{nome} nº {evento.objeto_id}" if evento.objeto_id else str(nome)


def nivel(evento) -> str:
    """Classe da etiqueta na lista: erro, aviso ou neutra."""
    if evento.tipo == TipoEvento.AUDITORIA_VERIFICADA and not evento.detalhes.get("integra"):
        return "erro"
    return "aviso" if evento.tipo in ATENCAO else "neutra"


def preparar(evento):
    """Junta ao evento o que o template mostra."""
    evento.objeto_texto = objeto(evento)
    evento.nivel = nivel(evento)
    evento.detalhes_texto = detalhes(evento)
    return evento
