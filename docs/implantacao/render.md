# Servidor de produção no Render (plano grátis)

Pedido do usuário em 23/12/2026: deixar o SUAP V2 num servidor grátis, para professores convidados
testarem pelo navegador. Na E10 (30/12/2026) o usuário definiu que este é o servidor do sistema (PRC-13).
Este guia diz como o servidor é montado; o dia a dia (atualizar, voltar versão, backup, restauração,
incidentes) está em `operacao.md`.

## Como fica

| Parte | Onde | Por quê |
|---|---|---|
| Site e fila de leitura | Render, *web service* grátis, região Virginia, imagem Docker (`Dockerfile`) | O Render monta a imagem a partir da `main` |
| Banco PostgreSQL | Neon, plano grátis, região AWS São Paulo, PostgreSQL 18 | O PostgreSQL grátis do Render é apagado em 30 dias; o Neon não expira. O banco fica longe do site (Virginia), por isso as telas fazem poucas consultas |
| PDFs e fotos | Dentro do banco (`apps/ops/armazenamento.py`) | O disco do Render grátis é apagado a cada reinício |
| E-mail | Apps Script do Google (`docs/implantacao/enviar-email.gs`) | O Render grátis bloqueia as portas de SMTP |
| OCR | Tesseract com `por`, instalado na imagem | O mesmo leitor do computador local |

`config/settings/render.py` reúne as diferenças: endereço público vindo do Render, HTTPS pelo proxy,
WhiteNoise para os arquivos estáticos, arquivos no banco, e-mail pelo Apps Script e fila com 1 processo.
`deploy/iniciar.sh` aplica as migrações, prepara o primeiro administrador, sobe a fila e sobe o site.

## Limites do plano grátis (conferidos em render.com/docs/free, 23/12/2026)

- Depois de 15 minutos sem acesso o serviço "dorme"; o primeiro acesso seguinte leva cerca de 1 minuto.
- 512 MB de memória e 0,1 CPU: leitura de PDF com texto leva segundos; OCR de PDF escaneado pode levar minutos.
- 750 horas por mês por conta; o serviço pode ser reiniciado a qualquer momento (nada se perde: tudo fica no banco).
- Sem terminal: o primeiro administrador é criado pelo comando `preparar_admin`, que roda a cada início.
- Neon grátis: 0,5 GB de dados.

## Acesso só por convite

Não existe cadastro aberto. O primeiro administrador (`SUAP_ADMIN_EMAIL`) recebe um convite por e-mail
para definir a senha; depois, ele convida os professores pela tela "Usuários". Os links dos e-mails usam
o endereço do Render (`RENDER_EXTERNAL_URL`, definido pelo próprio Render).

## Variáveis de ambiente do serviço

Ficam só no painel do Render (Environment), nunca no repositório:

| Variável | Valor |
|---|---|
| `DATABASE_URL` | conexão do Neon (`postgresql://…?sslmode=require`), a "direta", sem *pooler* |
| `DJANGO_SECRET_KEY` | gerada aleatoriamente |
| `AUDITORIA_CHAVE` | assina os eventos da auditoria; gerada aleatoriamente. **Não troque:** a conferência acusaria todos os eventos antigos. Cópia em `%USERPROFILE%\.suap_v2\auditoria_chave.txt` |
| `SUAP_ADMIN_EMAIL` e `SUAP_ADMIN_NOME` | o primeiro administrador |
| `DJANGO_EMAIL_APPS_SCRIPT_URL` e `DJANGO_EMAIL_APPS_SCRIPT_CHAVE` | o Apps Script publicado e a chave dele |
| `DJANGO_DEFAULT_FROM_EMAIL` | nome do remetente (o endereço é o da conta Google do script) |

Os segredos locais (chave da API do Render, conexão do Neon e chave do Apps Script) ficam em
`%USERPROFILE%\.suap_v2\`, como as outras senhas.

## Endereço IP de quem acessa

Toda requisição passa pela Cloudflare, que escreve o IP no cabeçalho `CF-Connecting-IP`. `config/settings/render.py`
manda o sistema ler esse cabeçalho; o endereço da conexão é o de uma máquina interna do Render.

## Atualizações

O *deploy* automático não funciona neste serviço: use `scripts\implantar.ps1` (`operacao.md`, seção 2). As migrações rodam no início.
O estado do serviço e do último *deploy* pode ser consultado pela API do Render com a chave guardada
(`GET https://api.render.com/v1/services/<id>/deploys`).
