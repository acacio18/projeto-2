# Evidência — E5: learning analytics (IDs 8, 9, 25 e 26) — 14/12/2026

Autorizada pelo usuário em 14/12/2026 ("pode começar a etapa 5"). Os critérios de risco seguem a escala dada pelo usuário em 14/11/2026. As fórmulas estão em `docs/design/formulas-e-indicadores.md` (seção "Learning analytics"), e as decisões, em `docs/planejamento/14-decisoes-pendencias.md`.

## O que foi feito

### Núcleo puro (`dominio/analise`, sem Django)
- **`risco` (ID 8):** nível pela qualidade da nota, na escala do usuário:

  | Nota | Nível |
  |---|---|
  | ≥ 80 | Adequado |
  | 70 a 79 | Atenção |
  | 40 a 69 | Risco moderado |
  | 30 a 39 | Risco alto |
  | < 30 | Risco crítico |

  Vale a pior faixa entre a média de referência e a última nota. Alguns fatores só podem **aumentar** o nível, sempre com o motivo e, quando há, o artigo:
  - faltas acima do limite (Arts. 77, 94 I e 95) ou acima da metade do permitido;
  - rendimento nulo (Art. 95);
  - queda de 15 pontos ou mais entre bimestres;
  - etapa sem nota (Arts. 59 a 61).
- **`projecao` (ID 25, camada a):**
  - a média necessária nos bimestres restantes para a média anual 70, com a conta à mostra;
  - os três casos: "já garantida", "alcançável" (diz se o ritmo atual basta e, se não, de quanto precisaria na AF) e "depende da Avaliação Final" (média máxima possível e AF necessária, ou Conselho de Classe quando nem 100 basta);
  - uma etapa sem nota conta como restante, porque pode ser reposta.
- **`recomendacoes` (ID 26):**
  - catálogo de 14 sugestões (10 para o estudante, 4 para a turma), cada uma com fundamento: no Regimento (Arts. 59 a 64, 88 a 92 e 95, Anexo 01) ou na pesquisa educacional (Black e Wiliam, 1998; Hattie e Timperley, 2007; Roediger e Karpicke, 2006; Dunlosky et al., 2013; Topping, 2005);
  - regras de disparo em ordem de urgência. Sempre "sugestão".
- **`comparacao` (ID 9):** indicadores lado a lado, diferença de cada média para a média do conjunto, aviso para grupos com menos de 5 alunos e para cortes diferentes, sem teste de significância.
- **`modelo` (ID 25, camada b):**
  - regressão logística (mínimos quadrados reponderados, L2), AUC (Mann-Whitney), Brier, sensibilidade e especificidade;
  - validação temporal (treina nos anos antigos, testa no mais recente) com exigências mínimas: 2 anos, 30 alunos, os dois desfechos e AUC ≥ 0,7.

### Parâmetros
- Migração `notas/0005`:
  - `RISCO_LIMITES` = 30;40;70;80, a escala do usuário;
  - `RISCO_QUEDA_PONTOS` = 15, proposta ajustável;
  - `COMPARACAO_N_MINIMO` = 5, proposta ajustável.
- `ANALYTICS_MODELO_ESTATISTICO` no `.env`: o modelo vem **desligado**.

### Tela
- **Terceira aba do diário, "Riscos e recomendações":**
  - contagem de estudantes por nível e sugestões para a turma;
  - tabela "Estudantes que pedem atenção", do maior para o menor risco, com os motivos, o que falta para chegar a 70 (ou a situação, com o ano completo) e as 3 sugestões mais urgentes;
  - os estudantes em nível adequado ficam recolhidos;
  - uma legenda com o texto e o fundamento de cada sugestão usada, e as referências bibliográficas.
- **Comparações** (`/diarios/comparar/`, botão "Comparar diários" na lista e atalhos "Comparar com" na aba de análise):
  - escolha livre ou atalhos (outras disciplinas da turma, outras turmas da disciplina, outros anos);
  - tabela lado a lado com boxplot em SVG (caixa Q1–Q3, mediana, extremos e linha em 70);
  - evolução das médias por bimestre;
  - avisos de grupo pequeno, de cortes diferentes e dos diários sem notas vigentes;
  - sempre pela versão vigente e dentro do escopo de quem pede.
- **Modelo, se ligado e validado:** aviso "Modelo estatístico (experimental)" com a AUC e os anos usados, e a "chance estimada de ficar abaixo de 70" ao lado do nome de cada estudante.

## Decisões e desvios
| Assunto | Decisão |
|---|---|
| Níveis de risco do plano (crítico = MA projetada < 40…) | Substituídos pela escala do usuário (qualidade da nota), com os mesmos fatores agravantes do plano (frequência, rendimento nulo, queda). |
| Catálogo de recomendações como tabela no banco (`CatalogoRecomendacao`) | Ficou no código (`dominio/analise/recomendacoes.py`): versionado, revisável e testado. Mudar um texto é editar o arquivo. |
| Sugestões por estudante | A tela mostra as 3 mais urgentes. Com todas, as linhas ficavam com até 6 itens e a tela poluída. |
| Modelo estatístico | Implementado e validado com dados sintéticos, mas **desligado**: os boletins de anos anteriores ainda não existem. Mesmo ligado, só aparece se passar na validação temporal. |
| Comparações por "anos" | Usam a mesma disciplina (mesmo código) em anos diferentes, pela versão vigente de cada diário. |
| Boxplot | SVG no próprio HTML (sem JavaScript nem biblioteca), com descrição textual para leitor de tela. Os gráficos completos ficam para a E6. |

## Defeitos encontrados e corrigidos
1. **Referências erradas nos meus testes:** MA 65 exige 28 na AF, e não 44; com MA 23,33 ainda dá para passar com 90 na AF. O código estava certo e os testes foram corrigidos.
2. **Texto "no(s) 2 bimestres":** virou "nos 2 bimestres restantes" ou "no bimestre restante".
3. **Revisão das capturas:**
   - linhas com até 6 sugestões passaram a mostrar as 3 mais urgentes;
   - "77,50" virou "77,5" (sem zero sobrando);
   - o boxplot estava pequeno;
   - no celular, o nome longo do diário escondia os números na tabela de evolução e agora quebra a linha.
4. **Dependências:** o pip-audit acusou CVEs novas no `filelock` 4.2.4 e no Django 5.2.18. Foram atualizados para `filelock` 4.6.1 e Django 5.2.20 (mesma série LTS); a auditoria ficou limpa e a suíte toda passou de novo.

## Critérios de aceitação da E5 (plano, 07-tarefas-por-etapa)
| Critério | Resultado | Prova |
|---|---|---|
| Casos de cada nível de risco | OK | `test_nivel_pela_qualidade_da_nota` (10 limites, de 0 a 100), `test_risco_pela_media_e_pela_ultima_nota`, `test_queda_brusca_sobe_para_atencao` (15 sobe, 14 não), `test_nota_que_falta_rendimento_nulo_e_faltas` |
| Motivos corretos | OK | os mesmos testes conferem o texto, o tipo e o fundamento de cada motivo |
| Projeção bate com o cálculo manual | OK | `test_projecao_alcancavel_com_a_conta_a_mostra` ((280 − 130)/2 = 75; máxima 82,5; AF 28), `test_projecao_garantida_no_ritmo_e_dependente_da_af`, `test_projecao_sem_notas_ou_ano_completo` |
| Comparação com n pequeno exibe aviso | OK | `test_comparacao_lado_a_lado_com_aviso_de_grupo_pequeno`, `test_um_diario_so_grupo_pequeno_e_diario_sem_notas` |
| Recomendações só disparam nas condições | OK | `test_recomendacoes_so_disparam_nas_condicoes`, `test_recomendacoes_de_situacao_frequencia_e_nota_ausente`, `test_recomendacoes_para_a_turma` (inclusive "4 casos não bastam") |
| Modelo opcional com dados sintéticos | OK | `test_modelo_aprende_com_dados_sinteticos_e_e_validado_no_ano_mais_recente` (AUC ≥ 0,9 no ano de teste), `test_modelo_so_aparece_com_historico_suficiente_e_qualidade` (1 ano, poucos exemplos, um desfecho, dados sem relação), `test_ligado_treina_com_anos_anteriores_e_estima_a_chance` |
| Cada saída reproduzível e explicada | OK | Tudo sai do snapshot da versão (`VERSAO_DO_CALCULO` 3), com motivo e fundamento; o domínio é puro e determinístico |
| Nenhuma saída sem rótulo de estimativa | OK | As abas e a comparação dizem "estimativas de apoio" e "sugestão"; `test_aba_de_riscos_na_tela` confere "a decisão pedagógica é sua" |
| Escopo | OK | `test_escolha_livre_e_escopo`: o diário alheio fica fora mesmo pedido pelo id, e um atalho com base alheia responde 404 |

## Pre-Delivery Checklist da skill (telas novas)
Capturas em `docs/evidencias/E5-telas/`: aba de riscos de Matemática III até o 2º bimestre com notas faltando, e comparação Análise e Projeto × Matemática III. Cada tela foi capturada a 1440 px nos temas claro e escuro e a 375 px, e as imagens foram revisadas uma a uma.

| Item | Situação | Como |
|---|---|---|
| Ícones de um conjunto só, sem emoji | OK | Só ícones Lucide já existentes |
| A cor não é o único indicador | OK | Níveis de risco com etiqueta de texto e ícone diferentes (círculo, triângulo, informação, visto); boxplot com descrição textual (`aria-label` e `title`) |
| Contraste nos dois temas | OK | Tokens existentes; `test_contraste.py` verde |
| Sem rolagem horizontal de 375 a 1440 px | OK | `test_telas_da_e2_sem_rolagem_horizontal` inclui a aba de riscos, a comparação e o atalho |
| Conteúdo longo sob controle | OK | Estudantes adequados recolhidos em `<details>`; 3 sugestões por linha; legenda única |
| Tabelas no celular | OK | Riscos e comparação viram cartões; a evolução rola dentro do quadro com o nome do diário quebrando linha |
| Teclado e leitor de tela | OK | Abas e atalhos são links; escolha dos diários com `fieldset`, `legend` e `label` clicável; tabelas com `caption` |

## Verificações executadas
| Verificação | Resultado |
|---|---|
| `test.ps1` (ruff, formatação, bandit, pytest com cobertura, pip-audit) | 5 etapas OK; **639 passed, 1 skipped** (a rotina de capturas); cobertura **100%** (3449 linhas, 776 desvios) |
| `makemigrations --check` | Nenhuma mudança pendente |
| CI (commit `9e3e8c3`) | [run 49442003633](https://github.com/acacio18/projeto-2/actions/runs/49442003633): success, 639 testes, cobertura 100% |
| pip-audit | Nenhuma vulnerabilidade conhecida, depois de atualizar o `filelock` e o Django |

## Pendências
- **Modelo estatístico:** fica desligado até existirem boletins completos de pelo menos 2 anos anteriores do mesmo curso. Depois, basta ligar `ANALYTICS_MODELO_ESTATISTICO`; o próprio sistema decide se ele tem qualidade para aparecer.
- **Textos e limites:** os textos das recomendações e os limites propostos pelo projeto (queda de 15 pontos, grupo mínimo de 5) podem ser ajustados quando o usuário quiser.

## Próximo passo (aguarda autorização)
- **E6: dashboards** (IDs 10, 19, 20 e 21):
  - painéis por perfil com gráficos (histograma, barras, rosca e boxplot);
  - painel do aluno, com notas, frequência, situação e recomendações;
  - painel da turma;
  - histórico de versões e evolução ano a ano.
