"""Filtros e conferência da tela de auditoria."""

from django import forms
from django.core.exceptions import ValidationError

from apps.auditoria.cadeia import FORMATO_DO_CODIGO
from apps.auditoria.models import TipoEvento
from apps.paineis.formularios import FormularioAcessivel

T = TipoEvento
GRUPOS = {
    "Acesso": [
        T.LOGIN_SUCESSO,
        T.LOGIN_FALHA,
        T.LOGOUT,
        T.CONTA_BLOQUEADA,
        T.LOGIN_DESBLOQUEADO,
        T.LIMITE_ATINGIDO,
        T.ACESSO_NEGADO,
        T.SENHA_ALTERADA,
        T.SENHA_REDEFINICAO_PEDIDA,
        T.SENHA_DEFINIDA,
    ],
    "Usuários e permissões": [
        T.USUARIO_CRIADO,
        T.USUARIO_ALTERADO,
        T.USUARIO_DESATIVADO,
        T.USUARIO_REATIVADO,
        T.CONVITE_ENVIADO,
        T.COORDENACAO_ADICIONADA,
        T.COORDENACAO_REMOVIDA,
    ],
    "Cadastros e regras": [
        T.CADASTRO_CRIADO,
        T.CADASTRO_ALTERADO,
        T.CADASTRO_EXCLUIDO,
        T.PARAMETRO_DEFINIDO,
    ],
    "Boletins e notas": [
        T.IMPORTACAO_RECEBIDA,
        T.IMPORTACAO_FALHOU,
        T.CAROMETRO_RECEBIDO,
        T.VERSAO_REGISTRADA,
        T.VERSAO_CONFIRMADA,
        T.VERSAO_VIGENTE_ALTERADA,
        T.VERSAO_DESCARTADA,
    ],
    "Relatórios": [T.RELATORIO_GERADO, T.RELATORIO_BAIXADO, T.RELATORIO_FALHOU],
    "API": [T.CLIENTE_API_CRIADO, T.CLIENTE_API_USADO, T.CLIENTE_API_REVOGADO, T.TOKEN_API_RECUSADO],
    "Auditoria": [T.AUDITORIA_VERIFICADA, T.AUDITORIA_EXPORTADA, T.AUDITORIA_EXPURGADA],
    "Backup": [T.BACKUP_CONCLUIDO, T.BACKUP_TESTADO, T.BACKUP_FALHOU],
}


def _opcoes():
    return [("", "Todos"), *((grupo, [(t.value, t.label) for t in tipos]) for grupo, tipos in GRUPOS.items())]


class FiltroAuditoria(FormularioAcessivel, forms.Form):
    tipo = forms.ChoiceField(label="Tipo de evento", required=False, choices=_opcoes)
    quem = forms.CharField(
        label="Pessoa (nome ou e-mail)", required=False, max_length=254, widget=forms.SearchInput()
    )
    ip = forms.GenericIPAddressField(label="Endereço IP", required=False)
    de = forms.DateField(
        label="De", required=False, widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")
    )
    ate = forms.DateField(
        label="Até", required=False, widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")
    )

    def clean(self):
        dados = super().clean()
        if dados.get("de") and dados.get("ate") and dados["de"] > dados["ate"]:
            self.add_error("ate", "A data final é anterior à inicial.")
        return dados


class FormularioConferencia(FormularioAcessivel, forms.Form):
    codigo = forms.CharField(
        label="Código anotado antes (opcional)",
        required=False,
        max_length=60,
        help_text="Mostra também se algo foi apagado depois da anotação. Ex.: 120-9f3a51c07be24d68.",
        widget=forms.TextInput(attrs={"autocomplete": "off", "spellcheck": "false"}),
    )

    def clean_codigo(self):
        codigo = self.cleaned_data["codigo"].strip()
        if codigo and not FORMATO_DO_CODIGO.fullmatch(codigo):
            raise ValidationError("O código tem o formato número-letras, como 120-9f3a51c07be24d68.")
        return codigo
