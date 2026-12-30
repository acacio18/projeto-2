"""Catálogo da E9: cada operação crítica gera exatamente um evento do seu tipo, feita como na vida real.

Cada cenário prepara o que precisa e devolve a operação; o teste conta os eventos antes e depois dela. Um
tipo novo sem cenário faz ``test_todo_tipo_tem_cenario`` falhar.
"""

from datetime import timedelta
from types import SimpleNamespace

import pytest
from django.contrib.auth.tokens import default_token_generator
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from apps.academico.models import Curso
from apps.api import servicos as api
from apps.api.models import ClienteApi, Permissao
from apps.auditoria import guarda
from apps.auditoria.models import EventoAuditoria, TipoEvento
from apps.contas.models import Usuario
from apps.importacao import servicos as versoes
from apps.importacao import tarefas as importacao
from apps.importacao.models import Importacao
from apps.notas.servicos import definir_parametro
from apps.ops.backup import servicos as backup
from apps.relatorios import tarefas as relatorios
from apps.relatorios.models import RelatorioNaFila
from tests.apoio import boletins_simulados as simulados
from tests.apoio import carometro_simulado
from tests.apoio.fabricas import (
    SENHA_PADRAO,
    AdminFactory,
    CoordenadorFactory,
    CursoFactory,
    ProfessorFactory,
)

pytestmark = pytest.mark.django_db
T = TipoEvento
NOVA_SENHA = "outra-frase-secreta-2026"


@pytest.fixture
def x(client, settings, tmp_path, boletim_exemplo, django_capture_on_commit_callbacks, monkeypatch):
    settings.MEDIA_ROOT = str(tmp_path / "midia")
    return SimpleNamespace(
        client=client,
        settings=settings,
        pasta=tmp_path,
        boletim=boletim_exemplo,
        ao_confirmar=django_capture_on_commit_callbacks,
        monkeypatch=monkeypatch,
    )


def _postar(x, pessoa, rota, *argumentos, **dados):
    """Entra como ``pessoa`` e devolve o envio do formulário, pronto para rodar."""
    if pessoa:
        x.client.force_login(pessoa)
    endereco = reverse(rota, args=argumentos)

    def enviar():
        with x.ao_confirmar(execute=True):
            return x.client.post(endereco, dados)

    return enviar


def _entrar(x, email, senha):
    return _postar(x, None, "contas:entrar", username=email, password=senha)


def _conta_quase_bloqueada(x):
    professor = ProfessorFactory()
    errar = _entrar(x, professor.email, "errada")
    for _ in range(x.settings.AXES_FAILURE_LIMIT - 1):
        errar()
    return errar


def _limite(x):
    x.settings.CONTAS_LIMITE_IP_FALHAS = 1
    errar = _entrar(x, "ninguem@ifpb.edu.br", "errada")
    errar()
    errar()  # daqui em diante o limite já avisou uma vez
    from django.core.cache import cache

    cache.clear()

    def insistir():
        errar()
        errar()

    return insistir


def _definir_senha(x):
    professor = ProfessorFactory()
    uid = urlsafe_base64_encode(force_bytes(professor.pk))
    pagina = x.client.get(
        reverse("contas:definir_senha", args=[uid, default_token_generator.make_token(professor)])
    )
    return lambda: x.client.post(pagina.url, {"new_password1": NOVA_SENHA, "new_password2": NOVA_SENHA})


def _versao(quantas=1, confirmar=True):
    professor = ProfessorFactory()
    for i in range(quantas):
        dados = simulados.dados_completos(simulados.DISCIPLINAS[0])
        v = versoes.registrar_versao(por=professor, dados=dados, bimestre_corte=4, sha256=str(i) * 64)
        if confirmar:
            versoes.confirmar_versao(por=professor, importacao=v)
    return professor, Importacao.objects.order_by("pk").first()


def _enviar_boletim(x, quebrar=False):
    if quebrar:
        x.monkeypatch.setattr(importacao, "ler_boletim", lambda c: (_ for _ in ()).throw(RuntimeError("x")))
    pdf = SimpleUploadedFile("b.pdf", x.boletim.read_bytes(), content_type="application/pdf")
    return _postar(x, ProfessorFactory(), "importacoes:enviar", arquivos=[pdf], bimestre_corte=4)


def _enviar_carometro(x):
    caminho = carometro_simulado.gerar_pdf(x.pasta / "c.pdf")
    pdf = SimpleUploadedFile("c.pdf", caminho.read_bytes(), content_type="application/pdf")
    return _postar(x, ProfessorFactory(), "importacoes:enviar", carometro=pdf, bimestre_corte=4)


def _da_versao(x, rota, quantas=1, confirmar=False):
    professor, versao = _versao(quantas, confirmar)
    return _postar(x, professor, rota, versao.diario_id, versao.pk)


def _relatorio(x, formato="json"):
    professor, versao = _versao()
    return _postar(x, professor, "relatorios:diario", versao.diario_id, formato=formato)


def _baixar(x):
    x.settings.RELATORIOS_LINHAS_NA_HORA = 1
    _relatorio(x, "pdf")()
    pedido = RelatorioNaFila.objects.get()
    return lambda: x.client.get(reverse("relatorios:baixar", args=[pedido.pk]))


def _relatorio_falho(x):
    x.settings.RELATORIOS_LINHAS_NA_HORA = 1
    x.monkeypatch.setattr(
        relatorios.servicos, "gerar", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("x"))
    )
    return _relatorio(x, "pdf")


def _credencial(**dados):
    padrao = {
        "por": AdminFactory(),
        "nome": "Sistema",
        "usuario": ProfessorFactory(),
        "permissoes": [Permissao.CADASTROS_LER],
        "validade_dias": 30,
    }
    return api.criar_cliente(**padrao | dados)


def _usar_api(x, segredo_errado=False):
    _, token = _credencial()
    token = f"{token}x" if segredo_errado else token

    def usar_tres_vezes():
        for _ in range(3):
            x.client.get("/api/v1/eu/", headers={"Authorization": f"Bearer {token}"})

    return usar_tres_vezes


def _acesso_negado(x):
    x.client.force_login(ProfessorFactory())

    def insistir():
        for _ in range(3):
            assert x.client.get(reverse("usuarios:lista")).status_code == 403

    return insistir


def _parametro(x):
    return lambda: definir_parametro(
        por=AdminFactory(), chave="MEDIA_APROVACAO", valor="65", fundamento="Regimento 2027"
    )


def _expurgo(x):
    x.settings.AUDITORIA_GUARDA_DIAS = 365
    EventoAuditoria.objects.create(tipo=T.LOGOUT, momento=timezone.now() - timedelta(days=900))
    return guarda.expurgar


def _coordenacao(x, adicionar):
    coordenador, curso = CoordenadorFactory(), CursoFactory()
    if adicionar:
        return _postar(x, AdminFactory(), "cadastros:coordenador_vincular", curso.pk, usuario=coordenador.pk)
    curso.coordenacoes.create(usuario=coordenador)
    return _postar(x, AdminFactory(), "cadastros:coordenador_desvincular", curso.pk, coordenador.pk)


def _usuario(x, rota, **alvo):
    usuario = ProfessorFactory(**alvo)
    return _postar(
        x, AdminFactory(), rota, usuario.pk, nome="Outro nome", email=usuario.email, perfil="ADMIN"
    )


def _backup(x):
    x.settings.BACKUP_PASTA = str(x.pasta / "backups")
    x.settings.BACKUP_CHAVE_ARQUIVO = str(x.pasta / "chave.txt")
    return backup.fazer


def _teste_de_backup(x):
    _backup(x)()
    return backup.verificar_restauracao


CENARIOS = {
    T.LOGIN_SUCESSO: lambda x: _entrar(x, ProfessorFactory().email, SENHA_PADRAO),
    T.LOGIN_FALHA: lambda x: _entrar(x, ProfessorFactory().email, "errada"),
    T.LOGOUT: lambda x: _postar(x, ProfessorFactory(), "contas:sair"),
    T.CONTA_BLOQUEADA: _conta_quase_bloqueada,
    T.LOGIN_DESBLOQUEADO: lambda x: _usuario(x, "usuarios:desbloquear"),
    T.LIMITE_ATINGIDO: _limite,
    T.ACESSO_NEGADO: _acesso_negado,
    T.USUARIO_CRIADO: lambda x: _postar(
        x, AdminFactory(), "usuarios:novo", nome="Nova", email="nova@ifpb.edu.br", perfil="PROFESSOR"
    ),
    T.USUARIO_ALTERADO: lambda x: _usuario(x, "usuarios:editar"),
    T.USUARIO_DESATIVADO: lambda x: _usuario(x, "usuarios:desativar"),
    T.USUARIO_REATIVADO: lambda x: _usuario(x, "usuarios:reativar", is_active=False),
    T.CONVITE_ENVIADO: lambda x: _postar(
        x, AdminFactory(), "usuarios:novo", nome="Nova", email="nova@ifpb.edu.br", perfil="PROFESSOR"
    ),
    T.SENHA_ALTERADA: lambda x: _postar(
        x,
        ProfessorFactory(),
        "contas:alterar_senha",
        old_password=SENHA_PADRAO,
        new_password1=NOVA_SENHA,
        new_password2=NOVA_SENHA,
    ),
    T.SENHA_REDEFINICAO_PEDIDA: lambda x: _postar(
        x, None, "contas:esqueci_senha", email=ProfessorFactory().email
    ),
    T.SENHA_DEFINIDA: _definir_senha,
    T.CADASTRO_CRIADO: lambda x: _postar(
        x, AdminFactory(), "cadastros:curso_novo", codigo="901", nome="Técnico em Testes"
    ),
    T.CADASTRO_ALTERADO: lambda x: _postar(
        x, AdminFactory(), "cadastros:curso_editar", CursoFactory().pk, codigo="902", nome="Outro nome"
    ),
    T.CADASTRO_EXCLUIDO: lambda x: _postar(x, AdminFactory(), "cadastros:curso_excluir", CursoFactory().pk),
    T.COORDENACAO_ADICIONADA: lambda x: _coordenacao(x, True),
    T.COORDENACAO_REMOVIDA: lambda x: _coordenacao(x, False),
    T.IMPORTACAO_RECEBIDA: _enviar_boletim,
    T.IMPORTACAO_FALHOU: lambda x: _enviar_boletim(x, quebrar=True),
    T.VERSAO_REGISTRADA: _enviar_boletim,
    T.CAROMETRO_RECEBIDO: _enviar_carometro,
    T.VERSAO_CONFIRMADA: lambda x: _da_versao(x, "diarios:confirmar"),
    T.VERSAO_DESCARTADA: lambda x: _da_versao(x, "diarios:descartar"),
    T.VERSAO_VIGENTE_ALTERADA: lambda x: _da_versao(x, "diarios:tornar_vigente", 2, True),
    T.RELATORIO_GERADO: _relatorio,
    T.RELATORIO_BAIXADO: _baixar,
    T.RELATORIO_FALHOU: _relatorio_falho,
    T.CLIENTE_API_CRIADO: lambda x: _postar(
        x,
        AdminFactory(),
        "integracoes:nova",
        nome="Sistema",
        usuario=ProfessorFactory().pk,
        permissoes=["cadastros:ler"],
        validade_dias=90,
    ),
    T.CLIENTE_API_REVOGADO: lambda x: _postar(x, AdminFactory(), "integracoes:revogar", _credencial()[0].pk),
    T.CLIENTE_API_USADO: _usar_api,
    T.TOKEN_API_RECUSADO: lambda x: _usar_api(x, segredo_errado=True),
    T.PARAMETRO_DEFINIDO: _parametro,
    T.AUDITORIA_EXPORTADA: lambda x: _postar(x, AdminFactory(), "auditoria:exportar"),
    T.AUDITORIA_VERIFICADA: lambda x: _postar(x, AdminFactory(), "auditoria:integridade"),
    T.AUDITORIA_EXPURGADA: _expurgo,
    T.BACKUP_CONCLUIDO: _backup,
    T.BACKUP_TESTADO: _teste_de_backup,
    T.BACKUP_FALHOU: lambda x: lambda: backup.registrar_falha(OSError("disco cheio")),
}
# Eventos que a mesma operação gera de propósito, além do principal.
JUNTO = {
    T.CONTA_BLOQUEADA: {T.LOGIN_FALHA},
    T.USUARIO_CRIADO: {T.CONVITE_ENVIADO},
    T.CONVITE_ENVIADO: {T.USUARIO_CRIADO},
    T.IMPORTACAO_RECEBIDA: {T.VERSAO_REGISTRADA, T.CADASTRO_CRIADO},
    T.VERSAO_REGISTRADA: {T.IMPORTACAO_RECEBIDA, T.CADASTRO_CRIADO},
    T.IMPORTACAO_FALHOU: {T.IMPORTACAO_RECEBIDA},
}


def test_todo_tipo_tem_cenario():
    assert set(CENARIOS) == set(TipoEvento)


@pytest.mark.parametrize("tipo", CENARIOS, ids=str)
def test_cada_operacao_gera_um_evento(x, tipo):
    operacao = CENARIOS[tipo](x)
    ultimo = EventoAuditoria.objects.order_by("-numero").values_list("numero", flat=True).first() or 0
    operacao()
    novos = list(EventoAuditoria.objects.filter(numero__gt=ultimo))
    tipos = [e.tipo for e in novos]
    assert tipos.count(tipo) == 1, tipos
    assert set(tipos) == {tipo} | JUNTO.get(tipo, set())
    evento = next(e for e in novos if e.tipo == tipo)
    sem_pessoa = {T.LOGIN_FALHA, T.CONTA_BLOQUEADA, T.LIMITE_ATINGIDO, T.SENHA_REDEFINICAO_PEDIDA}
    sem_pessoa |= {T.TOKEN_API_RECUSADO, T.AUDITORIA_EXPURGADA}
    sem_pessoa |= {T.BACKUP_CONCLUIDO, T.BACKUP_TESTADO, T.BACKUP_FALHOU}
    assert (evento.usuario is None) == (tipo in sem_pessoa)


def test_operacao_recusada_nao_gera_o_evento(client):
    client.force_login(ProfessorFactory())
    client.post(reverse("cadastros:curso_novo"), {"codigo": "903", "nome": "Proibido"})
    client.post(reverse("usuarios:novo"), {"nome": "X", "email": "x@ifpb.edu.br", "perfil": "ADMIN"})
    assert not Curso.objects.filter(codigo="903").exists()
    assert not Usuario.objects.filter(email="x@ifpb.edu.br").exists()
    tipos = set(EventoAuditoria.objects.values_list("tipo", flat=True))
    assert tipos == {T.LOGIN_SUCESSO, T.ACESSO_NEGADO}


@pytest.mark.parametrize(
    ("mudanca", "motivo"),
    [
        ({"revogado_em": timezone.now()}, "revogado"),
        ({"expira_em": timezone.now() - timedelta(days=1)}, "expirado"),
    ],
)
def test_token_vencido_ou_revogado_deixa_o_motivo(client, mudanca, motivo):
    cliente, token = _credencial()
    ClienteApi.objects.filter(pk=cliente.pk).update(**mudanca)
    cabecalho = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/v1/eu/", headers=cabecalho).status_code == 401
    evento = EventoAuditoria.objects.get(tipo=T.TOKEN_API_RECUSADO)
    assert (evento.detalhes["motivo"], evento.objeto_id) == (motivo, str(cliente.pk))


def test_token_inventado_nao_enche_a_trilha(client):
    for i in range(5):
        cabecalho = {"Authorization": f"Bearer suapv2_inventado{i}_segredo"}
        assert client.get("/api/v1/eu/", headers=cabecalho).status_code == 401
    assert not EventoAuditoria.objects.exists()


def test_acesso_negado_guarda_a_rota_e_nao_dados(client):
    client.force_login(ProfessorFactory())
    client.get(reverse("usuarios:editar", args=[12]))
    evento = EventoAuditoria.objects.get(tipo=T.ACESSO_NEGADO)
    assert evento.detalhes == {"rota": "usuarios/<int:pk>/", "metodo": "GET"}
