"""Telas da auditoria: filtros, evento, exportação e conferência, só para o administrador."""

import csv
import io

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.auditoria import apresentacao, formularios
from apps.auditoria.models import EventoAuditoria, TipoEvento
from apps.auditoria.registro import registrar
from tests.apoio.fabricas import AdminFactory, DiarioFactory, ProfessorFactory

pytestmark = pytest.mark.django_db
LISTA = reverse("auditoria:lista")
INTEGRIDADE = reverse("auditoria:integridade")


@pytest.fixture
def admin(client):
    usuario = AdminFactory(nome="Rachel de Queiroz")
    client.force_login(usuario)
    return usuario


@pytest.fixture
def eventos(admin, rf):
    professor = ProfessorFactory(nome="Jorge Amado", email="jorge@ifpb.edu.br")
    pedido = rf.get("/", REMOTE_ADDR="198.51.100.7")
    registrar(
        TipoEvento.LOGIN_FALHA, request=pedido, email_informado="=cmd@ifpb.edu.br", conta_bloqueada=True
    )
    registrar(TipoEvento.RELATORIO_GERADO, usuario=professor, objeto=DiarioFactory(), formato="pdf")
    return professor


def _linhas(html: str) -> int:
    return html.count('aria-label="Ver o evento')


def test_lista_mostra_quem_o_que_e_o_que_afetou(client, eventos):
    html = client.get(LISTA).content.decode()
    assert _linhas(html) == EventoAuditoria.objects.count()
    for texto in ("Jorge Amado", "Relatório ou exportação gerada", "diário nº", "198.51.100.7", "sem login"):
        assert texto in html
    assert "=cmd@ifpb.edu.br" in html


@pytest.mark.parametrize(
    ("filtro", "quantos"),
    [
        ({"tipo": "LOGIN_FALHA"}, 1),
        ({"quem": "amado"}, 1),
        ({"quem": "cmd@"}, 1),
        ({"ip": "198.51.100.7"}, 1),
        ({"ip": "198.51.100.8"}, 0),
        ({"de": "2020-01-01", "ate": "2020-12-31"}, 0),
        ({"tipo": "LOGIN_FALHA", "quem": "amado"}, 0),
    ],
)
def test_filtros(client, eventos, filtro, quantos):
    html = client.get(LISTA, filtro).content.decode()
    assert _linhas(html) == quantos
    assert "Limpar filtros" in html


def test_periodo_inclui_o_dia_inteiro(client, eventos):
    hoje = timezone.localdate().isoformat()
    assert _linhas(client.get(LISTA, {"de": hoje, "ate": hoje}).content.decode()) >= 3


def test_filtro_invalido_explica_e_nao_mostra_nada(client, eventos):
    html = client.get(LISTA, {"de": "2026-02-01", "ate": "2026-01-01", "ip": "999"}).content.decode()
    assert "A data final é anterior à inicial." in html
    assert _linhas(html) == 0


def test_paginacao_guarda_o_filtro(client, admin, monkeypatch):
    monkeypatch.setattr("apps.auditoria.views.POR_PAGINA", 2)
    for _ in range(3):
        registrar(TipoEvento.LOGOUT, usuario=admin)
    html = client.get(LISTA, {"tipo": "LOGOUT"}).content.decode()
    assert "Página 1 de 2" in html
    assert "?tipo=LOGOUT&amp;pagina=2" in html


def test_evento_por_extenso(client, admin):
    evento = registrar(
        TipoEvento.USUARIO_ALTERADO,
        usuario=admin,
        objeto=admin,
        mudancas={"perfil": {"de": "PROFESSOR", "para": "ADMIN"}},
        lista=["a", "b"],
        vazio=None,
        sim=True,
    )
    html = client.get(reverse("auditoria:evento", args=[evento.numero])).content.decode()
    assert "Perfil: Professor → Administrador" in html
    assert "a, b" in html
    assert evento.assinatura in html
    assert client.get(reverse("auditoria:evento", args=[999999])).status_code == 404


def test_texto_do_evento_nao_vira_html(client, admin):
    evento = registrar(TipoEvento.LOGIN_FALHA, email_informado="<script>alert(1)</script>", nota="<b>x</b>")
    for endereco in (LISTA, reverse("auditoria:evento", args=[evento.numero])):
        html = client.get(endereco).content.decode()
        assert "<script>alert(1)" not in html
        assert "<b>x</b>" not in html


def test_objeto_de_modelo_que_nao_existe_mais():
    evento = EventoAuditoria(tipo=TipoEvento.LOGOUT, objeto_tipo="antiga.Tabela", objeto_id="3")
    assert apresentacao.objeto(evento) == "antiga.Tabela nº 3"
    assert apresentacao.objeto(EventoAuditoria(objeto_tipo="contas.Usuario")) == "usuário"


def test_exportar_leva_o_filtro_protege_de_formula_e_fica_registrado(client, eventos):
    resposta = client.post(reverse("auditoria:exportar"), {"quem": "cmd@", "de": "2026-01-01"})
    assert resposta["Content-Disposition"].startswith('attachment; filename="auditoria-')
    assert "no-store" in resposta["Cache-Control"]
    linhas = list(csv.DictReader(io.StringIO(resposta.content.decode("utf-8-sig")), delimiter=";"))
    assert len(linhas) == 1
    assert linhas[0]["email_informado"] == "'=cmd@ifpb.edu.br"
    assert linhas[0]["detalhes"] == '{"conta_bloqueada": true}'
    alvo = EventoAuditoria.objects.get(tipo=TipoEvento.LOGIN_FALHA)
    assert linhas[0]["codigo"] == f"{alvo.numero}-{alvo.assinatura[:16]}"
    evento = EventoAuditoria.objects.get(tipo=TipoEvento.AUDITORIA_EXPORTADA)
    assert evento.detalhes == {"quantidade": 1, "filtros": {"quem": True, "de": "2026-01-01"}}


def test_exportar_com_filtro_invalido_volta_com_aviso(client, admin):
    resposta = client.post(reverse("auditoria:exportar"), {"ip": "nada"}, follow=True)
    assert "Os filtros não são válidos" in resposta.content.decode()
    assert not EventoAuditoria.objects.filter(tipo=TipoEvento.AUDITORIA_EXPORTADA).exists()


def test_conferir_pela_tela(client, admin):
    html = client.get(INTEGRIDADE).content.decode()
    assert "ainda não foi conferida" in html
    codigo = html.split('id="codigo-atual" value="')[1].split('"')[0]
    html = client.post(INTEGRIDADE, {"codigo": codigo}, follow=True).content.decode()
    assert "Nenhuma adulteração encontrada" in html
    evento = EventoAuditoria.objects.get(tipo=TipoEvento.AUDITORIA_VERIFICADA)
    assert (evento.usuario, evento.detalhes["codigo_conferido"]) == (admin, codigo)
    assert "íntegra" in client.get(reverse("painel")).content.decode()


def test_codigo_que_nao_bate_vira_alerta_em_toda_parte(client, admin):
    html = client.post(INTEGRIDADE, {"codigo": "900-" + "a" * 16}, follow=True).content.decode()
    assert "alterada por fora do sistema" in html
    assert "O evento 900, do código anotado, não existe mais." in html
    assert "Ver os problemas" in client.get(LISTA).content.decode()
    assert "adulterada: ver" in client.get(reverse("painel")).content.decode()


def test_codigo_mal_digitado_nao_confere_nada(client, admin):
    html = client.post(INTEGRIDADE, {"codigo": "abc"}).content.decode()
    assert "O código tem o formato número-letras" in html
    assert not EventoAuditoria.objects.filter(tipo=TipoEvento.AUDITORIA_VERIFICADA).exists()


def test_problemas_demais_dizem_quantos_ficaram_de_fora(client, admin):
    registrar(
        TipoEvento.AUDITORIA_VERIFICADA, integra=False, total=9, problemas=["a"], quantidade_de_problemas=7
    )
    assert "Só os primeiros 1 de 7" in client.get(INTEGRIDADE).content.decode()


def test_todo_tipo_de_evento_esta_no_filtro():
    agrupados = [tipo for tipos in formularios.GRUPOS.values() for tipo in tipos]
    assert sorted(agrupados) == sorted(TipoEvento)
