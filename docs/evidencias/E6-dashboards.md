# Evidência — E6: dashboards (IDs 10, 19, 20, 21 e a tela do 22) — 28/12/2026

Autorizada pelo usuário em 28/12/2026 ("pode começar a etapa 6"). As origens dos números estão em `docs/design/formulas-e-indicadores.md` (seção "Painéis"), e as decisões, em `docs/planejamento/14-decisoes-pendencias.md` ("Decisões da E6").

## O que foi feito

### Painel inicial por perfil (ID 10, `/painel/`)
- **Todos:**
  - **"O que pede atenção"** (para quem tem diários ou alertas), do mais urgente ao menos urgente: leituras que falharam (30 dias), notas aguardando a sua confirmação, alertas do Art. 64 e estudantes em risco alto ou crítico. Cada item tem um rótulo escrito e um link para a ação;
  - escolha do ano letivo e o carimbo "Notas confirmadas até…";
  - quando há boletim na fila, a página avisa e se recarrega sozinha quando a leitura termina (`/painel/em-andamento/`, mesmo mecanismo da E3).
- **Professor:** cartões dos seus diários do ano, com a média, os estudantes em risco e o alerta do Art. 64.
- **Coordenação:** os cartões dos próprios diários (se tiver) e a tabela das turmas dos cursos que coordena, com as disciplinas com notas, os alertas e os estudantes em risco.
- **Administração:** as turmas de todos os cursos e o "Uso e funcionamento do sistema":
  - usuários ativos, convites pendentes e acessos em 30 dias;
  - boletins enviados, confirmados, com falha, aguardando e na fila;
  - saúde do banco e do Tesseract, tarefas na fila e com erro.

### Painel da turma (ID 21, `/turmas/<id>/`)
- **Indicadores:** estudantes, disciplinas com notas, alertas do Art. 64, estudantes com alguma média abaixo de 70 e estudantes em risco.
- **Disciplinas:** gráfico de barras ordenadas da média de cada disciplina, com a linha de 70, e o resumo de cada diário (corte, % com 70 ou mais, alerta).
- **Mapa estudante × disciplina:**
  - a média de cada um em cada disciplina, com a cor da faixa de desempenho e o número escrito;
  - quantas médias estão abaixo de 70;
  - a **situação do ano** pelas regras dos Arts. 89 e 92 a 94.

  Primeiro aparece quem precisa de mais atenção.
- **Escopo:** o professor vê só os próprios diários da turma, e a tela avisa que a situação do ano considera só essas disciplinas.

### Painel do estudante (ID 20, `/estudantes/<matrícula>/`)
- **Por ano letivo:**
  - média das disciplinas, quantas estão abaixo de 70 e a situação do ano (estimativa);
  - **por disciplina:** notas dos bimestres coloridas pela faixa, média, situação projetada com motivo e artigo, frequência (com o alerta de faltas), risco com a projeção e a posição relativa ("à frente de X% da turma", **sem nomes de colegas**);
  - gráfico da evolução do estudante por bimestre ao lado da média das turmas, e barras com a média em cada disciplina;
  - sugestões de acompanhamento juntando as disciplinas ("Em: Matemática III, …"), com o fundamento.
- **Mais de um ano:** gráfico de evolução ano a ano.
- **Foto:** aparece só para quem `escopo.pode_ver_foto` permite (LGPD).
- **Acesso:** pelo nome do estudante em qualquer tabela do diário e no mapa da turma.

### Gráficos do diário (ID 21, aba "Análise e indicadores")
- **Gráficos:**
  - histograma da média;
  - faixas de desempenho em barra segmentada;
  - evolução da média e da mediana por bimestre;
  - boxplot de cada etapa;
  - **ranking da turma** (ID 22): barras ordenadas, posição densa e links para o painel de cada estudante.
- **Filtro de risco:** na aba "Riscos e recomendações", cada nível vira um filtro da lista ("Mostrar todos" desfaz).

### Histórico do diário (ID 19, `/diarios/<id>/historico/`)
- **Linha do tempo** de envios e versões: quem enviou, quem confirmou, o corte e o método de leitura.
- **"O que mudou entre versões":** escolha de duas versões (padrão: a vigente contra a anterior). Por estudante, mostra cada nota e falta que mudou, a MD, a AF, a MFD, o total de faltas, a situação no SUAP e quem entrou ou saiu.
- **"A mesma disciplina em outros anos":** a média de cada diário visível, em barras.

### Filtros
- **Lista de diários:** filtros de **turma**, **disciplina** e **bimestre** (o corte da versão vigente), além dos que já havia. As opções vêm só do escopo de quem filtra.
- **Notas vigentes:** a coluna mostra "versão N · até o Kº bim.", e a turma virou link para o painel da turma.

## Decisões e desvios
| Assunto | Decisão |
|---|---|
| Chart.js (plano) | Gráficos em **SVG gerado no servidor**: funcionam sem JavaScript, dispensam exceção na CSP da E9, cada um tem a tabela "Ver os números do gráfico" e dica nativa em cada marca, e o HTML é testável. |
| HTMX (plano) | Formulários GET com botão. Enviar o filtro sozinho ao trocar o `<select>` foi feito e **desfeito**: fere a WCAG 3.2.2, porque no Windows as setas do teclado num `<select>` fechado disparam a troca a cada opção. |
| Rosca das faixas (plano) | **Barra segmentada**, pela recomendação da skill UI/UX Pro Max (pizza e rosca são difíceis para acessibilidade). |
| Cores dos gráficos | Paleta própria derivada das cores do IF, validada pelo método da skill de visualização (faixa de luminosidade, croma, ΔE para protanopia e deuteranopia, ΔE em visão normal, contraste) nos dois temas. O validador da skill é em JavaScript e o ambiente não tem Node, então ele foi portado para `tests/apoio/paleta.py`. |
| Posição do estudante | Só o percentual ("à frente de X%"). O ranking denso (por exemplo "11º") ao lado de "à frente de 14%" parecia contraditório, porque os empates acima ocupam um lugar só. |
| Média do estudante no ano | Média simples das disciplinas visíveis, mostrada só como apoio visual, sem valor normativo. A situação do ano segue o Regimento. |

## Defeitos encontrados e corrigidos
1. **Contraste antigo (E2), achado pelo axe:** o link da versão aberta na lista de versões do diário tinha 4,42:1 (verde sobre o fundo alternativo, abaixo de 4,5:1). Agora usa a cor do texto, e a borda verde continua marcando a versão.
2. **Consultas repetidas:** cada diário recarregava os ~20 parâmetros do Regimento um a um (121 consultas na turma). `parametros.carregar` passou a usar uma consulta só, e a página caiu para **26 consultas**. Isso importa no Render, onde o banco fica longe do servidor.
3. **Revisão das capturas:**
   - no celular, a tabela do estudante crescia com o conteúdo e escondia as notas; agora fica na largura da tela e as explicações descem de linha;
   - na legenda das faixas, a classe `.nota` (com margem) desalinhava os números; agora é uma grade com as colunas alinhadas;
   - os rótulos do eixo Y ficaram centrados nas linhas de grade;
   - nos cartões dos diários, o número do rótulo de duas linhas ficava desalinhado;
   - as etiquetas da lista de atenção esticavam;
   - a legenda da tabela "Resumo de cada diário" aparecia no meio da tabela;
   - o título do ano ficava colado no texto;
   - no painel do administrador, os números dos usuários quebravam a linha, e "Seus diários" aparecia vazio para quem não dá aula.
4. **Segunda revisão das capturas, depois da primeira bateria verde:**
   - **escala dos eixos errada:** no histograma, o "80" caía em 77% da largura; no boxplot, o desenho e o eixo tinham larguras diferentes, e a mediana 70 parecia 66. Agora coincidem, e `test_numeros_do_eixo_ficam_na_escala_do_desenho` mede isso no navegador;
   - **CSS órfão:** um `}` sobrando anulava a regra da lista "O que pede atenção" (itens recuados e colados). `test_css_sem_bloco_orfao` passa a barrar esse erro;
   - a coordenação e a administração sem diários próprios viam "Nada pendente" ao lado de uma turma com alertas; a seção agora só aparece para quem tem diários ou alertas;
   - no celular, o nome do estudante fica parado no mapa da turma, e as mudanças do histórico ficam alinhadas à esquerda.
5. **Texto com número fixo:** o alerta "mais de 30% abaixo de 70" do painel virou "alerta de Conselho de Classe em …". Os limites são parâmetros e não podem ficar escritos na tela.
6. **Cabeçalhos truncados no mapa da turma:** o leitor de tela agora ouve o nome completo da disciplina.

## Critérios de aceitação da E6 (plano, 07-tarefas-por-etapa)
| Critério | Resultado | Prova |
|---|---|---|
| Cada perfil vê só o seu escopo | OK | `test_turma_fora_do_escopo_responde_404`, `test_estudante_fora_do_escopo_responde_404`, `test_historico_fora_do_escopo_responde_404`, `test_turma_para_o_professor_so_tem_os_diarios_dele`, `test_estudante_para_o_professor_so_tem_as_disciplinas_dele`, `test_painel_do_professor_mostra_os_seus_diarios_e_os_alertas`, `test_em_andamento_conta_so_o_que_a_pessoa_ve`, `test_lista_de_diarios_filtra_por_turma_disciplina_e_bimestre` (filtro só oferece turmas visíveis) |
| Valores iguais aos da E4 | OK | `test_turma_para_a_coordenacao_tem_todas_as_disciplinas_e_os_numeros_do_snapshot` (média de cada disciplina = média da coluna MD do snapshot), `test_estudante_mostra_as_disciplinas_visiveis_e_a_posicao_sem_nomes_dos_colegas` (notas e situação = snapshot), `test_painel_do_professor_mostra_os_seus_diarios_e_os_alertas` (alertas = snapshot) |
| Atualiza após a importação | OK | `test_em_andamento_conta_so_o_que_a_pessoa_ve` (JSON e `data-acompanhar` no painel); o `acompanhar.js` recarrega a página quando a fila esvazia |
| Turma com 45 estudantes em menos de 2 s | OK | `test_turma_com_45_estudantes_abre_em_menos_de_2_segundos`: **0,14 s** calculando os indicadores, **0,05 s** com o snapshot, 26 consultas (4 disciplinas × 45 estudantes, máquina local) |
| Sem nomes de colegas no painel do estudante | OK | `test_estudante_mostra_as_disciplinas_visiveis_e_a_posicao_sem_nomes_dos_colegas` procura o nome de cada colega no HTML |
| Diferença entre versões | OK | `test_historico_compara_a_vigente_com_a_anterior`, `test_historico_mostra_quem_entrou_e_quem_saiu` |
| Playwright nos fluxos principais | OK | `test_coordenacao_vai_do_painel_ao_historico` (painel → turma → estudante → diário → histórico), `test_professor_filtra_os_riscos_e_abre_os_numeros_do_grafico` (filtro por nível e tabela do gráfico pelo teclado) |
| Acessibilidade básica (axe) | OK | `test_paineis_sem_violacoes_de_acessibilidade[light/dark]`: axe-core 4.14 (WCAG 2.0/2.1 A e AA) sem violações em 7 páginas, nos dois temas |

## Pre-Delivery Checklist da skill (telas novas)
Capturas em `docs/evidencias/E6-telas/`: painel do professor, da coordenação e do administrador; turma; estudante; gráficos do diário; e histórico. Cada tela foi capturada a 1440 px nos temas claro e escuro e a 375 px, e as imagens foram revisadas uma a uma. Os defeitos achados estão nos itens 3 e 4 acima.

| Item | Situação | Como |
|---|---|---|
| Ícones de um conjunto só, sem emoji | OK | Só ícones Lucide já existentes |
| A cor não é o único indicador | OK | Células coloridas sempre com o número; faixas com nome e intervalo na legenda; etiquetas de risco e situação com texto e ícone; a série do estudante e a da turma também têm legenda |
| Contraste nos dois temas | OK | `test_contraste.py` (novos pares: informação e células de faixa), `test_paleta_graficos.py` (séries e faixas) e o axe |
| Tipo de gráfico adequado ao dado | OK | Pela skill (domínio de gráficos): distribuição → histograma e boxplot; comparação → barras ordenadas com valor; evolução → linha; partes do todo → barra segmentada |
| Escala fiel ao dado | OK | `test_numeros_do_eixo_ficam_na_escala_do_desenho`, a 375 e a 1440 px |
| Gráficos acessíveis | OK | `role="img"` com descrição; tabela com os mesmos números em cada gráfico; dica em cada marca; cores forçadas (alto contraste do Windows) tratadas no CSS |
| Sem rolagem horizontal de 375 a 1440 px | OK | `test_paineis_sem_rolagem_horizontal` (7 páginas × 4 larguras) |
| Teclado | OK | Tudo é link, botão ou `<details>`; o teste abre a tabela do gráfico com Enter |
| Movimento | OK | Sem animações novas; capturas com `reduced_motion` |
| Tabelas no celular | OK | Painel do estudante em cartões; mapa da turma rola dentro do quadro, com o nome do estudante parado |

## Verificações executadas
| Verificação | Resultado |
|---|---|
| `test.ps1` (ruff, formatação, bandit, pytest com cobertura, pip-audit) | 5 etapas OK; **732 passed, 2 skipped** (as rotinas de capturas); cobertura **100%** (4202 linhas, 948 desvios) |
| `makemigrations --check` | Nenhuma mudança pendente (a E6 não tem migração) |
| CI (commit `0a4ca1f`) | [run 52331209242](https://github.com/acacio18/projeto-2/actions/runs/52331209242): success, 732 testes, cobertura 100% |
| Servidor de testes (Render) | Deploy do mesmo commit no ar; `/healthz` 200 e `/painel/` pede login (302). As telas com dados não foram conferidas lá |
| pip-audit | Nenhuma vulnerabilidade nova; `axe-playwright-python` 0.1.10 entrou só nas dependências de desenvolvimento |

## Pendências
- **Exportar os painéis** (PDF ou planilha) fica para a E7, como o plano prevê.
- **Desempenho no Render:** o tempo medido é o local. No servidor de testes, o banco fica em outra região, e cada consulta custa mais. Com 26 consultas por página, a turma deve abrir em menos de 2 s, mas vale conferir quando houver dados lá.

## Próximo passo (aguarda autorização)
- **E7: relatórios e exportações** (IDs 11, 30, 31 e 32): relatórios em PDF, Excel, CSV e JSON por diário, turma e estudante.
