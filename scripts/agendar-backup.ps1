<#
.SYNOPSIS
    Agenda (ou tira) a rotina diária de backup do SUAP V2 no Agendador de Tarefas do Windows.

.DESCRIPTION
    Cria a tarefa "SUAP V2 - backup diario", que roda scripts\backup-producao.ps1 com o usuário atual, sem
    senha guardada e sem permissão de administrador. Se o computador estiver desligado na hora, ela roda
    assim que ele ligar e o usuário entrar.

.PARAMETER Hora
    Hora do dia, no formato HH:mm.

.PARAMETER Remover
    Tira a tarefa. Os backups já feitos ficam.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\agendar-backup.ps1
.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\agendar-backup.ps1 -Remover
#>
[CmdletBinding()]
param(
    [string]$Hora = '12:30',
    [switch]$Remover
)

$Nome = 'SUAP V2 - backup diario'
if ($Remover) {
    Unregister-ScheduledTask -TaskName $Nome -Confirm:$false -ErrorAction Stop
    Write-Host "Tarefa '$Nome' removida. Os backups continuam na pasta."
    exit 0
}

$script = Join-Path $PSScriptRoot 'backup-producao.ps1'
$acao = New-ScheduledTaskAction -Execute 'powershell.exe' -WorkingDirectory (Split-Path -Parent $PSScriptRoot) `
    -Argument "-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$script`""
$gatilho = New-ScheduledTaskTrigger -Daily -At $Hora
$ajustes = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -RunOnlyIfNetworkAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 1) -MultipleInstances IgnoreNew
$quem = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $Nome -Action $acao -Trigger $gatilho -Settings $ajustes -Principal $quem -Force `
    -Description 'Confere o site do SUAP V2, faz o backup criptografado e testa a restauracao toda semana.' `
    -ErrorAction Stop | Out-Null
Write-Host "Tarefa '$Nome' agendada para todo dia às $Hora."
