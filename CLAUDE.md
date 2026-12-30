# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Estado do projeto

SUAP V2: sistema web para professores e coordenadores do IFPB (cursos técnicos integrados ao ensino médio). Ele importa o PDF "Boletim de Notas do Diário" exportado pelo SUAP, guarda o histórico, calcula estatísticas e aplica as regras do Regimento Didático. Também mostra alunos em risco, comparações, projeções e recomendações, gera relatórios (PDF/Excel/CSV/JSON) e expõe uma API REST.

A **Etapa 0 (E0) está concluída** (tarefas 1 a 8): programas instalados, repositório e banco, esqueleto Django com `/healthz`, ferramentas de qualidade com os primeiros testes, scripts PowerShell, fixtures de boletim e CI no GitHub Actions. A **E1 está concluída**: design system aprovado, login, perfis, política de escopo, cadastro de usuários com convite por e-mail, auditoria e telas. A evidência está em `docs/evidencias/E1-infraestrutura-e-acesso.md`. A **E2 está concluída**: cadastros, versões das notas, escopo de diários e telas (evidência em `docs/evidencias/E2-modelo-de-dados-e-cadastros.md`). A **E3 está tecnicamente concluída**: envio, leitor (texto e OCR), validação, fila, lote e telas (evidência em `docs/evidencias/E3-importacao-de-boletins.md`; acurácia em `E3-acuracia-leitor.md`). Os 28 boletins simulados foram aceitos pelo usuário no lugar dos reais (PRC-08). A **E4 está concluída**: regras do Regimento e estatística em `dominio/`, indicadores por versão e tela no diário (evidência em `docs/evidencias/E4-regras-e-estatisticas.md`; fórmulas em `docs/design/formulas-e-indicadores.md`). A **E5 está concluída**: risco, projeção, recomendações, comparações e modelo estatístico opcional (evidência em `docs/evidencias/E5-learning-analytics.md`). A **E6 está concluída**: painéis por perfil, da turma, do estudante, histórico de versões e gráficos (evidência em `docs/evidencias/E6-dashboards.md`). A **E7 está concluída**: relatórios em PDF, Excel, CSV e JSON do diário, da turma e do estudante (evidência em `docs/evidencias/E7-relatorios-e-exportacoes.md`). A **E8 está concluída**: API REST em `/api/v1/`, integrações com token e documentação OpenAPI com Swagger UI (evidência em `docs/evidencias/E8-api-e-documentacao.md`; guia em `docs/design/api.md`). A **E9 está concluída**: tela de auditoria, trilha assinada, limites, CSP e guarda de dados (evidência em `docs/evidencias/E9-seguranca-e-auditoria.md`; guia em `docs/design/seguranca.md`). A **E10 está tecnicamente concluída**: backup criptografado com teste de restauração, monitoramento com alertas, varredura ZAP, guia de operação e Ajuda (evidência em `docs/evidencias/E10-producao.md`); falta a homologação com professores (`docs/homologacao/README.md`). O planejamento aprovado está em `docs/planejamento/` (comece pelo `README.md`; a matriz dos 32 requisitos fica em `08-matriz-rastreabilidade.md`). As evidências de cada etapa vão em `docs/evidencias/`.

## Regras de trabalho definidas pelo usuário (obrigatórias)

- **Pedir autorização explícita antes de iniciar cada próximo passo** (cada etapa ou tarefa do plano, e sempre antes de escrever código do programa). Seguir a ordem das etapas E0→E10 do plano.
- **Código novo, do zero.** Os repositórios `phmferreira/projectMaths` e `phmferreira/leitordeboletim` e o TCC são do protótipo: servem só para entender os boletins. Nunca copiar nem adaptar o código deles.
- **UI/UX:** toda tela e todo artefato visual seguem a skill **UI/UX Pro Max**, descompactada em `.claude/skills/ui-ux-pro-max/`. Ela fica idêntica ao zip original em `.claude/skils/`, e por isso o ruff e o pre-commit a ignoram. Os scripts rodam com `python -E -s` (o `-I` impede o script de importar o próprio `core.py`). O design system está em `docs/design/design-system.md`, com as cores oficiais do IF e os contrastes. Aplique o Pre-Delivery Checklist da skill no aceite. Detalhes em `docs/planejamento/16-diretrizes-ui-ux.md`.
- Responder em português; salvar os artefatos dentro desta pasta.
- Não inventar regras institucionais. Regras sem base normativa ficam parametrizadas (lista PRC-01…18 em `docs/planejamento/04-regimento-regras-de-negocio.md`; as decisões já tomadas estão em `14-decisoes-pendencias.md`). Onde o Regimento é ambíguo, use a leitura mais favorável ao estudante e coerente com o texto, sem esperar confirmação institucional (decisão do usuário, 14/11/2026).

## Ambiente (Windows nativo, sem Docker/WSL)

Verificado em 25/10/2026: Git 2.56; Python 3.12.10 (`py -3.12`); PostgreSQL 16.15 como serviço `postgresql-x64-16`, porta 5432; Tesseract 5.4 em `C:\Program Files\Tesseract-OCR\` com os idiomas `eng`, `osd` e `por`. O shell é Windows PowerShell 5.1.

- **Banco da aplicação:** banco e usuário `suap_v2` em `localhost:5432` (o usuário tem CREATEDB para os testes).
- **Senhas:** só em `%USERPROFILE%\.suap_v2\` (`suap_v2_db_password.txt` e `postgres_superuser_password.txt`); nunca copiar para o repositório.
- **Repositório:** `git@github.com:acacio18/projeto-2.git` (público, branch `main`), acessado por deploy key com escrita (`~/.ssh/id_ed25519_suapv2`). Use o `git` normalmente: ele usa o próprio SSH; o OpenSSH do Windows (`System32`) não funciona com o GitHub.
- **Commits:** autor "Acácio <lab.nisa.programar@gmail.com>", configurado no repositório. Mensagens com acento: usar `git commit -F arquivo.txt` (UTF-8), porque o PowerShell 5.1 pode corromper acentos passados como argumento.

## Comandos (PowerShell, na raiz do projeto)

Scripts de uso diário. O Windows bloqueia `.ps1` por padrão, então chame-os com `-ExecutionPolicy Bypass`, que vale só para aquele comando:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\verificar-ambiente.ps1   # .venv, dependências, .env, PostgreSQL, Chromium, banco e Tesseract
powershell -ExecutionPolicy Bypass -File scripts\dev.ps1                  # verifica o ambiente e sobe o servidor e a fila (qcluster)
powershell -ExecutionPolicy Bypass -File scripts\test.ps1                 # ruff, bandit, pytest --cov, pip-audit (-Rapido: sem e2e, ocr, fila e pip-audit)
```

Os `.ps1` precisam ficar em **UTF-8 com BOM**: o PowerShell 5.1 lê arquivos sem BOM como ANSI e corrompe os acentos.

Comandos avulsos:

```powershell
.\.venv\Scripts\pip-compile requirements.in      # após editar dependências de execução
.\.venv\Scripts\pip-compile requirements-dev.in  # após editar dependências de desenvolvimento
.\.venv\Scripts\pip-sync requirements.txt requirements-dev.txt   # sincroniza o .venv
.\.venv\Scripts\python -m pytest                 # todos os testes (inclui e2e com Chromium)
.\.venv\Scripts\python -m pytest -m "not e2e and not ocr and not fila"   # rápido: sem navegador, OCR nem qcluster
.\.venv\Scripts\python -m pytest tests/ops/test_healthz.py::test_rejeita_metodos_diferentes_de_get   # um teste
.\.venv\Scripts\python -m pytest --cov           # com cobertura
.\.venv\Scripts\ruff check . ; .\.venv\Scripts\ruff format .
.\.venv\Scripts\bandit -c pyproject.toml -r apps config dominio manage.py
.\.venv\Scripts\pip-audit -r requirements.txt -r requirements-dev.txt
.\.venv\Scripts\pre-commit run --all-files       # o mesmo que roda em cada commit
.\.venv\Scripts\python manage.py check           # configurações de dev (padrão do manage.py)
$env:DJANGO_SETTINGS_MODULE='config.settings.prod'; .\.venv\Scripts\python manage.py check --deploy
.\.venv\Scripts\python manage.py runserver       # http://127.0.0.1:8000/healthz → 200 se banco e Tesseract/por OK
.\.venv\Scripts\python manage.py verificar_saude # mesmas verificações do /healthz no terminal (código 1 se falhar)
```

- **Saúde:** as verificações ficam em `apps/ops/saude.py`, e a view `/healthz`, o comando `verificar_saude` e os scripts usam esse módulo. Uma verificação nova entra em `saude.verificar()`.

- **Configuração:** fica em `.env` (fora do Git; modelo em `.env.example`). `manage.py` usa `config.settings.dev`; `wsgi.py` e `asgi.py` usam `config.settings.prod`; o pytest usa `config.settings.test` (definido no `pyproject.toml`).
- **Testes:** ficam em `tests/`, espelhando as apps (`tests/ops/…`). Os de navegador ficam em `tests/e2e/`, com o marcador `e2e`; o `conftest.py` dessa pasta liga `DJANGO_ALLOW_ASYNC_UNSAFE` por causa do Playwright síncrono. O banco de teste (`test_suap_v2`) é criado pelo usuário `suap_v2`, que tem CREATEDB.
- **Pre-commit:** roda ruff e bandit em cada commit. Um `# nosec` exige justificativa no próprio código.
- **Terminais antigos:** se não acharem `python`, `py` ou `git` (abertos antes da instalação), use os caminhos do `.venv` ou recarregue o PATH.
- **Banco:** depois de puxar mudanças, rode `.\.venv\Scripts\python manage.py migrate`. O usuário é `contas.Usuario`, com login pelo e-mail institucional e perfil PROFESSOR, COORDENADOR ou ADMIN. O primeiro administrador é criado com `manage.py createsuperuser`. A tabela de auditoria tem um gatilho no PostgreSQL que barra `UPDATE` e `DELETE` (migração `auditoria/0002`).
- **Contas (E1):**
  - regras de acesso só em `apps/contas/escopo.py`;
  - casos de uso do cadastro em `apps/contas/servicos.py`, porque as views só chamam os serviços;
  - auditoria pelo `apps/auditoria/registro.registrar()`; login, logout, falha e bloqueio são gravados por sinais em `apps/auditoria/sinais.py`;
  - bloqueio por tentativas pelo django-axes, por conta e não por IP (justificativa em `config/settings/base.py`);
  - em testes, use `client.force_login`, porque `client.login` não passa a requisição que o axes exige;
  - e-mail (convites e redefinição): sem configuração, sai no terminal. O SMTP vem do `.env` (`DJANGO_EMAIL_*`; conta Google: `smtp.gmail.com`, 587, TLS) e a senha de app fica só em `%USERPROFILE%\.suap_v2\smtp_senha_de_app.txt` (`DJANGO_EMAIL_SENHA_ARQUIVO`). `DJANGO_ENDERECO_PUBLICO` troca o endereço dos links dos e-mails. Teste com `manage.py sendtestemail <e-mail>`.
- **Telas:**
  - templates em `templates/` (bases `base.html`, para quem está logado, e `base_acesso.html`, para login e senhas; parciais em `templates/parciais/`, como `campo.html` para campos acessíveis);
  - CSS próprio em `static/css/app.css`, com tokens do design system e temas claro e escuro; JS em `static/js/`, sem código em linha;
  - ícones com `{% load interface %}{% icone "nome" %}` (SVGs Lucide em `apps/paineis/icones/`);
  - formulários herdam `apps.paineis.formularios.FormularioAcessivel`;
  - não use `style=` nos templates: crie uma classe no CSS (a CSP bloqueia).
- **Testes de interface:**
  - `tests/paineis/test_contraste.py` lê os tokens do CSS e exige contraste WCAG nos dois temas;
  - `tests/e2e/test_acesso_navegador.py` cobre o fluxo do convite, as larguras de 375 a 1440 px, o menu, o tema, a senha e o teclado;
  - capturas para revisão visual: `$env:SUAP_CAPTURAS='pasta'; .\.venv\Scripts\python -m pytest tests/e2e/test_capturas_telas.py`.
- **Dados (E2):**
  - cadastros em `apps/academico` (Curso, CoordenacaoCurso, Turma, Disciplina, Diario, Estudante, MatriculaDiario);
  - versões em `apps/importacao` (`Importacao`, uma vigente por diário);
  - notas em `apps/notas` (ResultadoAluno, RegistroBimestral, ParametroRegra).
  Diagrama e garantias em `docs/design/modelo-de-dados.md`.
- **Versões:**
  - grave sempre por `apps/importacao/servicos.py` (`registrar_versao`, que recebe o formato do gabarito, `"esquema": 1`; `confirmar_versao`; `definir_versao_vigente`; `descartar_versao`);
  - consulte por `apps/notas/consultas.py`;
  - versão confirmada e as notas dela são imutáveis, com gatilhos em `notas/0002`; correção = nova versão.
- **Escopo:** `escopo.diarios_visiveis`, `cursos_visiveis`, `turmas_visiveis`, `disciplinas_visiveis` e `cursos_gerenciaveis`. Fora do escopo responde 404; visível mas sem permissão para alterar, 403.
- **Parâmetros do Regimento:** `ParametroRegra.vigente(chave, em=data)`. Os valores iniciais estão na migração `notas/0003`.
- **Testes transacionais:** os testes com `transaction=True` (navegador e migrações) rodam por último e apagam até os dados criados por migração. O `serialized_rollback` não funciona depois do Playwright, então não dependa de `ParametroRegra` nesses testes.
- **Importação (E3):**
  - envio por `apps/importacao/envio.py` (`receber_envio`, `reprocessar`); verificação de PDF e ZIP em `arquivos.py`; limites `IMPORTACAO_*` em `config/settings/base.py`;
  - a leitura roda na fila (`tarefas.processar_importacao`, gancho `ao_terminar`), agendada com `transaction.on_commit`: em testes, use `django_capture_on_commit_callbacks(execute=True)`;
  - leitor em `apps/importacao/leitura/` (`ler_boletim`: texto pelo pdfplumber, OCR pelo `ocr.py` se não houver texto; regras do layout do SUAP em `perfil_suap.py`). Ao mudar o leitor, suba `VERSAO_LEITOR` e rode `tests/apoio/medir_leitor.py` para atualizar `docs/evidencias/E3-acuracia-leitor.md`;
  - validação em `validacao.py`: erro impede, aviso só alerta (os valores do boletim são oficiais);
  - estados `RECEBIDA → PROCESSANDO → AGUARDANDO_CONFIRMACAO | FALHOU`; a confirmação é a da E2.
- **Fila (Django-Q2):** `Q_CLUSTER` em `base.py`, broker no PostgreSQL. `config.settings.test` usa `sync=True` (a tarefa roda na hora). Marcadores lentos: `ocr` (Tesseract, cerca de 20 s por boletim) e `fila` (`tests/importacao/test_fila_real.py`, que sobe um `qcluster` de verdade no banco de teste).
- **Regras e estatística (E4):**
  - `dominio/regras` (`medias`, `frequencia`, `situacao`, `parametros`) e `dominio/estatistica` (`descritiva`, `recuperacao`) são puros: recebem um `Parametros` pronto e não importam Django (`tests/dominio/test_dominio_sem_django.py` confere);
  - `apps/analytics/parametros.carregar()` monta o `Parametros` a partir de `ParametroRegra`; `indicadores.calcular(importacao, p)` faz os indicadores de uma versão (só até o corte; cancelados e "fora das comparações" fora das estatísticas); `servicos.indicadores_da_versao` guarda em `SnapshotIndicadores` pela assinatura;
  - ao mudar o formato ou as regras do cálculo, suba `indicadores.VERSAO_DO_CALCULO` (os snapshots antigos deixam de ser usados);
  - a situação projetada nunca diz "Reprovado": é estimativa com motivo e artigo;
  - a tela fica na aba "Análise e indicadores" do diário (`?aba=indicadores`; a aba padrão é a das notas), em `templates/academico/diarios/_indicadores.html`, com formatação de `apps/analytics/apresentacao.py`. Os indicadores só são calculados quando essa aba é aberta.
- **Learning analytics (E5):**
  - `dominio/analise` (puro): `risco` (nível pela qualidade da nota, limites `RISCO_LIMITES` 30;40;70;80; faltas, queda, nota ausente e rendimento nulo só sobem o nível), `projecao` (média necessária para 70 e AF), `recomendacoes` (catálogo com fundamento; regras de disparo), `comparacao` e `modelo` (regressão logística opcional);
  - risco, projeção e recomendações entram em `indicadores.calcular` (snapshot, `VERSAO_DO_CALCULO` 5) e aparecem na aba "Riscos e recomendações" (`?aba=riscos`, `templates/academico/diarios/_riscos.html`), com as 3 sugestões mais urgentes por estudante;
  - comparações em `/diarios/comparar/` (`apps/analytics/views.comparar`, `comparacoes.py`): escolha livre ou atalhos `?base=<diário>&modo=turma|disciplina|anos`, sempre pela versão vigente e dentro do escopo; boxplot em SVG no template;
  - o modelo estatístico só roda com `ANALYTICS_MODELO_ESTATISTICO=True` e aparece apenas com 2+ anos de histórico do curso e AUC ≥ 0,7 na validação temporal (`apps/analytics/modelo.py`).
- **Painéis (E6, `apps/paineis`):**
  - `perfil.painel` (painel inicial: alertas, cartões dos diários, turmas para quem gerencia curso, uso e saúde para o admin), `turma.painel_da_turma`, `estudante.painel_do_estudante`, `historico.historico_do_diario` (e `diferencas` entre versões); `comum.py` tem o que eles dividem (`com_versao_vigente`, `regras_do_ano`, etiquetas);
  - rotas em `apps/paineis/urls.py` (`paineis:turma`, `paineis:estudante`, `paineis:historico`, `paineis:em_andamento`); escopo por `escopo.turmas_visiveis`, `estudantes_visiveis` e `diarios_visiveis` (fora dele, 404). O professor vê na turma e no estudante só os próprios diários (`so_os_seus`);
  - os números vêm do snapshot da E4 (`indicadores_da_versao`); nada é recalculado na tela;
  - gráficos em SVG no servidor: geometria em `apps/paineis/graficos.py`, modelos em `templates/parciais/graficos/` (variável `g`), sempre com a tabela dos números. Marcas em SVG esticável, textos em HTML. Cores `--cor-serie-*`, `--cor-faixa-*` e `--cor-celula-*`, validadas por `tests/apoio/paleta.py`;
  - filtros são GET com botão (nada de enviar ao trocar o `<select>`: WCAG 3.2.2);
  - `tests/e2e/test_paineis_navegador.py` roda o axe-core (`axe-playwright-python`, WCAG 2.1 A e AA) nos dois temas; `tests/paineis/test_desempenho.py` mede a turma com 45 estudantes (< 2 s, consultas constantes).
- **Relatórios (E7, `apps/relatorios`):**
  - `conjunto.py` (`do_diario`, `da_turma`, `do_estudante`) monta um dicionário só, pelas funções dos painéis e já arredondado como na tela; `formatos.py` (JSON, CSV, Excel) e `pdf.py`/`pdf_base.py` (ReportLab, gráficos em vetor, sem matplotlib) só leem dele. Conta nova entra no painel ou no conjunto, nunca num formato;
  - ao mudar o conjunto, atualize `esquemas/relatorio-v1.schema.json` e `docs/design/formatos-de-exportacao.md`; mudança que quebra quem lê exige `VERSAO_DO_ESQUEMA` nova;
  - `servicos.py`: `obter_alvo` (escopo, 404), `gerar` (audita), `pedir` e `baixar` (fila, só para PDF acima de `RELATORIOS_LINHAS_NA_HORA`; apagado após `RELATORIOS_VALIDADE_HORAS`). Gerar é sempre POST;
  - nome de arquivo e auditoria sem dado pessoal; quem está "fora das comparações" (Art. 72) sai só como contagem;
  - aparência do PDF: `tests/relatorios/test_pdf.py` compara com `tests/fixtures/relatorios/`; depois de mudar de propósito, rode com `$env:SUAP_ATUALIZAR_IMAGENS='1'` e olhe as imagens novas;
  - nomes em listas ordenadas no Python: `apps.paineis.comum.ordem_alfabetica` (ignora acentos).
- **API (E8, `apps/api`):**
  - endpoints em `views.py`, sem regra própria: escopo por `escopo.py` (fora dele, 404), gravação pelos serviços das telas, indicadores por `relatorios.montar_conjunto`. A API não confirma notas nem exclui nada;
  - toda view declara `permissoes` (método HTTP → `models.Permissao`); sem declaração, a credencial é recusada. Endpoint novo precisa de uma linha em `OPERACOES` (`tests/api/test_contrato.py`), que testa 401, 403, escopo e a resposta contra o OpenAPI;
  - `ClienteApi` age em nome de um usuário; criar e revogar só por `servicos.py`. O banco guarda só o SHA-256, e o token aparece uma vez;
  - OpenAPI gerado do código (`documentacao.py`; confira com `manage.py spectacular --validate --fail-on-warn --file <arquivo>`); os indicadores usam o esquema publicado dos relatórios;
  - limites em `API_LIMITES` (cache do processo; em testes, limpe com `cache.clear()`);
  - os comandos de `docs/design/api.md` são executados por `tests/api/test_guia.py`;
  - o Swagger UI usa estilos em linha: a CSP abre essa exceção só para a página `/api/` (`apps/ops/seguranca.py`).
- **Segurança e auditoria (E9):**
  - grave eventos só por `registro.registrar()` (ou `registrar_uma_vez`, para o que pode se repetir muito): `EventoAuditoria.save` numera e assina (`apps/auditoria/cadeia.py`). Tipo novo exige migração, um grupo em `apps/auditoria/formularios.GRUPOS` e um cenário em `tests/auditoria/test_catalogo.py`;
  - não mude o conteúdo assinado (`cadeia._conteudo`) nem a `AUDITORIA_CHAVE`: os eventos antigos passariam a acusar adulteração;
  - endereço novo precisa entrar em `tests/test_matriz_de_acesso.py` (telas e ações por 6 tipos de pessoa);
  - número vindo do endereço (`request.GET`) só por `apps.ops.enderecos.numero_inteiro` (o `isdigit()` aceita "²"), e matrícula na rota só por `<matricula:...>`, nunca `<str:...>`; `tests/test_parametros_estranhos.py` manda lixo em todos os parâmetros que cada tela lê;
  - registro com campo único grava por `apps.ops.gravacao.salvar_conferido` (clique duplo vira aviso, não erro 500), e a gravação de boletins e fotos usa `um_de_cada_vez`; provas com pedidos simultâneos em `tests/test_envios_simultaneos.py`;
  - a CSP bloqueia estilo e script em linha; os testes de navegador falham se houver violação (`tests/e2e/conftest.py`), e um `<style>` injetado por teste também é barrado;
  - o IP vem de `apps/contas/rede.ip_do_cliente` (cabeçalho do proxy só por `CABECALHO_DO_IP`); limites em `apps/contas/limites.py`;
  - o log passa por `apps/ops/logs.py` (tira e-mail, matrícula, token e link de senha);
  - rotina diária `apps/ops/rotina.diaria`, agendada na fila pelo `post_migrate`;
  - o e-mail de "Esqueci a senha" sai pela fila: sem o `qcluster` (só `runserver`), ele não é enviado;
  - parâmetro do Regimento: `manage.py definir_parametro CHAVE VALOR --por <admin> --fundamento "..." --desde AAAA-MM-DD`; conferência: `manage.py verificar_auditoria [--codigo ...]`.
- **Operação (E10, `apps/ops`; guia em `docs/implantacao/operacao.md`):**
  - backup em `apps/ops/backup/` (`cifra`, `retencao`, `postgres`, `conteudo`, `servicos`); comandos `fazer_backup`, `testar_backup`, `restaurar_backup` e `rotina_de_backup`. Não mude `cifra` sem manter a leitura dos arquivos antigos (`test_formato_do_arquivo_e_estavel`);
  - produção: `scripts\backup-producao.ps1` (tarefa agendada "SUAP V2 - backup diario", criada por `scripts\agendar-backup.ps1`). Usa o PostgreSQL 18 portátil em `%USERPROFILE%\.suap_v2\postgresql-18`, porque o Neon é 18 e o `pg_dump` 16 recusa;
  - quem grava no banco de produção de fora do servidor precisa da `AUDITORIA_CHAVE` certa: confira com `cadeia.chave_confere()` antes;
  - `/readyz` e o painel usam `prontidao.verificar()`; a fila prova que está viva por `prontidao.dar_sinal`, a cada 5 minutos. Alerta novo entra em `alertas.problemas()`, com uma falha simulada em `tests/ops/test_monitoramento.py`;
  - implantar ou voltar versão: `scripts\implantar.ps1 [-Commit <sha>]` (o deploy automático do Render não funciona);
  - `.github/workflows/varredura-zap.yml` sobe a imagem de produção do zero e roda o OWASP ZAP; achado médio só passa com motivo em `tests/apoio/resumo_zap.py`;
  - o manual é `templates/paineis/ajuda.html`: ao mudar o nome de um botão, mude lá também.
- **Cenário de teste caro:** `tests/apoio/cenario.banco_do_arquivo` monta os dados uma vez por arquivo de testes (usado em `tests/paineis` e `tests/relatorios`).
- **Carômetro e fotos (pedido do usuário, 17/12/2026):**
  - o carômetro da turma do SUAP (A4, grade 5 × 4, foto 150 × 200 px, matrícula em negrito e nome abaixo, silhueta cinza para quem não tem foto) é lido por `apps/academico/carometro.py` e gravado por `fotos.receber_carometro` em `FotoEstudante`, uma por matrícula (sem ligação direta com `Estudante`: o carômetro pode chegar antes do boletim);
  - vai junto com os boletins no campo opcional "Carômetro da turma" da tela de envio, ou sozinho;
  - a foto só sai por `/estudantes/<matrícula>/foto/` (`views_fotos.foto`), para quem `escopo.pode_ver_foto` permite (dado de adolescente, LGPD);
  - nas abas do diário, o nome vira um botão com `popover` nativo (`templates/parciais/aluno.html`; o contexto precisa de `fotos`, de `escopo.matriculas_com_foto`);
  - o carômetro simulado (rostos desenhados pelo programa) fica em `docs/referencias/carometros/simulados/`. **Nunca** versione carômetro ou foto real.
- **Servidor no Render (produção desde a E10; pedido do usuário, 23/12/2026):** guia em `docs/implantacao/render.md`.
  - imagem `Dockerfile` (Python 3.12.10, Tesseract com `por`), início por `deploy/iniciar.sh` (migrate, `preparar_admin`, `qcluster` em segundo plano, Waitress em `$PORT`); configurações em `config/settings/render.py`;
  - sem disco permanente: PDFs e fotos no banco (`apps/ops/armazenamento.ArmazenamentoNoBanco`, tabela `ArquivoGuardado`); quem precisa de caminho copia o conteúdo para uma pasta temporária (como `tarefas.ler_arquivo_da_importacao`). Não use `.path` nem `.url` em arquivos enviados;
  - sem SMTP: e-mail pelo Apps Script do Google (`apps/ops/email_apps_script.py`, modelo `docs/implantacao/enviar-email.gs`);
  - banco no Neon (grátis, não expira), PostgreSQL 18 em São Paulo; o Render fica na Virginia;
  - segredos locais em `%USERPROFILE%\.suap_v2\` (`render_api_key.txt`, `neon_database_url.txt`, `apps_script_chave.txt`); no Render, só nas variáveis de ambiente do serviço;
  - depois do `git push`, implante com `scripts\implantar.ps1`.
- **Demonstração:** `.\.venv\Scripts\python manage.py carregar_exemplo --email <professor>` carrega o boletim de exemplo em 2 versões.
- **Fábricas de teste:** `tests/apoio/fabricas.py` (`ProfessorFactory`, `CoordenadorFactory`, `AdminFactory`, `CursoFactory`, `TurmaFactory`, `DisciplinaFactory`, `DiarioFactory`; senha padrão `SENHA_PADRAO`).
- **Boletins de teste:** o gabarito JSON do boletim de exemplo fica em `tests/fixtures/boletins/` (detalhes no `README.md` dessa pasta). As fixtures `boletim_exemplo`, `gabarito_exemplo` e `boletim_digitalizado("300dpi" | "150dpi" | "300dpi_inclinado" | "300dpi_girado90")` estão em `tests/conftest.py`. As versões digitalizadas (só imagem, para OCR) são geradas na hora por `tests/apoio/digitalizacao.py` e não são versionadas. O código de apoio aos testes fica em `tests/apoio/`. Boletins simulados no mesmo modelo (4 disciplinas, cortes do 1º ao 4º bimestre e versões com notas faltando) ficam em `docs/referencias/boletins/simulados/`, gerados por `tests/apoio/boletins_simulados.py`, que troca só os valores sobre o PDF original.
- **CI:** `.github/workflows/ci.yml` roda em cada push na `main` e em pull requests. Ele usa o runner `windows-2025`, instala as mesmas versões do ambiente local e executa `verificar-ambiente.ps1`, `makemigrations --check`, o pre-commit e o `test.ps1`. As versões instaladas:
  - Python 3.12.10;
  - PostgreSQL 16.15, pelo zip oficial da EDB com cache, porque o pacote Chocolatey levava 9 min;
  - Tesseract 5.4.0 da UB-Mannheim com `por`;
  - Chromium.

  Downloads externos são conferidos por SHA-256, e as actions ficam fixadas por SHA de commit. Ao mudar uma versão no ambiente local, mude também no `env:` do workflow. Os blocos `run:` usam o Windows PowerShell 5.1 e não podem ter acentos, porque o runner grava o script sem BOM. O log só abre com login; o passo "Resumo" publica versões e placar dos testes numa anotação, que a API pública (`/check-runs/<job>/annotations`) lê sem autenticação.

## Arquitetura-alvo (ver `docs/planejamento/05-arquitetura.md`)

Monolito Django 5.2 modular + DRF + PostgreSQL. Templates Django + HTMX + Chart.js, com Tailwind via CLI standalone (sem Node). Escolhas por rodar nativo no Windows: **Django-Q2** com broker ORM no lugar de Celery/Redis, **Waitress** no lugar de Gunicorn, **ReportLab** no lugar de WeasyPrint e **pypdfium2 + pytesseract** no lugar de OCRmyPDF/Poppler.

Princípios que atravessam vários módulos:
- **Estrutura:** apps Django em `apps/<nome>` (contas, academico, importacao, notas, analytics, paineis, relatorios, api, auditoria, ops). `dominio/regras` (Regimento) e `dominio/estatistica` são **funções puras, sem Django**, com `Decimal`, e não podem importar `django`. Cada regra cita o artigo do Regimento e lê os limiares de `ParametroRegra`, que tem a flag `confirmada`.
- **Escopo de dados central:** toda consulta de domínio (views, API, exportações) passa por uma única política de escopo. Professor vê só os próprios diários; Coordenador, os diários do curso; Admin, tudo. Não existe perfil "Aluno": o "dashboard do aluno" é um painel sobre o aluno, visto por professor e coordenador.
- **Importação versionada:** cada PDF gera uma nova versão (nada é sobrescrito); a versão vigente só muda após confirmação do professor; hash SHA-256 evita duplicatas. O pipeline roda em tarefas Django-Q2: texto via pdfplumber, OCR como fallback.
- Toda saída analítica (risco, ranking, predição, recomendação) é **estimativa** com motivo explicado. O sistema nunca grava resultado acadêmico oficial, porque a decisão é do Conselho de Classe.
- Auditoria só de inserção (`EventoAuditoria`) desde a E1.

## Formato do boletim SUAP (fixture de referência: `docs/referencias/boletins/exemplo_boletins.pdf`)

PDF com camada de texto. Cabeçalho por rótulos: `Curso:`, `Diário:` (`70764 - TIN.0054 - Nome - Médio [67 h/80 Aulas]`), `Ano/Período Letivo:`, `Aulas Ministradas:`. Colunas: `# | Matrícula (12 dígitos) | Nome | T. Faltas | % Freq. | Situação | E1..E4 (N, F) | MD | NAF (N, F) | MFD/Conceito`. A tabela continua na página 2 sem repetir o cabeçalho. `-` significa ausente, não zero. Alunos `Cancelado` ficam fora das estatísticas. Os 4 bimestres vêm no mesmo PDF; o bimestre informado no upload é o "corte". **Não há** nota de recuperação bimestral separada nem notas por avaliação. Análise completa em `docs/planejamento/15-analise-boletim-exemplo.md`.

## Regras do Regimento mais usadas (Regimento Didático Integrado 2024)

- Notas de 0 a 100. MB = média aritmética das avaliações; MA = (MB1+MB2+MB3+MB4)/4 (Art. 55).
- Recuperação bimestral se MB < 70; prevalece a maior nota (Art. 63).
- Aprovado: MA ≥ 70 e frequência ≥ 75% da carga horária **total do ano** (Art. 88). Avaliação Final se 40 ≤ MA < 70 (MA = 40 incluída: PRC-02). MA < 40 em até 3 componentes também tem AF, com a nota mínima do Anexo 01.
- MF = (6·MA + 4·AF)/10, aprovado com MF ≥ 50 (Art. 91).
- Alerta de Conselho de Classe quando mais de 30% da turma tem nota da etapa < 70 (Art. 64, interpretação PRC-05).
- Arredondamento: os valores do boletim são oficiais e o sistema não arredonda por conta própria (contas exatas; 69,5 continua abaixo de 70). O recálculo só confere o boletim, usando meio para o par (*half-even*), comportamento observado no SUAP (PRC-01, decisão de 14/11/2026).
- Nota mínima na AF = ⌈(500 − 6·MA)/4⌉, que reproduz o Anexo 01 inteiro (MA 69 → 22 … 17 → 100); abaixo de 17, nem 100 basta e a situação vai ao Conselho de Classe (Art. 89 §2).
