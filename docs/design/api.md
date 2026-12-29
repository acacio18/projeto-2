# API do SUAP V2: guia para integradores

Para quem vai ligar outro sistema ao SUAP V2. A lista completa de endpoints, campos e respostas está na página **Documentação da API** (`/api/`, com login), que também tem o arquivo OpenAPI 3.1 para baixar (`/api/openapi.json`).

## 1. Conseguir um token

Um administrador do SUAP V2 cria a integração em **Cadastros → Integrações → Nova integração** e escolhe:

- **Age em nome de:** uma pessoa cadastrada. O sistema vê e altera só o que essa pessoa pode: os próprios diários (professor), os cursos que coordena (coordenação) ou tudo (administração).
- **Permissões:** só o necessário.

| Permissão | Libera |
|---|---|
| `cadastros:ler` | Consultar cursos, turmas, disciplinas e diários |
| `estudantes:ler` | Consultar estudantes, notas, indicadores e riscos (dados pessoais) |
| `relatorios:gerar` | Gerar e baixar relatórios (dados pessoais) |
| `boletins:enviar` | Enviar boletins e acompanhar a leitura |
| `cadastros:escrever` | Criar e alterar cadastros, se a pessoa também puder |

- **Validade:** 30 dias a 1 ano. Não há renovação: antes de vencer, crie outra integração com outro nome, troque o token no seu sistema e revogue a antiga.

O token aparece **uma única vez**. Guarde-o como uma senha: fora do código e do repositório, e nunca no navegador do usuário final.

## 2. Primeira chamada

Troque `ENDERECO` pelo endereço do site e `TOKEN` pelo token recebido.

```bash
curl --fail -H "Authorization: Bearer TOKEN" ENDERECO/api/v1/eu/
```

A resposta diz em nome de quem o token age, o que ele pode fazer e até quando vale.

## 3. Consultar

```bash
curl --fail -H "Authorization: Bearer TOKEN" "ENDERECO/api/v1/diarios/?ano_letivo=2023&por_pagina=10"
curl --fail -H "Authorization: Bearer TOKEN" ENDERECO/api/v1/diarios/DIARIO/notas/
curl --fail -H "Authorization: Bearer TOKEN" "ENDERECO/api/v1/diarios/DIARIO/riscos/?nivel_minimo=ALTO"
```

- **Listas** vêm em páginas de 50 (até 200, com `por_pagina`). Siga o endereço de `next` até ele ser `null`.
- **Versões:** sem `versao`, valem as notas vigentes. Com `?versao=1`, valem as da versão confirmada nº 1.
- **Números:** com até 2 casas, como na tela. `null` é ausente, **não zero**.
- **Indicadores** têm o mesmo formato do relatório em JSON ([formatos de exportação](formatos-de-exportacao.md)).
- **Estimativas:** situação, risco, posição, projeção e sugestões são apoio pedagógico. O resultado oficial é o do SUAP e do Conselho de Classe. Mostre o campo `aviso` junto dos dados.

## 4. Enviar um boletim

```bash
curl --fail -H "Authorization: Bearer TOKEN" -F "arquivos=@boletim.pdf" -F "bimestre_corte=4" ENDERECO/api/v1/importacoes/
```

A resposta é **202**: a leitura acontece na fila. Consulte `/api/v1/importacoes/{id}/` a cada 10 segundos, mais ou menos, até o `status` mudar:

| `status` | Significa |
|---|---|
| `RECEBIDA`, `PROCESSANDO` | Ainda lendo |
| `AGUARDANDO_CONFIRMACAO` | Lido. Falta o professor conferir e confirmar **na tela**; a API não confirma notas |
| `CONFIRMADA` | As notas valem |
| `DESCARTADA` | O professor não aceitou esta leitura |
| `FALHOU` | Veja `mensagem` e `problemas` |

Arquivos repetidos ou que não são boletins aparecem em `ignorados`, com o motivo.

## 5. Gerar um relatório

```bash
curl --fail -H "Authorization: Bearer TOKEN" -H "Content-Type: application/json" -d "{\"formato\": \"xlsx\"}" -o relatorio.xlsx ENDERECO/api/v1/diarios/DIARIO/relatorio/
```

Formatos: `pdf`, `xlsx`, `csv` e `json`. A resposta costuma ser o arquivo (**200**). Um PDF muito grande responde **202**, com o cabeçalho `Location`: consulte esse endereço até o `status` ser `PRONTO` e baixe em `.../arquivo/`.

## 6. Cadastros

`POST` cria e `PATCH` altera (envie só os campos que mudam). Curso, só em nome de um administrador; turma, disciplina e diário, também em nome da coordenação do curso. Excluir, só pelas telas.

## 7. Erros

Sempre em JSON: `{"detail": "..."}` ou uma lista de textos por campo.

| Código | O que fazer |
|---|---|
| 400 | Corrigir o campo indicado |
| 401 | Token errado, expirado ou revogado: peça outro ao administrador |
| 403 | A integração não tem a permissão, ou a pessoa não pode fazer isso |
| 404 | Não existe **ou** está fora do alcance da pessoa. Confira também a barra no fim do endereço |
| 415 | O envio de boletim é `multipart/form-data`, não JSON |
| 429 | Passou do limite (120 requisições por minuto; 20 para envios e relatórios). Espere os segundos de `Retry-After` |

## 8. Cuidados

- As respostas têm dados de adolescentes (LGPD, Art. 14): guarde só o necessário e pelo tempo necessário. Fotos não saem pela API.
- Tudo o que a integração grava ou gera entra na auditoria com o nome dela. O uso da credencial também aparece: um evento por hora, por endereço.
- **Versão:** mudança que quebra quem já usa a API sai em `/api/v2/`. Campos novos podem aparecer na v1; ignore os que não conhecer.
