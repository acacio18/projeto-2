"""Endpoints de ``/api/v1/`` (IDs 12 e 29).

Nenhuma regra mora aqui: o escopo é o de ``apps/contas/escopo.py`` (fora dele, 404), quem grava são os
serviços que as telas usam, e os indicadores são os mesmos dos relatórios (E7). Cada view declara em
``permissoes`` o que exige de uma credencial.

A API não confirma nem descarta notas: a conferência do boletim é uma decisão do professor, na tela.
"""

from django.db.models import Prefetch, Q
from django.urls import reverse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.academico import servicos as cadastros
from apps.api import serializadores as s
from apps.api.documentacao import DA_TURMA, DO_DIARIO, DO_ESTUDANTE, respostas_do_relatorio
from apps.api.limites import LimiteGeral, LimitePesado
from apps.api.models import ClienteApi, Permissao
from apps.contas import escopo
from apps.importacao import envio
from apps.importacao.models import Importacao
from apps.notas import consultas
from apps.relatorios import servicos as relatorios
from apps.relatorios.models import Formato, RelatorioNaFila, StatusRelatorio, Tipo
from apps.relatorios.servicos import TIPOS_MIME
from apps.relatorios.views import resposta_com_arquivo
from dominio.analise.risco import Nivel

PESADO = [LimiteGeral, LimitePesado]
SEM_NOTAS = "Ainda não há notas confirmadas."
ANALISES, RELATORIOS = ["Notas e análises"], ["Relatórios"]


class VistaDaApi(APIView):
    http_method_names = ["get", "head", "post", "patch"]
    permissoes: dict = {}  # método HTTP → permissão exigida da credencial (None: qualquer credencial)
    etiqueta = ""

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Cache-Control"] = "private, no-store"  # dados pessoais: nada fica em cache
        return response


class Eu(VistaDaApi):
    permissoes = {"GET": None}
    etiqueta = "Acesso"

    @extend_schema(operation_id="eu", summary="Conferir o acesso", responses=s.Eu)
    def get(self, request):
        """Em nome de quem a credencial age, o que ela pode fazer e até quando vale."""
        cliente = request.auth if isinstance(request.auth, ClienteApi) else None
        return Response(s.Eu({"usuario": request.user, "cliente": cliente}).data)


# --- Apoio ------------------------------------------------------------------------------------------


def _filtros(serializador, request) -> dict:
    filtro = serializador(data=request.query_params)
    filtro.is_valid(raise_exception=True)
    return filtro.validated_data


def _versao(diario, numero=None) -> Importacao:
    """A versão confirmada pedida (padrão: a vigente)."""
    escolha = {"vigente": True} if numero is None else {"numero_versao": numero}
    versao = consultas.versoes(diario).select_related("confirmada_por").filter(**escolha).first()
    if versao is None:
        raise NotFound(SEM_NOTAS if numero is None else "Este diário não tem essa versão confirmada.")
    return versao


def _alvo(request, tipo, objeto, versao=None) -> relatorios.Alvo:
    """O alvo de um relatório: ``objeto`` já veio de uma consulta dentro do escopo."""
    if tipo == Tipo.DIARIO:
        return relatorios.Alvo(tipo, objeto, _versao(objeto, versao))
    alvo = relatorios.Alvo(tipo, objeto)
    if not relatorios.tem_notas(request.user, alvo):
        raise NotFound(SEM_NOTAS)
    return alvo


def _conjunto(request, *alvo) -> dict:
    return relatorios.montar_conjunto(request.user, _alvo(request, *alvo)).dados


def _relatorio(request, tipo, objeto, serializador=s.PedidoDeRelatorio):
    entrada = serializador(data=request.data)
    entrada.is_valid(raise_exception=True)
    formato = Formato(entrada.validated_data["formato"])
    alvo = _alvo(request, tipo, objeto, entrada.validated_data.get("versao"))
    if relatorios.vai_para_a_fila(request.user, alvo, formato):
        pedido = relatorios.pedir(request.user, alvo, formato)
        endereco = request.build_absolute_uri(reverse("api:relatorios-detail", args=[pedido.pk]))
        dados = s.RelatorioSerializer(pedido).data
        return Response(dados, status=status.HTTP_202_ACCEPTED, headers={"Location": endereco})
    return resposta_com_arquivo(relatorios.gerar(request.user, alvo, formato, request=request._request))


class _Consulta(VistaDaApi, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Lista e detalhe dentro do escopo: cada view diz em ``visiveis()`` o que a pessoa vê.

    ``filtro`` são os parâmetros da lista (nome = campo do modelo).
    """

    filtro = None
    lookup_value_regex = r"\d+"

    def filtrar(self, consulta, filtros):
        return consulta.filter(**filtros)

    def get_queryset(self):
        if self.action == "list" and self.filtro:
            return self.filtrar(self.visiveis(), _filtros(self.filtro, self.request))
        return self.visiveis()


class _Cadastro(_Consulta):
    """Consulta mais criação e alteração, pelos serviços dos cadastros. Excluir continua só na tela."""

    permissoes = {
        "GET": Permissao.CADASTROS_LER,
        "POST": Permissao.CADASTROS_ESCREVER,
        "PATCH": Permissao.CADASTROS_ESCREVER,
    }
    etiqueta = "Cadastros"
    quem_cadastra = "Só administradores e a coordenação do curso."
    serializador_de_escrita = None
    salvar = None  # função de apps.academico.servicos
    registro = ""  # como ela chama o registro a alterar

    def pode_cadastrar(self) -> bool:
        return escopo.cursos_gerenciaveis(self.request.user).exists()

    def pode_alterar(self, registro) -> bool:
        return escopo.pode_gerenciar_curso(self.request.user, registro.curso)

    def _gravar(self, request, atual=None):
        if not (self.pode_cadastrar() if atual is None else self.pode_alterar(atual)):
            raise PermissionDenied
        entrada = self.serializador_de_escrita(
            atual, data=request.data, partial=atual is not None, context=self.get_serializer_context()
        )
        entrada.is_valid(raise_exception=True)
        salvo = self.salvar(
            por=request.user,
            dados=entrada.validated_data,
            request=request._request,
            **{self.registro: atual},
        )
        return self.get_serializer(self.visiveis().get(pk=salvo.pk)).data

    def create(self, request):
        return Response(self._gravar(request), status=status.HTTP_201_CREATED)

    def partial_update(self, request, pk):
        return Response(self._gravar(request, self.get_object()))


# --- Cadastros, notas e análises --------------------------------------------------------------------


class Cursos(_Cadastro):
    nomes = ("um curso", "cursos")
    quem_cadastra = "Só administradores."
    serializer_class = serializador_de_escrita = s.CursoSerializer
    salvar, registro = staticmethod(cadastros.salvar_curso), "curso"

    def visiveis(self):
        return escopo.cursos_visiveis(self.request.user).order_by("nome", "pk")

    def pode_cadastrar(self):
        return escopo.pode_cadastrar_cursos(self.request.user)

    def pode_alterar(self, registro):
        return self.pode_cadastrar()


class Disciplinas(_Cadastro):
    nomes = ("uma disciplina", "disciplinas")
    serializer_class, serializador_de_escrita = s.DisciplinaSerializer, s.DisciplinaEscrita
    filtro = s.FiltroPorCurso
    salvar, registro = staticmethod(cadastros.salvar_disciplina), "disciplina"

    def visiveis(self):
        return escopo.disciplinas_visiveis(self.request.user).select_related("curso").order_by("nome", "pk")


class Turmas(_Cadastro):
    nomes = ("uma turma", "turmas")
    serializer_class, serializador_de_escrita = s.TurmaSerializer, s.TurmaEscrita
    filtro = s.FiltroTurmas
    salvar, registro = staticmethod(cadastros.salvar_turma), "turma"

    def visiveis(self):
        turmas = escopo.turmas_visiveis(self.request.user).select_related("curso")
        return turmas.order_by("-ano_letivo", "identificador", "pk")

    @extend_schema(summary="Indicadores da turma", responses={200: DA_TURMA}, tags=ANALISES)
    @action(detail=True, permissoes={"GET": Permissao.ESTUDANTES_LER})
    def indicadores(self, request, pk):
        """Médias por disciplina e a situação de cada estudante, como no painel da turma."""
        return Response(_conjunto(request, Tipo.TURMA, self.get_object()))

    @extend_schema(
        summary="Gerar o relatório da turma",
        request=s.PedidoDeRelatorio,
        responses=respostas_do_relatorio(s.RelatorioSerializer, DA_TURMA),
        tags=RELATORIOS,
    )
    @action(
        detail=True,
        methods=["post"],
        permissoes={"POST": Permissao.RELATORIOS_GERAR},
        throttle_classes=PESADO,
    )
    def relatorio(self, request, pk):
        """Devolve o arquivo (200). Um PDF grande vai para a fila (202): acompanhe em `/relatorios/{id}/`."""
        return _relatorio(request, Tipo.TURMA, self.get_object())


class Diarios(_Cadastro):
    nomes = ("um diário", "diários")
    serializer_class, serializador_de_escrita = s.DiarioSerializer, s.DiarioEscrita
    filtro = s.FiltroDiarios
    salvar, registro = staticmethod(cadastros.salvar_diario), "diario"

    def visiveis(self):
        vigentes = Prefetch("importacoes", Importacao.objects.filter(vigente=True), to_attr="vigentes")
        return (
            escopo.diarios_visiveis(self.request.user)
            .select_related("curso", "disciplina", "turma", "professor")
            .prefetch_related(vigentes)
            .order_by("-ano_letivo", "disciplina__nome", "pk")
        )

    @extend_schema(summary="Versões das notas", responses=s.VersaoSerializer(many=True), tags=ANALISES)
    @action(detail=True, permissoes={"GET": Permissao.ESTUDANTES_LER}, pagination_class=None)
    def versoes(self, request, pk):
        """As versões confirmadas do diário, da mais nova para a mais antiga."""
        versoes = consultas.versoes(self.get_object()).select_related("confirmada_por")
        return Response(s.VersaoSerializer(versoes, many=True).data)

    @extend_schema(
        summary="Notas do diário", parameters=[s.FiltroVersao], responses=s.NotasDoDiario, tags=ANALISES
    )
    @action(detail=True, permissoes={"GET": Permissao.ESTUDANTES_LER})
    def notas(self, request, pk):
        """Os valores do boletim do SUAP, que são os oficiais."""
        versao = _versao(self.get_object(), _filtros(s.FiltroVersao, request).get("versao"))
        dados = {"versao": versao, "estudantes": consultas.linhas_da_versao(versao)}
        return Response(s.NotasDoDiario(dados).data)

    @extend_schema(
        summary="Indicadores do diário",
        parameters=[s.FiltroVersao],
        responses={200: DO_DIARIO},
        tags=ANALISES,
    )
    @action(detail=True, permissoes={"GET": Permissao.ESTUDANTES_LER})
    def indicadores(self, request, pk):
        """Estatísticas, faixas, situação estimada e risco: o mesmo conteúdo do relatório em JSON."""
        numero = _filtros(s.FiltroVersao, request).get("versao")
        return Response(_conjunto(request, Tipo.DIARIO, self.get_object(), numero))

    @extend_schema(
        summary="Estudantes em risco",
        parameters=[s.FiltroRiscos],
        responses=s.RiscosDoDiario,
        tags=ANALISES,
    )
    @action(detail=True, permissoes={"GET": Permissao.ESTUDANTES_LER})
    def riscos(self, request, pk):
        """Nível de risco, com os motivos e as sugestões. É estimativa de apoio pedagógico."""
        filtros = _filtros(s.FiltroRiscos, request)
        dados = _conjunto(request, Tipo.DIARIO, self.get_object(), filtros.get("versao"))
        minimo = Nivel[filtros["nivel_minimo"]]
        estudantes = [
            e | {"nivel": e["risco_estimado"]["codigo"], "motivos": e["risco_estimado"]["motivos"]}
            for e in dados["estudantes"]
            if e["risco_estimado"] and Nivel[e["risco_estimado"]["codigo"]] >= minimo
        ]
        estudantes.sort(key=lambda e: (-Nivel[e["nivel"]], e["media"] or 0, e["ordem"]))
        resposta = {
            "aviso": dados["aviso"],
            "versao": dados["fontes"][0]["versao"],
            "estudantes": estudantes,
        }
        return Response(s.RiscosDoDiario(resposta).data)

    @extend_schema(
        summary="Gerar o relatório do diário",
        request=s.PedidoDeRelatorioDoDiario,
        responses=respostas_do_relatorio(s.RelatorioSerializer, DO_DIARIO),
        tags=RELATORIOS,
    )
    @action(
        detail=True,
        methods=["post"],
        permissoes={"POST": Permissao.RELATORIOS_GERAR},
        throttle_classes=PESADO,
    )
    def relatorio(self, request, pk):
        """Devolve o arquivo (200). Um PDF grande vai para a fila (202): acompanhe em `/relatorios/{id}/`."""
        return _relatorio(request, Tipo.DIARIO, self.get_object(), s.PedidoDeRelatorioDoDiario)


class Estudantes(_Consulta):
    nomes = ("um estudante", "estudantes")
    permissoes = {"GET": Permissao.ESTUDANTES_LER}
    etiqueta = "Estudantes"
    serializer_class = s.EstudanteSerializer
    filtro = s.FiltroEstudantes
    lookup_field = "matricula"

    def visiveis(self):
        return escopo.estudantes_visiveis(self.request.user).order_by("nome", "pk")

    def filtrar(self, consulta, filtros):
        # Turma e diário só pelos diários visíveis: senão, o filtro contaria a um professor em que outros
        # diários o estudante está.
        diarios = escopo.diarios_visiveis(self.request.user)
        for campo in ("diario", "turma"):
            if campo in filtros:
                escolha = {"pk" if campo == "diario" else "turma": filtros[campo]}
                consulta = consulta.filter(matriculas__diario__in=diarios.filter(**escolha))
        if busca := filtros.get("busca"):
            consulta = consulta.filter(Q(nome__icontains=busca) | Q(matricula__contains=busca))
        return consulta

    @extend_schema(responses=s.EstudanteDetalhe)
    def retrieve(self, request, matricula):
        estudante = self.get_object()
        estudante.diarios = (
            escopo.diarios_visiveis(request.user)
            .filter(matriculas__estudante=estudante)
            .select_related("disciplina", "turma")
            .order_by("-ano_letivo", "disciplina__nome")
        )
        return Response(s.EstudanteDetalhe(estudante).data)

    @extend_schema(summary="Indicadores do estudante", responses={200: DO_ESTUDANTE}, tags=ANALISES)
    @action(detail=True)
    def indicadores(self, request, matricula):
        """Notas, situação estimada, frequência e risco em cada ano, como no painel do estudante."""
        return Response(_conjunto(request, Tipo.ESTUDANTE, self.get_object()))

    @extend_schema(
        summary="Gerar o relatório do estudante",
        request=s.PedidoDeRelatorio,
        responses=respostas_do_relatorio(s.RelatorioSerializer, DO_ESTUDANTE),
        tags=RELATORIOS,
    )
    @action(
        detail=True,
        methods=["post"],
        permissoes={"POST": Permissao.RELATORIOS_GERAR},
        throttle_classes=PESADO,
    )
    def relatorio(self, request, matricula):
        """Devolve o arquivo (200). Um PDF grande vai para a fila (202): acompanhe em `/relatorios/{id}/`."""
        return _relatorio(request, Tipo.ESTUDANTE, self.get_object())


# --- Boletins e relatórios da fila ------------------------------------------------------------------


class Importacoes(_Consulta):
    nomes = ("um envio de boletim", "envios de boletins")
    permissoes = {"GET": Permissao.BOLETINS_ENVIAR, "POST": Permissao.BOLETINS_ENVIAR}
    etiqueta = "Boletins"
    serializer_class = s.ImportacaoSerializer
    filtro = s.FiltroImportacoes
    parser_classes = [MultiPartParser]
    throttle_classes = PESADO

    def visiveis(self):
        return escopo.importacoes_visiveis(self.request.user).order_by("-criada_em", "-pk")

    @extend_schema(
        summary="Enviar boletins",
        request={"multipart/form-data": s.EnvioDeBoletins},
        responses={202: s.EnvioRecebido},
    )
    def create(self, request):
        """Recebe os PDFs do SUAP e põe a leitura na fila. Acompanhe cada um em `/importacoes/{id}/`.

        Quando o `status` chega a `AGUARDANDO_CONFIRMACAO`, falta o professor conferir e confirmar na tela.
        """
        entrada = s.EnvioDeBoletins(data=request.data)
        entrada.is_valid(raise_exception=True)
        lote = envio.receber_envio(
            por=request.user,
            arquivos_enviados=entrada.validated_data["arquivos"],
            bimestre_corte=entrada.validated_data["bimestre_corte"],
            request=request._request,
        )
        dados = {"importacoes": lote.importacoes.order_by("pk"), "ignorados": lote.ignorados}
        return Response(s.EnvioRecebido(dados).data, status=status.HTTP_202_ACCEPTED)


class Relatorios(VistaDaApi, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Os PDFs grandes, que ficam prontos na fila. Só quem pediu acompanha e baixa."""

    nomes = ("um relatório na fila", "")
    permissoes = {"GET": Permissao.RELATORIOS_GERAR}
    etiqueta = "Relatórios"
    serializer_class = s.RelatorioSerializer
    queryset = RelatorioNaFila.objects.none()  # só para o OpenAPI saber o tipo do id

    def get_queryset(self):
        return relatorios.pedidos_de(self.request.user)

    @extend_schema(
        summary="Baixar um relatório da fila",
        responses={(200, TIPOS_MIME[Formato.PDF]): OpenApiTypes.BINARY},
    )
    @action(detail=True)
    def arquivo(self, request, pk):
        """Disponível quando o `status` é `PRONTO`, até o prazo de `expira_em`."""
        pedido = self.get_object()
        if pedido.status != StatusRelatorio.PRONTO:
            raise NotFound("O arquivo ainda não está pronto.")
        return resposta_com_arquivo(relatorios.baixar(pedido, request=request._request))
