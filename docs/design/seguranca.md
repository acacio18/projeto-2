# Segurança, auditoria e guarda de dados (E9)

Para quem mantém o sistema e para quem vai avaliar a implantação no IFPB. Regras de acesso: `apps/contas/escopo.py`.

## 1. Auditoria (ID 13)

**O que fica registrado:** 41 tipos de evento, em 8 grupos.

| Grupo | Eventos |
|---|---|
| Acesso | login, falha de login, logout, conta bloqueada e desbloqueada, limite de tentativas, acesso negado, senha alterada, pedida e definida |
| Usuários e permissões | criação, alteração, desativação, reativação, convite, coordenador vinculado e desvinculado |
| Cadastros e regras | criação, alteração e exclusão; troca de parâmetro do Regimento |
| Boletins e notas | envio, falha de leitura, carômetro, versão registrada, confirmada, descartada e trocada |
| Relatórios | gerado, baixado, falha |
| API | credencial criada, usada (um evento por hora, por endereço) e revogada; token recusado |
| Auditoria | conferida, exportada, eventos apagados pelo prazo |
| Backup | feito, restauração testada, falha |

**O que não fica registrado:** abrir telas e consultar pela API (só o uso da credencial aparece). É uma decisão que a instituição pode rever.

**Como a adulteração aparece:**

1. O código do sistema recusa alterar ou apagar eventos.
2. Um gatilho no PostgreSQL recusa `UPDATE` e `DELETE`, mesmo para quem entra direto no banco.
3. Cada evento tem um número e uma assinatura (HMAC-SHA256) calculada com o conteúdo dele e a assinatura do anterior. Quem desligar o gatilho e mexer nos dados quebra a sequência, e não consegue refazê-la sem a chave `AUDITORIA_CHAVE`, que fica fora do banco.

**Onde conferir:** em **Auditoria → Conferir integridade**, pelo comando `manage.py verificar_auditoria` e, todo dia, pela rotina automática. O painel do administrador mostra o último resultado.

**Limites:**

- Apagar **só os últimos** eventos não quebra a sequência. Isso só aparece comparando com um código anotado antes, que sai na tela, no CSV e no log do servidor. O backup diário faz essa comparação sozinho desde a E10: cada um confere o código anotado no anterior.
- Quem tiver o banco **e** a chave consegue forjar a trilha. Por isso os dois não devem ficar com a mesma pessoa.
- Trocar a chave faz a conferência acusar todos os eventos antigos.

## 2. Guarda e descarte de dados (PRC-14)

Nenhum documento do projeto fixa prazos. A coluna "Hoje" é o que o sistema faz; os prazos marcados com **decidir** cabem ao Encarregado de dados do IFPB.

| Dado | Hoje | Institucional |
|---|---|---|
| Eventos de auditoria | Guarda tudo. Com `AUDITORIA_GUARDA_DIAS`, apaga os mais antigos e registra o que saiu (mínimo aceito: 180 dias) | **decidir** |
| Tentativas de login (django-axes: e-mail, IP, navegador) | Apagadas depois de 180 dias (`ACESSOS_GUARDA_DIAS`) | **decidir** |
| Sessões vencidas | Apagadas todo dia | – |
| Relatórios gerados na fila | Apagados depois de 24 h | – |
| Notas, faltas e versões | Guardadas sem prazo, porque o histórico entre anos depende delas | **decidir** |
| PDFs dos boletins | Guardados sem prazo | **decidir** |
| Fotos do carômetro | Guardadas até chegar outra da mesma matrícula | **decidir** (dado de adolescente, LGPD Art. 14) |
| Backups | Criptografados, no computador do responsável: 7 dias, 4 semanas e 12 meses. Um dado apagado do sistema ainda fica neles por até 12 meses | **decidir** |
| Log do servidor | Fora do sistema (terminal ou painel do Render), sem e-mail, matrícula, token nem link de senha | conforme o servidor |

O sistema não guarda CPF, endereço, telefone nem dado de saúde.

## 3. Checklist OWASP Top 10 (2021)

| Risco | Situação | Como, e onde está a prova |
|---|---|---|
| A01 Quebra de controle de acesso | OK | Política única em `escopo.py`. Matriz de 60 telas e 11 ações por 6 tipos de pessoa (`tests/test_matriz_de_acesso.py`) e das operações da API (`tests/api/test_contrato.py`). Registro alheio responde 404, igual a um inexistente |
| A02 Falhas criptográficas | OK | Senhas em Argon2, token da API só como SHA-256, HTTPS obrigatório em produção, cookies seguros. HSTS de 1 ano no Render; na configuração genérica (`prod.py`) ele vem desligado, para ser ligado com o HTTPS do servidor. Backups em AES-256-GCM |
| A03 Injeção | OK | Só ORM e SQL com parâmetros; escape automático nos templates; CSP sem código em linha; CSV e Excel protegidos contra fórmula. Valor inválido no endereço vira 404 ou é ignorado, nunca erro 500 (`apps/ops/enderecos.py`, `tests/test_parametros_estranhos.py`) |
| A04 Projeto inseguro | OK | Limites por conta, por IP e por e-mail; notas só valem depois de conferidas; versões imutáveis |
| A05 Configuração insegura | OK, com exceção | `DEBUG` desligado; CSP e demais cabeçalhos em toda resposta. Exceção: a página `/api/` aceita estilo em linha, que o Swagger UI exige (script em linha, não) |
| A06 Componentes vulneráveis | OK, com exceção | pip-audit a cada push. Exceção antiga e justificada: Pillow GHSA-rr9w-vmjp-9cg9 |
| A07 Falhas de autenticação | OK | Bloqueio após 5 falhas; limite por IP; sessão expira em 30 minutos sem uso e troca de número no login; "Esqueci a senha" não revela quem tem conta, nem pelo tempo de resposta |
| A08 Falhas de integridade | OK | Dependências com versão fixa; actions da CI fixadas por SHA; trilha assinada |
| A09 Falhas de registro e monitoramento | OK | Catálogo acima, conferência diária, aviso no painel e por e-mail aos administradores (`apps/ops/alertas.py`) |
| A10 SSRF | OK | O sistema não busca endereços informados por usuários |

**Envio de arquivos:** o conteúdo é verificado (não só a extensão), com limite de tamanho, de páginas e de conteúdo do ZIP. Os arquivos ficam fora da pasta pública. O servidor recusa envios acima de 110 MB.

## 4. Limites de tentativas

| Situação | Limite padrão | O que acontece |
|---|---|---|
| Senha errada na mesma conta | 5 seguidas | Conta bloqueada por 30 minutos |
| Senha errada vinda do mesmo IP, em qualquer conta | 60 em 15 minutos | O login daquele IP para até as falhas saírem da janela; quem já entrou continua |
| "Esqueci a senha" para o mesmo e-mail | 3 por hora | Mesma página de resposta, sem outro e-mail |
| "Esqueci a senha" do mesmo IP | 20 por hora | Idem |

O limite por IP é alto porque, na rede de um campus, todos podem sair pelo mesmo endereço.

## 5. IP atrás de um proxy

O IP vem do endereço da conexão. Atrás de um proxy, configure `DJANGO_CABECALHO_DO_IP` com o cabeçalho que **ele** escreve, e só se toda requisição passar por ele: senão, qualquer um forja o próprio IP.
