"""Impressão digital do banco: prova de que a restauração trouxe exatamente os mesmos dados.

Para cada tabela, a quantidade de linhas e a soma dos resumos (MD5) de cada linha, que não depende da
ordem. A conta é feita no próprio servidor: só os totais viajam pela rede. O MD5 aqui serve para comparar
cópias, e não para segurança (o arquivo já é autenticado pela criptografia).
"""

from psycopg import sql

TABELAS = """
    SELECT n.nspname, c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE c.relkind = 'r' AND n.nspname NOT LIKE 'pg\\_%' AND n.nspname <> 'information_schema' ORDER BY 1, 2
"""
GATILHOS = """
    SELECT c.relname || '.' || t.tgname FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid
    WHERE NOT t.tgisinternal ORDER BY 1
"""
SEQUENCIAS = """
    SELECT sequencename, last_value FROM pg_sequences WHERE schemaname NOT LIKE 'pg\\_%' ORDER BY 1
"""
LINHAS = """
    SELECT count(*), coalesce(sum(('x' || left(md5(t::text), 15))::bit(60)::bigint), 0)::text FROM {} t
"""


def sequencias(banco) -> dict:
    return {nome: valor or 0 for nome, valor in banco.execute(SEQUENCIAS).fetchall()}


def impressao_digital(banco) -> dict:
    """``banco`` é uma conexão do psycopg, já na transação que deve ser retratada."""
    for ajuste in ("TimeZone = 'UTC'", "DateStyle = 'ISO, YMD'", "IntervalStyle = 'postgres'"):
        banco.execute(f"SET LOCAL {ajuste}")
    tabelas = {}
    for esquema, tabela in banco.execute(TABELAS).fetchall():
        consulta = sql.SQL(LINHAS).format(sql.Identifier(esquema, tabela))
        tabelas[f"{esquema}.{tabela}"] = list(banco.execute(consulta).fetchone())
    return {
        "tabelas": tabelas,
        "sequencias": sequencias(banco),
        "gatilhos": [nome for (nome,) in banco.execute(GATILHOS).fetchall()],
    }


def diferencas(esperada: dict, encontrada: dict, sequencias_antes: dict) -> list[str]:
    """O que não bate entre as duas impressões, em frases; vazia se forem iguais.

    Os contadores (sequências) andam fora das transações: com o sistema em uso, o copiado fica entre o
    valor de antes e o de depois da cópia. Qualquer valor desse intervalo está certo.
    """
    antes, depois = esperada["tabelas"], encontrada["tabelas"]
    saida = [
        f"{nome}: esperado {antes.get(nome)}, encontrado {depois.get(nome)}"
        for nome in sorted(antes.keys() | depois.keys())
        if antes.get(nome) != depois.get(nome)
    ]
    maximos, achados = esperada["sequencias"], encontrada["sequencias"]
    if maximos.keys() != achados.keys():
        saida.append("os contadores do banco não são os mesmos")
    saida += [
        f"contador {nome}: esperado de {sequencias_antes.get(nome, 0)} a {maximo}, encontrado {achados[nome]}"
        for nome, maximo in maximos.items()
        if nome in achados and not sequencias_antes.get(nome, 0) <= achados[nome] <= maximo
    ]
    if esperada["gatilhos"] != encontrada["gatilhos"]:
        saida.append("os gatilhos do banco não são os mesmos")
    return saida
