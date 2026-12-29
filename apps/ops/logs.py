"""Log do servidor sem dados pessoais nem segredos (minimização da LGPD, E9).

O log do servidor fica fora do controle de acesso do sistema (no Render, no painel do serviço). Por isso
o texto pronto, inclusive o das exceções, passa por estas trocas antes de sair.
"""

import logging
import re

OCULTO = "***"
TROCAS = [
    # Links de convite e de nova senha: quem lê o link define a senha da conta.
    (re.compile(r"(/senha/definir/)[^/\s\"']+/[^/\s\"']+"), rf"\1{OCULTO}/{OCULTO}"),
    (re.compile(r"\b(suapv2)_[A-Za-z0-9]+_[A-Za-z0-9_-]+"), rf"\1_{OCULTO}"),  # tokens da API
    (re.compile(r"\b(Bearer)\s+[^\s\"',]+", re.IGNORECASE), rf"\1 {OCULTO}"),
    (re.compile(r"(\w+://[^:/\s]+:)[^@\s]+@"), rf"\1{OCULTO}@"),  # senha dentro de um endereço de banco
    # Mensagens do PostgreSQL, em inglês ou português, que repetem os valores da linha recusada.
    (re.compile(r"((?:Key|Chave) \([^)]*\)=\().*(\))"), rf"\1{OCULTO}\2"),
    (re.compile(r"((?:Failing row contains|Registro que falhou contém) \().*"), rf"\1{OCULTO})"),
    (re.compile(r"[\w.+-]+@([\w-]+\.[\w.-]+)"), rf"{OCULTO}@\1"),
    (re.compile(r"(?<!\d)\d{12}(?!\d)"), OCULTO),  # matrículas
]


def mascarar(texto: str) -> str:
    for padrao, troca in TROCAS:
        texto = padrao.sub(troca, texto)
    return texto


class FormatadorSemDadosPessoais(logging.Formatter):
    def format(self, record):
        return mascarar(super().format(record))
