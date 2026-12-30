"""Matriz perfil × tela (E9): cada endereço do sistema, pedido por cada tipo de pessoa.

Um endereço novo precisa entrar em ``TELAS``; sem isso, ``test_nenhum_endereco_fica_de_fora`` falha. A API
tem a própria matriz em ``tests/api/test_contrato.py``.
"""

import copy
import uuid
from datetime import timedelta

import pytest
from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.files.base import ContentFile
from django.db import transaction
from django.urls import URLPattern, get_resolver, reverse
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from apps.academico.models import FotoEstudante
from apps.api import servicos as api
from apps.api.models import Permissao
from apps.auditoria.models import EventoAuditoria
from apps.importacao import servicos as versoes
from apps.importacao.models import LoteImportacao
from apps.ops import prontidao
from apps.relatorios.models import Formato, RelatorioNaFila, Tipo
from tests.apoio import boletins_simulados as simulados
from tests.apoio.cenario import banco_do_arquivo
from tests.apoio.fabricas import AdminFactory, CoordenadorFactory, CursoFactory, ProfessorFactory
from tests.relatorios.conftest import montar_escola

PESSOAS = ("anonimo", "admin", "coordenador", "professor", "outro_coordenador", "outro_professor")
PUBLICA = (200, 200, 200, 200, 200, 200)
DE_QUEM_ENTROU = (302, 200, 200, 200, 200, 200)
SO_ADMIN = (302, 200, 403, 403, 403, 403)
DO_DIARIO = (302, 200, 200, 200, 404, 404)  # quem é de fora não descobre nem que existe
GERENCIA = (302, 200, 200, 403, 404, 404)  # o professor vê, mas o cadastro é da coordenação
CADASTRAR = (302, 200, 200, 403, 200, 403)

# nome da rota: (argumentos, situação esperada de cada pessoa)
TELAS = {
    "inicio": ((), (302,) * 6),
    "painel": ((), DE_QUEM_ENTROU),
    "healthz": ((), PUBLICA),
    "readyz": ((), PUBLICA),  # sem login: serve ao monitoramento
    "ajuda": ((), DE_QUEM_ENTROU),
    "contas:entrar": ((), (200, 302, 302, 302, 302, 302)),
    "contas:alterar_senha": ((), DE_QUEM_ENTROU),
    "contas:esqueci_senha": ((), PUBLICA),
    "contas:esqueci_senha_enviado": ((), PUBLICA),
    "contas:definir_senha": (("uid", "token"), (302,) * 6),  # o link já é a credencial
    "contas:senha_definida": ((), PUBLICA),
    "usuarios:lista": ((), SO_ADMIN),
    "usuarios:novo": ((), SO_ADMIN),
    "usuarios:editar": (("alvo",), SO_ADMIN),
    "usuarios:desativar": (("alvo",), SO_ADMIN),
    "diarios:lista": ((), DE_QUEM_ENTROU),
    "diarios:novo": ((), CADASTRAR),
    "diarios:comparar": ((), DE_QUEM_ENTROU),
    "diarios:detalhe": (("diario",), DO_DIARIO),
    "diarios:editar": (("diario",), GERENCIA),
    "diarios:excluir": (("diario",), GERENCIA),
    "importacoes:lista": ((), DE_QUEM_ENTROU),
    "importacoes:enviar": ((), DE_QUEM_ENTROU),
    "importacoes:detalhe": (("versao",), (302, 302, 302, 302, 404, 404)),  # leva ao diário
    "importacoes:situacao": (("versao",), DO_DIARIO),
    "importacoes:lote": (("lote",), (302, 200, 404, 200, 404, 404)),  # o lote é de quem enviou
    "importacoes:lote_situacao": (("lote",), (302, 200, 404, 200, 404, 404)),
    "cadastros:inicio": ((), DE_QUEM_ENTROU),
    "cadastros:cursos": ((), DE_QUEM_ENTROU),
    "cadastros:curso_novo": ((), SO_ADMIN),
    "cadastros:curso": (("curso",), DO_DIARIO),
    "cadastros:curso_editar": (("curso",), SO_ADMIN),
    "cadastros:curso_excluir": (("curso",), SO_ADMIN),
    "cadastros:turmas": ((), DE_QUEM_ENTROU),
    "cadastros:turma_nova": ((), CADASTRAR),
    "cadastros:turma_editar": (("turma",), GERENCIA),
    "cadastros:turma_excluir": (("turma",), GERENCIA),
    "cadastros:disciplinas": ((), DE_QUEM_ENTROU),
    "cadastros:disciplina_nova": ((), CADASTRAR),
    "cadastros:disciplina_editar": (("disciplina",), GERENCIA),
    "cadastros:disciplina_excluir": (("disciplina",), GERENCIA),
    "foto_do_estudante": (("matricula",), DO_DIARIO),
    "relatorios:diario": (("diario",), DO_DIARIO),
    "relatorios:turma": (("turma",), DO_DIARIO),
    "relatorios:estudante": (("matricula",), DO_DIARIO),
    # O arquivo da fila é só de quem pediu: nem o administrador baixa o de outra pessoa.
    "relatorios:pedido": (("pedido",), (302, 404, 200, 404, 404, 404)),
    "relatorios:situacao": (("pedido",), (302, 404, 200, 404, 404, 404)),
    "relatorios:baixar": (("pedido",), (302, 404, 200, 404, 404, 404)),
    "auditoria:lista": ((), SO_ADMIN),
    "auditoria:integridade": ((), SO_ADMIN),
    "auditoria:evento": (("evento",), SO_ADMIN),
    "api:documentacao": ((), DE_QUEM_ENTROU),
    "api:contrato": ((), (401, 200, 200, 200, 200, 200)),
    "integracoes:lista": ((), SO_ADMIN),
    "integracoes:nova": ((), SO_ADMIN),
    "integracoes:revogar": (("integracao",), SO_ADMIN),
    "paineis:em_andamento": ((), DE_QUEM_ENTROU),
    "paineis:turma": (("turma",), DO_DIARIO),
    "paineis:estudante": (("matricula",), DO_DIARIO),
    "paineis:historico": (("diario",), DO_DIARIO),
}
# Ações (só POST): quem pode é redirecionado depois de fazer; ver e não poder responde 403.
ACAO_SO_ADMIN = (302, 302, 403, 403, 403, 403)
ACAO_DE_QUEM_CUIDA = (302, 302, 302, 302, 404, 404)
ACOES = {
    "contas:sair": ((), {}, (302,) * 6),
    "usuarios:reativar": (("alvo",), {}, ACAO_SO_ADMIN),
    "usuarios:reenviar_convite": (("alvo",), {}, ACAO_SO_ADMIN),
    "usuarios:desbloquear": (("alvo",), {}, ACAO_SO_ADMIN),
    "diarios:confirmar": (("diario", "pendente"), {}, ACAO_DE_QUEM_CUIDA),
    "diarios:descartar": (("diario", "pendente"), {}, ACAO_DE_QUEM_CUIDA),
    "diarios:tornar_vigente": (("diario_antigo", "antiga"), {}, ACAO_DE_QUEM_CUIDA),
    "importacoes:ler_de_novo": (("versao",), {}, ACAO_DE_QUEM_CUIDA),
    "cadastros:coordenador_vincular": (("curso",), {}, ACAO_SO_ADMIN),
    "cadastros:coordenador_desvincular": (("curso", "coordenador"), {}, ACAO_SO_ADMIN),
    "auditoria:exportar": ((), {}, (302, 200, 403, 403, 403, 403)),
}


@pytest.fixture(scope="module")
def _cenario_pronto(django_db_setup, django_db_blocker, tmp_path_factory):
    with banco_do_arquivo(django_db_blocker), pytest.MonkeyPatch.context() as ambiente:
        ambiente.setattr(settings, "MEDIA_ROOT", str(tmp_path_factory.mktemp("midia")))
        yield _montar()


def _montar() -> dict:
    prontidao.dar_sinal()  # sem o sinal da fila, o /readyz responde 503
    escola = montar_escola()
    professor, versao = escola["professor"], escola["vigentes"][0]
    pendente = versoes.registrar_versao(
        por=professor,
        dados=simulados.dados_completos(simulados.DISCIPLINAS[0]),
        bimestre_corte=4,
        sha256="a" * 64,
    )
    nova = versoes.registrar_versao(
        por=professor,
        dados=simulados.dados_completos(simulados.DISCIPLINAS[1]),
        bimestre_corte=4,
        sha256="b" * 64,
    )
    versoes.confirmar_versao(por=professor, importacao=nova)
    outro_coordenador = CoordenadorFactory()
    CursoFactory().coordenacoes.create(usuario=outro_coordenador)
    admin, alvo = AdminFactory(), ProfessorFactory()
    alvo.set_unusable_password()
    alvo.save()
    foto = FotoEstudante(matricula=escola["estudante"].matricula, enviada_por=professor)
    foto.arquivo.save("foto.jpg", ContentFile(b"imagem"))
    pedido = RelatorioNaFila(
        tipo=Tipo.TURMA,
        objeto_id=escola["turma"].pk,
        formato=Formato.PDF,
        pedido_por=escola["coordenador"],
        status="PRONTO",
        nome_do_arquivo="turma.pdf",
        expira_em=timezone.now() + timedelta(hours=1),
    )
    pedido.arquivo.save("turma.pdf", ContentFile(b"%PDF-"))
    integracao, _ = api.criar_cliente(
        por=admin, nome="Sistema", usuario=professor, permissoes=[Permissao.CADASTROS_LER], validade_dias=30
    )
    return {
        "pessoas": {
            "anonimo": None,
            "admin": admin,
            "coordenador": escola["coordenador"],
            "professor": professor,
            "outro_coordenador": outro_coordenador,
            "outro_professor": ProfessorFactory(),
        },
        "alvo": alvo.pk,
        "diario": versao.diario_id,
        "versao": versao.pk,
        "pendente": pendente.pk,
        "diario_antigo": escola["vigentes"][1].diario_id,
        "antiga": escola["vigentes"][1].pk,
        "lote": LoteImportacao.objects.create(enviado_por=professor, bimestre_corte=4).pk,
        "curso": escola["turma"].curso_id,
        "coordenador": escola["coordenador"].pk,
        "turma": escola["turma"].pk,
        "disciplina": versao.diario.disciplina_id,
        "matricula": escola["estudante"].matricula,
        "pedido": pedido.pk,
        "integracao": integracao.pk,
        "evento": EventoAuditoria.objects.first().numero,
        "uid": urlsafe_base64_encode(force_bytes(alvo.pk)),
        "token": default_token_generator.make_token(alvo),
    }


@pytest.fixture
def cenario(_cenario_pronto, db):
    return copy.deepcopy(_cenario_pronto)


def _situacoes(client, cenario, rota, argumentos, metodo="get", dados=None) -> tuple:
    endereco = reverse(rota, args=[cenario[a] for a in argumentos])
    vistas = []
    for pessoa in PESSOAS:
        client.logout()
        if usuario := cenario["pessoas"][pessoa]:
            client.force_login(usuario)
        vistas.append(getattr(client, metodo)(endereco, dados or {}).status_code)
    return tuple(vistas)


@pytest.mark.parametrize("rota", TELAS)
def test_quem_abre_cada_tela(client, cenario, rota):
    argumentos, esperadas = TELAS[rota]
    assert _situacoes(client, cenario, rota, argumentos) == esperadas


@pytest.mark.parametrize("rota", [r for r, (_, esperadas) in TELAS.items() if {403, 404} & set(esperadas)])
def test_quem_nao_abre_a_tela_tambem_nao_envia_o_formulario(client, cenario, rota):
    """Esconder o botão não protege nada: o POST direto recebe a mesma recusa (ou nem é aceito)."""
    argumentos, esperadas = TELAS[rota]
    enviadas = _situacoes(client, cenario, rota, argumentos, "post")
    for pessoa, ao_abrir, ao_enviar in zip(PESSOAS, esperadas, enviadas, strict=True):
        if ao_abrir in (403, 404):
            assert ao_enviar in (ao_abrir, 405), (pessoa, ao_enviar)


@pytest.mark.parametrize("rota", ACOES)
def test_quem_faz_cada_acao(client, cenario, rota):
    argumentos, dados, esperadas = ACOES[rota]
    # Cada pessoa tenta sozinha: a ação de uma não pode mudar o resultado da outra.
    endereco = reverse(rota, args=[cenario[a] for a in argumentos])
    vistas = []
    for pessoa in PESSOAS:
        with transaction.atomic():
            client.logout()
            if usuario := cenario["pessoas"][pessoa]:
                client.force_login(usuario)
            assert client.get(endereco).status_code in (302, 403, 405), pessoa
            vistas.append(client.post(endereco, dados).status_code)
            transaction.set_rollback(True)
    assert tuple(vistas) == esperadas


def test_sem_login_vai_para_a_entrada(client, cenario):
    for rota, (argumentos, esperadas) in TELAS.items():
        if esperadas[0] == 302 and rota not in ("inicio", "contas:definir_senha"):
            endereco = reverse(rota, args=[cenario[a] for a in argumentos])
            assert client.get(endereco).url.startswith(reverse("contas:entrar")), rota


def test_registro_que_nao_existe_responde_como_o_de_outra_pessoa(client, cenario):
    """404 nos dois casos: a resposta não conta se aquele número existe."""
    client.force_login(cenario["pessoas"]["outro_professor"])
    for rota in ("diarios:detalhe", "paineis:turma", "importacoes:detalhe", "relatorios:diario"):
        alheio = client.get(reverse(rota, args=[cenario[TELAS[rota][0][0]]]))
        inexistente = client.get(reverse(rota, args=[999_999_999]))
        assert alheio.status_code == inexistente.status_code == 404
        assert alheio.content == inexistente.content
    assert client.get(reverse("relatorios:baixar", args=[uuid.uuid4()])).status_code == 404


def _rotas(padroes, prefixo=""):
    for padrao in padroes:
        if isinstance(padrao, URLPattern):
            yield f"{prefixo}{padrao.name}", str(padrao.pattern)
        else:
            espaco = f"{padrao.namespace}:" if padrao.namespace else ""
            yield from (
                (n, str(padrao.pattern) + p) for n, p in _rotas(padrao.url_patterns, prefixo + espaco)
            )


def test_nenhum_endereco_fica_de_fora():
    existentes = {nome for nome, caminho in _rotas(get_resolver().url_patterns) if "v1/" not in caminho}
    assert existentes == set(TELAS) | set(ACOES)
