# Formatos de exportação (E7: IDs 11, 30, 31 e 32)

Os relatórios de **diário**, **turma** e **estudante** saem em PDF, Excel, CSV e JSON. Os quatro partem do mesmo conjunto de dados (`apps/relatorios/conjunto.py`), montado com os números que os painéis já mostram.

## Regras comuns
- **Números:** iguais aos da tela. Notas com até 2 casas, percentuais com 1, "à frente de" sem casas; o meio arredonda para cima. As regras do Regimento usam o valor exato, antes do arredondamento.
- **Ausente não é zero:** `–` no PDF, célula vazia no Excel e no CSV, `null` no JSON.
- **Estimativas:** situação, risco, posição, projeção e sugestões são apoio pedagógico (RN-21). O PDF traz o aviso em todas as páginas; o Excel, na aba Metadados; o JSON, no campo `aviso`; e no CSV as colunas se chamam `..._estimada` e `..._estimado`.
- **Versão das notas:** o diário usa a versão vigente ou uma versão confirmada anterior, escolhida na tela. Turma e estudante usam sempre as vigentes. Cada arquivo diz que versões usou.
- **Privacidade:** o nome do arquivo não tem nome nem matrícula de estudante. Quem está fora das comparações (Art. 72) aparece sem posição; o arquivo diz só quantos são.

## Nome do arquivo
| Relatório | Exemplo |
|---|---|
| Diário | `diario-70771-2023-versao-1-20261228-1430.pdf` |
| Turma | `turma-2023-1-a-2023-20261228-1430.xlsx` |
| Estudante | `estudante-57-20261228-1430.csv` (57 é o número interno, não a matrícula) |

## CSV
UTF-8 com BOM, separador `;`, vírgula decimal e linhas `CRLF`, para abrir direto no Excel em português. Uma tabela por arquivo, com as mesmas colunas sempre. Vários textos numa célula são separados por ` | `. Texto que começa com `=`, `+`, `-`, `@` ou tabulação ganha um apóstrofo na frente, para não virar fórmula.

No Excel, a matrícula de um CSV pode aparecer como `2,01928E+11`: é só a exibição. Para trabalhar no Excel, prefira o formato Excel.

| Coluna | Diário | Turma | Estudante | O que é |
|---|---|---|---|---|
| `ano_letivo` | x | x | x | Ano letivo |
| `turma` | x | x | | Turma |
| `diario` | x | x | x | Código do diário |
| `disciplina` | x | x | x | Nome da disciplina |
| `versao` | x | | x | Versão das notas |
| `bimestre_corte` | x | x | x | Último bimestre considerado |
| `matricula` | x | x | x | Matrícula (texto) |
| `nome` | x | x | x | Nome do estudante |
| `nota_1_bimestre`, `nota_2_bimestre`, `nota_3_bimestre`, `nota_4_bimestre` | x | | x | Notas |
| `media` | x | x | x | MD no ano completo; antes disso, a média até o corte |
| `presenca_percentual` | x | | x | Presença até agora, em % |
| `faltas` | x | | x | Faltas |
| `faltas_ate_o_limite` | x | | x | Faltas que ainda cabem no limite |
| `posicao` | x | | | Posição na turma, com empates no mesmo lugar |
| `a_frente_de_percentual` | | | x | % dos colegas com média menor |
| `situacao_estimada` | x | x | x | Situação pelas regras do Regimento |
| `motivo_da_situacao` | x | | x | Por que essa situação |
| `risco_estimado` | x | x | x | Nível de risco |
| `motivos_do_risco` | x | | x | Motivos, do mais grave ao menos grave |
| `projecao` | x | | x | O que falta para chegar à média (vazio no ano completo) |
| `sugestoes` | x | | | Títulos das sugestões |
| `situacao_do_ano_estimada` | | x | | Situação juntando as disciplinas do ano |

Linhas: no diário, uma por estudante; na turma, uma por estudante e disciplina; no estudante, uma por ano e disciplina.

## Excel
Números são números e a matrícula é texto. A primeira linha e o nome ficam parados ao rolar, há filtro em cada coluna, e as notas ganham a cor da faixa de desempenho (formatação condicional).

| Aba | Diário | Turma | Estudante |
|---|---|---|---|
| Resumo | Dados do diário, faixas, situações, riscos e sugestões | Contagens do painel | Dados, situação de cada ano e sugestões |
| Alunos (Notas, no estudante) | Uma linha por estudante | Estudante × disciplina | Uma linha por disciplina |
| Estatísticas | Indicador × etapa | Uma linha por disciplina | Evolução do estudante e das turmas |
| Metadados | Aviso, quem gerou, boletins e regras usados | idem | idem |

## JSON
Esquema em `apps/relatorios/esquemas/relatorio-v1.schema.json` (JSON Schema 2020-12), com a descrição de cada campo. `esquema` é sempre `suap-v2/relatorio`, e `tipo` diz se é `diario`, `turma` ou `estudante`.

**Quando mudar:** renomear ou tirar um campo do JSON ou uma coluna do CSV exige subir `conjunto.VERSAO_DO_ESQUEMA`, criar o esquema `v2` e atualizar este documento. `test_formatos.py` falha se o arquivo e o esquema, ou o CSV e esta tabela, deixarem de combinar.

## PDF
A4 com ReportLab: em pé para diário e estudante, deitado para a turma. Os gráficos são vetores com a mesma geometria dos da tela, a fonte Open Sans vai embutida, e as cores são as do design system. Uma letra que a fonte não tem é trocada pela letra sem acento ou por `?`.

- **Diário:** indicadores, alerta do Art. 64, quatro gráficos, estatísticas por etapa, estudantes em risco com os motivos, listas por faixa, notas de todos e sugestões para a turma.
- **Turma:** indicadores, média por disciplina, resumo dos diários e o mapa estudante × disciplina com a situação do ano.
- **Estudante:** por ano, notas, situação com motivo, evolução e sugestões, sem nome de colegas.

## Relatórios grandes
Um PDF com mais de `RELATORIOS_LINHAS_NA_HORA` linhas de notas (estudante × disciplina; padrão 400) é gerado na fila. Só quem pediu acompanha e baixa, o escopo é conferido de novo na geração e no download, e o arquivo é apagado depois de `RELATORIOS_VALIDADE_HORAS` (padrão 24).
