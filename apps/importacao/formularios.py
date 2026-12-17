"""Formulário de envio de boletins (um ou vários PDFs, ou ZIPs com PDFs)."""

from django import forms
from django.conf import settings

from apps.paineis.formularios import FormularioAcessivel


class EntradaDeVariosArquivos(forms.FileInput):
    allow_multiple_selected = True


class CampoDeVariosArquivos(forms.FileField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", EntradaDeVariosArquivos(attrs={"accept": ".pdf,.zip,application/pdf"}))
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        limpar = super().clean
        itens = data if isinstance(data, list | tuple) else [data]
        return [arquivo for arquivo in (limpar(item, initial) for item in itens) if arquivo]


class FormularioEnvio(FormularioAcessivel, forms.Form):
    arquivos = CampoDeVariosArquivos(label="Boletins do SUAP (PDF)", required=False)
    carometro = forms.FileField(
        label="Carômetro da turma (PDF, opcional)",
        required=False,
        widget=forms.FileInput(attrs={"accept": ".pdf,application/pdf"}),
        help_text=(
            "O carômetro do SUAP traz a foto, a matrícula e o nome de cada aluno. Com ele, clicar no nome do "
            "aluno nas telas do diário mostra a foto. Pode ser enviado junto com os boletins ou sozinho."
        ),
    )
    bimestre_corte = forms.TypedChoiceField(
        label="Até qual bimestre as notas estão fechadas?",
        choices=[(n, f"{n}º bimestre") for n in range(1, 5)],
        coerce=int,
        initial=4,
        help_text=(
            "O boletim do SUAP traz os quatro bimestres. As análises consideram só até o bimestre escolhido; "
            "notas posteriores ficam guardadas e são avisadas."
        ),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["arquivos"].help_text = (
            "Exporte no SUAP o “Boletim de Notas do Diário” em PDF. "
            "Pode enviar vários de uma vez, ou um ZIP, "
            f"até {settings.IMPORTACAO_LOTE_MAXIMO_ARQUIVOS} arquivos de no máximo "
            f"{settings.IMPORTACAO_TAMANHO_MAXIMO_MB} MB cada."
        )
        for nome in ("arquivos", "carometro"):
            identificador = self.auto_id % self.add_prefix(nome)
            self.fields[nome].widget.attrs["aria-describedby"] = f"{identificador}_ajuda"

    def clean(self):
        dados = super().clean()
        if not dados.get("arquivos") and not dados.get("carometro") and not self.has_error("arquivos"):
            self.add_error("arquivos", "Envie pelo menos um boletim ou o carômetro da turma.")
        return dados
