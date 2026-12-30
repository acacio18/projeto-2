# Evidência — E10: produção (IDs 14 e 27) — 30/12/2026

Autorizada pelo usuário em 30/12/2026 ("pode começar a última etapa… faz aí o que falta fazer"). O servidor já existia (Render, desde 23/12/2026). Como operar: `docs/implantacao/operacao.md`. Decisões: `docs/planejamento/14-decisoes-pendencias.md` ("Decisões da E10").

**Situação: tecnicamente concluída.** Falta a homologação com professores, que depende de pessoas (`docs/homologacao/README.md`).

## O que foi feito
- **Backup diário criptografado**, feito pelo computador do responsável: banco, PDFs e fotos num arquivo só, com retenção de 7 dias, 4 semanas e 12 meses.
- **Teste de restauração automático**, uma vez por semana, num PostgreSQL temporário e vazio, com comparação de cada tabela.
- **Monitoramento:** `/readyz` (banco, fila, migrações, Tesseract e espaço), saúde no painel e e-mail aos administradores. O site vigia o backup, e o computador vigia o site.
- **Backup que confere a auditoria:** cada um compara o código anotado no anterior. Isso fecha o limite conhecido da E9 (apagar só os últimos eventos).
- **Varredura com o OWASP ZAP** contra a imagem de produção, montada do zero a cada execução.
- **Implantação por um comando** (`scripts\implantar.ps1`), com conferência no fim e volta para uma versão anterior.
- **Página de Ajuda** no sistema, com a parte de cada perfil, e roteiro de teste para os professores.

## Defeitos encontrados e corrigidos
1. **A fila parada não aparecia em lugar nenhum:** `/healthz` respondia "ok" mesmo sem ninguém lendo os boletins.
2. **A rotina das 3h não roda no horário** no servidor grátis, porque ele dorme sem visitas. A tarefa do computador agora o acorda todo dia.
3. No desenvolvimento do backup, os testes pegaram dois erros antes da entrega: a pasta de PDFs e fotos podia ficar de fora sem aviso, e o teste de restauração acusava diferença falsa se alguém usasse o sistema durante a cópia.
4. **Achados da varredura ZAP**, todos corrigidos:
   - arquivos estáticos podiam ser lidos por outros sites (`Access-Control-Allow-Origin: *`);
   - valor estranho no endereço derrubava a página com erro 500 em comparações, painel, relatórios e telas do estudante. Agora é ignorado ou vira 404, e `tests/test_parametros_estranhos.py` testa todos os parâmetros que cada tela lê;
   - **clique duplo em "Salvar"** mostrava erro 500 nos cadastros e nos usuários. O dado não se repetia, porque o banco recusava. Agora aparece o aviso "já existe".
5. Procurando casos parecidos, os testes mostraram que dois boletins da mesma turma lidos ao mesmo tempo podiam criar o mesmo estudante, e uma das leituras falhava. No Render isso não acontecia, porque a fila lê um por vez. Corrigido (`tests/test_envios_simultaneos.py`).

**Falha de processo:** o commit `290a711` foi implantado antes da leitura do resultado da varredura, que tinha falhado por causa dos erros 500. Os erros já existiam nas versões anteriores, e o site continuou no ar. O commit seguinte só foi implantado com a CI e a varredura aprovadas (`8c3c593`).

## Critérios de aceitação da E10
| Critério | Resultado | Prova |
|---|---|---|
| Implantação reproduzível pelo guia | OK | A cada envio, o GitHub Actions monta a imagem de produção do zero, com banco vazio, e o sistema sobe ([run 52850041575](https://github.com/acacio18/projeto-2/actions/runs/52850041575)). No Render, `scripts\implantar.ps1` publica e faz 7 conferências |
| HTTPS nota A em scanner TLS | Configuração conferida, sem nota oficial | Só TLS 1.2 e 1.3, certificado válido, HTTP levado para HTTPS e HSTS de 1 ano. O endereço não foi enviado a um scanner público (ver "Não verificado") |
| Restauração bem-sucedida com dados conferidos | OK | Banco de produção: 35 tabelas e 781 linhas restauradas num PostgreSQL 18 vazio, idênticas. `tests/ops/test_backup.py` repete o ciclo com dados de teste |
| Alertas disparam em falha simulada | OK | `tests/ops/test_monitoramento.py`. Backup atrasado, tarefa com erro, falta de espaço e auditoria adulterada: o site manda e-mail aos administradores. Fila parada, banco fora do ar e migração pendente: o `/readyz` acusa, e o computador avisa por e-mail |
| Varredura sem achado alto | OK, com exceções justificadas | [Run 52850041575](https://github.com/acacio18/projeto-2/actions/runs/52850041575), sem erro 500. Dois alertas altos e um médio foram avaliados e aceitos, com o motivo em `tests/apoio/resumo_zap.py`: a exportação da auditoria é um CSV que o navegador só baixa; a biblioteca dentro do Swagger UI tem falha em modos que ele não usa; e a página `/api/` precisa de estilo em linha |

## Pre-Delivery Checklist da skill (Ajuda e painel)
Imagens em `docs/evidencias/E10-telas/`, revisadas nos temas claro e escuro, a 1440, 768 e 375 px.

| Item | Situação | Como |
|---|---|---|
| Ícones de um conjunto só, sem emoji | OK | Lucide; ícone novo `circle-question-mark` |
| A cor não é o único indicador | OK | Etiquetas de saúde com ícone e texto |
| Contraste e nomes acessíveis | OK | axe sem violações nos dois temas, em 4 larguras |
| Nada escondido atrás do cabeçalho fixo | OK | Teste segue um link do sumário e confere a posição do título |
| Sem rolagem horizontal | OK | 375, 768, 1024 e 1440 px; o cabeçalho continua em uma linha |

## Verificações executadas
| Verificação | Resultado |
|---|---|
| pytest | **1453 testes** passaram, 7 pulados (as rotinas de capturas); cobertura 100% (linhas e desvios) |
| ruff, formatação, bandit, `makemigrations --check` | OK |
| pip-audit | Nenhuma vulnerabilidade nova (1 exceção antiga e justificada, do Pillow) |
| CI | Commit `8c3c593`, [run 52850041568](https://github.com/acacio18/projeto-2/actions/runs/52850041568): success, 1453 testes, cobertura 100% |
| Prova dos testes novos | Com os defeitos recolocados de propósito, os testes de valores estranhos e de envios simultâneos falham |
| Backup de produção | Rotina executada pelo Agendador do Windows em 30/12/2026, resultado 0. Tarefa diária às 12:30 |
| Servidor (Render) | Commit `8c3c593` no ar em 30/12/2026, com backup feito antes. `/readyz` completo, login, HSTS, CSP, painel e API fechados sem login e HTTP levado para HTTPS: tudo OK |

## Não verificado
- **Homologação com professores:** não foi feita.
- **Nota de um scanner TLS público** (como o SSL Labs): exigiria mandar o endereço do site a um serviço de terceiros. Quem quiser a nota pode consultar por conta própria.
- **Restauração até o fim na produção:** a troca de `DATABASE_URL` no Render por um banco restaurado está no guia, mas não foi ensaiada com o site no ar.
- **Uso simultâneo por muitas pessoas** no servidor grátis (0,1 CPU).

## Depende de outras pessoas
- Convite aos professores e retorno do roteiro.
- IFPB: autorização para dados reais, prazos de guarda e quem mantém o sistema (PRC-13 e PRC-14).
