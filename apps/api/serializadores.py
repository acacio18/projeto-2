"""Formato dos dados na API. Números como na tela (`null` é ausente, não zero)."""

from rest_framework import serializers

from apps.academico.models import ANO_MAXIMO, ANO_MINIMO, Curso, Diario, Disciplina, Estudante, Turma
from apps.api.models import Permissao
from apps.contas import escopo
from apps.contas.models import Perfil
from apps.importacao.models import Importacao, MetodoExtracao, StatusImportacao
from apps.relatorios.conjunto import arredondar
from apps.relatorios.models import Formato, RelatorioNaFila, StatusRelatorio, Tipo
from dominio.analise.risco import Nivel


class Numero(serializers.FloatField):
    """Número do JSON, com até 2 casas: 70 e 82.75, nunca "82.75"."""

    def to_representation(self, valor):
        return arredondar(valor)


def _codigo_e_nome(modelo):
    class Resumo(serializers.ModelSerializer):
        class Meta:
            model = modelo
            fields = ["id", "codigo", "nome"]

    Resumo.__name__ = f"{modelo.__name__}Resumo"
    return Resumo


CursoResumo, DisciplinaResumo = _codigo_e_nome(Curso), _codigo_e_nome(Disciplina)


class TurmaResumo(serializers.ModelSerializer):
    class Meta:
        model = Turma
        fields = ["id", "identificador"]


class ProfessorResumo(serializers.Serializer):
    nome = serializers.CharField()
    email = serializers.EmailField()


# --- Quem está chamando -----------------------------------------------------------------------------


class UsuarioAtual(serializers.Serializer):
    nome = serializers.CharField()
    email = serializers.EmailField()
    perfil = serializers.ChoiceField(choices=Perfil.choices)


class ClienteAtual(serializers.Serializer):
    nome = serializers.CharField()
    permissoes = serializers.ListField(child=serializers.ChoiceField(choices=Permissao.choices))
    expira_em = serializers.DateTimeField()


class Eu(serializers.Serializer):
    usuario = UsuarioAtual(help_text="Pessoa cujo escopo vale nas consultas.")
    cliente = ClienteAtual(allow_null=True, help_text="Credencial usada (nulo pelo navegador).")


# --- Cadastros --------------------------------------------------------------------------------------


class CursoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Curso
        fields = ["id", "codigo", "nome"]


class _Leitura(serializers.ModelSerializer):
    curso = CursoResumo()


class TurmaSerializer(_Leitura):
    class Meta:
        model = Turma
        fields = ["id", "identificador", "ano_letivo", "serie", "curso"]


class DisciplinaSerializer(_Leitura):
    class Meta:
        model = Disciplina
        fields = ["id", "codigo", "nome", "carga_horaria_horas", "optativa", "curso"]


class VersaoResumo(serializers.ModelSerializer):
    versao = serializers.IntegerField(source="numero_versao")

    class Meta:
        model = Importacao
        fields = ["versao", "bimestre_corte", "confirmada_em"]


class DiarioSerializer(_Leitura):
    disciplina = DisciplinaResumo()
    turma = TurmaResumo(allow_null=True)
    professor = ProfessorResumo(allow_null=True)
    versao_vigente = serializers.SerializerMethodField(help_text="Nulo enquanto não há notas confirmadas.")

    class Meta:
        model = Diario
        fields = [
            "id",
            "codigo",
            "ano_letivo",
            "periodo_letivo",
            "aulas_previstas",
            "carga_horaria_horas",
            "curso",
            "disciplina",
            "turma",
            "professor",
            "versao_vigente",
        ]

    def get_versao_vigente(self, diario) -> VersaoResumo(allow_null=True):
        return VersaoResumo(diario.vigentes[0]).data if diario.vigentes else None


class _Escrita(serializers.ModelSerializer):
    """As opções de cada campo são só as que a pessoa pode usar; outra responde "não existe" (400)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        pedido = self.context.get("request")
        usuario = pedido.user if pedido else None
        cursos = escopo.cursos_gerenciaveis(usuario)
        opcoes = {
            "curso": cursos,
            "disciplina": Disciplina.objects.filter(curso__in=cursos),
            "turma": Turma.objects.filter(curso__in=cursos),
        }
        for nome in opcoes.keys() & self.fields.keys():
            self.fields[nome].queryset = opcoes[nome]


class TurmaEscrita(_Escrita):
    class Meta:
        model = Turma
        fields = ["curso", "ano_letivo", "serie", "identificador"]


class DisciplinaEscrita(_Escrita):
    class Meta:
        model = Disciplina
        fields = ["curso", "codigo", "nome", "carga_horaria_horas", "optativa"]


class DiarioEscrita(_Escrita):
    professor = serializers.SlugRelatedField(
        slug_field="email",
        queryset=escopo.professores_atribuiveis(),
        required=False,
        allow_null=True,
        help_text="E-mail institucional do professor responsável.",
    )

    class Meta:
        model = Diario
        fields = [
            "codigo",
            "curso",
            "disciplina",
            "turma",
            "professor",
            "ano_letivo",
            "periodo_letivo",
            "aulas_previstas",
            "carga_horaria_horas",
        ]


# --- Estudantes e notas -----------------------------------------------------------------------------


class EstudanteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Estudante
        fields = ["matricula", "nome"]


class DiarioDoEstudante(serializers.ModelSerializer):
    disciplina = DisciplinaResumo()
    turma = TurmaResumo(allow_null=True)

    class Meta:
        model = Diario
        fields = ["id", "codigo", "ano_letivo", "disciplina", "turma"]


class EstudanteDetalhe(EstudanteSerializer):
    diarios = DiarioDoEstudante(many=True, help_text="Só os diários que você pode ver.")

    class Meta(EstudanteSerializer.Meta):
        fields = ["matricula", "nome", "diarios"]


class VersaoSerializer(serializers.ModelSerializer):
    versao = serializers.IntegerField(source="numero_versao")
    confirmada_por = serializers.CharField(source="confirmada_por.nome")

    class Meta:
        model = Importacao
        fields = [
            "versao",
            "vigente",
            "bimestre_corte",
            "aulas_ministradas",
            "confirmada_em",
            "confirmada_por",
        ]


class NotaDoBimestre(serializers.Serializer):
    bimestre = serializers.IntegerField(min_value=1, max_value=4)
    nota = Numero(allow_null=True)
    faltas = serializers.IntegerField()


class NotasDoEstudante(serializers.Serializer):
    ordem = serializers.IntegerField(help_text="Número no boletim.")
    matricula = serializers.CharField(source="matricula.estudante.matricula")
    nome = serializers.CharField(source="nome_no_boletim")
    situacao = serializers.CharField(help_text="Situação escrita no boletim do SUAP.")
    bimestres = NotaDoBimestre(many=True)
    total_faltas = serializers.IntegerField()
    frequencia_percentual = Numero(allow_null=True)
    media_disciplina = Numero(allow_null=True)
    nota_avaliacao_final = Numero(allow_null=True)
    media_final = Numero(allow_null=True)
    conceito = serializers.CharField(allow_blank=True)


class NotasDoDiario(serializers.Serializer):
    versao = VersaoSerializer()
    estudantes = NotasDoEstudante(many=True)


NIVEIS = [n.name for n in Nivel]


class SugestaoSerializer(serializers.Serializer):
    titulo = serializers.CharField()
    texto = serializers.CharField()
    fundamento = serializers.CharField()


class RiscoDoEstudante(serializers.Serializer):
    matricula = serializers.CharField()
    nome = serializers.CharField()
    media = serializers.FloatField(allow_null=True)
    nivel = serializers.ChoiceField(choices=NIVEIS)
    motivos = serializers.ListField(child=serializers.CharField())
    projecao = serializers.CharField(allow_null=True)
    sugestoes = SugestaoSerializer(many=True)


class RiscosDoDiario(serializers.Serializer):
    aviso = serializers.CharField(help_text="Risco é estimativa de apoio pedagógico.")
    versao = serializers.IntegerField()
    estudantes = RiscoDoEstudante(many=True, help_text="Do risco mais alto para o mais baixo.")


# --- Boletins ---------------------------------------------------------------------------------------


class ProblemaSerializer(serializers.Serializer):
    nivel = serializers.ChoiceField(choices=["erro", "aviso"])
    mensagem = serializers.CharField()
    aluno = serializers.CharField(allow_blank=True)


class ImportacaoSerializer(serializers.ModelSerializer):
    arquivo = serializers.CharField(source="nome_arquivo_original")
    enviada_em = serializers.DateTimeField(source="criada_em")
    status = serializers.ChoiceField(choices=StatusImportacao.choices)
    metodo = serializers.ChoiceField(source="metodo_extracao", choices=MetodoExtracao.choices)
    diario = serializers.SerializerMethodField(help_text="Nulo até a leitura identificar o diário.")
    versao = serializers.IntegerField(source="numero_versao", allow_null=True)
    mensagem = serializers.SerializerMethodField(help_text="Por que a leitura falhou.")
    problemas = serializers.SerializerMethodField(help_text="Erros e avisos da conferência das notas.")

    class Meta:
        model = Importacao
        fields = [
            "id",
            "arquivo",
            "bimestre_corte",
            "enviada_em",
            "status",
            "metodo",
            "diario",
            "versao",
            "vigente",
            "mensagem",
            "problemas",
        ]

    def get_diario(self, importacao) -> int | None:
        return importacao.diario_id

    def get_mensagem(self, importacao) -> str:
        return importacao.relatorio_validacao.get("mensagem", "")

    def get_problemas(self, importacao) -> ProblemaSerializer(many=True):
        return importacao.relatorio_validacao.get("problemas", [])


class EnvioDeBoletins(serializers.Serializer):
    arquivos = serializers.ListField(
        child=serializers.FileField(), min_length=1, help_text="Um ou mais PDFs do SUAP, ou um ZIP com eles."
    )
    bimestre_corte = serializers.IntegerField(
        min_value=1, max_value=4, help_text="Último bimestre fechado no boletim."
    )


class ArquivoIgnorado(serializers.Serializer):
    nome = serializers.CharField()
    motivo = serializers.CharField()


class EnvioRecebido(serializers.Serializer):
    importacoes = ImportacaoSerializer(many=True)
    ignorados = ArquivoIgnorado(many=True)


# --- Relatórios -------------------------------------------------------------------------------------


class PedidoDeRelatorio(serializers.Serializer):
    formato = serializers.ChoiceField(choices=Formato.choices)


class PedidoDeRelatorioDoDiario(PedidoDeRelatorio):
    versao = serializers.IntegerField(
        required=False, min_value=1, help_text="Número de uma versão confirmada (padrão: a vigente)."
    )


class RelatorioSerializer(serializers.ModelSerializer):
    tipo = serializers.ChoiceField(choices=Tipo.choices)
    formato = serializers.ChoiceField(choices=Formato.choices)
    status = serializers.ChoiceField(choices=StatusRelatorio.choices)

    class Meta:
        model = RelatorioNaFila
        fields = ["id", "tipo", "formato", "status", "pedido_em", "expira_em"]


# --- Filtros (parâmetros do endereço) ---------------------------------------------------------------


class FiltroPorCurso(serializers.Serializer):
    curso = serializers.IntegerField(required=False, help_text="Id do curso.")


class FiltroTurmas(FiltroPorCurso):
    ano_letivo = serializers.IntegerField(required=False, min_value=ANO_MINIMO, max_value=ANO_MAXIMO)


class FiltroDiarios(FiltroTurmas):
    turma = serializers.IntegerField(required=False, help_text="Id da turma.")
    disciplina = serializers.IntegerField(required=False, help_text="Id da disciplina.")
    codigo = serializers.CharField(required=False, help_text="Código do diário no SUAP.")


class FiltroEstudantes(serializers.Serializer):
    diario = serializers.IntegerField(required=False, help_text="Id do diário.")
    turma = serializers.IntegerField(required=False, help_text="Id da turma.")
    busca = serializers.CharField(required=False, help_text="Parte do nome ou da matrícula.")


class FiltroImportacoes(serializers.Serializer):
    status = serializers.ChoiceField(required=False, choices=StatusImportacao.choices)
    diario = serializers.IntegerField(required=False, help_text="Id do diário.")


class FiltroVersao(serializers.Serializer):
    versao = serializers.IntegerField(
        required=False, min_value=1, help_text="Número de uma versão confirmada (padrão: a vigente)."
    )


class FiltroRiscos(FiltroVersao):
    nivel_minimo = serializers.ChoiceField(
        choices=NIVEIS, default=Nivel.MODERADO.name, help_text="Mostra deste nível para cima."
    )
