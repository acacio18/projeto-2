"""Capturas das telas para a revisão visual (Pre-Delivery Checklist da skill UI/UX Pro Max).

Só roda com a variável SUAP_CAPTURAS apontando para a pasta de saída:
    $env:SUAP_CAPTURAS = "docs\\evidencias\\E1-telas"
    .venv\\Scripts\\python -m pytest tests/e2e/test_capturas_telas.py
"""

import os
from pathlib import Path

import pytest
from playwright.sync_api import expect

from apps.contas.models import Perfil
from tests.apoio.fabricas import SENHA_PADRAO, AdminFactory, CoordenadorFactory, ProfessorFactory

PASTA = os.environ.get("SUAP_CAPTURAS")
pytestmark = [
    pytest.mark.e2e,
    pytest.mark.django_db(transaction=True),
    pytest.mark.skipif(not PASTA, reason="defina SUAP_CAPTURAS para gerar as capturas"),
]


def _preparar(page, largura, tema, altura=900):
    page.set_viewport_size({"width": largura, "height": altura})
    # Sem animação: senão a foto pega a transição de 200 ms entre os temas pela metade.
    page.emulate_media(color_scheme="dark" if tema == "escuro" else "light", reduced_motion="reduce")
    page.evaluate("document.documentElement.removeAttribute('data-tema')")
    page.wait_for_timeout(50)


def _foto(page, nome, largura, tema="claro", altura=900):
    _preparar(page, largura, tema, altura)
    page.screenshot(path=str(Path(PASTA) / f"{nome}-{largura}-{tema}.png"), full_page=True)


def _foto_da_secao(page, seletor, nome, largura, tema="claro"):
    _preparar(page, largura, tema)
    # A foto de um trecho é montada rolando a página: sem isto, o cabeçalho fixo aparece no meio dela.
    # Folha criada por script: um <style> na página seria barrado pela política de conteúdo (CSP).
    page.evaluate(
        """() => {
            const folha = new CSSStyleSheet();
            folha.replaceSync(".cabecalho, .tabela thead th { position: static !important; }");
            document.adoptedStyleSheets = [folha];
        }"""
    )
    page.locator(seletor).screenshot(path=str(Path(PASTA) / f"{nome}-{largura}-{tema}.png"))


def test_capturas(page, live_server):
    base = live_server.url
    AdminFactory(email="ada.admin@ifpb.edu.br", nome="Ada Lovelace")
    CoordenadorFactory(nome="Carlos Drummond de Andrade", email="carlos.drummond@ifpb.edu.br")
    for numero, nome in enumerate(
        ["Cecília Meireles", "Graciliano Ramos", "Rachel de Queiroz", "José Lins do Rego"]
    ):
        ProfessorFactory(nome=nome, email=f"professor{numero}@ifpb.edu.br")
    convidado = ProfessorFactory(nome="Ariano Suassuna", email="ariano.suassuna@ifpb.edu.br")
    convidado.set_unusable_password()
    convidado.save()
    ProfessorFactory(nome="Augusto dos Anjos", email="augusto.anjos@ifpb.edu.br", is_active=False)

    page.goto(f"{base}/entrar/")
    for largura, tema in [(375, "claro"), (1440, "claro"), (1440, "escuro")]:
        _foto(page, "01-entrar", largura, tema)
    page.get_by_label("E-mail institucional").fill("ada.admin@ifpb.edu.br")
    page.get_by_label("Senha", exact=True).fill("senha-errada")
    page.get_by_role("button", name="Entrar").click()
    _foto(page, "02-entrar-erro", 768)

    page.get_by_label("E-mail institucional").fill("ada.admin@ifpb.edu.br")
    page.get_by_label("Senha", exact=True).fill(SENHA_PADRAO)
    page.get_by_role("button", name="Entrar").click()
    for largura, tema in [(1440, "claro"), (1440, "escuro"), (375, "claro")]:
        _foto(page, "03-painel-admin", largura, tema)
    page.set_viewport_size({"width": 375, "height": 900})
    page.get_by_role("button", name="Abrir menu de navegação").click()
    _foto(page, "04-menu-aberto", 375)

    page.goto(f"{base}/usuarios/")
    for largura, tema in [(1440, "claro"), (1440, "escuro"), (1024, "claro"), (375, "claro")]:
        _foto(page, "05-usuarios", largura, tema)

    page.goto(f"{base}/usuarios/novo/")
    page.get_by_label("E-mail institucional").fill("alguem@gmail.com")
    page.get_by_label("Perfil").select_option(Perfil.PROFESSOR)
    page.get_by_role("button", name="Cadastrar e enviar convite").click()
    for largura, tema in [(768, "claro"), (768, "escuro")]:
        _foto(page, "06-novo-usuario-erros", largura, tema)

    page.goto(f"{base}/usuarios/{convidado.pk}/")
    for largura, tema in [(1440, "claro"), (375, "escuro")]:
        _foto(page, "07-editar-usuario", largura, tema)
    page.goto(f"{base}/usuarios/{convidado.pk}/desativar/")
    _foto(page, "08-confirmar-desativacao", 1024)

    page.goto(f"{base}/senha/alterar/")
    _foto(page, "09-alterar-senha", 1024, "escuro")
    page.goto(f"{base}/usuarios/999999/")
    _foto(page, "10-nao-encontrado", 768)

    # --- E2: diários, versões e cadastros ---
    from apps.academico.models import CoordenacaoCurso
    from apps.importacao import servicos as versoes
    from apps.importacao.management.commands.carregar_exemplo import ate_o_bimestre
    from tests.apoio.boletins import carregar_gabarito
    from tests.apoio.fabricas import DiarioFactory, DisciplinaFactory, TurmaFactory

    professora = ProfessorFactory(nome="Cecília Benevides", email="cecilia.benevides@ifpb.edu.br")
    dados = carregar_gabarito()
    v1 = versoes.registrar_versao(
        por=professora, dados=ate_o_bimestre(dados, 2), bimestre_corte=2, sha256="1" * 64
    )
    versoes.confirmar_versao(por=professora, importacao=v1)
    v2 = versoes.registrar_versao(por=professora, dados=dados, bimestre_corte=4, sha256="2" * 64)
    diario = v2.diario
    coordenadora = CoordenadorFactory(nome="Nísia Floresta", email="nisia.floresta@ifpb.edu.br")
    CoordenacaoCurso.objects.create(curso=diario.curso, usuario=coordenadora)
    turma = TurmaFactory(curso=diario.curso, ano_letivo=2023, serie=3, identificador="3º A")
    DiarioFactory(
        disciplina=DisciplinaFactory(curso=diario.curso, nome="Banco de Dados"), turma=turma, ano_letivo=2023
    )

    page.goto(f"{base}/diarios/")
    for largura, tema in [(1440, "claro"), (375, "claro")]:
        _foto(page, "11-diarios", largura, tema)
    page.goto(f"{base}/diarios/{diario.pk}/")
    for largura, tema in [(1440, "claro"), (1440, "escuro"), (375, "claro")]:
        _foto(page, "12-diario-aguardando-confirmacao", largura, tema)
    versoes.confirmar_versao(por=professora, importacao=v2)
    page.goto(f"{base}/diarios/{diario.pk}/?importacao={v1.pk}")
    _foto(page, "13-diario-versao-antiga", 1440)
    page.goto(f"{base}/cadastros/")
    _foto(page, "14-cadastros", 1024)
    page.goto(f"{base}/cadastros/cursos/{diario.curso_id}/")
    for largura, tema in [(1440, "escuro"), (375, "claro")]:
        _foto(page, "15-curso", largura, tema)
    page.goto(f"{base}/cadastros/turmas/")
    _foto(page, "16-turmas", 768)
    page.goto(f"{base}/diarios/{diario.pk}/editar/")
    _foto(page, "17-editar-diario", 1024)

    # --- E3: envio, lote, falha, conferência com o relatório da leitura ---
    import tempfile

    from apps.importacao.models import Importacao, StatusImportacao
    from tests.apoio import digitalizacao
    from tests.apoio.boletins import BOLETIM_EXEMPLO

    escaneado = digitalizacao.gerar(
        BOLETIM_EXEMPLO,
        Path(tempfile.mkdtemp()) / "boletim-escaneado.pdf",
        digitalizacao.VARIANTES["300dpi_inclinado"],
    )
    page.context.clear_cookies()
    page.goto(f"{base}/entrar/")
    page.get_by_label("E-mail institucional").fill("cecilia.benevides@ifpb.edu.br")
    page.get_by_label("Senha", exact=True).fill(SENHA_PADRAO)
    page.get_by_role("button", name="Entrar").click()
    page.goto(f"{base}/importacoes/enviar/")
    for largura, tema in [(1440, "claro"), (1440, "escuro"), (375, "claro")]:
        _foto(page, "18-enviar", largura, tema)

    page.set_viewport_size({"width": 1440, "height": 900})
    page.get_by_label("Boletins do SUAP (PDF)").set_input_files(
        [
            {"name": c.name, "mimeType": "application/pdf", "buffer": c.read_bytes()}
            for c in (BOLETIM_EXEMPLO, escaneado)
        ]
        + [
            {"name": "boletim-corrompido.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1.4 lixo"},
            {"name": "foto-do-boletim.jpg", "mimeType": "image/jpeg", "buffer": b"\xff\xd8\xff"},
        ]
    )
    page.get_by_label("Até qual bimestre as notas estão fechadas?").select_option("4")
    page.set_default_timeout(180_000)  # a fila roda na hora: o OCR do escaneado leva uns 20 s
    page.get_by_role("button", name="Enviar e ler").click()
    page.get_by_text("Arquivos não recebidos").wait_for()
    page.set_default_timeout(30_000)
    for largura, tema in [(1440, "claro"), (1440, "escuro"), (375, "claro")]:
        _foto(page, "19-lote", largura, tema)

    falhou = Importacao.objects.get(status=StatusImportacao.FALHOU)
    page.goto(f"{base}/importacoes/{falhou.pk}/")
    for largura, tema in [(1024, "claro"), (375, "escuro")]:
        _foto(page, "20-importacao-falhou", largura, tema)

    por_ocr = Importacao.objects.get(nome_arquivo_original="boletim-escaneado.pdf")
    page.goto(f"{base}/importacoes/{por_ocr.pk}/")  # leva à conferência no diário
    for largura, tema in [(1440, "claro"), (1440, "escuro"), (375, "claro")]:
        _foto(page, "21-conferencia-ocr", largura, tema)
    por_texto = Importacao.objects.get(nome_arquivo_original=BOLETIM_EXEMPLO.name)
    page.goto(f"{base}/importacoes/{por_texto.pk}/")
    _foto(page, "22-conferencia-texto", 1024)

    page.goto(f"{base}/importacoes/")
    for largura, tema in [(1440, "claro"), (375, "claro")]:
        _foto(page, "23-importacoes", largura, tema)

    lendo = Importacao.objects.create(
        enviada_por=Importacao.objects.first().enviada_por,
        nome_arquivo_original="boletim-3A-matematica.pdf",
        bimestre_corte=2,
        sha256="3" * 64,
    )
    page.goto(f"{base}/importacoes/{lendo.pk}/")
    _foto(page, "24-lendo", 768)

    # --- E4: indicadores do diário ---
    from tests.apoio import boletins_simulados as simulados

    matematica = simulados.dados_completos(simulados.DISCIPLINAS[3])
    v_mat = versoes.registrar_versao(por=professora, dados=matematica, bimestre_corte=4, sha256="4" * 64)
    versoes.confirmar_versao(por=professora, importacao=v_mat)
    web = simulados.ate_o_bimestre(
        simulados.dados_completos(simulados.DISCIPLINAS[1]), 2, simulados.NOTAS_FALTANDO
    )
    v_web = versoes.registrar_versao(por=professora, dados=web, bimestre_corte=2, sha256="5" * 64)
    secao = "section[aria-labelledby=titulo-indicadores]"
    for versao, nome in [(v_mat, "25-indicadores-completo"), (v_web, "26-indicadores-2o-bimestre")]:
        page.goto(f"{base}/diarios/{versao.diario_id}/?aba=indicadores")
        for largura, tema in [(1440, "claro"), (1440, "escuro"), (375, "claro")]:
            _foto_da_secao(page, secao, nome, largura, tema)

    # Abas do diário: a tela abre nas notas; a análise fica na outra aba (pulando direto para #abas).
    for aba, nome in [("", "27-aba-notas"), ("&aba=indicadores", "28-aba-analise")]:
        for largura, tema in [(1440, "claro"), (375, "escuro")]:
            _preparar(page, largura, tema)  # largura antes de abrir: o pulo para #abas depende dela
            page.goto(f"{base}/diarios/{v_mat.diario_id}/?importacao={v_mat.pk}{aba}#abas")
            page.screenshot(path=str(Path(PASTA) / f"{nome}-{largura}-{tema}.png"))

    # --- E5: riscos e recomendações (Matemática III no meio do ano, com notas faltando) ---
    meio = simulados.ate_o_bimestre(matematica, 2, simulados.NOTAS_FALTANDO)
    v_meio = versoes.registrar_versao(por=professora, dados=meio, bimestre_corte=2, sha256="6" * 64)
    page.goto(f"{base}/diarios/{v_meio.diario_id}/?importacao={v_meio.pk}&aba=riscos")
    for largura, tema in [(1440, "claro"), (1440, "escuro"), (375, "claro")]:
        _foto_da_secao(page, "section[aria-labelledby=titulo-riscos]", "29-riscos", largura, tema)

    # --- E5: comparação entre diários (Análise e Projeto de Sistema × Matemática III) ---
    page.goto(f"{base}/diarios/comparar/?diarios={diario.pk}&diarios={v_mat.diario_id}")
    for largura, tema in [(1440, "claro"), (1440, "escuro"), (375, "claro")]:
        _foto(page, "30-comparar", largura, tema)

    # --- Carômetro: nome clicável com a foto do aluno ---
    from django.core.files.uploadedfile import SimpleUploadedFile

    from apps.academico import fotos
    from tests.apoio import carometro_simulado

    caro = carometro_simulado.gerar_pdf(Path(tempfile.mkdtemp()) / "carometro.pdf")
    fotos.receber_carometro(por=professora, arquivo_enviado=SimpleUploadedFile("c.pdf", caro.read_bytes()))
    for largura, tema in [(1440, "claro"), (1440, "escuro"), (375, "claro")]:
        _preparar(page, largura, tema)
        page.goto(f"{base}/diarios/{diario.pk}/?aba=riscos#abas")
        page.get_by_role("button", name="Ver foto de Daniel Queiroz Dantas").first.click()
        foto = page.get_by_role("dialog", name="Foto de Daniel Queiroz Dantas").get_by_role("img")
        page.wait_for_function("img => img.complete && img.naturalWidth > 0", arg=foto.element_handle())
        page.screenshot(path=str(Path(PASTA) / f"31-foto-do-aluno-{largura}-{tema}.png"))
        page.keyboard.press("Escape")  # fecha o cartão: a próxima volta abre de novo


def test_capturas_dos_paineis(page, live_server):
    """E6: painel de cada perfil, turma, estudante, gráficos do diário e histórico."""
    from tests.e2e.test_paineis_navegador import _entrar as entrar_no_painel
    from tests.e2e.test_paineis_navegador import _escola

    base = live_server.url
    escola = _escola()
    AdminFactory(email="ada.admin@ifpb.edu.br", nome="Ada Lovelace")
    diario = escola["diarios"][3].pk  # Matemática III: alerta do Art. 64 e estudantes em risco
    telas = [
        ("prof@ifpb.edu.br", "/painel/", "40-painel-professor"),
        ("coord@ifpb.edu.br", "/painel/", "41-painel-coordenacao"),
        ("ada.admin@ifpb.edu.br", "/painel/", "42-painel-admin"),
        ("coord@ifpb.edu.br", f"/turmas/{escola['turma'].pk}/", "43-turma"),
        ("coord@ifpb.edu.br", f"/estudantes/{escola['aluno'].matricula}/", "44-estudante"),
        ("coord@ifpb.edu.br", f"/diarios/{diario}/?aba=indicadores", "45-graficos-do-diario"),
        ("coord@ifpb.edu.br", f"/diarios/{escola['diarios'][0].pk}/historico/", "46-historico"),
    ]
    atual = None
    for email, caminho, nome in telas:
        if email != atual:
            page.context.clear_cookies()
            entrar_no_painel(page, base, email)
            atual = email
        page.goto(base + caminho)
        for largura, tema in [(1440, "claro"), (1440, "escuro"), (375, "claro")]:
            _foto(page, nome, largura, tema)


def test_capturas_da_exportacao(page, live_server, settings, tmp_path):
    """E7: escolha do formato, relatório na fila e pronto, e os botões "Exportar"."""
    from tests.e2e.test_paineis_navegador import _entrar as entrar_no_painel
    from tests.e2e.test_paineis_navegador import _escola
    from tests.e2e.test_relatorios_navegador import _caminhos

    settings.MEDIA_ROOT = str(tmp_path)
    escola = _escola()
    entrar_no_painel(page, live_server.url, "coord@ifpb.edu.br")
    turma, diario, estudante, na_fila, pronto, falhou = _caminhos(escola)
    telas = [
        (turma, "50-exportar-turma"),
        (diario, "51-exportar-diario"),
        (estudante, "52-exportar-estudante"),
        (na_fila, "53-relatorio-na-fila"),
        (pronto, "54-relatorio-pronto"),
        (falhou, "55-relatorio-falhou"),
        (f"/estudantes/{escola['aluno'].matricula}/", "56-estudante-com-exportar"),
        (f"/diarios/{escola['diarios'][3].pk}/", "57-diario-com-exportar"),
        (f"/turmas/{escola['turma'].pk}/", "58-turma-com-exportar"),
    ]
    for caminho, nome in telas:
        page.goto(live_server.url + caminho)
        for largura, tema in [(1440, "claro"), (1440, "escuro"), (375, "claro")]:
            _foto(page, nome, largura, tema)


def test_capturas_da_api(page, live_server):
    """E8: integrações (lista, formulário, token criado, revogação) e a documentação da API."""
    from tests.e2e.test_api_navegador import ADMIN, _abrir_documentacao, _criar_token, _integracoes
    from tests.e2e.test_paineis_navegador import _entrar as entrar_no_painel

    base = live_server.url
    clientes = _integracoes()
    entrar_no_painel(page, base, ADMIN)

    def fotografar(nome):
        page.evaluate("window.scrollTo(0, 0)")
        for largura, tema in [(1440, "claro"), (1440, "escuro"), (375, "claro")]:
            _foto(page, nome, largura, tema)

    for caminho, nome in [
        ("/cadastros/", "60-cadastros-com-integracoes"),
        ("/cadastros/integracoes/", "61-integracoes"),
        (f"/cadastros/integracoes/{clientes[0].pk}/revogar/", "64-revogar"),
    ]:
        page.goto(base + caminho)
        fotografar(nome)
    page.goto(f"{base}/cadastros/integracoes/nova/")
    page.get_by_role("button", name="Criar token").click()
    expect(page.get_by_text("Escolha pelo menos uma permissão.")).to_be_visible()
    fotografar("62-nova-integracao")
    _criar_token(page, base)
    page.get_by_role("textbox", name="Token").evaluate("campo => campo.value = 'suapv2_exemplo_de_token'")
    fotografar("63-token-criado")
    _abrir_documentacao(page, base)
    fotografar("65-documentacao")
    consulta = page.locator("#operations-Acesso-eu")
    consulta.locator(".opblock-summary-control").click()
    consulta.get_by_role("button", name="Try it out").click()
    consulta.get_by_role("button", name="Execute").click()
    expect(consulta.locator(".live-responses-table .response .response-col_status")).to_contain_text("200")
    fotografar("66-documentacao-teste")


def test_capturas_da_auditoria(page, live_server):
    """E9: auditoria (lista, filtro, evento, conferência em cada situação) e o limite de tentativas."""
    from tests.e2e.test_auditoria_navegador import ADMIN, _adulterar, _trilha
    from tests.e2e.test_paineis_navegador import _entrar as entrar_no_painel

    base = live_server.url
    evento = _trilha()
    page.goto(f"{base}/entrar/")
    entrar_no_painel(page, base, ADMIN)

    def fotografar(nome, larguras=((1440, "claro"), (1440, "escuro"), (375, "claro"))):
        page.evaluate("window.scrollTo(0, 0)")
        for largura, tema in larguras:
            _foto(page, nome, largura, tema)

    page.goto(f"{base}/auditoria/")
    fotografar("70-auditoria", ((1440, "claro"), (1440, "escuro"), (1024, "claro"), (375, "claro")))
    page.goto(f"{base}/auditoria/?tipo=LOGIN_FALHA&de=2026-02-01&ate=2026-01-01")
    fotografar("71-auditoria-filtro-invalido")
    page.goto(f"{base}/auditoria/?quem=ninguem")
    fotografar("72-auditoria-vazia")
    page.goto(f"{base}/auditoria/{evento}/")
    fotografar("73-evento")
    page.goto(f"{base}/auditoria/integridade/")
    fotografar("74-integridade-nunca-conferida")
    page.get_by_role("button", name="Conferir").click()
    expect(page.get_by_text("Nenhuma adulteração encontrada")).to_be_visible()
    fotografar("75-integridade-certa")
    _adulterar()
    page.get_by_role("button", name="Conferir").click()
    expect(page.get_by_role("heading", name="O que está errado")).to_be_visible()
    fotografar("76-integridade-adulterada")
    page.goto(f"{base}/painel/")
    fotografar("77-painel-com-alerta")
    page.goto(f"{base}/auditoria/")
    fotografar("78-auditoria-com-alerta", ((1440, "claro"), (375, "claro")))


def test_captura_do_limite_de_tentativas(page, live_server, settings):
    settings.CONTAS_LIMITE_IP_FALHAS = 1
    page.goto(f"{live_server.url}/entrar/")
    for _ in range(2):
        page.get_by_label("E-mail institucional").fill("ninguem@ifpb.edu.br")
        page.get_by_label("Senha", exact=True).fill("senha-errada")
        page.get_by_role("button", name="Entrar").click()
    expect(page.get_by_role("heading", level=1)).to_have_text("Muitas tentativas de entrar")
    for largura, tema in [(1440, "claro"), (1440, "escuro"), (375, "claro")]:
        _foto(page, "79-limite-de-tentativas", largura, tema)


def test_capturas_da_operacao(page, live_server, settings):
    """E10: ajuda de cada perfil e a saúde do sistema no painel do administrador."""
    from apps.auditoria.models import TipoEvento
    from apps.auditoria.registro import registrar
    from apps.ops import prontidao
    from tests.e2e.test_paineis_navegador import _entrar as entrar_no_painel

    base = live_server.url
    AdminFactory(email="ada.admin@ifpb.edu.br", nome="Ada Lovelace")
    page.goto(f"{base}/entrar/")
    entrar_no_painel(page, base, "ada.admin@ifpb.edu.br")
    page.goto(f"{base}/ajuda/")
    for largura, tema in [(1440, "claro"), (1440, "escuro"), (768, "claro"), (375, "claro"), (375, "escuro")]:
        _foto(page, "80-ajuda", largura, tema)
    prontidao.dar_sinal()
    registrar(TipoEvento.BACKUP_CONCLUIDO, arquivo="suap-v2_2026-12-30_123000.backup")
    settings.BACKUP_ALERTA_DIAS = 3
    page.goto(f"{base}/painel/")
    for largura, tema in [(1440, "claro"), (375, "claro")]:
        _foto(page, "81-painel-saude", largura, tema)
