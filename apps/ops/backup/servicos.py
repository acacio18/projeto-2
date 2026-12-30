"""Casos de uso do backup: fazer, conferir, testar a restauração e restaurar (ID 27).

Cada backup é um arquivo só, criptografado, com o banco (``pg_dump``), a pasta de PDFs e fotos (quando eles
não ficam no banco) e um manifesto com a impressão digital dos dados. O resultado vai para a auditoria do
próprio sistema: é por ela que o site sabe que o backup está em dia (``apps/ops/alertas.py``).
"""

import hashlib
import json
import re
import shutil
import tarfile
import tempfile
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

import psycopg
from django.conf import settings
from django.core.files.storage import default_storage
from django.utils import timezone

from apps.auditoria import cadeia
from apps.auditoria.models import TipoEvento
from apps.auditoria.registro import registrar
from apps.ops import alertas
from apps.ops.armazenamento import ArmazenamentoNoBanco
from apps.ops.backup import cifra, conteudo, postgres, retencao
from apps.ops.logs import mascarar

FORMATO = 1
NOME = re.compile(r"suap-v2_(\d{4}-\d{2}-\d{2}_\d{6})\.backup")
MOMENTO = "%Y-%m-%d_%H%M%S"
MANIFESTO, BANCO, MIDIA = "manifesto.json", "banco.dump", "midia"


class ErroDeBackup(Exception):
    """O backup não foi feito, não abriu ou não pôde ser restaurado."""


ERROS = (ErroDeBackup, cifra.ErroDeCifra, postgres.ErroDoPostgres, psycopg.Error, OSError, tarfile.TarError)


# --- pasta, chave e estado -----------------------------------------------------------------------
def _pasta() -> Path:
    pasta = Path(settings.BACKUP_PASTA)
    pasta.mkdir(parents=True, exist_ok=True)
    return pasta


def existentes() -> dict[datetime, Path]:
    """Backups da pasta, do mais novo ao mais antigo. Arquivos com outro nome são ignorados."""
    achados = {}
    for arquivo in _pasta().iterdir():
        nome = NOME.fullmatch(arquivo.name)
        if nome and arquivo.is_file():
            achados[datetime.strptime(nome[1], MOMENTO)] = arquivo
    return dict(sorted(achados.items(), reverse=True))


def ler_estado() -> dict:
    """Anotações entre um backup e outro: código da auditoria, último teste e quem avisar."""
    try:
        return json.loads((_pasta() / "estado.json").read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return {}


def _anotar(**dados) -> None:
    texto = json.dumps(ler_estado() | dados, ensure_ascii=False, indent=2)
    (_pasta() / "estado.json").write_text(texto, encoding="utf-8")


def _chave(criar: bool = False) -> bytes:
    caminho = Path(settings.BACKUP_CHAVE_ARQUIVO)
    if criar and not caminho.exists():
        if existentes():
            raise ErroDeBackup(
                f"A chave {caminho} sumiu e há backups antigos feitos com ela. Recupere a cópia da chave; "
                "para recomeçar com outra, mude os backups antigos de pasta."
            )
        cifra.criar_chave(caminho)
    return cifra.ler_chave(caminho)


# --- auditoria -----------------------------------------------------------------------------------
def _conferir_auditoria() -> str:
    """Confere a trilha com o código do backup anterior e devolve o código de agora.

    Fecha a brecha que a sequência sozinha não mostra: os últimos eventos apagados de uma vez.
    """
    if not cadeia.chave_confere():
        raise ErroDeBackup("AUDITORIA_CHAVE não é a que assinou a auditoria deste banco: nada foi gravado.")
    resultado = cadeia.verificar(ler_estado().get("auditoria", ""))
    if not resultado.integra:
        raise ErroDeBackup("A auditoria foi adulterada: " + " ".join(resultado.problemas[:3]))
    return resultado.ultimo_codigo


def registrar_falha(erro: Exception) -> None:
    """Deixa a falha na auditoria, se o banco responder e a chave for a certa."""
    if cadeia.chave_confere():
        registrar(TipoEvento.BACKUP_FALHOU, motivo=mascarar(str(erro))[:500])


# --- fazer ---------------------------------------------------------------------------------------
def _sha256(arquivo: Path) -> str:
    with arquivo.open("rb") as aberto:
        return hashlib.file_digest(aberto, "sha256").hexdigest()


def _copiar_banco(destino: Path) -> dict:
    """``pg_dump`` e impressão digital do mesmo instante, com o sistema em uso."""
    conexao = postgres.direta(postgres.do_django(settings.DATABASES["default"]))
    with psycopg.connect(conexao) as banco:
        banco.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        instantaneo = banco.execute("SELECT pg_export_snapshot()").fetchone()[0]
        antes = conteudo.sequencias(banco)
        postgres.copiar(conexao, destino, instantaneo)
        impressao = conteudo.impressao_digital(banco)
        servidor = banco.execute("SHOW server_version").fetchone()[0]
    return {
        "servidor": servidor,
        "impressao": impressao,
        "sequencias_antes": antes,
        "sha256": _sha256(destino),
    }


def _pasta_da_midia() -> Path | None:
    """A pasta de PDFs e fotos, ou nada quando eles já estão no banco (Render)."""
    if isinstance(default_storage, ArmazenamentoNoBanco):
        return None
    pasta = Path(default_storage.location)
    return pasta if pasta.is_dir() else None  # sem a pasta, ninguém enviou nada ainda


def _nome_livre(agora: datetime) -> Path:
    destino = _pasta() / f"suap-v2_{agora:{MOMENTO}}.backup"
    if destino.exists():
        raise ErroDeBackup("Já existe um backup deste mesmo segundo: tente de novo.")
    return destino


def _aposentar_antigos() -> list[str]:
    """Apaga só arquivos com o nome de backup do sistema, e só os que a retenção dispensa."""
    todos = existentes()
    ficam = retencao.que_ficam(
        todos,
        dias=settings.BACKUP_DIAS,
        semanas=settings.BACKUP_SEMANAS,
        meses=settings.BACKUP_MESES,
    )
    apagados = [arquivo for momento, arquivo in todos.items() if momento not in ficam]
    for arquivo in apagados:
        arquivo.unlink()
    return [arquivo.name for arquivo in apagados]


def fazer() -> dict:
    """Faz um backup, confere se ele abre, aposenta os antigos e registra na auditoria."""
    chave = _chave(criar=True)
    codigo = _conferir_auditoria()
    destino = _nome_livre(timezone.localtime().replace(tzinfo=None))
    with tempfile.TemporaryDirectory(prefix="suap-backup-") as nome_da_pasta:
        trabalho = Path(nome_da_pasta)
        banco = _copiar_banco(trabalho / BANCO)
        midia = _pasta_da_midia()
        manifesto = {
            "formato": FORMATO,
            "criado_em": timezone.now().isoformat(timespec="seconds"),
            "auditoria": codigo,
            "banco": banco,
            "arquivos": sum(1 for a in midia.rglob("*") if a.is_file()) if midia else 0,
        }
        (trabalho / MANIFESTO).write_text(json.dumps(manifesto, ensure_ascii=False), encoding="utf-8")
        pacote = trabalho / "pacote.tar"
        with tarfile.open(pacote, "w") as tar:
            tar.add(trabalho / MANIFESTO, MANIFESTO)
            tar.add(trabalho / BANCO, BANCO)
            if midia:
                tar.add(midia, MIDIA)
        parcial = destino.with_suffix(".parcial")
        try:
            cifra.cifrar(pacote, parcial, chave)
            conferido = trabalho / "conferido.tar"
            cifra.decifrar(parcial, conferido, chave)
            if _sha256(conferido) != _sha256(pacote):
                raise ErroDeBackup("O backup gravado não é igual ao original.")
            parcial.replace(destino)
        finally:
            parcial.unlink(missing_ok=True)
    tabelas = banco["impressao"]["tabelas"]
    resumo = {
        "arquivo": destino.name,
        "bytes": destino.stat().st_size,
        "tabelas": len(tabelas),
        "linhas": sum(linhas for linhas, _ in tabelas.values()),
        "apagados": _aposentar_antigos(),
    }
    registrar(TipoEvento.BACKUP_CONCLUIDO, **resumo)
    _anotar(auditoria=codigo, avisar=alertas.administradores())
    return resumo


# --- abrir, testar e restaurar -------------------------------------------------------------------
@contextmanager
def _aberto(arquivo: Path):
    """O conteúdo do backup numa pasta temporária, apagada no fim."""
    if not arquivo.is_file():
        raise ErroDeBackup(f"Backup não encontrado: {arquivo}")
    with tempfile.TemporaryDirectory(prefix="suap-restaurar-") as nome_da_pasta:
        trabalho = Path(nome_da_pasta)
        cifra.decifrar(arquivo, trabalho / "pacote.tar", _chave())
        with tarfile.open(trabalho / "pacote.tar") as tar:
            tar.extractall(trabalho, filter="data")
        manifesto = json.loads((trabalho / MANIFESTO).read_text(encoding="utf-8"))
        if manifesto["formato"] != FORMATO:
            raise ErroDeBackup(f"O formato {manifesto['formato']} é de outra versão do sistema.")
        if _sha256(trabalho / BANCO) != manifesto["banco"]["sha256"]:
            raise ErroDeBackup("A cópia do banco dentro do backup não confere com o manifesto.")
        yield trabalho, manifesto


def _restaurar_e_comparar(trabalho: Path, manifesto: dict, conexao: str) -> list[str]:
    postgres.restaurar(trabalho / BANCO, conexao)
    with psycopg.connect(conexao) as banco:
        encontrada = conteudo.impressao_digital(banco)
    original = manifesto["banco"]
    return conteudo.diferencas(original["impressao"], encontrada, original["sequencias_antes"])


def verificar_restauracao(arquivo: Path | None = None) -> dict:
    """Restaura num PostgreSQL novo, temporário, e compara cada tabela com o original."""
    arquivo = arquivo or next(iter(existentes().values()), None)
    if arquivo is None:
        raise ErroDeBackup("Não há backup para testar.")
    with _aberto(arquivo) as (trabalho, manifesto), postgres.servidor_temporario(trabalho) as conexao:
        diferentes = _restaurar_e_comparar(trabalho, manifesto, conexao)
    if diferentes:
        raise ErroDeBackup(f"A restauração de {arquivo.name} não é igual ao original: {diferentes[0]}")
    tabelas = manifesto["banco"]["impressao"]["tabelas"]
    resumo = {
        "arquivo": arquivo.name,
        "tabelas": len(tabelas),
        "linhas": sum(linhas for linhas, _ in tabelas.values()),
    }
    if not cadeia.chave_confere():
        raise ErroDeBackup("O teste passou, mas AUDITORIA_CHAVE não é a deste banco: nada foi registrado.")
    registrar(TipoEvento.BACKUP_TESTADO, **resumo)
    _anotar(testado_em=timezone.now().isoformat(timespec="seconds"))
    return resumo


def teste_vencido() -> bool:
    testado_em = ler_estado().get("testado_em")
    prazo = timedelta(days=settings.BACKUP_TESTE_A_CADA_DIAS)
    return testado_em is None or timezone.now() - datetime.fromisoformat(testado_em) >= prazo


def restaurar(arquivo: Path, *, para: str, midia: Path | None = None) -> dict:
    """Restaura num banco VAZIO; nunca escreve por cima de dados."""
    conexao = postgres.direta(para)
    with psycopg.connect(conexao) as banco:
        if banco.execute(conteudo.TABELAS).fetchone():
            raise ErroDeBackup("O banco de destino não está vazio. Crie um banco novo para a restauração.")
    if midia is not None and midia.exists() and any(midia.iterdir()):
        raise ErroDeBackup(f"A pasta {midia} não está vazia.")
    with _aberto(arquivo) as (trabalho, manifesto):
        if manifesto["arquivos"] and midia is None:
            raise ErroDeBackup("Este backup também tem PDFs e fotos: informe a pasta em que devem ficar.")
        diferentes = _restaurar_e_comparar(trabalho, manifesto, conexao)
        if diferentes:
            raise ErroDeBackup("O banco restaurado não é igual ao original: " + "; ".join(diferentes[:5]))
        if manifesto["arquivos"]:
            shutil.copytree(trabalho / MIDIA, midia, dirs_exist_ok=True)
    return {"criado_em": manifesto["criado_em"], "arquivos": manifesto["arquivos"]}
