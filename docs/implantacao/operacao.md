# Guia de operação do SUAP V2

Para quem cuida do sistema no ar. Montagem do servidor: `render.md`. Segurança: `../design/seguranca.md`.

Todos os comandos rodam no PowerShell, na pasta do projeto. Os segredos ficam em `%USERPROFILE%\.suap_v2\`
e nunca entram no repositório.

## 1. O que roda onde

| Parte | Lugar |
|---|---|
| Site e fila | Render, serviço `suap-v2` (https://suap-v2.onrender.com) |
| Banco, PDFs e fotos | Neon (PostgreSQL 18, São Paulo) |
| E-mail | Apps Script da conta Google do projeto |
| Backup, teste de restauração e vigia do site | Computador do responsável, tarefa agendada "SUAP V2 - backup diario" |

O site e o computador vigiam um ao outro. O computador confere o site todo dia. O site avisa os
administradores por e-mail se passar 3 dias sem backup.

## 2. Atualizar o sistema

1. Confira se a CI do commit está verde: https://github.com/acacio18/projeto-2/actions
2. Se houver migração nova, faça um backup antes: `scripts\backup-producao.ps1`.
3. Implante e confira:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\implantar.ps1
```

O script espera o Render terminar e confere banco, fila, migrações, HTTPS, cabeçalhos e login. Se o deploy
falhar, a versão anterior continua no ar.

Só conferir o que está no ar: `scripts\implantar.ps1 -SoConferir`.

## 3. Voltar para a versão anterior

```powershell
git log --oneline -5
powershell -ExecutionPolicy Bypass -File scripts\implantar.ps1 -Commit <sha anterior>
```

Isto troca o programa, mas não desfaz migrações. Olhe o que mudou no banco:

```powershell
git diff --name-only <sha anterior> HEAD -- "*/migrations/*"
```

- **Nada listado:** pode voltar.
- **Só tabela ou coluna nova que aceita ficar vazia:** pode voltar; a versão antiga ignora o que não conhece.
- **Coluna apagada, renomeada ou obrigatória:** não volte o programa. Corrija e implante uma versão nova, ou
  restaure o backup feito antes da atualização (seção 5).

## 4. Backup

A tarefa agendada roda todo dia às 12h30, ou assim que o computador ligar. Ela confere o site, copia o banco,
criptografa, confere o arquivo e, uma vez por semana, restaura tudo num PostgreSQL temporário e compara
tabela por tabela.

| O quê | Onde |
|---|---|
| Backups | `%USERPROFILE%\Backups SUAP V2\` |
| Registro das execuções | `rotina.log`, na mesma pasta |
| Chave que abre os backups | `%USERPROFILE%\.suap_v2\backup_chave.txt` |
| Programas do PostgreSQL 18 | `%USERPROFILE%\.suap_v2\postgresql-18\` |

Ficam o último backup de cada um dos 7 dias, 4 semanas e 12 meses mais recentes; os outros são apagados.

**Guarde fora deste computador:**
- **a chave** (num gerenciador de senhas, por exemplo): sem ela nenhum backup abre;
- **uma cópia da pasta de backups** de vez em quando (pendrive ou nuvem). Os arquivos são criptografados, mas
  não os deixe junto com a chave.

```powershell
powershell -ExecutionPolicy Bypass -File scripts\backup-producao.ps1          # um backup agora
powershell -ExecutionPolicy Bypass -File scripts\agendar-backup.ps1           # agendar (-Hora 18:00 muda a hora)
powershell -ExecutionPolicy Bypass -File scripts\agendar-backup.ps1 -Remover  # parar; os arquivos ficam
```

Em outro computador, instale o ambiente do projeto (`README.md`), copie a pasta `.suap_v2` e agende.

## 5. Restaurar

Use quando o banco se perdeu ou os dados foram estragados. O destino é sempre um banco **novo e vazio**: o
comando se recusa a escrever por cima de dados.

1. No painel do Neon, crie um projeto (região São Paulo, PostgreSQL 18) e copie a conexão.
2. Salve a conexão em `%USERPROFILE%\.suap_v2\neon_novo.txt`.
3. Restaure:

```powershell
$env:BACKUP_POSTGRES_BIN = "$env:USERPROFILE\.suap_v2\postgresql-18\pgsql\bin"
.\.venv\Scripts\python manage.py restaurar_backup "$env:USERPROFILE\Backups SUAP V2\<arquivo>.backup" `
    --para-arquivo "$env:USERPROFILE\.suap_v2\neon_novo.txt"
```

4. Se aparecer "Restaurado e conferido", troque `DATABASE_URL` no Render (Environment) pela conexão nova.
   `AUDITORIA_CHAVE` continua a mesma.
5. Troque também o conteúdo de `neon_database_url.txt` e rode `scripts\implantar.ps1 -SoConferir`.
6. Peça aos professores para reenviar os boletins mandados depois do backup.

O que se perde: o que entrou depois do último backup (até 1 dia com o computador ligado). Os PDFs originais
continuam no SUAP. Para um acidente percebido na hora, veja antes se o Neon ainda oferece voltar no tempo
(menu *Restore* do projeto).

## 6. Monitoramento

| Endereço ou lugar | O que diz |
|---|---|
| `/healthz` | O site, o banco e o Tesseract respondem |
| `/readyz` | Também a fila, as migrações e o espaço. 200 = pronto; 503 = iniciando ou com falha |
| Painel do administrador, "Saúde" | O mesmo, mais auditoria, último backup e tarefas com erro |
| E-mail "[SUAP V2] O sistema precisa de atenção" | Auditoria adulterada, backup atrasado, pouco espaço, tarefa com erro, site fora do ar ou backup que falhou |
| Render, aba *Logs* | O log do servidor, sem dados pessoais |

O servidor grátis dorme depois de 15 minutos sem visitas. Ao acordar, `/readyz` responde "iniciando" por um
ou dois minutos: é normal.

## 7. Incidentes

| O que acontece | O que fazer |
|---|---|
| Site não abre | Espere 2 minutos e rode `scripts\implantar.ps1 -SoConferir`. Veja os *Logs* no Render e https://status.render.com |
| Site abre, mas os boletins não são lidos | A fila parou. No Render, *Manual Deploy > Restart service* |
| Erro depois de uma atualização | Volte a versão (seção 3) |
| Banco não responde | Veja o painel do Neon: cota do mês esgotada ou serviço fora. Se os dados se perderam, seção 5 |
| **Espaço** acabando (limite do Neon grátis: 512 MB) | Veja o tamanho no painel do Neon. O que ocupa mais são os PDFs e as fotos. Contrate um plano maior ou defina com a instituição o que pode ser apagado |
| Auditoria adulterada | Não apague nada. Faça um backup dos arquivos existentes em outro lugar, troque a senha do banco no Neon e veja `../design/seguranca.md` |
| Senha ou chave vazou | Troque no serviço de origem (Neon, Render ou Apps Script), atualize a variável no Render e o arquivo em `.suap_v2`. **Nunca troque `AUDITORIA_CHAVE`** |
| Dado de estudante exposto | Desative a conta envolvida, guarde a exportação da auditoria e avise a direção e o encarregado de dados (DPO) do IFPB |
| E-mails não saem | Confira se o Apps Script continua publicado e se a cota diária do Gmail não acabou |

## 8. Primeiro administrador de um servidor novo

Defina `SUAP_ADMIN_EMAIL` e `SUAP_ADMIN_NOME` no Render. Ao iniciar, o sistema cria a conta e envia o convite
por e-mail. Com terminal, também serve `manage.py createsuperuser`.
