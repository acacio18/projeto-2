# SUAP V2

[![CI](https://github.com/acacio18/projeto-2/actions/workflows/ci.yml/badge.svg)](https://github.com/acacio18/projeto-2/actions/workflows/ci.yml)

Sistema web de apoio a professores e coordenadores do **IFPB** (cursos técnicos integrados ao ensino médio). Ele lê o PDF "Boletim de Notas do Diário" exportado pelo SUAP e transforma as notas em estatísticas, painéis, alertas de alunos em risco, comparações entre turmas e bimestres, projeções e relatórios. Tudo segue o Regimento Didático dos Cursos Técnicos Integrados do IFPB (2024).

É uma reimplementação completa, escrita do zero, da proposta do TCC *"Automação do tratamento estatístico das notas dos alunos do IFPB pelo SUAP para docentes"* (IFPB Campus Itaporanga, 2025).

> **Aviso:** os indicadores, riscos e projeções do sistema são **apoio pedagógico e estimativas**. Eles não substituem o registro oficial no SUAP nem as decisões do Conselho de Classe.

## Situação

Em desenvolvimento. Etapas concluídas:
- **E0, fundação técnica:** ambiente, testes, scripts, boletins de teste e integração contínua.
- **E1, acesso:** login pelo e-mail institucional, perfis Professor, Coordenador e Administrador, cadastro de usuários com convite por e-mail, bloqueio após 5 senhas erradas, auditoria e telas com tema claro e escuro.
- **E2, dados e cadastros:** cursos com coordenadores, turmas, disciplinas e diários; notas guardadas em versões (nada é sobrescrito; uma versão vigente por diário); cada um vê só o seu escopo.
- **E3, importação de boletins:**
  - envio de um ou vários PDFs do SUAP, ou de um ZIP;
  - leitura pelo texto do PDF e, se o PDF for escaneado, por OCR;
  - conferência das contas e confirmação pelo professor antes de as notas valerem.
  - O aceite final depende de boletins reais (PRC-08).

- **E4, regras e estatísticas:**
  - no diário, na aba **Análise e indicadores** (separada da aba das notas), os indicadores de cada versão: média, mediana, moda, desvio-padrão, quartis e faixas de desempenho por bimestre;
  - alerta para o Conselho de Classe e índice de recuperação;
  - situação projetada de cada aluno pelas regras do Regimento, com motivo e artigo;
  - faltas que ainda cabem até o limite e posição na turma.

- **E5, learning analytics:**
  - na aba **Riscos e recomendações** do diário, o nível de risco de cada aluno pela qualidade da nota, com os motivos;
  - quanto falta para a média 70 (e quando vai depender da Avaliação Final) e sugestões pedagógicas com fundamento;
  - em **Diários → Comparar diários**, turmas, disciplinas e anos lado a lado;
  - um modelo estatístico opcional, desligado até haver histórico real.

- **Carômetro:** envie o carômetro da turma do SUAP junto com os boletins. Nas telas do diário, clicar no nome do aluno mostra a foto dele.

- **E6, painéis:**
  - o **Painel** de cada perfil: o que pede atenção (leituras que falharam, notas para conferir, alertas do Art. 64, estudantes em risco), os seus diários, as turmas do curso (coordenação) e o uso do sistema (administração);
  - o **painel da turma** (clique na turma): médias por disciplina e o mapa estudante × disciplina com a situação do ano;
  - o **painel do estudante** (clique no nome): notas, frequência, situação, risco, posição na turma sem nomes dos colegas e sugestões;
  - gráficos na aba de análise do diário (distribuição, faixas, evolução, dispersão e ranking), o **histórico** das versões com o que mudou e filtros de turma, disciplina e bimestre na lista de diários.

- **E7, relatórios e exportações:** o botão **Exportar** no diário, na turma e no estudante gera o relatório em **PDF**, **Excel**, **CSV** ou **JSON**, com os mesmos números da tela. Cada um só exporta o que pode ver, e cada arquivo gerado fica na auditoria.

- **E8, API:** outros sistemas podem consultar cadastros, notas, indicadores e riscos, enviar boletins e gerar relatórios em `/api/v1/`. O administrador cria o acesso em **Cadastros → Integrações**, com um token que age em nome de uma pessoa e pode ser revogado na hora. A documentação interativa fica em `/api/`.

- **E9, segurança e auditoria:** o administrador vê em **Auditoria** quem fez o quê, quando e de onde, filtra e exporta. Os eventos são assinados em sequência, e a conferência mostra se alguém mexeu neles direto no banco. Há também limites de tentativas por rede e uma política de conteúdo que barra código estranho nas páginas.

- **E10, produção:** o sistema está no ar em https://suap-v2.onrender.com, só para convidados. Há backup diário criptografado com teste de restauração, aviso por e-mail quando algo vai mal e uma página de **Ajuda** (botão "?"). O dia a dia de quem cuida do servidor está no [guia de operação](docs/implantacao/operacao.md). Falta a [homologação com professores](docs/homologacao/README.md).

## Documentação

- [Planejamento completo](docs/planejamento/README.md): requisitos (32 funcionalidades), regras do Regimento, arquitetura, etapas E0–E10, matriz de rastreabilidade e plano de testes.
- [Decisões sobre regras pendentes](docs/planejamento/14-decisoes-pendencias.md)
- [Análise do boletim SUAP de exemplo](docs/planejamento/15-analise-boletim-exemplo.md); o PDF (nomes fictícios) está em [docs/referencias/boletins/](docs/referencias/boletins/)
- [Diretrizes de UI/UX](docs/planejamento/16-diretrizes-ui-ux.md) e [design system](docs/design/design-system.md) (cores oficiais do IF, tipografia, componentes)
- [Modelo de dados](docs/design/modelo-de-dados.md) (diagrama e garantias do banco)
- [Fórmulas, regras e indicadores](docs/design/formulas-e-indicadores.md) (como cada número é calculado)
- [Formatos de exportação](docs/design/formatos-de-exportacao.md) (o que há em cada arquivo)
- [Guia da API](docs/design/api.md) (para quem vai ligar outro sistema)
- [Segurança, auditoria e guarda de dados](docs/design/seguranca.md)
- [Evidências por etapa](docs/evidencias/)

## Stack prevista

Python 3.12 · Django 5.2 · Django REST Framework · PostgreSQL 16 · Django-Q2 · Tesseract OCR (português) · HTMX · Chart.js · Tailwind CSS. Execução nativa no Windows, sem Docker.

## Pré-requisitos do ambiente (Windows)

- Python 3.12, PostgreSQL 16, Tesseract OCR 5 com o idioma `por` e Git.
- Ambiente virtual e dependências: `py -3.12 -m venv .venv` e `.venv\Scripts\pip install pip-tools`, depois `.venv\Scripts\pip-sync requirements.txt requirements-dev.txt` e `.venv\Scripts\playwright install chromium`.
- Configuração: copie `.env.example` para `.env` e preencha.

## Como rodar (PowerShell, na raiz do projeto)

```powershell
powershell -ExecutionPolicy Bypass -File scripts\verificar-ambiente.ps1   # confere se está tudo pronto
powershell -ExecutionPolicy Bypass -File scripts\dev.ps1                  # sobe em http://127.0.0.1:8000 (saúde: /healthz)
powershell -ExecutionPolicy Bypass -File scripts\test.ps1                 # lint, segurança, testes e auditoria de dependências
```

### Primeiro acesso

```powershell
.\.venv\Scripts\python manage.py migrate            # cria as tabelas (rode de novo depois de cada atualização)
.\.venv\Scripts\python manage.py createsuperuser    # primeiro administrador (e-mail @ifpb.edu.br)
```

Para importar um boletim, entre como professor e use **Importações → Enviar boletins**. O `dev.ps1` sobe junto a fila de tarefas (`manage.py qcluster`), que faz a leitura; sem ela, o envio fica em "Recebida". Para ter dados sem enviar PDF, carregue o boletim de exemplo: `.\.venv\Scripts\python manage.py carregar_exemplo --email <e-mail de um professor>`.

Depois, entre em http://127.0.0.1:8000 e cadastre os professores e coordenadores em **Usuários**. Cada um recebe um convite por e-mail para criar a própria senha. Sem SMTP configurado, o e-mail só aparece no terminal do `dev.ps1`; para enviar de verdade, veja o bloco de e-mail no `.env.example`.

## Integração contínua

A cada envio para a `main` e em cada pull request, o GitHub Actions ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) monta numa máquina Windows o mesmo ambiente acima, com as mesmas versões. Depois roda `verificar-ambiente.ps1`, a checagem de migrações pendentes, o pre-commit e o `test.ps1`. O selo no topo desta página mostra o resultado da última execução.
