"""Backup (E10, ID 27): criptografia, retenção, cópia fiel, restauração em ambiente limpo e falhas.

Os testes que copiam o banco gravam de verdade (``transaction=True``): o ``pg_dump`` usa outra conexão e
só enxerga o que foi confirmado.
"""

import json
import shutil
from datetime import datetime, timedelta
from io import StringIO
from pathlib import Path

import psycopg
import pytest
from cryptography.exceptions import InvalidTag
from django.conf import settings as configuracao
from django.core.management import CommandError, call_command
from django.db import connection
from django.utils import timezone
from hypothesis import given
from hypothesis import strategies as st

from apps.auditoria import cadeia
from apps.auditoria.models import EventoAuditoria, TipoEvento
from apps.auditoria.registro import registrar
from apps.ops.backup import cifra, conteudo, postgres, retencao, servicos
from tests.apoio.fabricas import AdminFactory, DiarioFactory

DEPOIS = "suap-v2_2099-01-01_000000.backup"
gravando = pytest.mark.django_db(transaction=True)


# --- criptografia --------------------------------------------------------------------------------
@pytest.fixture
def pequeno(monkeypatch):
    monkeypatch.setattr(cifra, "TAMANHO_DO_BLOCO", 64)


@pytest.mark.parametrize("tamanho", [0, 1, 63, 64, 65, 128, 1000])
def test_cifra_ida_e_volta(tmp_path, pequeno, tamanho):
    claro, cifrado, volta = (tmp_path / n for n in ("a", "b", "c"))
    claro.write_bytes(bytes(i % 251 for i in range(tamanho)))
    cifra.cifrar(claro, cifrado, b"k" * 32)
    cifra.decifrar(cifrado, volta, b"k" * 32)
    assert volta.read_bytes() == claro.read_bytes()
    if tamanho > 60:
        assert claro.read_bytes()[:40] not in cifrado.read_bytes()


def _cifrado(tmp_path) -> tuple[Path, bytes]:
    (tmp_path / "a").write_bytes(b"x" * 200)
    cifra.cifrar(tmp_path / "a", tmp_path / "b", b"k" * 32)
    return tmp_path / "b", (tmp_path / "b").read_bytes()


@pytest.mark.parametrize(
    "estrago",
    [
        lambda b: b[:30] + bytes([b[30] ^ 1]) + b[31:],  # um bit trocado
        lambda b: b[: 16 + 80 * 2],  # cortado bem no fim de um bloco
        lambda b: b[:-5],
        lambda b: b[:16] + b[96:176] + b[16:96] + b[176:],  # dois blocos trocados de lugar
        lambda b: b + b"sobra",
        lambda b: b[:16],
    ],
)
def test_arquivo_estragado_nao_abre(tmp_path, pequeno, estrago):
    arquivo, conteudo_cifrado = _cifrado(tmp_path)
    arquivo.write_bytes(estrago(conteudo_cifrado))
    with pytest.raises(cifra.ErroDeCifra, match="alterado, está incompleto ou a chave é outra"):
        cifra.decifrar(arquivo, tmp_path / "c", b"k" * 32)


def test_outra_chave_e_outro_tipo_de_arquivo_nao_abrem(tmp_path):
    arquivo, _ = _cifrado(tmp_path)
    with pytest.raises(cifra.ErroDeCifra, match="a chave é outra"):
        cifra.decifrar(arquivo, tmp_path / "c", b"z" * 32)
    with pytest.raises(cifra.ErroDeCifra, match="não é um backup"):
        cifra.decifrar(tmp_path / "a", tmp_path / "c", b"k" * 32)


def test_formato_do_arquivo_e_estavel(tmp_path):
    """Um arquivo feito hoje precisa abrir daqui a anos: a derivação da chave não pode mudar."""
    prefixo = b"12345678"
    selo = cifra._cifrador(b"k" * 32, prefixo).encrypt(prefixo + bytes(4), b"dados", b"fim")
    assert selo.hex() == "3466a74b958f825f0e1d02d5b9f797965e4a95f62e"
    (tmp_path / "antigo").write_bytes(cifra.MARCA + prefixo + selo)
    cifra.decifrar(tmp_path / "antigo", tmp_path / "c", b"k" * 32)
    assert (tmp_path / "c").read_bytes() == b"dados"
    with pytest.raises(InvalidTag):
        cifra._cifrador(b"k" * 32, prefixo).decrypt(prefixo + bytes(4), selo, b"meio")


def test_chave_criada_uma_vez_e_conferida(tmp_path):
    caminho = tmp_path / "segredos" / "chave.txt"
    with pytest.raises(cifra.ErroDeCifra, match="não encontrada"):
        cifra.ler_chave(caminho)
    cifra.criar_chave(caminho)
    assert len(cifra.ler_chave(caminho)) == 32
    with pytest.raises(FileExistsError):
        cifra.criar_chave(caminho)
    for ruim in ("não é hexadecimal", "abcd"):
        caminho.write_text(ruim.encode("ascii", "ignore").decode(), encoding="ascii")
        with pytest.raises(cifra.ErroDeCifra, match="não tem uma chave válida"):
            cifra.ler_chave(caminho)


# --- retenção ------------------------------------------------------------------------------------
REGRA = {"dias": 7, "semanas": 4, "meses": 12}


def test_retencao_de_um_ano_e_meio_de_backups_diarios():
    hoje = datetime(2026, 12, 30, 12, 30)
    todos = [hoje - timedelta(days=d) for d in range(540)]
    ficam = sorted(retencao.que_ficam(todos, **REGRA), reverse=True)
    assert ficam[:7] == todos[:7]
    # 30/12/2026 é quarta: além da semana atual e da passada (já nos 7 dias), os domingos 20 e 13.
    assert [f"{m:%d/%m}" for m in ficam[7:9]] == ["20/12", "13/12"]
    assert [f"{m:%d/%m/%y}" for m in ficam[9:12]] == ["30/11/26", "31/10/26", "30/09/26"]
    assert (len(ficam), f"{ficam[-1]:%m/%Y}") == (7 + 2 + 11, "01/2026")


def test_computador_desligado_por_meses_nao_apaga_os_antigos():
    antigos = [datetime(2026, 1, d) for d in (1, 2, 3)]
    assert retencao.que_ficam([datetime(2026, 12, 1), *antigos], **REGRA) == {datetime(2026, 12, 1), *antigos}


@given(st.sets(st.datetimes(datetime(2020, 1, 1), datetime(2030, 1, 1)), min_size=1, max_size=60))
def test_retencao_nunca_perde_o_mais_novo_nem_passa_do_total(momentos):
    ficam = retencao.que_ficam(momentos, **REGRA)
    assert max(momentos) in ficam
    assert ficam <= momentos
    assert len(ficam) <= 7 + 4 + 12
    assert retencao.que_ficam(ficam, **REGRA) == ficam  # repetir não apaga mais nada
    assert retencao.que_ficam(momentos, dias=0, semanas=0, meses=0) == {max(momentos)}


# --- conexão e programas -------------------------------------------------------------------------
def test_conexao_direta_tira_so_o_pooler():
    neon = "postgresql://dono:s%40nha@ep-azul-123-pooler.c-2.sa-east-1.aws.neon.tech/neondb?sslmode=require"
    partes = psycopg.conninfo.conninfo_to_dict(postgres.direta(neon))
    assert partes == {
        "user": "dono",
        "password": "s@nha",
        "host": "ep-azul-123.c-2.sa-east-1.aws.neon.tech",
        "dbname": "neondb",
        "sslmode": "require",
    }
    assert "host=localhost" in postgres.direta("host=localhost dbname=x")
    assert postgres.direta("dbname=x") == "dbname=x"


def test_conexao_a_partir_do_django():
    banco = {"HOST": "h", "PORT": 5433, "USER": "u", "PASSWORD": "p", "NAME": "n", "ENGINE": "x"}
    banco["OPTIONS"] = {"sslmode": "require", "outra": 1}
    assert psycopg.conninfo.conninfo_to_dict(postgres.do_django(banco)) == {
        "host": "h",
        "port": "5433",
        "user": "u",
        "password": "p",
        "dbname": "n",
        "sslmode": "require",
    }


def test_programa_que_falta_que_falha_e_que_demora(settings, tmp_path, monkeypatch):
    with pytest.raises(postgres.ErroDoPostgres, match="pg_dump terminou com erro") as erro:
        postgres.executar("pg_dump", "--opcao-que-nao-existe", conexao="password=segredo dbname=x")
    assert "segredo" not in str(erro.value)
    monkeypatch.setattr(postgres, "LIMITE_EM_SEGUNDOS", 0)
    with pytest.raises(postgres.ErroDoPostgres, match="passou de"):
        postgres.executar("pg_dump", "--version")
    settings.BACKUP_POSTGRES_BIN = str(tmp_path)
    with pytest.raises(postgres.ErroDoPostgres, match="não está em"):
        postgres.executar("pg_dump")


# --- backup de ponta a ponta ---------------------------------------------------------------------
@pytest.fixture
def ambiente(settings, tmp_path):
    settings.BACKUP_PASTA = str(tmp_path / "backups")
    settings.BACKUP_CHAVE_ARQUIVO = str(tmp_path / "segredos" / "chave.txt")
    settings.MEDIA_ROOT = str(tmp_path / "midia")
    (tmp_path / "midia" / "boletins").mkdir(parents=True)
    (tmp_path / "midia" / "boletins" / "a.pdf").write_bytes(b"%PDF conteudo do boletim")
    return tmp_path


@pytest.fixture
def escola(transactional_db, ambiente):
    AdminFactory(email="ada.admin@ifpb.edu.br")
    DiarioFactory()
    registrar(TipoEvento.LOGOUT)
    return ambiente


def _comando(nome, *argumentos, **opcoes) -> str:
    saida = StringIO()
    call_command(nome, *argumentos, stdout=saida, stderr=saida, **opcoes)
    return saida.getvalue()


def _banco_vazio(nome):
    with connection.cursor() as cursor:
        cursor.execute(f"DROP DATABASE IF EXISTS {nome}")
        cursor.execute(f"CREATE DATABASE {nome}")
    return postgres.do_django(configuracao.DATABASES["default"] | {"NAME": nome})


@pytest.fixture
def banco_novo(transactional_db):
    nome = f"{connection.settings_dict['NAME']}_restaurado"
    yield _banco_vazio(nome)
    with connection.cursor() as cursor:
        cursor.execute(f"DROP DATABASE {nome} WITH (FORCE)")


@gravando
def test_backup_teste_e_restauracao_com_dados_identicos(escola, banco_novo, tmp_path):
    assert "Restauração testada: igual ao original." in _comando("fazer_backup", testar=True)
    (arquivo,) = servicos.existentes().values()
    cru = arquivo.read_bytes()
    assert cru.startswith(cifra.MARCA)
    assert b"ada.admin" not in cru
    assert b"boletim" not in cru
    feito, testado = EventoAuditoria.objects.filter(tipo__startswith="BACKUP").order_by("numero")
    assert (feito.tipo, testado.tipo) == (TipoEvento.BACKUP_CONCLUIDO, TipoEvento.BACKUP_TESTADO)
    assert feito.detalhes["arquivo"] == testado.detalhes["arquivo"] == arquivo.name
    assert feito.detalhes["linhas"] == testado.detalhes["linhas"] > 0
    assert servicos.ler_estado()["avisar"] == ["ada.admin@ifpb.edu.br"]
    assert not servicos.teste_vencido()

    destino = tmp_path / "destino.txt"
    destino.write_text(banco_novo, encoding="utf-8")
    with pytest.raises(CommandError, match="informe a pasta"):
        _comando("restaurar_backup", str(arquivo), para_arquivo=destino)
    midia = tmp_path / "restaurada"
    assert "Restaurado e conferido" in _comando(
        "restaurar_backup", str(arquivo), para_arquivo=destino, midia=midia
    )
    assert (midia / "boletins" / "a.pdf").read_bytes() == b"%PDF conteudo do boletim"
    with psycopg.connect(banco_novo) as banco:
        assert banco.execute("SELECT count(*) FROM academico_diario").fetchone() == (1,)
        with pytest.raises(psycopg.Error, match="auditoria"):  # os gatilhos também voltaram
            banco.execute("DELETE FROM auditoria_eventoauditoria")
    # De novo no mesmo lugar: nunca por cima de dados.
    with pytest.raises(CommandError, match="não está vazio"):
        _comando("restaurar_backup", str(arquivo), para_arquivo=destino, midia=tmp_path / "outra")


@gravando
def test_pasta_de_arquivos_ocupada_e_formato_desconhecido(escola, banco_novo, monkeypatch):
    monkeypatch.setattr(servicos, "FORMATO", 99)
    servicos.fazer()
    monkeypatch.undo()
    (arquivo,) = servicos.existentes().values()
    with pytest.raises(servicos.ErroDeBackup, match="não está vazia"):
        servicos.restaurar(arquivo, para=banco_novo, midia=escola / "midia")
    with pytest.raises(servicos.ErroDeBackup, match="outra versão"):
        servicos.restaurar(arquivo, para=banco_novo, midia=escola / "nova")
    with pytest.raises(servicos.ErroDeBackup, match="não encontrado"):
        servicos.restaurar(escola / "sumiu.backup", para=banco_novo)


@gravando
def test_restauracao_diferente_do_original_e_apontada(escola, banco_novo, monkeypatch):
    shutil.rmtree(escola / "midia")  # sem arquivos: só o banco, como no servidor do Render
    servicos.fazer()
    (arquivo,) = servicos.existentes().values()
    verdadeira = conteudo.impressao_digital

    def com_uma_linha_a_menos(banco):
        impressao = verdadeira(banco)
        impressao["tabelas"]["public.academico_diario"][0] -= 1
        return impressao

    monkeypatch.setattr(conteudo, "impressao_digital", com_uma_linha_a_menos)
    with pytest.raises(CommandError, match="não é igual ao original: public.academico_diario"):
        _comando("testar_backup")
    with pytest.raises(servicos.ErroDeBackup, match="não é igual ao original"):
        servicos.restaurar(arquivo, para=banco_novo)
    monkeypatch.undo()
    assert "restaurado e igual ao original" in _comando("testar_backup", str(arquivo))
    vazio = _banco_vazio(psycopg.conninfo.conninfo_to_dict(banco_novo)["dbname"])
    assert servicos.restaurar(arquivo, para=vazio)["arquivos"] == 0
    monkeypatch.setattr(servicos, "_sha256", lambda caminho: "outro")
    with pytest.raises(servicos.ErroDeBackup, match="não confere com o manifesto"):
        servicos.verificar_restauracao(arquivo)


def test_diferencas_entre_impressoes():
    contadores = {"s": 5, "t": 9}
    uma = {"tabelas": {"a": [1, "2"], "b": [1, "1"]}, "sequencias": contadores, "gatilhos": ["g"]}
    outra = {"tabelas": {"a": [1, "2"], "c": [0, "0"]}, "sequencias": {"s": 2, "u": 1}, "gatilhos": []}
    assert conteudo.diferencas(uma, json.loads(json.dumps(uma)), contadores) == []
    durante = uma | {"sequencias": {"s": 4, "t": 9}}  # copiado entre o valor de antes e o de depois
    assert conteudo.diferencas(uma, durante, {"s": 3, "t": 9}) == []
    assert conteudo.diferencas(uma, outra, {"s": 3}) == [
        "b: esperado [1, '1'], encontrado None",
        "c: esperado None, encontrado [0, '0']",
        "os contadores do banco não são os mesmos",
        "contador s: esperado de 3 a 5, encontrado 2",
        "os gatilhos do banco não são os mesmos",
    ]


@gravando
def test_backup_com_o_sistema_em_uso_retrata_um_instante_so(escola, monkeypatch):
    """Um evento gravado durante a cópia não entra nem na cópia nem na impressão: as duas batem."""
    copiar = postgres.copiar
    assert "Antigos apagados: 0" in _comando("fazer_backup")
    monkeypatch.setattr(servicos, "_nome_livre", lambda agora: escola / "backups" / DEPOIS)

    def copiar_com_gente_usando(*argumentos):
        registrar(TipoEvento.LOGOUT)
        copiar(*argumentos)
        registrar(TipoEvento.LOGOUT)

    monkeypatch.setattr(postgres, "copiar", copiar_com_gente_usando)
    servicos.fazer()
    servicos.verificar_restauracao()


def test_arquivos_guardados_no_banco_nao_tem_pasta(ambiente, settings):
    assert servicos._pasta_da_midia() == ambiente / "midia"
    settings.STORAGES = settings.STORAGES | {
        "default": {"BACKEND": "apps.ops.armazenamento.ArmazenamentoNoBanco"}
    }
    assert servicos._pasta_da_midia() is None


@gravando
def test_gravacao_que_nao_confere_nao_vira_backup(escola, monkeypatch):
    decifrar = cifra.decifrar

    def com_defeito(origem, destino, chave):
        decifrar(origem, destino, chave)
        destino.write_bytes(b"outra coisa")

    monkeypatch.setattr(cifra, "decifrar", com_defeito)
    with pytest.raises(CommandError, match="não é igual ao original"):
        _comando("fazer_backup")
    assert servicos.existentes() == {}
    assert not list((escola / "backups").glob("*.parcial"))


# --- pasta, chave e auditoria --------------------------------------------------------------------
@pytest.mark.django_db
def test_sem_backup_nao_ha_o_que_testar(ambiente):
    assert servicos.teste_vencido()
    with pytest.raises(CommandError, match="Não há backup"):
        _comando("testar_backup")


@pytest.mark.django_db
def test_chave_sumida_com_backups_antigos_nao_e_trocada(ambiente):
    (ambiente / "backups").mkdir()
    (ambiente / "backups" / "suap-v2_2026-01-01_000000.backup").write_bytes(b"")
    with pytest.raises(servicos.ErroDeBackup, match="Recupere a cópia da chave"):
        servicos.fazer()
    assert not (ambiente / "segredos").exists()


def test_so_apaga_o_que_e_seu(ambiente, settings):
    settings.BACKUP_DIAS = settings.BACKUP_SEMANAS = settings.BACKUP_MESES = 1
    pasta = ambiente / "backups"
    pasta.mkdir()
    for nome in ("suap-v2_2026-01-01_000000.backup", "suap-v2_2026-02-01_000000.backup"):
        (pasta / nome).write_bytes(b"")
    for nome in ("fotos da família.zip", "suap-v2_copia.backup", "estado.json"):
        (pasta / nome).write_bytes(b"")
    (pasta / "suap-v2_2025-01-01_000000.backup").mkdir()  # uma pasta com nome de backup
    assert servicos._aposentar_antigos() == ["suap-v2_2026-01-01_000000.backup"]
    assert len(list(pasta.iterdir())) == 5
    assert servicos.ler_estado() == {}  # vazio ou estragado não impede o backup


def test_dois_backups_no_mesmo_segundo(ambiente):
    agora = datetime(2026, 1, 1)
    servicos._nome_livre(agora).write_bytes(b"")
    with pytest.raises(servicos.ErroDeBackup, match="mesmo segundo"):
        servicos._nome_livre(agora)


@pytest.mark.django_db
def test_chave_errada_da_auditoria_nao_grava_nada(ambiente, settings):
    assert cadeia.chave_confere()  # trilha vazia
    registrar(TipoEvento.LOGOUT)
    assert cadeia.chave_confere()  # só um evento
    registrar(TipoEvento.LOGOUT)
    assert cadeia.chave_confere()
    settings.AUDITORIA_CHAVE = "a chave de outro lugar"
    with pytest.raises(servicos.ErroDeBackup, match="AUDITORIA_CHAVE"):
        servicos.fazer()
    servicos.registrar_falha(ValueError("x"))
    assert EventoAuditoria.objects.count() == 2


@gravando
def test_chave_da_auditoria_errada_depois_do_teste(escola, settings):
    servicos.fazer()
    settings.AUDITORIA_CHAVE = "a chave de outro lugar"
    with pytest.raises(servicos.ErroDeBackup, match="O teste passou, mas"):
        servicos.verificar_restauracao()


@gravando
def test_backup_percebe_os_ultimos_eventos_apagados(escola):
    """O que a sequência sozinha não mostra: o código do backup anterior denuncia."""
    servicos.fazer()
    with connection.cursor() as cursor:
        cursor.execute("ALTER TABLE auditoria_eventoauditoria DISABLE TRIGGER auditoria_somente_insercao")
        cursor.execute("DELETE FROM auditoria_eventoauditoria WHERE numero > 0")
        cursor.execute("ALTER TABLE auditoria_eventoauditoria ENABLE TRIGGER auditoria_somente_insercao")
    assert cadeia.verificar().integra
    with pytest.raises(servicos.ErroDeBackup, match="A auditoria foi adulterada"):
        servicos.fazer()


def test_teste_semanal(ambiente, settings):
    servicos._pasta()
    for dias, vencido in ((settings.BACKUP_TESTE_A_CADA_DIAS, True), (1, False)):
        servicos._anotar(testado_em=(timezone.now() - timedelta(days=dias)).isoformat())
        assert servicos.teste_vencido() is vencido
