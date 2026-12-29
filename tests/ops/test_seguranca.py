"""Cabeçalhos de segurança (CSP e afins) em todas as respostas."""

import re
from pathlib import Path

import pytest
from django.conf import settings as configuracoes
from django.test import Client
from django.urls import reverse

from apps.ops.seguranca import CSP
from tests.apoio.fabricas import AdminFactory, ProfessorFactory

pytestmark = pytest.mark.django_db
TEMPLATES = sorted(Path(configuracoes.BASE_DIR, "templates").rglob("*.html"))


def _politica(resposta) -> dict:
    partes = (p.strip().split(" ", 1) for p in resposta["Content-Security-Policy"].split(";"))
    return dict(partes)


@pytest.mark.parametrize("caminho", ["/entrar/", "/healthz", "/nao-existe/", "/api/v1/eu/", "/painel/"])
def test_toda_resposta_leva_os_cabecalhos(client, caminho):
    resposta = client.get(caminho)
    assert _politica(resposta) == CSP
    assert resposta["X-Frame-Options"] == "DENY"
    assert resposta["X-Content-Type-Options"] == "nosniff"
    assert resposta["Referrer-Policy"] == "same-origin"
    assert resposta["Cross-Origin-Opener-Policy"] == "same-origin"
    assert resposta["Cross-Origin-Resource-Policy"] == "same-origin"
    assert "camera=()" in resposta["Permissions-Policy"]


def test_nada_em_linha_a_nao_ser_estilo_no_swagger(client):
    assert not any("unsafe" in origem or "http" in origem for origem in CSP.values())
    client.force_login(AdminFactory())
    documentacao = _politica(client.get(reverse("api:documentacao")))
    assert documentacao == CSP | {"style-src": "'self' 'unsafe-inline'"}
    assert _politica(client.get(reverse("integracoes:lista"))) == CSP


def test_paginas_de_quem_entrou_nao_ficam_no_navegador(client):
    assert "Cache-Control" not in client.get("/healthz")
    client.force_login(ProfessorFactory())
    assert client.get(reverse("painel"))["Cache-Control"] == "private, no-store"
    assert client.get(reverse("usuarios:lista"))["Cache-Control"] == "private, no-store"  # o 403 também


def test_pagina_de_erro_do_django_em_desenvolvimento_fica_sem_csp(client, settings):
    settings.DEBUG = True
    assert "Content-Security-Policy" not in client.get("/nao-existe/")
    assert "Content-Security-Policy" in client.get("/entrar/")


@pytest.mark.parametrize("arquivo", TEMPLATES, ids=lambda a: a.relative_to(configuracoes.BASE_DIR).as_posix())
def test_nenhum_template_tem_codigo_ou_estilo_em_linha(arquivo):
    """A CSP bloquearia, e a tela quebraria só no navegador. Inclui endereços de outros sites."""
    texto = arquivo.read_text(encoding="utf-8")
    assert not re.search(r"\sstyle\s*=|<style|\son[a-z]+\s*=\s*[\"']|javascript:", texto, re.IGNORECASE)
    assert not re.search(r"<script(?![^>]*\bsrc=)", texto, re.IGNORECASE)
    assert not re.search(r"(?:src|<link[^>]*href)=[\"'](?:https?:)?//", texto, re.IGNORECASE)


@pytest.mark.parametrize("caminho", ["/entrar/", "/sair/", "/senha/esqueci/"])
def test_formulario_sem_csrf_e_recusado(caminho):
    assert Client(enforce_csrf_checks=True).post(caminho, {}).status_code == 403


def test_login_nao_redireciona_para_outro_site(client):
    from tests.apoio.fabricas import SENHA_PADRAO

    dados = {
        "username": ProfessorFactory().email,
        "password": SENHA_PADRAO,
        "next": "https://malicioso.example/",
    }
    assert client.post(reverse("contas:entrar"), dados).url == reverse("painel")


def test_a_sessao_muda_de_numero_ao_entrar(client):
    """Quem plantou um cookie de sessão antes do login não herda a sessão da pessoa."""
    from tests.apoio.fabricas import SENHA_PADRAO

    sessao = client.session
    sessao["x"] = 1
    sessao.save()
    antes = sessao.session_key
    client.cookies[configuracoes.SESSION_COOKIE_NAME] = antes
    client.post(reverse("contas:entrar"), {"username": ProfessorFactory().email, "password": SENHA_PADRAO})
    assert client.session.session_key != antes
