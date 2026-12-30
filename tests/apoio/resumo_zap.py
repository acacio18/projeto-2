"""Resume os relatórios JSON do OWASP ZAP em anotações do GitHub e decide se a varredura passou.

Uso (em .github/workflows/varredura-zap.yml): python3 tests/apoio/resumo_zap.py <relatorio.json>...
Sai com código 1 se houver achado médio ou alto que não esteja em ``ACEITOS``, se um relatório faltar ou
se a varredura não tiver chegado às telas de quem está logado.
"""

import json
import sys
from pathlib import Path

RISCOS = {"3": "ALTO", "2": "médio", "1": "baixo", "0": "informativo"}
# Achados aceitos: regra do ZAP e trecho do endereço (só ali), com o motivo. Em outro endereço, reprova.
ACEITOS = {
    ("10055", "/api/"): "O Swagger UI escreve estilos em linha; script em linha continua barrado (E9).",
    ("40014", "/auditoria/exportar/"): (
        "Falso positivo: a resposta é um CSV para baixar (text/csv, attachment, nosniff), que o navegador "
        "não abre como página. As telas da auditoria escapam o mesmo texto."
    ),
    ("10003", "/swagger-ui-dist/"): (
        "DOMPurify 3.4.13 dentro do Swagger UI: as falhas abertas são de modos que ele não usa, o texto é o "
        "contrato gerado pelo próprio sistema e a CSP barra script em linha. Ainda sem versão corrigida do "
        "drf-spectacular-sidecar em 30/12/2026: conferir a cada atualização."
    ),
}
SO_COM_LOGIN = "/usuarios/"


def achados(relatorio: dict) -> list[dict]:
    return [alerta for site in relatorio.get("site", []) for alerta in site.get("alerts", [])]


def aceito(alerta: dict) -> bool:
    """Todos os endereços do achado precisam estar entre os aceitos daquela regra."""
    trechos = [trecho for regra, trecho in ACEITOS if regra == alerta["pluginid"]]
    enderecos = [i["uri"] for i in alerta.get("instances", [])]
    return bool(enderecos) and all(any(t in e for t in trechos) for e in enderecos)


def recusados(alertas: list[dict]) -> list[dict]:
    return [a for a in alertas if a["riskcode"] in ("2", "3") and not aceito(a)]


def linha(alerta: dict) -> str:
    exemplos = ", ".join(sorted({i["uri"] for i in alerta.get("instances", [])})[:2])
    risco, regra = RISCOS[alerta["riskcode"]], alerta["pluginid"]
    risco += " (aceito)" if aceito(alerta) else ""
    return f"{risco}: {alerta['name']} (regra {regra}, {alerta['count']}x) {exemplos}"


def principal(arquivos: list[str]) -> int:
    ruim = False
    for nome in arquivos:
        caminho = Path(nome)
        if not caminho.is_file():
            print(f"::error title=ZAP::{caminho.name} não foi gerado")
            ruim = True
            continue
        texto = caminho.read_text(encoding="utf-8")
        alertas = sorted(achados(json.loads(texto)), key=lambda a: a["riskcode"], reverse=True)
        falhou = bool(recusados(alertas))
        if caminho.stem == "administrador" and SO_COM_LOGIN not in texto:
            alertas.insert(
                0, {"riskcode": "3", "name": "a varredura não entrou", "pluginid": "-", "count": "1"}
            )
            falhou = True
        corpo = "%0A".join(linha(a).replace("%", "%25") for a in alertas) or "nenhum achado"
        print(f"::{'error' if falhou else 'notice'} title=ZAP {caminho.stem}::{corpo}")
        ruim |= falhou
    return int(ruim)


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
