"""Telas de exportação: escopo, auditoria, fila, prazo do arquivo e privacidade."""

import json
from datetime import timedelta
from types import SimpleNamespace

import pytest
from django.urls import reverse
from django.utils import timezone
from django_q.models import Schedule

from apps.academico.models import Diario
from apps.auditoria.models import EventoAuditoria, TipoEvento
from apps.importacao import servicos as versoes
from apps.relatorios import servicos, tarefas
from apps.relatorios.models import Formato, RelatorioNaFila, StatusRelatorio, Tipo
from tests.apoio import boletins_simulados as simulados
from tests.apoio.fabricas import (
    AdminFactory,
    CoordenadorFactory,
    DiarioFactory,
    ProfessorFactory,
    TurmaFactory,
)

ASSINATURAS = {"pdf": b"%PDF-", "xlsx": b"PK\x03\x04", "csv": b"\xef\xbb\xbf", "json": b"{"}


@pytest.fixture(autouse=True)
def _arquivos_no_temporario(settings, tmp_path):
    settings.MEDIA_ROOT = str(tmp_path)


def _urls(escola) -> dict[str, str]:
    return {
        "diario": reverse("relatorios:diario", args=[escola["diarios"][3].pk]),
        "turma": reverse("relatorios:turma", args=[escola["turma"].pk]),
        "estudante": reverse("relatorios:estudante", args=[escola["estudante"].matricula]),
    }


def _eventos(tipo):
    return EventoAuditoria.objects.filter(tipo=tipo)


# --- Baixar na hora ---------------------------------------------------------------------------------


@pytest.mark.parametrize("formato", Formato.values)
@pytest.mark.parametrize("tipo", Tipo.values)
def test_cada_tipo_sai_em_cada_formato_com_um_evento(client, escola, tipo, formato):
    client.force_login(escola["coordenador"])
    resposta = client.post(_urls(escola)[tipo], {"formato": formato})
    assert resposta.status_code == 200
    assert resposta.content.startswith(ASSINATURAS[formato])
    assert resposta["Content-Type"] == servicos.TIPOS_MIME[Formato(formato)]
    assert resposta["Cache-Control"] == "private, no-store"
    disposicao = resposta["Content-Disposition"]
    assert disposicao.startswith(f'attachment; filename="{tipo}-')
    assert disposicao.endswith(f'.{formato}"')
    assert escola["estudante"].matricula not in disposicao
    assert escola["estudante"].nome.split()[0].lower() not in disposicao.lower()
    evento = _eventos(TipoEvento.RELATORIO_GERADO).get()
    assert evento.usuario == escola["coordenador"]
    assert evento.ip
    assert (
        evento.objeto_tipo.lower()
        == {
            "diario": "academico.diario",
            "turma": "academico.turma",
            "estudante": "academico.estudante",
        }[tipo]
    )
    assert evento.detalhes["formato"] == formato
    assert "70771 v1" in evento.detalhes["versoes"]
    assert escola["estudante"].nome not in json.dumps(evento.detalhes, ensure_ascii=False)


def test_abrir_a_pagina_nao_gera_nada(client, escola):
    client.force_login(escola["coordenador"])
    for url in _urls(escola).values():
        resposta = client.get(url)
        assert resposta.status_code == 200
        assert "Baixar PDF" in resposta.content.decode()
    assert not _eventos(TipoEvento.RELATORIO_GERADO).exists()


def test_post_exige_csrf(escola):
    from django.test import Client

    rigoroso = Client(enforce_csrf_checks=True)
    rigoroso.force_login(escola["coordenador"])
    assert rigoroso.post(_urls(escola)["diario"], {"formato": "pdf"}).status_code == 403


def test_formato_desconhecido_responde_404(client, escola):
    client.force_login(escola["coordenador"])
    assert client.post(_urls(escola)["diario"], {"formato": "exe"}).status_code == 404
    assert client.post(_urls(escola)["diario"]).status_code == 404


# --- Escopo -----------------------------------------------------------------------------------------


@pytest.mark.parametrize("fabrica", [ProfessorFactory, CoordenadorFactory])
def test_fora_do_escopo_responde_404(client, escola, fabrica):
    client.force_login(fabrica())
    for url in _urls(escola).values():
        assert client.get(url).status_code == 404
        for formato in Formato.values:
            assert client.post(url, {"formato": formato}).status_code == 404
    assert not _eventos(TipoEvento.RELATORIO_GERADO).exists()


def test_professor_exporta_so_o_que_e_seu(client, escola):
    client.force_login(escola["colega"])  # só dá Matemática III
    assert client.post(_urls(escola)["diario"], {"formato": "json"}).status_code == 200
    de_outro = reverse("relatorios:diario", args=[escola["diarios"][0].pk])
    assert client.post(de_outro, {"formato": "json"}).status_code == 404
    da_turma = json.loads(client.post(_urls(escola)["turma"], {"formato": "json"}).content)
    assert [d["disciplina"] for d in da_turma["disciplinas"]] == ["Matemática III"]
    do_estudante = json.loads(client.post(_urls(escola)["estudante"], {"formato": "json"}).content)
    assert [d["disciplina"] for d in do_estudante["anos"][0]["disciplinas"]] == ["Matemática III"]
    assert do_estudante["estudante"]["visao_parcial"]


def test_admin_exporta_e_sem_login_vai_para_a_entrada(client, escola):
    url = _urls(escola)["turma"]
    assert client.post(url, {"formato": "csv"}).url.startswith(reverse("contas:entrar"))
    client.force_login(AdminFactory())
    assert client.post(url, {"formato": "csv"}).status_code == 200


# --- Versões ----------------------------------------------------------------------------------------


def test_versao_anterior_sim_e_notas_por_confirmar_nao(client, escola):
    diario, professor = escola["diarios"][0], escola["professor"]
    dados = simulados.dados_completos(simulados.DISCIPLINAS[0])
    nova = versoes.registrar_versao(por=professor, dados=dados, bimestre_corte=4, sha256="n" * 64)
    url = reverse("relatorios:diario", args=[diario.pk])
    client.force_login(professor)
    assert client.get(f"{url}?importacao={nova.pk}").status_code == 404  # ainda não confirmada
    versoes.confirmar_versao(por=professor, importacao=nova)
    antiga = escola["vigentes"][0]
    assert "anterior à vigente" in client.get(f"{url}?importacao={antiga.pk}").content.decode()
    da_antiga = json.loads(client.post(f"{url}?importacao={antiga.pk}", {"formato": "json"}).content)
    assert (da_antiga["fontes"][0]["versao"], da_antiga["diario"]["versao_vigente"]) == (1, False)
    da_vigente = json.loads(client.post(url, {"formato": "json"}).content)
    assert da_vigente["fontes"][0]["versao"] == 2
    de_outro_diario = escola["vigentes"][1].pk
    assert client.get(f"{url}?importacao={de_outro_diario}").status_code == 404
    assert client.get(f"{url}?importacao=abc").status_code == 404


def test_sem_notas_nao_ha_o_que_exportar(client, escola):
    turma = TurmaFactory(curso=escola["turma"].curso)
    diario = DiarioFactory(curso=turma.curso, turma=turma)
    client.force_login(escola["coordenador"])
    for nome, objeto in (("diario", diario), ("turma", turma)):
        url = reverse(f"relatorios:{nome}", args=[objeto.pk])
        assert "Ainda não há notas confirmadas" in client.get(url).content.decode()
        assert client.post(url, {"formato": "pdf"}).status_code == 404


def test_botao_exportar_nas_telas(client, escola):
    client.force_login(escola["coordenador"])
    urls = _urls(escola)
    diario = escola["diarios"][3]
    assert urls["diario"] in client.get(reverse("diarios:detalhe", args=[diario.pk])).content.decode()
    assert urls["turma"] in client.get(reverse("paineis:turma", args=[escola["turma"].pk])).content.decode()
    painel = reverse("paineis:estudante", args=[escola["estudante"].matricula])
    assert urls["estudante"] in client.get(painel).content.decode()
    vazio = DiarioFactory(curso=escola["turma"].curso)
    assert "Exportar" not in client.get(reverse("diarios:detalhe", args=[vazio.pk])).content.decode()


# --- Fila -------------------------------------------------------------------------------------------


@pytest.fixture
def pedido(client, escola, settings, django_capture_on_commit_callbacks):
    """Um PDF de turma grande demais para sair na hora, já gerado (a fila dos testes roda na hora)."""
    settings.RELATORIOS_LINHAS_NA_HORA = 10
    client.force_login(escola["coordenador"])
    with django_capture_on_commit_callbacks(execute=True):
        resposta = client.post(_urls(escola)["turma"], {"formato": "pdf"})
    assert resposta.status_code == 302
    return RelatorioNaFila.objects.get()


def test_pdf_grande_vai_para_a_fila_e_e_baixado(client, escola, pedido):
    assert pedido.status == StatusRelatorio.PRONTO
    pagina = client.get(reverse("relatorios:pedido", args=[pedido.pk])).content.decode()
    assert "O relatório está pronto" in pagina
    assert "data-acompanhar" not in pagina
    resposta = client.get(reverse("relatorios:baixar", args=[pedido.pk]))
    assert resposta.content.startswith(b"%PDF-")
    assert resposta["Content-Disposition"].startswith('attachment; filename="turma-2023-1-a-2023-')
    situacao = client.get(reverse("relatorios:situacao", args=[pedido.pk])).json()
    assert situacao == {"id": str(pedido.pk), "rotulo": "Pronto para baixar", "terminal": True}
    assert _eventos(TipoEvento.RELATORIO_GERADO).count() == 1
    assert _eventos(TipoEvento.RELATORIO_BAIXADO).get().detalhes["pedido"] == str(pedido.pk)
    assert str(pedido) == "Turma em PDF (Pronto para baixar)"
    agendado = Schedule.objects.get(name=f"apagar-relatorio-{pedido.pk}")
    assert agendado.next_run > pedido.expira_em


def test_so_o_pdf_grande_vai_para_a_fila(client, escola, settings):
    settings.RELATORIOS_LINHAS_NA_HORA = 10
    client.force_login(escola["coordenador"])
    urls = _urls(escola)
    assert "Preparar PDF" in client.get(urls["turma"]).content.decode()
    assert client.post(urls["turma"], {"formato": "xlsx"}).status_code == 200
    assert client.post(urls["estudante"], {"formato": "pdf"}).status_code == 200  # 4 linhas
    assert client.post(urls["diario"], {"formato": "pdf"}).status_code == 302  # 32 linhas
    assert RelatorioNaFila.objects.get().versao == escola["vigentes"][3]


def test_so_quem_pediu_acompanha_e_baixa(client, escola, pedido):
    client.force_login(AdminFactory())
    for nome in ("pedido", "situacao", "baixar"):
        assert client.get(reverse(f"relatorios:{nome}", args=[pedido.pk])).status_code == 404


def test_quem_perde_o_acesso_nao_baixa_mais(client, escola, pedido):
    escola["coordenador"].coordenacoes.all().delete()
    for nome in ("pedido", "baixar"):
        assert client.get(reverse(f"relatorios:{nome}", args=[pedido.pk])).status_code == 404
    assert not _eventos(TipoEvento.RELATORIO_BAIXADO).exists()


def test_arquivo_e_apagado_quando_vence(client, pedido):
    armazenamento, nome = pedido.arquivo.storage, pedido.arquivo.name
    assert armazenamento.exists(nome)
    RelatorioNaFila.objects.update(expira_em=timezone.now() - timedelta(seconds=1))
    assert client.get(reverse("relatorios:baixar", args=[pedido.pk])).status_code == 404
    assert tarefas.apagar_vencidos() == 1
    assert not armazenamento.exists(nome)
    assert not RelatorioNaFila.objects.exists()


def _na_fila(escola, **mudancas):
    campos = {
        "tipo": Tipo.TURMA,
        "objeto_id": escola["turma"].pk,
        "formato": Formato.PDF,
        "pedido_por": escola["coordenador"],
        "expira_em": timezone.now() + timedelta(hours=1),
    }
    return RelatorioNaFila.objects.create(**campos | mudancas)


def test_enquanto_gera_a_pagina_acompanha(client, escola):
    pedido = _na_fila(escola)
    client.force_login(escola["coordenador"])
    pagina = client.get(reverse("relatorios:pedido", args=[pedido.pk])).content.decode()
    assert "acompanhar.js" in pagina
    assert reverse("relatorios:situacao", args=[pedido.pk]) in pagina
    assert not client.get(reverse("relatorios:situacao", args=[pedido.pk])).json()["terminal"]
    assert client.get(reverse("relatorios:baixar", args=[pedido.pk])).status_code == 404


def test_perder_o_acesso_antes_de_gerar_falha_sem_vazar(client, escola):
    pedido = _na_fila(escola, pedido_por=ProfessorFactory())
    assert tarefas.gerar_relatorio(str(pedido.pk)) == "falhou"
    pedido.refresh_from_db()
    assert (pedido.status, bool(pedido.arquivo)) == (StatusRelatorio.FALHOU, False)
    assert "acesso" in _eventos(TipoEvento.RELATORIO_FALHOU).get().detalhes["motivo"]


def test_erro_inesperado_e_tarefa_interrompida(client, escola, monkeypatch):
    pedido = _na_fila(escola)

    def quebrar(*_, **__):
        raise RuntimeError("defeito")

    monkeypatch.setattr(servicos, "gerar", quebrar)
    assert tarefas.gerar_relatorio(str(pedido.pk)) == "falhou"
    assert tarefas.gerar_relatorio(str(pedido.pk)) == "ignorado"  # repetir a tarefa não muda nada
    client.force_login(escola["coordenador"])
    pagina = client.get(reverse("relatorios:pedido", args=[pedido.pk])).content.decode()
    assert "Não foi possível gerar" in pagina
    assert "defeito" not in pagina

    parado = _na_fila(escola, status=StatusRelatorio.GERANDO)
    tarefas.ao_terminar(SimpleNamespace(success=True, args=(str(parado.pk),)))
    parado.refresh_from_db()
    assert parado.status == StatusRelatorio.GERANDO
    morta = SimpleNamespace(success=False, args=(str(parado.pk),))
    tarefas.ao_terminar(morta)
    tarefas.ao_terminar(morta)  # já marcado: não repete o evento
    parado.refresh_from_db()
    assert parado.status == StatusRelatorio.FALHOU
    assert _eventos(TipoEvento.RELATORIO_FALHOU).count() == 2


def test_vencido_sem_arquivo_tambem_sai(escola):
    pedido = _na_fila(escola, expira_em=timezone.now() - timedelta(minutes=1))
    assert pedido.expira_em < timezone.now()
    assert servicos.apagar_vencidos() == 1


def test_diario_fora_da_turma_nao_conta_no_tamanho(escola):
    alvo = servicos.obter_alvo(escola["coordenador"], Tipo.TURMA, pk=escola["turma"].pk)
    antes = servicos.tamanho(escola["coordenador"], alvo)
    Diario.objects.filter(pk=escola["diarios"][0].pk).update(turma=None)
    assert servicos.tamanho(escola["coordenador"], alvo) == antes - 32
