from django import forms
from django.contrib.auth import get_user_model

from apps.api.models import ClienteApi, Permissao
from apps.paineis.formularios import FormularioAcessivel


class FormularioCliente(FormularioAcessivel, forms.ModelForm):
    permissoes = forms.MultipleChoiceField(
        label="O que este sistema pode fazer",
        choices=Permissao.choices,
        widget=forms.CheckboxSelectMultiple(),
        error_messages={"required": "Escolha pelo menos uma permissão."},
    )
    validade_dias = forms.TypedChoiceField(
        label="Validade",
        coerce=int,
        initial=90,
        choices=[(30, "30 dias"), (90, "90 dias"), (180, "6 meses"), (365, "1 ano")],
        help_text="Depois deste prazo o token para de funcionar, e é preciso criar outro.",
    )

    class Meta:
        model = ClienteApi
        fields = ["nome", "usuario"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        campo = self.fields["usuario"]
        campo.queryset = get_user_model().objects.filter(is_active=True).order_by("nome")
        campo.label_from_instance = lambda u: f"{u.nome} ({u.get_perfil_display()})"
        campo.empty_label = "Escolha a pessoa"
