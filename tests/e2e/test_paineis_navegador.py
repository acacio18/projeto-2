"""Painéis da E6 no Chromium: o caminho painel → turma → estudante → diário → histórico, as larguras de
375 a 1440 px, o teclado e a verificação automática de acessibilidade (axe-core, WCAG 2.1 A e AA)."""

import pytest
from axe_playwright_python.sync_playwright import Axe
from playwright.sync_api import expect

from apps.academico.models import CoordenacaoCurso, Diario
from apps.importacao import servicos as versoes
from tests.apoio import boletins_simulados as simulados
from tests.apoio.fabricas import SENHA_PADRAO, CoordenadorFactory, ProfessorFactory, TurmaFactory

pytestmark = [pytest.mark.e2e, pytest.mark.django_db(transaction=True)]

REGRAS_WCAG = {"runOnly": {"type": "tag", "values": ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]}}


def _escola():
    professor = ProfessorFactory(email="prof@ifpb.edu.br", nome="Cecília Meireles")
    vigentes = []
    for i, disciplina in enumerate(simulados.DISCIPLINAS):
        dados = simulados.dados_completos(disciplina)
        if i == 0:
            dados = simulados.ate_o_bimestre(dados, 3)
        v = versoes.registrar_versao(
            por=professor, dados=dados, bimestre_corte=3 if i == 0 else 4, sha256=str(i) * 64
        )
        vigentes.append(versoes.confirmar_versao(por=professor, importacao=v))
    # Uma segunda versão no 1º diário, para o histórico ter o que comparar.
    nova = versoes.registrar_versao(
        por=professor,
        dados=simulados.dados_completos(simulados.DISCIPLINAS[0]),
        bimestre_corte=4,
        sha256="n" * 64,
    )
    versoes.confirmar_versao(por=professor, importacao=nova)
    diarios = [v.diario for v in vigentes]
    turma = TurmaFactory(curso=diarios[0].curso, ano_letivo=diarios[0].ano_letivo, identificador="2023.1.A")
    Diario.objects.filter(pk__in=[d.pk for d in diarios]).update(turma=turma)
    coordenador = CoordenadorFactory(email="coord@ifpb.edu.br")
    CoordenacaoCurso.objects.create(curso=turma.curso, usuario=coordenador)
    aluno = vigentes[0].resultados.order_by("ordem").first().matricula.estudante
    return {"turma": turma, "diarios": diarios, "aluno": aluno}


def _entrar(page, base, email):
    page.goto(f"{base}/entrar/")
    page.get_by_label("E-mail institucional").fill(email)
    page.get_by_label("Senha", exact=True).fill(SENHA_PADRAO)
    page.get_by_role("button", name="Entrar").click()
    expect(page.get_by_role("heading", level=1)).to_contain_text("Olá")


def _caminhos(escola):
    diario = escola["diarios"][0].pk
    return [
        "/painel/",
        f"/turmas/{escola['turma'].pk}/",
        f"/estudantes/{escola['aluno'].matricula}/",
        f"/diarios/{diario}/?aba=indicadores",
        f"/diarios/{diario}/?aba=riscos",
        f"/diarios/{diario}/historico/",
        f"/diarios/?turma={escola['turma'].pk}&bimestre=4",
    ]


def test_coordenacao_vai_do_painel_ao_historico(page, live_server):
    escola = _escola()
    _entrar(page, live_server.url, "coord@ifpb.edu.br")
    # Sem diários próprios, a coordenação não vê "Nada pendente" ao lado dos alertas da turma.
    expect(page.get_by_role("heading", name="O que pede atenção")).to_have_count(0)
    expect(page.get_by_role("heading", name="Turmas dos cursos que você coordena")).to_be_visible()
    page.get_by_role("link", name="2023.1.A").first.click()
    expect(page.get_by_role("heading", level=1)).to_have_text("Turma 2023.1.A")
    expect(page.get_by_role("heading", name="Estudantes × disciplinas")).to_be_visible()
    page.get_by_role("link", name=escola["aluno"].nome).first.click()
    expect(page.get_by_role("heading", level=1)).to_have_text(escola["aluno"].nome)
    page.get_by_role("link", name=escola["diarios"][0].disciplina.nome).first.click()
    expect(page.get_by_role("heading", level=1)).to_have_text(escola["diarios"][0].disciplina.nome)
    page.get_by_role("link", name="Histórico").click()
    expect(page.get_by_role("heading", name="O que mudou entre versões")).to_be_visible()
    expect(page.get_by_text("Versão 1").first).to_be_visible()


def test_professor_filtra_os_riscos_e_abre_os_numeros_do_grafico(page, live_server):
    escola = _escola()
    _entrar(page, live_server.url, "prof@ifpb.edu.br")
    page.goto(f"{live_server.url}/diarios/{escola['diarios'][3].pk}/?aba=riscos")
    chip = page.locator("a.filtro-nivel").first
    chip.click()
    expect(page.locator("a.filtro-nivel[aria-current]")).to_have_count(1)
    expect(page.get_by_role("link", name="Mostrar todos")).to_be_visible()
    page.goto(f"{live_server.url}/diarios/{escola['diarios'][3].pk}/?aba=indicadores")
    resumo = page.locator(".grafico__dados summary").first
    resumo.focus()
    page.keyboard.press("Enter")
    expect(page.locator(".grafico__dados").first).to_have_attribute("open", "")
    expect(page.locator(".grafico__dados table").first).to_be_visible()


@pytest.mark.parametrize("largura", [375, 768, 1024, 1440])
def test_paineis_sem_rolagem_horizontal(page, live_server, largura):
    escola = _escola()
    page.set_viewport_size({"width": largura, "height": 800})
    _entrar(page, live_server.url, "coord@ifpb.edu.br")
    for caminho in _caminhos(escola):
        page.goto(live_server.url + caminho)
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), (caminho, largura)


@pytest.mark.parametrize("tema", ["light", "dark"])
def test_paineis_sem_violacoes_de_acessibilidade(page, live_server, tema):
    escola = _escola()
    page.emulate_media(color_scheme=tema, reduced_motion="reduce")
    _entrar(page, live_server.url, "coord@ifpb.edu.br")
    axe = Axe()
    for caminho in _caminhos(escola):
        page.goto(live_server.url + caminho)
        resultado = axe.run(page, options=REGRAS_WCAG)
        assert resultado.violations_count == 0, f"{caminho} ({tema}):\n{resultado.generate_report()}"


@pytest.mark.parametrize("largura", [375, 1440])
def test_numeros_do_eixo_ficam_na_escala_do_desenho(page, live_server, largura):
    """O centro de cada número (0, 20... 100) cai no mesmo ponto da escala do SVG (tolerância: 1,5 px)."""
    escola = _escola()
    page.set_viewport_size({"width": largura, "height": 900})
    _entrar(page, live_server.url, "prof@ifpb.edu.br")
    page.goto(f"{live_server.url}/diarios/{escola['diarios'][3].pk}/?aba=indicadores")
    desvios = page.evaluate(
        """() => [...document.querySelectorAll(".grafico__eixo-x--escala")].map((eixo) => {
            const svg = eixo.closest("figure").querySelector("svg.grafico__area, svg.boxplot");
            const area = svg.getBoundingClientRect();
            return Math.max(...[...eixo.children].map((rotulo) => {
                const caixa = rotulo.getBoundingClientRect();
                const esperado = area.left + (area.width * Number(rotulo.textContent)) / 100;
                return Math.abs(caixa.left + caixa.width / 2 - esperado);
            }));
        })"""
    )
    assert len(desvios) == 2  # histograma e boxplot
    assert max(desvios) <= 1.5, desvios
