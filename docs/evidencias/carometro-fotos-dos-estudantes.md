# Evidência — Carômetro da turma: foto do estudante ao clicar no nome — 17/12/2026

Pedido do usuário em 17/12/2026: enviar, junto com os boletins, o carômetro da turma exportado pelo SUAP e mostrar a foto do aluno ao clicar no nome, para o professor reconhecer quem é. O usuário mandou um carômetro real como **modelo do formato**. Esse PDF não foi copiado para o projeto nem usado no site: dele foram medidos só a grade, os tamanhos e as fontes.

## Formato do carômetro do SUAP (medido no exemplo)
- **Página e grade:** A4 em pé, com 5 colunas por 4 linhas (20 alunos por página).
- **Em cada célula:**
  - foto de 150 × 200 px (90 × 120 pt);
  - logo abaixo, a matrícula de 12 dígitos em Helvetica Bold 11,2;
  - embaixo, o nome em Helvetica 8, com uma ou duas linhas.
- **Sem foto:** silhueta cinza.
- **Conferência no exemplo real:** 41 células, 38 fotos e 3 silhuetas; todos os nomes completos.

## O que foi feito
- **Leitor (`apps/academico/carometro.py`):**
  - acha cada matrícula de 12 dígitos e pega a foto logo acima dela (até 30 pt) e o nome logo abaixo;
  - renderiza a página a 200 dpi e recorta a foto, que é guardada em JPEG de até 300 × 400;
  - reconhece a silhueta cinza (sem cor) e não a guarda;
  - recusa PDF sem matrículas ou sem fotos, como um boletim enviado no campo errado.
- **Fotos (`FotoEstudante`, migração `academico/0002`):**
  - uma foto por matrícula, sem ligação direta com `Estudante`: o carômetro pode chegar antes do boletim;
  - um carômetro novo substitui a foto anterior, e o arquivo antigo é apagado depois do commit;
  - cada envio gera o evento de auditoria `CAROMETRO_RECEBIDO` (migração `auditoria/0006`), só com as contagens.
- **Envio:** novo campo "Carômetro da turma (PDF, opcional)" em **Importações → Enviar boletins**.
  - Pode ir junto com os boletins ou sozinho.
  - A mensagem diz quantas fotos foram guardadas, quantos alunos estão sem foto no SUAP e quantos ainda não estão em nenhum diário.
- **Exibição:** nas três abas do diário (notas, análise e riscos), o nome de quem tem foto vira um botão com um ícone.
  - **Ao clicar,** abre um cartão com a foto, o nome e a matrícula, com o fundo escurecido.
  - **Como funciona:** usa o `popover` nativo do navegador, sem JavaScript. Fecha com Esc, com um clique fora ou pelo botão "Fechar".
  - **Carregamento:** a foto só é baixada quando o cartão abre (`loading="lazy"`).
  - **Comparações:** não mostram fotos, como pedido.
- **Carômetro simulado** (`docs/referencias/carometros/simulados/`, gerado por `tests/apoio/carometro_simulado.py`), no mesmo formato do SUAP:
  - os 32 alunos do boletim de exemplo, com as mesmas matrículas, mais 2 alunos fora dos boletins;
  - 3 silhuetas de "sem foto";
  - **rostos desenhados pelo programa.**

## Decisões
| Assunto | Decisão |
|---|---|
| Imagens do carômetro simulado | O usuário sugeriu fotos de pessoas públicas, personagens de desenho ou rostos feitos por IA. Foto de pessoa real tem direito de imagem e direito autoral, e personagens conhecidos têm direito autoral. Como o repositório é público, os rostos foram **desenhados pelo próprio programa** (avatares em estilo de desenho, com o uniforme verde e branco). Rostos realistas por IA (por exemplo, pelo Canva da conta do usuário) ficam como opção, se o usuário quiser. |
| Proteção dos dados (LGPD, Art. 14: dados de adolescentes) | As fotos ficam na pasta privada de mídia, com nome aleatório e sem endereço público. A rota `/estudantes/<matrícula>/foto/` exige login e só entrega a foto a quem vê algum diário do estudante, a quem enviou o carômetro ou ao administrador; para os demais, responde 404, sem revelar se a foto existe. A resposta tem `Cache-Control: private`. O uso com dados reais segue a pendência PRC-14 (orientação do encarregado de dados do IFPB). |
| Ligação pela matrícula | A matrícula é única e é a mesma no boletim e no carômetro; o nome pode variar e serve só para conferência. |

## Testes
- **`tests/academico/test_carometro.py` (10 testes):**
  - leitura de todas as células, com nomes de duas linhas e silhuetas;
  - recusa de PDF sem carômetro;
  - matrícula repetida e célula sem imagem;
  - gravação, substituição com o arquivo antigo apagado, e auditoria;
  - mensagens;
  - recusas: não PDF, boletim no lugar do carômetro, usuário inativo;
  - **quem vê a foto:** o dono do diário, quem enviou e o administrador veem; outro professor recebe 404; sem login, vai para a entrada;
  - envio sozinho, junto com o boletim, vazio e inválido;
  - botão com a foto nas três abas, e só para quem tem foto.
- **`test_clicar_no_nome_mostra_a_foto_do_carometro` (Chromium):** o clique abre o cartão, a foto carrega de verdade (`naturalWidth > 0`) e o Esc fecha.
- **Capturas** em `docs/evidencias/carometro-telas/`, nos temas claro e escuro e no celular, revisadas. Ajuste feito na revisão: no celular, o cartão herdava o negrito da célula da tabela.
- **Verificações:** `test.ps1` com as 5 etapas OK; **651 passed, 1 skipped**; cobertura **100%**. CI (commit `be7e491`): [run 50145870481](https://github.com/acacio18/projeto-2/actions/runs/50145870481), success.
