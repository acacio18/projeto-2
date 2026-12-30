> Parte do Planejamento SUAP V2. Índice: [README.md](README.md)

# 14. Decisões sobre as pendências PRC-01, PRC-02, PRC-03 e PRC-05 (25/10/2026)

O usuário pediu que estas quatro pendências fossem resolvidas com base nas informações oficiais do IFPB.

**Limitação da pesquisa.** Em 25/10/2026 os servidores `ifpb.edu.br` e `estudante.ifpb.edu.br` recusaram conexão (ECONNREFUSED/HTTP 502). Por isso, os trechos das versões **2014** e **2024** abaixo vêm dos resultados de busca que indexam esses documentos oficiais, e não de uma leitura direta. O texto de 2024 foi conferido no PDF fornecido pelo usuário (`Regimento_didatico_-_integrado_-_2024.pdf`). A busca indica que o Regimento vigente foi aprovado pela **Resolução 44/2024-CONSUPER**. A Resolução 153/2017-CS (Regulamento do Conselho de Classe) não pôde ser aberta.

## PRC-01 — Arredondamento de médias → **RESOLVIDA por evidência do SUAP (a confirmar com mais boletins)**

> **Atualizada em 14/11/2026:** o sistema não arredonda por conta própria; o item 3 abaixo foi substituído (ver "Decisões do usuário em 14/11/2026").

- **Normas:** nem o Regimento 2024, nem a versão 2014, nem os manuais do estudante encontrados definem o arredondamento das médias escolares. A única regra de arredondamento encontrada em documento do IFPB (Edital 146/2025, processo seletivo) trata de outro assunto e não se aplica.
- **Evidência empírica (boletim oficial do SUAP, `exemplo_boletins.pdf`, diário 70764):** recalculando MD = (N1+N2+N3+N4)/4 para os 29 alunos ativos:
  - **meio para o par** (*round half to even*): **29/29** acertos;
  - meio para cima: 28/29 (falha em 82,5 → o SUAP registrou **82**, não 83).
  - Outros casos de x,5: 87,5 → 88; 79,5 → 80 (coerentes com as duas hipóteses).
  - `% Freq.` = (aulas ministradas − faltas)/aulas ministradas: 97,5% → **98%** (coerente com meio para o par).
  - MFD = (6·MD + 4·NAF)/10 confere nos 3 casos com AF (68, 51, 71). No caso de Diego, 50,6 ou 50,75 → **51**, nas duas hipóteses.
- **Decisão adotada:**
  1. Os valores **MD, NAF, MFD, T. Faltas e % Freq. lidos do boletim são os valores oficiais**. O sistema não os substitui por cálculo próprio.
  2. O recálculo interno serve só para **conferência de qualidade**. Ele usa `Decimal` com arredondamento *meio para o par* para inteiro; divergência gera **aviso** na importação (não bloqueia).
  3. Nas projeções (ID 25), a comparação com os limiares (70, 40, 50) usa a média **arredondada da mesma forma que o SUAP**, e a interface mostra também o valor exato.
  4. **Confirmação pendente:** a hipótese "meio para o par" se apoia em um único caso discriminante (82,5). Ela deve ser revalidada com mais boletins. A regra fica parametrizada (`ARREDONDAMENTO_MEDIA = HALF_EVEN`) e com o selo "confirmada por evidência, não por norma".

## PRC-02 — Média Anual exatamente 40 → **RESOLVIDA: MA = 40 tem direito à Avaliação Final, com AF mínima 65**

- O Regimento 2024 (Art. 89 caput) exige MA "inferior a 70 e superior a 40", e o §1 trata de MA "inferior a 40". O valor 40 fica sem cobertura literal.
- O **Regimento dos Cursos Técnicos Integrados de 2014** (versão anterior, oficial) dizia: "Submeter-se-á à Avaliação Final (AF) da disciplina o discente que apresentar frequência mínima de 75% da carga horária total prevista para o ano letivo e obtiver Média Anual (MA) inferior a 70 (setenta) e **igual ou superior a 40** (quarenta)".
- O **Anexo 01 do Regimento 2024** lista explicitamente **MA 40 → AF mínima 65**, coerente com MF = (6·40 + 4·65)/10 = 50.
- **Decisão adotada:** MA = 40 é tratada como elegível à AF pelo caput (sem consumir o limite de "até 3 componentes" do §1), com AF mínima 65. Fundamento: redação de 2014 + Anexo 01 de 2024. Selo: "interpretação documentada".

## PRC-03 — Frequência por componente ou global anual → **RESOLVIDA: a regra normativa é global anual; o indicador do boletim é por diário**

- **Regimento 2024:** Art. 88 (aprovação) e Art. 89 (AF): "75% … da **carga horária total prevista para o ano letivo**"; Art. 94 I (retenção): idem; Art. 77: limite de 25% de faltas "do total da carga horária estabelecida para o período letivo". A versão 2014 usa a mesma redação.
- **Contraste oficial:** o Regimento dos **Cursos Técnicos Subsequentes** fixa a frequência mínima de 75% **por componente curricular**. A diferença de redação entre as modalidades confirma que, no **integrado**, a apuração normativa é **global, sobre a carga horária total do ano letivo**.
- **O que o boletim traz:** `T. Faltas` e `% Freq.` **do diário** (por componente), com denominador nas aulas ministradas (ex.: 4 faltas em 80 aulas → 95%), e faltas por etapa (F).
- **Decisão adotada:**
  1. **Indicador por componente** (sempre disponível): o `% Freq.` do boletim, mais uma projeção de quantas faltas faltam para 25% no componente. É rotulado como **alerta precoce**, não como regra de retenção.
  2. **Frequência global anual** (regra RN-08/09/15): calculada somando faltas e aulas de **todos os diários da turma no ano**, quando todos estiverem importados. A interface mostra "cobertura: X de Y diários importados"; com cobertura incompleta, o sistema **não** emite situação baseada em frequência global.
  3. Faltas justificadas (Art. 94 §1) não aparecem no boletim: o sistema avisa que usa faltas brutas.

## PRC-05 — "Rendimento satisfatório" (Art. 64) → **ADOTADA INTERPRETAÇÃO: MB ≥ 70**

- O Regimento 2024 (Art. 64) e o de 2014 (artigo equivalente) usam "rendimento satisfatório nas avaliações bimestrais" **sem definir número**. Os regulamentos de Conselho de Classe encontrados (Guarabira; Resolução 153/2017-CS, não acessível) não trouxeram definição nos trechos obtidos.
- A âncora normativa mais próxima é o Art. 63: a recuperação bimestral é destinada a quem "não atingiu a média bimestral de 70 (setenta) pontos". Portanto, quem atinge 70 não precisa de recuperação, o que caracteriza rendimento satisfatório no bimestre.
- **Decisão adotada:** rendimento satisfatório no bimestre = **N da etapa ≥ 70**. Alerta do Art. 64 quando a proporção de alunos **ativos** (excluídos cancelados/transferidos) com N < 70 for **> 30%** (estritamente maior). Selo: "interpretação — validar com a coordenação pedagógica"; limiar parametrizado.

## Decisões do usuário em 14/11/2026 (início da E4)

**Regra geral:** nas questões de interpretação do Regimento, vale a leitura mais favorável ao estudante e coerente com o texto, sem esperar validação institucional. Os parâmetros que estavam "pendentes de confirmação" passaram a confirmados (migração `notas/0004`).

| Pendência | Decisão |
|---|---|
| PRC-01 (arredondamento) | O Regimento não define arredondamento, e o professor pode manter 69 sem arredondar. **O sistema não arredonda:** as contas são exatas (69,5 continua abaixo de 70), e os valores do boletim são os oficiais. O recálculo "meio para o par" continua só para conferir o boletim, e uma diferença gera aviso, sem bloquear. |
| PRC-02 (MA = 40) | Tem Avaliação Final, desde que a nota mínima seja alcançável. Com MA 40, a AF mínima é 65 (Anexo 01). **Observação:** a meta da AF é a **média final 50** (Art. 91), não 70. O sistema usa 50, como está no Regimento, e o usuário confirmou: em caso de diferença, vale o Regimento. |
| PRC-05 (rendimento satisfatório) | Nota da etapa ≥ 70, como proposto. |
| PRC-06 (faixas) | [0, 40), [40, 70), [70, 86) e [86, 100], como propostas. |
| PRC-07 (níveis de risco, E5) | Baseados na qualidade da nota. Exemplos dados pelo usuário: 100 ótimo; 80 bom; 70 "mais ou menos"; abaixo de 70 "algo está acontecendo"; 40 "indo mal"; 30 "péssimo". A E5 transforma isso em níveis com limiares parametrizados. |
| PRC-08 (boletins reais) | Considerada atendida pelos 28 boletins simulados no modelo do SUAP (`docs/referencias/boletins/simulados/`). Um boletim real do meio do ano ainda ajudaria a confirmar como o SUAP mostra MD e situação antes do 4º bimestre. |
| PRC-09 (matrícula) | Sempre 12 dígitos: é regra. |
| PRC-15 (recomendações, E5) | Criadas pelo projeto com base em conhecimento acadêmico atual, sem catálogo institucional. |
| Índice de recuperação (ID 24) | Como o boletim não traz a nota da recuperação bimestral separada, o índice mede a recuperação entre bimestres (nota < 70 seguida de ≥ 70) e a recuperação na Avaliação Final (MF ≥ 50). Detalhes em `docs/design/formulas-e-indicadores.md`. |

## Decisões da E5 (14/12/2026)

- **PRC-07 (níveis de risco):** a escala do usuário virou o parâmetro `RISCO_LIMITES` = 30;40;70;80:
  - < 30: crítico;
  - [30, 40): alto;
  - [40, 70): moderado;
  - [70, 80): atenção;
  - ≥ 80: adequado.

  Frequência, queda de 15 pontos ou mais (`RISCO_QUEDA_PONTOS`, proposta do projeto), nota que falta e rendimento nulo só podem aumentar o nível.
- **PRC-15 (recomendações):** catálogo escrito pelo projeto, com fundamento em cada item (Regimento ou pesquisa educacional citada). As sugestões são sempre "sugestão".
- **Comparações:** grupos com menos de 5 alunos levam aviso (`COMPARACAO_N_MINIMO`). Não há teste de significância apresentado como conclusão.
- **Modelo estatístico (ID 25, camada b):** implementado e testado com dados sintéticos, mas **desligado por padrão** (`ANALYTICS_MODELO_ESTATISTICO`). Ele só aparece com histórico real de 2 anos ou mais e AUC ≥ 0,7 na validação temporal.

## Decisões da E6 (28/12/2026)

- **Gráficos em SVG desenhados no servidor, sem Chart.js:**
  - funcionam sem JavaScript;
  - não precisam de exceção na política de segurança (CSP) da E9;
  - cada um tem a tabela com os mesmos números ("Ver os números do gráfico") e dica nativa (`<title>`) em cada marca;
  - são testáveis no próprio HTML.

  O plano previa Chart.js; a troca não muda nenhum requisito.
- **Sem HTMX:** os filtros são formulários GET com botão. Enviar sozinho ao trocar a opção foi descartado, porque fere a WCAG 3.2.2: no Windows, as setas do teclado num `<select>` fechado disparam a troca a cada opção. A atualização automática quando um boletim termina de ser lido usa o `acompanhar.js` que já existia.
- **Faixas de desempenho em barra segmentada, e não em rosca:** a skill UI/UX Pro Max (domínio de gráficos) desaconselha pizza e rosca por acessibilidade. **Mantida pelo usuário em 29/12/2026** ("deixa como está").
- **Cores dos gráficos:** séries e faixas foram validadas pela regra da skill de visualização (luminosidade, croma, distância para daltonismo de protanopia e deuteranopia, contraste) nos dois temas, em `tests/paineis/test_paleta_graficos.py`.
- **Posição relativa do estudante:** só "à frente de X% da turma", sem nomes dos colegas e sem o número do ranking denso.
- **Parâmetros numa consulta só:** `parametros.carregar` passou a buscar todas as chaves de uma vez. Os painéis montam os parâmetros de cada diário, e o banco do servidor de testes (Neon, São Paulo) fica longe do Render (Virgínia).

## Decisões da E7 (28/12/2026)

- **Gráficos do PDF sem matplotlib:** são vetores do ReportLab, com a mesma geometria dos gráficos da tela (`apps/paineis/graficos.py`). O plano previa matplotlib; a troca não muda nenhum requisito e tira 8 pacotes do projeto.
- **Fila só para PDF grande:** acima de `RELATORIOS_LINHAS_NA_HORA` (400 linhas de notas, estudante × disciplina). O resto sai na hora.
- **Guarda curta (LGPD):** o arquivo gerado na fila é apagado depois de `RELATORIOS_VALIDADE_HORAS` (24 h). O que sai na hora não fica guardado no servidor.
- **Quem exporta (DIV-05):** cada pessoa exporta o que já vê nas telas. A coordenação exporta as turmas dos cursos que coordena.
- **Art. 72:** o arquivo diz quantos estudantes estão fora das comparações, sem identificar quem são, porque ele pode circular fora do sistema.
- **CSV com `;` e vírgula decimal:** é o que o Excel em português espera. O cabeçalho é fixo.
- **Versões:** no diário, exporta a versão vigente ou outra já confirmada. Notas ainda não confirmadas não viram relatório.

## Decisões da E8 (29/12/2026)

- **PRC-11 e DIV-08, o "Desenvolvedor" do ID 12:** é um cliente da API, não um perfil. O administrador cria a integração, que age **em nome de um usuário**: vale o escopo dele, limitado pelas permissões escolhidas. A coordenação do projeto ainda pode confirmar.
- **Sem renovação de token:** validade de 30 dias a 1 ano (padrão: 90 dias). Para trocar, cria-se outra integração e revoga-se a antiga.
- **A API não confirma nem descarta notas:** a conferência do boletim é do professor, na tela.
- **A API não exclui cadastros nem entrega fotos.**
- **Limite de requisições:** 120 por minuto, e 20 para envio de boletins e relatórios, por integração ou pessoa. O contador fica na memória do processo, porque hoje há um só processo web.
- **Leitura não vai para a auditoria:** só o que grava, gera ou baixa. A E9 decide se as consultas também entram.
- **Art. 72:** como nos relatórios, a API diz quantos estudantes estão fora das comparações, sem dizer quais.

## Decisões da E9 (29/12/2026)

- **Consultas não entram na auditoria:** nem abrir telas, nem ler pela API. Da API fica um evento por hora, por credencial e endereço. A instituição pode pedir o registro de consultas.
- **Guarda da auditoria (PRC-14):** o sistema guarda tudo até a instituição definir um prazo. O prazo mínimo aceito é de 180 dias, por referência ao Marco Civil da Internet (Lei 12.965/2014, Art. 15, 6 meses para registros de acesso).
- **Chave da auditoria separada** (`AUDITORIA_CHAVE`): trocar a `SECRET_KEY` não invalida a trilha.
- **Limite de login por IP alto (60 falhas em 15 minutos):** a rede do campus pode sair por um IP só. Ajustável no `.env`.
- **Parâmetro do Regimento por comando, sem tela:** a troca é rara e muda a situação de turmas inteiras. A vigência não pode começar no passado.
- **HSTS desligado por padrão** até o HTTPS definitivo da E10.
- **Exceção da CSP:** só a página `/api/` aceita estilo em linha, exigido pelo Swagger UI.

## Decisões da E10 (30/12/2026)

- **PRC-13 (servidor):** o servidor do sistema é o Render, com o banco no Neon. O usuário definiu ("no caso a gente colocou no render"). A instalação em Windows no IFPB, com serviços e proxy próprios, não foi feita; se a instituição pedir, o programa já roda em Windows e o `Dockerfile` serve para Linux.
- **Backup fora do servidor:** quem copia é o computador do responsável, pelo Agendador de Tarefas. O Render grátis não tem disco nem fica acordado, e mandar os dados para mais uma nuvem ampliaria a exposição. O preço: com o computador desligado não há backup, e por isso o site avisa depois de 3 dias.
- **Criptografia:** AES-256-GCM, com a chave só no computador e na cópia que o responsável guardar.
- **Retenção:** 7 dias, 4 semanas e 12 meses, como o plano propunha. A instituição ainda precisa validar (PRC-14).
- **Alertas por e-mail** aos administradores, pelo mesmo caminho dos convites, sem serviço de monitoramento de terceiros.
- **HSTS de 1 ano** no Render.

## Carômetro e fotos dos estudantes (17/12/2026)

- **Pedido do usuário:** enviar o carômetro da turma (PDF padrão do SUAP) junto com os boletins e mostrar a foto do aluno ao clicar no nome.
- **Ligação:** a foto é ligada ao aluno pela matrícula.
- **Proteção:** as fotos são dados pessoais de adolescentes (LGPD, Art. 14). Ficam na mídia privada e só são entregues a quem vê algum diário do aluno, a quem enviou o carômetro ou ao administrador.
- **Uso com dados reais:** depende da orientação institucional (PRC-14).
- **Material de teste:** o carômetro simulado usa rostos desenhados pelo programa, e não fotos de pessoas reais ou personagens com direito autoral.

## Domínios de e-mail do cadastro → **CONFIRMADA pelo usuário em 11/11/2026**

- O cadastro aceita `@ifpb.edu.br` e `@academico.ifpb.edu.br`. Outros subdomínios (ex.: `@estudante.ifpb.edu.br`) continuam recusados.
- A lista fica em `CONTAS_DOMINIOS_EMAIL` (`config/settings/base.py`) e pode ser trocada pelo `.env` sem mudar o código.

## Fontes consultadas
- Regimento Didático dos Cursos Técnicos Integrados ao Ensino Médio (IFPB, 2024), PDF fornecido pelo usuário; versão online: https://www.ifpb.edu.br/pro-reitoria/pre/assuntos/regulamentos/regimento-didatico-cursos-tecnicos-integrados-ao-ensino-medio.pdf/@@download/file
- Regimento Didático Cursos Técnicos Integrados (IFPB, out/2014): https://www.ifpb.edu.br/pre/assuntos/regulamentos/Arquivos/regimento-didatico-dos-cursos-tecnicos-integrados.pdf
- Regimento Didático Cursos Técnicos Subsequentes (IFPB): https://www.ifpb.edu.br/pro-reitoria/pre/assuntos/regulamentos/regimento-didatico-cursos-tecnicos-subsequentes-ao-ensino-medio.pdf/@@download/file
- Regimento do Conselho de Classe — Cursos Técnicos Integrados (IFPB Guarabira): http://editor.ifpb.edu.br/campi/guarabira/arquivos/documentos/Regimento_do_Conselho_de_Classe.pdf
- Resolução nº 153/2017-CS (Conselho de Classe; não acessível em 25/10/2026): https://www.ifpb.edu.br/orgaoscolegiados/consuper/resolucoes/2017/resolucoes-aprovadas-pelo-colegiado/resolucao-no-153/view
- Regulamentos Institucionais (lista que indica a Resolução 44/2024): https://www.ifpb.edu.br/pre/assuntos/regulamentos
- Edital nº 146/2025 (arredondamento no processo seletivo; não aplicável): https://estudante.ifpb.edu.br/media/Edital_n%C2%BA_146-2025_-_Cursos_Integrados_PSCT_2026.docx_FNKSxLe.pdf
- Boletim de exemplo do SUAP: `C:\Users\Pichau\Downloads\exemplo_boletins.pdf` (ver [15-analise-boletim-exemplo.md](15-analise-boletim-exemplo.md))
