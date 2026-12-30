<#
.SYNOPSIS
    Implanta uma versão no Render e confere se ela ficou de pé.

.DESCRIPTION
    Pede o deploy pela API do Render (a chave fica em %USERPROFILE%\.suap_v2\), espera terminar e faz a
    conferência básica: /readyz pronto, HTTPS obrigatório, cabeçalhos de segurança e login exigido.
    Sem -Commit, vai a última versão da main. Para voltar atrás, informe o commit anterior; antes, leia em
    docs\implantacao\operacao.md o que fazer quando a versão nova tinha migração de banco.

.PARAMETER Commit
    SHA do commit a implantar (de preferência, com a CI verde).

.PARAMETER SoConferir
    Não implanta nada: só confere o site que está no ar.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\implantar.ps1
.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\implantar.ps1 -Commit fd0c2e0
#>
[CmdletBinding()]
param(
    [string]$Commit = '',
    [switch]$SoConferir,
    [string]$Site = 'https://suap-v2.onrender.com'
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$Segredos = Join-Path $env:USERPROFILE '.suap_v2'

if (-not $SoConferir) {
    $chave = ([IO.File]::ReadAllText((Join-Path $Segredos 'render_api_key.txt'))).Trim()
    $servico = ([IO.File]::ReadAllText((Join-Path $Segredos 'render_servico_id.txt'))).Trim()
    $api = "https://api.render.com/v1/services/$servico/deploys"
    $cabecalhos = @{ Authorization = "Bearer $chave"; Accept = 'application/json' }
    $pedido = @{}
    if ($Commit) {
        $completo = (& git rev-parse --verify "$Commit^{commit}")
        if ($LASTEXITCODE -ne 0) { throw "Commit não encontrado: $Commit" }
        $pedido.commitId = $completo
    }
    $deploy = Invoke-RestMethod -Method Post -Uri $api -Headers $cabecalhos -ContentType 'application/json' `
        -Body ($pedido | ConvertTo-Json -Compress)
    Write-Host "Deploy $($deploy.id) pedido. Costuma levar de 2 a 5 minutos."
    $fim = (Get-Date).AddMinutes(20)
    do {
        Start-Sleep -Seconds 10
        $estado = Invoke-RestMethod -Uri "$api/$($deploy.id)" -Headers $cabecalhos
    } while ($estado.status -match 'created|queued|in_progress' -and (Get-Date) -lt $fim)
    if ($estado.status -ne 'live') {
        Write-Host "FALHA O deploy terminou como '$($estado.status)'. A versão anterior continua no ar." -ForegroundColor Red
        exit 1
    }
    Write-Host "OK    Commit $($estado.commit.id.Substring(0, 7)) no ar" -ForegroundColor Green
}

$script:falhas = 0
function Conferir([bool]$Passou, [string]$Descricao) {
    if ($Passou) { Write-Host "OK    $Descricao" -ForegroundColor Green }
    else { Write-Host "FALHA $Descricao" -ForegroundColor Red; $script:falhas++ }
}
function Pedir([string]$Endereco) {
    # curl.exe vem com o Windows 10; o Invoke-WebRequest do PowerShell 5.1 esconde as respostas de erro.
    return (& curl.exe -s -i --max-time 90 $Endereco) -join "`n"
}

$pronto = ''
for ($i = 0; $i -lt 20 -and $pronto -notmatch '"status": "ok"'; $i++) {
    if ($i) { Start-Sleep -Seconds 15 }
    $pronto = Pedir "$Site/readyz"
}
Conferir ($pronto -match '"status": "ok"') 'Site pronto: banco, migrações, fila, Tesseract e espaço (/readyz)'
if ($script:falhas) { Write-Host "      $(($pronto -split "`n")[-1])" -ForegroundColor Yellow }
$login = Pedir "$Site/entrar/"
Conferir ($login -match '^HTTP/\S+ 200') 'Página de login abre'
Conferir ($login -match '(?im)^strict-transport-security: max-age=31536000') 'HSTS de 1 ano'
Conferir ($login -match "(?im)^content-security-policy: default-src 'self'") 'Política de conteúdo (CSP)'
Conferir ((Pedir "$Site/painel/") -match '^HTTP/\S+ 302') 'O painel exige login'
Conferir ((Pedir "$Site/api/v1/eu/") -match '^HTTP/\S+ 401') 'A API exige credencial'
Conferir ((Pedir ($Site -replace '^https', 'http')) -match '^HTTP/\S+ 301') 'HTTP é levado para HTTPS'
if ($script:falhas) { exit 1 }
Write-Host 'Implantação conferida.' -ForegroundColor Cyan
