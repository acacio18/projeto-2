# Evidência — E7: relatórios e exportações (IDs 11, 30, 31 e 32) — 28/12/2026

Autorizada pelo usuário em 28/12/2026 ("pode ir para a etapa 7"). O conteúdo de cada formato está em `docs/design/formatos-de-exportacao.md`, e as decisões, em `docs/planejamento/14-decisoes-pendencias.md` ("Decisões da E7").

## O que foi feito
- **Botão "Exportar"** no diário, no painel da turma e no painel do estudante. Ele abre a página "Relatório e exportação", com os 4 formatos e o aviso de que os arquivos têm dados de estudantes.
- **Um conjunto de dados só** (`apps/relatorios/conjunto.py`), montado pelas mesmas funções dos painéis e com o mesmo arredondamento. Os 4 formatos leem dele, então não há conta refeita em cada arquivo.

| Formato | Conteúdo |
|---|---|
| **PDF** (ID 11) | Diário: resumo, alerta do Art. 64, 4 gráficos, estatísticas por etapa, estudantes em risco, listas por faixa, notas de todos e sugestões. Turma: médias, resumo das disciplinas e mapa estudante × disciplina com a situação do ano. Estudante: notas, situação, gráficos e sugestões, por ano. Todas as páginas têm o aviso de estimativa, quem gerou, a data e a numeração; no fim, as versões dos boletins e das regras usadas. |
| **Excel** (ID 30) | Abas Resumo, Alunos (Notas, no estudante), Estatísticas e Metadados, com números de verdade, filtros e cores por faixa. |
| **CSV** (ID 31) | UTF-8 com BOM, `;`, vírgula decimal e cabeçalho fixo. |
| **JSON** (ID 32) | Versão 1 do esquema, publicada em `apps/relatorios/esquemas/relatorio-v1.schema.json`. |

- **Relatórios grandes:** o PDF com mais de 400 linhas de notas (estudante × disciplina) vai para a fila. A página acompanha e mostra o botão quando fica pronto. O arquivo é apagado depois de 24 h.
- **Proteção:**
  - escopo conferido na página, na geração e no download; só quem pediu baixa o relatório da fila;
  - cada geração, download e falha entra na auditoria, sem nomes;
  - o nome do arquivo não leva dado pessoal;
  - texto que parece fórmula não vira fórmula no CSV nem no Excel.

## Desvios do plano
| Assunto | Decisão |
|---|---|
| matplotlib | Saiu do projeto, com 7 dependências que vinham junto. Os gráficos do PDF são vetores do ReportLab com a mesma geometria dos gráficos da tela. |
| "Geração assíncrona" | Só para o PDF grande. Um relatório comum leva menos de 1 s, e a fila só atrasaria. |
| Estudantes fora das comparações (Art. 72) | O arquivo diz só quantos são, sem identificar. |

## Defeitos encontrados e corrigidos
1. **Motivo do risco com dízima (desde a E5):** aparecia "Média 48,333333…". Agora usa no máximo 2 casas; a versão do cálculo passou para 5, e os indicadores guardados são refeitos.
2. **Ordem alfabética (desde a E6):** no mapa da turma, "Érica" vinha depois de "Tainá". A ordenação passou a ignorar acentos.
3. **Revisão das páginas do PDF:** palavra cortada na coluna de risco, rótulos escondidos no gráfico de linhas, legenda do boxplot fora da página, lista enorme de modas empatadas, espaço vazio na primeira página e títulos do mapa sempre em pé, mesmo com espaço.

## Critérios de aceitação da E7
| Critério | Resultado | Prova |
|---|---|---|
| 4 formatos para turma e estudante (e diário) | OK | `test_cada_tipo_sai_em_cada_formato_com_um_evento` (12 combinações) |
| Números idênticos aos do painel | OK | `test_diario_tem_os_numeros_do_snapshot`, `test_turma_tem_os_numeros_do_painel`, `test_estudante_tem_os_numeros_do_painel_e_nenhum_colega` |
| Mesmos números nos 4 formatos | OK | `test_diario_igual_nos_4_formatos`, `test_turma_igual_nos_4_formatos`, `test_estudante_igual_nos_4_formatos` (arquivos abertos com openpyxl, csv, json e pypdfium2) |
| JSON válido no esquema | OK | `test_json_segue_o_esquema_publicado` |
| Fora do escopo | OK | `test_fora_do_escopo_responde_404`, `test_quem_perde_o_acesso_nao_baixa_mais`, `test_so_quem_pediu_acompanha_e_baixa` |
| Proteção contra fórmulas | OK | `test_texto_que_parece_formula_nao_vira_formula` |
| Aparência do PDF | OK | `test_aparencia_do_pdf` compara com `tests/fixtures/relatorios/`; `test_nada_sai_da_folha` |
| Fila | OK | `test_pdf_grande_vai_para_a_fila_e_e_baixado`, `test_arquivo_e_apagado_quando_vence` e `test_qcluster_gera_o_relatorio_pedido` (com um `qcluster` de verdade) |
| Navegador | OK | `test_relatorios_navegador.py`: os 4 downloads, teclado, página da fila, axe nos dois temas e larguras de 375 a 1440 px |

Tempo do PDF na máquina local: diário 0,17 s; turma 0,08 s; estudante 0,03 s; turma com 45 estudantes × 20 disciplinas (900 linhas) 0,34 s.

## Pre-Delivery Checklist da skill (telas novas)
Imagens em `docs/evidencias/E7-telas/` (telas e primeiras páginas dos PDFs). Foram revisadas as telas nos temas claro e escuro, a 1440 e a 375 px, e as 10 páginas dos PDFs de referência.

| Item | Situação | Como |
|---|---|---|
| Ícones de um conjunto só, sem emoji | OK | 4 ícones Lucide novos (`download`, `file-spreadsheet`, `table`, `braces`) |
| Uma ação principal por tela | OK | O PDF é o botão cheio; os outros têm contorno |
| A cor não é o único indicador | OK | Células com o número; situação e risco escritos; estado da fila com texto e ícone |
| Contraste nos dois temas | OK | axe sem violações; as cores do PDF são as do design system (`test_cores_sao_as_do_design_system`) |
| Teclado e alvos de toque | OK | Botões de 44 px; download testado só com o teclado |
| Sem rolagem horizontal | OK | 375 a 1440 px |
| Retorno em operação demorada | OK | Página da fila se atualiza sozinha e avisa quando fica pronto ou falha |

## Verificações executadas
| Verificação | Resultado |
|---|---|
| pytest (todos, em grupos simultâneos) | **808 testes** passaram, 3 pulados (as rotinas de capturas); cobertura 100% (linhas e desvios) |
| ruff, formatação, bandit | OK |
| pip-audit | Nenhuma vulnerabilidade nova (1 exceção antiga e justificada, do Pillow) |
| `makemigrations --check` | Nenhuma mudança pendente |
| `check --deploy` | Só o aviso do HSTS, previsto para a E9 e a E10 |
| CI | Commit `7723f6b`, [run 52364959468](https://github.com/acacio18/projeto-2/actions/runs/52364959468): success, 808 testes, cobertura 100% numa execução só |
| Servidor de testes (Render) | Deploy do mesmo commit no ar; `/healthz` 200, e as páginas de exportação pedem login (302). A geração de arquivos com dados não foi conferida lá |

A cobertura de 100% junta a bateria completa (807 testes, com 2 desvios sem cobrir nos relatórios) e a repetição dos testes de relatórios depois do ajuste desses 2 desvios.

## Não verificado
- **Excel de verdade:** não há Excel nem LibreOffice nesta máquina. A planilha foi aberta e conferida só pelo openpyxl; a aparência precisa ser vista por uma pessoa.
- **PDF impresso em papel.**

## Próximo passo (aguarda autorização)
- **E8: API e documentação** (IDs 29, 12 e 28).
