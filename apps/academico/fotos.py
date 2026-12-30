"""Recebe o carômetro da turma (PDF do SUAP) e guarda a foto de cada estudante, pela matrícula."""

import os
import tempfile
from dataclasses import dataclass, field

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.base import ContentFile
from django.db import transaction

from apps.academico.carometro import ler_carometro
from apps.academico.models import Estudante, FotoEstudante
from apps.auditoria.models import TipoEvento
from apps.auditoria.registro import registrar
from apps.contas import escopo
from apps.importacao.arquivos import _ler_com_limite, _limite_pdf, motivo_para_recusar_pdf
from apps.importacao.leitura.modelo import ErroDeLeitura
from apps.ops.gravacao import TRAVA_DAS_FOTOS, um_de_cada_vez


@dataclass
class ResultadoDoCarometro:
    fotos: int = 0  # fotos guardadas (novas ou substituídas)
    sem_foto: list[str] = field(default_factory=list)  # nomes com a silhueta de "sem foto" do SUAP
    ja_no_sistema: int = 0  # das fotos guardadas, quantas são de estudantes que já estão em algum diário

    @property
    def mensagem(self) -> str:
        plural = "" if self.fotos == 1 else "s"
        texto = f"Carômetro lido: {self.fotos} foto{plural} guardada{plural}"
        if self.sem_foto:
            texto += f"; {len(self.sem_foto)} sem foto no SUAP"
        texto += "."
        fora = self.fotos - self.ja_no_sistema
        if fora:
            verbo = "está" if fora == 1 else "estão"
            texto += f" {fora} ainda não {verbo} em nenhum diário: a foto aparece quando o boletim chegar."
        return texto


def _apagar_depois(arquivos) -> None:
    for arquivo in arquivos:
        arquivo.storage.delete(arquivo.name)


def receber_carometro(*, por, arquivo_enviado, request=None) -> ResultadoDoCarometro:
    """Lê o PDF e guarda as fotos. Um carômetro novo substitui a foto anterior da mesma matrícula."""
    if not escopo.esta_ativo(por):
        raise PermissionDenied
    conteudo = _ler_com_limite(arquivo_enviado, _limite_pdf())
    if motivo := motivo_para_recusar_pdf(conteudo):
        raise ValidationError(f"O carômetro não foi recebido: {motivo}.", code="carometro")
    descritor, caminho = tempfile.mkstemp(suffix=".pdf")
    try:
        with os.fdopen(descritor, "wb") as temporario:
            temporario.write(conteudo)
        lidas = ler_carometro(caminho)
    except ErroDeLeitura as erro:
        raise ValidationError(f"O carômetro não foi lido: {erro}", code="carometro") from erro
    finally:
        os.remove(caminho)

    resultado = ResultadoDoCarometro()
    antigos = []
    with transaction.atomic():
        um_de_cada_vez(TRAVA_DAS_FOTOS)
        for lida in lidas:
            if lida.jpeg is None:
                resultado.sem_foto.append(lida.nome or lida.matricula)
                continue
            foto = FotoEstudante.objects.filter(matricula=lida.matricula).first()
            if foto is None:
                foto = FotoEstudante(matricula=lida.matricula)
            else:
                antigos.append(foto.arquivo)  # o arquivo antigo sai do disco depois do commit
            foto.nome_no_carometro = lida.nome
            foto.enviada_por = por
            foto.arquivo = ContentFile(lida.jpeg, name="foto.jpg")
            foto.save()
            resultado.fotos += 1
        guardadas = [lida.matricula for lida in lidas if lida.jpeg]
        resultado.ja_no_sistema = Estudante.objects.filter(matricula__in=guardadas).count()
        registrar(
            TipoEvento.CAROMETRO_RECEBIDO,
            request=request,
            usuario=por,
            fotos=resultado.fotos,
            sem_foto=len(resultado.sem_foto),
        )
        transaction.on_commit(lambda: _apagar_depois(antigos))
    return resultado
