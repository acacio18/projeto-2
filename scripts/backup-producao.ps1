<#
.SYNOPSIS
    Rotina diária do computador para o SUAP V2 de produção: confere o site, faz o backup e testa a restauração.

.DESCRIPTION
    Lê os segredos de %USERPROFILE%\.suap_v2\ (nunca do repositório), aponta o Django para o banco de
    produção e roda "manage.py rotina_de_backup". O resultado fica no registro
    %USERPROFILE%\Backups SUAP V2\rotina.log. Termina com código 1 se algo falhar.
    Normalmente quem chama é a tarefa agendada (scripts\agendar-backup.ps1). Guia: docs\implantacao\operacao.md.

.PARAMETER Site
    Endereço do site a conferir.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\backup-producao.ps1
#>
[CmdletBinding()]
param(
    [string]$Site = 'https://suap-v2.onrender.com'
)

$Raiz = Split-Path -Parent $PSScriptRoot
$Segredos = Join-Path $env:USERPROFILE '.suap_v2'
$Pasta = Join-Path $env:USERPROFILE 'Backups SUAP V2'
New-Item -ItemType Directory -Force $Pasta | Out-Null
$Registro = Join-Path $Pasta 'rotina.log'

function Ler-Segredo([string]$Nome) {
    $arquivo = Join-Path $Segredos $Nome
    if (-not (Test-Path $arquivo)) { throw "Falta o arquivo $arquivo" }
    return ([IO.File]::ReadAllText($arquivo)).Trim()
}

function Anotar([string]$Texto) {
    Write-Host $Texto
    [IO.File]::AppendAllText($Registro, "$(Get-Date -Format 'dd/MM/yyyy HH:mm:ss') $Texto`r`n")
}

$codigo = 1
Push-Location $Raiz
try {
    $env:PYTHONIOENCODING = 'utf-8'
    [Console]::OutputEncoding = [Text.Encoding]::UTF8
    $env:DJANGO_SETTINGS_MODULE = 'config.settings.render'
    $env:DATABASE_URL = Ler-Segredo 'neon_database_url.txt'
    $env:AUDITORIA_CHAVE = Ler-Segredo 'auditoria_chave.txt'
    $env:DJANGO_EMAIL_APPS_SCRIPT_URL = Ler-Segredo 'apps_script_url.txt'
    $env:DJANGO_EMAIL_APPS_SCRIPT_CHAVE = Ler-Segredo 'apps_script_chave.txt'
    $env:DJANGO_DEFAULT_FROM_EMAIL = 'SUAP V2 <nao-responda@localhost>'
    $env:DJANGO_EMAIL_BACKEND = 'apps.ops.email_apps_script.EmailPeloAppsScript'
    $env:DJANGO_ENDERECO_PUBLICO = $Site
    $env:DJANGO_LOG_LEVEL = 'WARNING'
    $env:BACKUP_PASTA = $Pasta
    $env:BACKUP_CHAVE_ARQUIVO = Join-Path $Segredos 'backup_chave.txt'
    # O pg_dump precisa ser da versão do servidor (o Neon usa a 18; o PostgreSQL local é o 16).
    $env:BACKUP_POSTGRES_BIN = Join-Path $Segredos 'postgresql-18\pgsql\bin'

    # A saída de erro do Python vem junto pelo cmd: no PowerShell 5.1, redirecioná-la vira exceção.
    $python = Join-Path $Raiz '.venv\Scripts\python.exe'
    & cmd.exe /c "`"$python`" manage.py rotina_de_backup --site $Site 2>&1" | ForEach-Object { Anotar $_ }
    $codigo = $LASTEXITCODE
} catch {
    Anotar "A rotina não chegou a rodar: $($_.Exception.Message)"
} finally {
    Pop-Location
}
Anotar $(if ($codigo -eq 0) { 'Rotina concluída.' } else { 'Rotina com FALHA.' })
exit $codigo
