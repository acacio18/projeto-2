# Evidência — E8: API e documentação (IDs 12, 28 e 29) — 29/12/2026

Autorizada pelo usuário em 29/12/2026 ("Agora pode começar a etapa 8"). O guia para quem vai ligar outro sistema está em `docs/design/api.md`, e as decisões, em `docs/planejamento/14-decisoes-pendencias.md` ("Decisões da E8").

## O que foi feito
- **API REST (ID 29):** 34 operações em `/api/v1/`, com páginas, filtros e respostas sempre em JSON.

| Grupo | O que faz |
|---|---|
| Acesso | Diz em nome de quem a credencial age e até quando vale |
| Cadastros | Lista, mostra, cria e altera cursos, turmas, disciplinas e diários |
| Notas e análises | Versões e notas do diário; indicadores do diário, da turma e do estudante; estudantes em risco |
| Estudantes | Lista (com busca) e detalhe |
| Boletins | Envia PDFs ou ZIP e acompanha a leitura |
| Relatórios | Gera nos 4 formatos da E7; o PDF grande vai para a fila |

- **Integrações (ID 12):** em **Cadastros → Integrações**, o administrador cria um token que age em nome de uma pessoa. A integração alcança só o que essa pessoa vê e, dentro disso, só o que as permissões escolhidas liberam.
- **Documentação (ID 28):** a página `/api/` (Swagger UI) pede login e permite testar cada endpoint. O arquivo OpenAPI 3.1 pode ser baixado.
- **Proteção:**
  - o banco guarda só o SHA-256 do token, que aparece uma única vez;
  - token revogado, vencido ou de pessoa desativada responde 401 na hora, sempre com o mesmo texto;
  - endpoint que não declara a permissão exigida recusa qualquer integração;
  - pelo navegador, gravar exige o CSRF;
  - limite de 120 requisições por minuto, e 20 para envios e relatórios;
  - a auditoria grava por qual integração cada ação veio;
  - nada da página de documentação vem de fora do sistema.

## O que a API não faz, de propósito
- Não confirma nem descarta notas: a conferência é do professor, na tela.
- Não exclui cadastros e não entrega fotos.
- O filtro de estudantes por turma ou diário só considera os diários visíveis. Sem isso, um professor descobriria em que outros diários o estudante está.

## Defeitos encontrados e corrigidos
1. **Contrato errado nas listas:** o OpenAPI dizia que `next` e `previous` são sempre texto, mas são nulos na última e na primeira página. Foi a comparação das respostas reais com o contrato que mostrou.
2. **Ordem dos endpoints mudava a cada execução:** agora é fixa, e o arquivo sai sempre igual.
3. **Formulário de integração enviado totalmente vazio** não mostrava os erros.
4. **Borda vermelha dos campos com erro (desde a E1):** não aparecia em campos de texto, só nas listas de escolha.
5. **Swagger UI:** cores sem contraste, exemplos que o teclado não rolava e listas sem nome para o leitor de tela. Tudo corrigido na página.
6. **Guia da API:** um exemplo usava um formato que não existe. Os comandos do guia agora são executados pelos testes.

## Critérios de aceitação da E8
| Critério | Resultado | Prova |
|---|---|---|
| 100% dos endpoints documentados | OK | `test_contrato_valido_e_completo`, `test_toda_rota_da_api_esta_no_contrato` |
| 100% dos endpoints com teste de permissão | OK | Tabela `OPERACOES`, com as 34 operações: `test_sem_credencial_ou_com_token_errado_responde_401`, `test_so_com_a_permissao_certa_e_a_resposta_segue_o_contrato`, `test_professor_de_fora_nao_ve_nem_grava`, `test_quem_ve_mas_nao_gerencia_recebe_403`. Operação nova sem linha na tabela faz o teste falhar |
| Respostas de acordo com o OpenAPI | OK | As respostas reais em JSON são validadas contra o próprio documento |
| Token revogado → 401 | OK | `test_revogada_expirada_ou_suspensa_responde_401_igual`, `test_admin_cria_copia_e_revoga` |
| Limite de requisições | OK | `test_limite_por_credencial`, `test_limite_menor_so_para_o_que_pesa` |
| Mesmos números do painel | OK | `test_indicadores_sao_os_mesmos_do_relatorio`, `test_riscos_do_mais_alto_para_o_mais_baixo`, `test_notas_sao_as_do_boletim` |
| Envio reaproveita a E3 | OK | `test_boletim_enviado_e_lido_mas_nao_confirmado` |
| Documentação só com login | OK | `test_contrato_e_documentacao_pedem_login` |
| Uso real, por HTTP | OK | `test_comandos_do_guia` (com o curl), `test_testar_um_endpoint_na_documentacao` (consulta e gravação no navegador, sem pedido para outro site) |

## Pre-Delivery Checklist da skill (telas novas)
Imagens em `docs/evidencias/E8-telas/`. As telas foram revisadas nos temas claro e escuro, a 1440 e a 375 px.

| Item | Situação | Como |
|---|---|---|
| Ícones de um conjunto só, sem emoji | OK | 3 ícones Lucide novos (`plug`, `code`, `copy`); os do Swagger UI são dele |
| Uma ação principal por tela | OK | "Nova integração", "Criar token", "Copiar token" |
| A cor não é o único indicador | OK | Situação com texto e ícone; métodos HTTP escritos |
| Contraste e nomes acessíveis | OK | axe sem violações nos dois temas, inclusive com os endpoints abertos |
| Alvos de toque | Parcial | 44 px nas telas do sistema; os botões internos do Swagger UI são menores |
| Sem rolagem horizontal | OK | 375, 768, 1024 e 1440 px |
| Ação sem volta pede confirmação | OK | Revogar tem página própria, que explica o efeito |

## Verificações executadas
| Verificação | Resultado |
|---|---|
| pytest | **1002 testes** passaram, 4 pulados (as rotinas de capturas); cobertura 100% (linhas e desvios). Localmente, 913 rodaram antes do commit; os 89 de `tests/apoio` ficaram fora da divisão em grupos por engano e rodaram depois |
| ruff, formatação, bandit | OK |
| pip-audit | Nenhuma vulnerabilidade nova (1 exceção antiga e justificada, do Pillow) |
| `spectacular --validate --fail-on-warn` | Contrato válido, sem avisos |
| `makemigrations --check` | Nenhuma mudança pendente |
| `collectstatic` com a configuração do Render | OK |
| `check --deploy` | Só o aviso do HSTS, previsto para a E9 e a E10 |
| CI | Commit `3f58561`, [run 52545023495](https://github.com/acacio18/projeto-2/actions/runs/52545023495): success, 1002 testes, cobertura 100% numa execução só |
| Servidor de testes (Render) | Deploy do mesmo commit no ar; `/healthz` 200, `/api/` pede login (302), `/api/v1/eu/` e o OpenAPI sem credencial respondem 401. O uso com token não foi conferido lá |

## Não verificado
- **Integração com um sistema real de terceiros:** só foram usados o curl, o navegador e os testes.
- **Textos do Swagger UI em português:** os botões da ferramenta ("Try it out", "Execute") são em inglês e não têm tradução oficial.

## Para a E9
- O Swagger UI usa estilos em linha: a política de segurança (CSP) precisa de uma regra para `/api/`.
- Decidir se as consultas pela API também entram na auditoria.

## Próximo passo (aguarda autorização)
- **E9: segurança e auditoria** (ID 13 e revisão geral).
