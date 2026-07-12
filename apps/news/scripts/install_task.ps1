[CmdletBinding()]
param(
    [string]$TaskName = "TechNewsCrawler0800",
    [string]$At = "08:00"
)

$ErrorActionPreference = "Stop"
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Runner = Join-Path $ProjectRoot "run_crawl.cmd"
$Python = Join-Path $ProjectRoot ".venv\Scripts\python.exe"

if (-not (Test-Path $Python)) {
    throw "Missing .venv. Run .\setup.ps1 before installing the task."
}

$Action = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/d /c `"`"$Runner`"`"" -WorkingDirectory $ProjectRoot
# Trigger once at 00:00 and repeat every 1 hour indefinitely
$Trigger = New-ScheduledTaskTrigger -Once -At "00:00" -RepetitionInterval (New-TimeSpan -Hours 1)
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 1)
$Principal = New-ScheduledTaskPrincipal -UserId ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited

Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Settings $Settings -Principal $Principal -Description "Collect technology RSS news into local SQLite hourly." -Force | Out-Null
Write-Host "Installed task '$TaskName' to repeat hourly."
Write-Host "Test it with: Start-ScheduledTask -TaskName '$TaskName'"

