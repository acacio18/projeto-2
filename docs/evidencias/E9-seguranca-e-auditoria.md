# Evidência — E9: segurança e auditoria (ID 13 e revisão geral) — 29/12/2026

Autorizada pelo usuário em 29/12/2026 ("Agora podemos partir para a etapa 9"). Como funciona, o checklist OWASP e a tabela de guarda de dados estão em `docs/design/seguranca.md`; as decisões, em `docs/planejamento/14-decisoes-pendencias.md` ("Decisões da E9").

## O que foi feito
- **Tela de Auditoria (só administrador):** lista com filtros por tipo, pessoa, IP e período; detalhe do evento; exportação em CSV, que também fica registrada.
- **Trilha à prova de adulteração silenciosa:** eventos numerados e assinados em sequência. Os que já existiam foram assinados pela migração.
- **Conferência:** pela tela, por comando e todo dia pela rotina automática. O painel do administrador avisa se houver problema.
- **Catálogo completo:** 8 tipos novos de evento (uso e recusa da API, acesso negado, limite atingido, parâmetro de regra, auditoria exportada, conferida e expurgada).
- **Troca de parâmetro do Regimento:** comando `definir_parametro`, com vigência, validação e auditoria. Antes não havia caminho registrado.
- **Limites novos:** falhas de login por IP e pedidos de nova senha por e-mail e por IP.
- **Cabeçalhos:** CSP sem código em linha, entre outros, em todas as respostas. Páginas de quem entrou não ficam guardadas no navegador.
- **Log do servidor** sem e-mails, matrículas, tokens nem links de senha.
- **Guarda de dados:** rotina de limpeza e prazo configurável para a auditoria, desligado até a instituição decidir.

## Defeitos encontrados e corrigidos
1. **IP errado no servidor de testes:** a auditoria gravava o IP de uma máquina interna do Render, e não o de quem acessou. Os eventos antigos ficam como estão.
2. **"Esqueci a senha" permitia descobrir quem tem conta:** a página demorava mais quando o e-mail existia. O envio foi para a fila.
3. **`/healthz` abria um processo do Tesseract a cada visita,** mesmo de anônimos. A resposta agora vale por 60 segundos.
4. **O servidor aceitava envios de até 1 GB;** agora, 110 MB.
5. **Mensagens de erro do PostgreSQL** levavam dados da linha para o log.
6. **Campos de data e de número** não tinham o estilo do sistema (visto nas capturas).

## Critérios de aceitação da E9
| Critério | Resultado | Prova |
|---|---|---|
| Cada operação crítica gera exatamente um evento correto | OK | `tests/auditoria/test_catalogo.py`: um cenário para cada um dos 38 tipos; tipo novo sem cenário faz o teste falhar |
| Adulteração detectada | OK, com um limite conhecido | `tests/auditoria/test_cadeia.py`: alterar qualquer campo, apagar, inserir, renumerar e trocar a ordem. Apagar só os últimos eventos exige um código anotado antes |
| Matriz perfil × recurso 100% verde | OK | `tests/test_matriz_de_acesso.py`: 58 telas e 11 ações por 6 tipos de pessoa; endereço novo fora da matriz faz o teste falhar |
| Acesso a registro de outra pessoa impossível | OK nas telas e operações testadas | Mesma matriz, por GET e POST; resposta igual à de um registro inexistente |
| Varredura sem achado alto | OK no bandit e no pip-audit | O OWASP ZAP não rodou (ver "Não verificado") |
| Checklist de segurança | OK, com exceções justificadas | `docs/design/seguranca.md`, seção 3 |

## Pre-Delivery Checklist da skill (telas novas)
Imagens em `docs/evidencias/E9-telas/`. Telas revisadas nos temas claro e escuro, a 1440 e a 375 px; a lista, também a 1024 px.

| Item | Situação | Como |
|---|---|---|
| Ícones de um conjunto só, sem emoji | OK | Lucide, já existentes |
| Uma ação principal por tela | OK | "Conferir"; na lista, nenhuma ação compete com a leitura |
| A cor não é o único indicador | OK | Etiquetas com ícone e texto |
| Contraste e nomes acessíveis | OK | axe sem violações nos dois temas, inclusive com a trilha adulterada |
| Alvos de toque | OK | 44 px nos campos e botões |
| Sem rolagem horizontal | OK | 375, 768, 1024 e 1440 px; o menu continua em uma linha |
| Erro perto do campo | OK | Datas invertidas, IP e código inválidos |

## Verificações executadas
| Verificação | Resultado |
|---|---|
| pytest | **1344 testes** passaram, 6 pulados (as rotinas de capturas); cobertura 100% (linhas e desvios) |
| ruff, formatação, bandit | OK |
| pip-audit | Nenhuma vulnerabilidade nova (1 exceção antiga e justificada, do Pillow) |
| Segredos no histórico do Git | Busca nos commits: só endereços de exemplo, nenhum segredo |
| `makemigrations --check` | Nenhuma mudança pendente |
| Migração em dados reais | Banco local: 22 eventos antigos assinados e conferidos, trilha íntegra |
| `collectstatic` com a configuração do Render | OK |
| `check --deploy` | Só o aviso do HSTS (exceção justificada, até a E10) |
| CI | Commit `bed4c08`, [run 52620085951](https://github.com/acacio18/projeto-2/actions/runs/52620085951): success, 1344 testes, cobertura 100% numa execução só |
| Servidor de testes (Render) | Deploy do mesmo commit no ar, com todos os cabeçalhos. Uma falha de login de teste (`teste-de-ip@ifpb.edu.br`) gravou o IP público certo; a tentativa com IP forjado foi recusada (403) pela Cloudflare. Trilha de produção íntegra (21 eventos) e rotina diária agendada |

## Não verificado
- **OWASP ZAP:** a varredura automática não foi feita. O plano de testes a prevê para "E9/E10"; fica para a E10, sobre a instalação definitiva.
- **Telas de auditoria no Render:** só foi conferido que pedem login; o uso foi testado localmente.
- **Teste de invasão por terceiros.**
- **Navegadores além do Chromium** com a nova política de conteúdo.

## Depende da instituição
- Prazos de guarda dos dados e fotos (PRC-14). O uso com dados reais continua aguardando essa orientação.

## Próximo passo (aguarda autorização)
- **E10: produção** (implantação, backup, manual e homologação).
