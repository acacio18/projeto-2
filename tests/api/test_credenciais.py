"""Credenciais das integrações: emissão, validade, revogação, limite de requisições e auditoria."""

import datetime

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import F
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from apps.api import servicos
from apps.api.models import ClienteApi, Permissao, resumo_do_segredo
from apps.auditoria.models import EventoAuditoria, TipoEvento
from tests.apoio.fabricas import AdminFactory, CoordenadorFactory, CursoFactory, ProfessorFactory

pytestmark = pytest.mark.django_db

EU = "/api/v1/eu/"


def _criar(**dados):
    padrao = {
        "por": AdminFactory(),
        "nome": "Painel do campus",
        "usuario": ProfessorFactory(),
        "permissoes": [Permissao.CADASTROS_LER],
        "validade_dias": 90,
    }
    return servicos.criar_cliente(**(padrao | dados))


def _com(token):
    return {"headers": {"Authorization": f"Bearer {token}"}}


# --- Emissão ----------------------------------------------------------------------------------------


def test_o_banco_guarda_so_o_hash_do_segredo():
    cliente, token = _criar()
    prefixo, identificador, segredo = token.split("_", 2)
    assert (prefixo, identificador) == ("suapv2", cliente.identificador)
    assert cliente.resumo == resumo_do_segredo(segredo)
    assert not any(segredo in str(v) for v in ClienteApi.objects.filter(pk=cliente.pk).values()[0].values())
    evento = EventoAuditoria.objects.get(tipo=TipoEvento.CLIENTE_API_CRIADO)
    assert evento.detalhes["permissoes"] == ["cadastros:ler"]
    assert segredo not in str(evento.detalhes)


def test_so_o_admin_emite_e_revoga():
    cliente, _ = _criar()
    for pessoa in (ProfessorFactory(), CoordenadorFactory()):
        with pytest.raises(PermissionDenied):
            _criar(por=pessoa, nome="Outra")
        with pytest.raises(PermissionDenied):
            servicos.revogar_cliente(por=pessoa, cliente=cliente)


@pytest.mark.parametrize("permissoes", [[], ["tudo"], [Permissao.CADASTROS_LER, "tudo"]])
def test_permissao_tem_de_ser_da_lista(permissoes):
    with pytest.raises(ValidationError, match="permissão"):
        _criar(permissoes=permissoes)


def test_so_em_nome_de_usuario_ativo():
    with pytest.raises(ValidationError, match="usuário ativo"):
        _criar(usuario=ProfessorFactory(is_active=False))


def test_nome_unico_entre_as_nao_revogadas():
    antiga, _ = _criar()
    with pytest.raises(ValidationError, match="Já existe uma integração com este nome"):
        _criar()
    servicos.revogar_cliente(por=AdminFactory(), cliente=antiga)
    nova, _ = _criar()
    assert str(nova) == antiga.nome


# --- Uso --------------------------------------------------------------------------------------------


def test_age_em_nome_da_pessoa_escolhida(client):
    cliente, token = _criar()
    dados = client.get(EU, **_com(token)).json()
    assert dados["usuario"]["email"] == cliente.usuario.email
    assert dados["cliente"]["permissoes"] == ["cadastros:ler"]
    client.force_login(cliente.usuario)
    assert client.get(EU).json()["cliente"] is None


def test_o_token_vale_mais_que_a_sessao_do_navegador(client):
    """Com os dois, vale o token: um token ruim não vira acesso pela sessão."""
    client.force_login(AdminFactory())
    cliente, token = _criar()
    assert client.get(EU, **_com(token)).json()["usuario"]["email"] == cliente.usuario.email
    assert client.get(EU, **_com("suapv2_x_y")).status_code == 401


def test_revogada_expirada_ou_suspensa_responde_401_igual(client):
    revogada, token_revogado = _criar(nome="A")
    servicos.revogar_cliente(por=AdminFactory(), cliente=revogada)
    expirada, token_expirado = _criar(nome="B")
    ClienteApi.objects.filter(pk=expirada.pk).update(expira_em=timezone.now())
    suspensa, token_suspenso = _criar(nome="C")
    suspensa.usuario.is_active = False
    suspensa.usuario.save()
    ativa, token = _criar(nome="D")
    respostas = [client.get(EU, **_com(t)) for t in (token_revogado, token_expirado, token_suspenso)]
    assert {r.status_code for r in respostas} == {401}
    assert {r.json()["detail"] for r in respostas} == {"Token inválido, expirado ou revogado."}
    situacoes = [ClienteApi.objects.get(pk=c.pk).situacao for c in (revogada, expirada, suspensa, ativa)]
    assert situacoes == ["revogado", "expirado", "suspenso", "ativo"]
    assert list(servicos.clientes_ativos()) == [ativa]


def test_revogar_de_novo_nao_muda_a_data_nem_repete_o_evento():
    cliente, _ = _criar()
    primeira = servicos.revogar_cliente(por=AdminFactory(), cliente=cliente).revogado_em
    assert servicos.revogar_cliente(por=AdminFactory(), cliente=cliente).revogado_em == primeira
    assert EventoAuditoria.objects.filter(tipo=TipoEvento.CLIENTE_API_REVOGADO).count() == 1


@pytest.mark.parametrize(
    "cabecalho",
    [
        "Bearer",
        "Bearer a b",
        "Bearer suapv2",
        "Bearer outro_abc_def",
        "Bearer suapv2_{id}_errado",
        "Bearer suapv2_\x00_x",
        "Bearer suapv2_é_ç",
    ],
)
def test_token_malformado_responde_401(client, cabecalho):
    cliente, _ = _criar()
    valor = cabecalho.replace("{id}", cliente.identificador)
    assert client.get(EU, headers={"Authorization": valor}).status_code == 401


def test_outro_tipo_de_autorizacao_nao_e_token(client):
    assert client.get(EU, headers={"Authorization": "Basic YTpi"}).status_code == 401


def test_ultimo_uso_e_gravado_no_maximo_uma_vez_por_minuto(client):
    cliente, token = _criar()
    client.get(EU, **_com(token))
    cliente.refresh_from_db()
    primeiro = cliente.ultimo_uso
    client.get(EU, **_com(token))
    cliente.refresh_from_db()
    assert cliente.ultimo_uso == primeiro
    ClienteApi.objects.update(ultimo_uso=F("ultimo_uso") - datetime.timedelta(minutes=2))
    client.get(EU, **_com(token))
    cliente.refresh_from_db()
    assert cliente.ultimo_uso > primeiro


def test_a_auditoria_diz_por_qual_integracao_veio(client):
    admin = AdminFactory()
    cliente, token = _criar(usuario=admin, permissoes=[Permissao.CADASTROS_ESCREVER])
    dados = {"codigo": "901", "nome": "Curso da API"}
    assert client.post("/api/v1/cursos/", dados, "application/json", **_com(token)).status_code == 201
    client.force_login(admin)
    dados = {"codigo": "902", "nome": "Curso da sessão"}
    assert client.post("/api/v1/cursos/", dados, "application/json").status_code == 201
    pela_sessao, pela_api = (
        EventoAuditoria.objects.order_by("-pk")[0],
        EventoAuditoria.objects.filter(tipo=TipoEvento.CADASTRO_CRIADO, detalhes__has_key="cliente_api"),
    )
    assert [e.detalhes["cliente_api"] for e in pela_api] == [{"id": cliente.pk, "nome": cliente.nome}]
    assert "cliente_api" not in pela_sessao.detalhes


def test_pela_sessao_gravar_exige_csrf():
    admin, dados = AdminFactory(), {"codigo": "903", "nome": "Curso"}
    navegador = Client(enforce_csrf_checks=True)
    navegador.force_login(admin)
    assert navegador.post("/api/v1/cursos/", dados, "application/json").status_code == 403
    _, token = _criar(usuario=admin, permissoes=[Permissao.CADASTROS_ESCREVER])
    integracao = Client(enforce_csrf_checks=True)
    assert integracao.post("/api/v1/cursos/", dados, "application/json", **_com(token)).status_code == 201


# --- Limite de requisições --------------------------------------------------------------------------


def test_limite_por_credencial(client, settings):
    settings.API_LIMITES = {"geral": 2, "pesado": 1}
    _, token = _criar(nome="A")
    _, outro = _criar(nome="B")
    assert [client.get(EU, **_com(token)).status_code for _ in range(3)] == [200, 200, 429]
    recusada = client.get(EU, **_com(token))
    assert 0 < int(recusada["Retry-After"]) <= 60
    assert recusada.json()["detail"]
    assert client.get(EU, **_com(outro)).status_code == 200


def test_limite_menor_so_para_o_que_pesa(client, settings):
    settings.API_LIMITES = {"geral": 100, "pesado": 1}
    _, token = _criar(permissoes=[Permissao.BOLETINS_ENVIAR])
    envios = [client.post("/api/v1/importacoes/", {}, **_com(token)).status_code for _ in range(2)]
    assert envios == [400, 429]
    assert client.get("/api/v1/importacoes/", **_com(token)).status_code == 200


def test_view_que_nao_declara_permissao_recusa_credenciais(client, monkeypatch):
    from apps.api.views import Cursos

    monkeypatch.setattr(Cursos, "permissoes", {})
    _, token = _criar(permissoes=Permissao.values)
    assert client.get("/api/v1/cursos/", **_com(token)).status_code == 403


# --- Telas do administrador -------------------------------------------------------------------------


def test_telas_so_para_o_admin(client):
    cliente, _ = _criar()
    enderecos = [
        reverse("integracoes:lista"),
        reverse("integracoes:nova"),
        reverse("integracoes:revogar", args=[cliente.pk]),
    ]
    for endereco in enderecos:
        assert client.get(endereco).status_code == 302
    for pessoa in (ProfessorFactory(), CoordenadorFactory()):
        client.force_login(pessoa)
        assert [client.get(e).status_code for e in enderecos] == [403, 403, 403]
    client.force_login(AdminFactory())
    assert [client.get(e).status_code for e in enderecos] == [200, 200, 200]


def test_o_token_aparece_uma_vez_e_funciona(client):
    client.force_login(AdminFactory())
    professor = ProfessorFactory()
    dados = {
        "nome": "Painel do campus",
        "usuario": professor.pk,
        "permissoes": ["cadastros:ler", "estudantes:ler"],
        "validade_dias": 30,
    }
    criada = client.post(reverse("integracoes:nova"), dados)
    token = criada.context["token"]
    assert criada["Cache-Control"] == "private, no-store"
    assert token in criada.content.decode()
    assert token not in str(dict(client.session))
    lista = client.get(reverse("integracoes:lista")).content.decode()
    assert "Painel do campus" in lista
    assert token.split("_", 2)[2] not in lista
    assert Client().get(EU, **_com(token)).status_code == 200
    repetida = client.post(reverse("integracoes:nova"), dados)
    assert "Já existe uma integração com este nome" in repetida.content.decode()


def test_formulario_vazio_diz_o_que_falta(client):
    client.force_login(AdminFactory())
    pagina = client.post(reverse("integracoes:nova"), {}).content.decode()
    assert "Escolha pelo menos uma permissão." in pagina
    assert not ClienteApi.objects.exists()


def test_revogar_pela_tela(client):
    cliente, token = _criar()
    client.force_login(AdminFactory())
    endereco = reverse("integracoes:revogar", args=[cliente.pk])
    lista = client.post(endereco, follow=True)
    assert "foi revogado" in lista.content.decode()
    assert Client().get(EU, **_com(token)).status_code == 401
    assert client.get(endereco).status_code == 404


def test_lista_mostra_cada_situacao(client):
    for nome in "ABCD":
        _criar(nome=nome)
    a, b, c, _ = ClienteApi.objects.order_by("nome")
    servicos.revogar_cliente(por=AdminFactory(), cliente=a)
    ClienteApi.objects.filter(pk=b.pk).update(expira_em=timezone.now())
    c.usuario.is_active = False
    c.usuario.save()
    client.force_login(AdminFactory())
    pagina = client.get(reverse("integracoes:lista")).content.decode()
    for situacao in ("Ativa", "Revogada", "Expirada", "Suspensa"):
        assert situacao in pagina


def test_cadastros_mostra_integracoes_so_para_o_admin(client):
    CursoFactory()
    for pessoa, aparece in ((AdminFactory(), True), (CoordenadorFactory(), False)):
        client.force_login(pessoa)
        pagina = client.get(reverse("cadastros:inicio")).content.decode()
        assert (reverse("integracoes:lista") in pagina) is aparece
