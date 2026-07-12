[CmdletBinding()]
param([string]$TaskName = "TechNewsCrawler0800")

$ErrorActionPreference = "Stop"
Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
Write-Host "Removed task '$TaskName'."

