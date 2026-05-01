#Requires -Version 5.1
$ErrorActionPreference = 'Stop'

$repo = (Resolve-Path "$PSScriptRoot\..").Path
$pythonExe = Join-Path $repo ".venv\Scripts\python.exe"
$args = "-m scraper.main --once"

if (-not (Test-Path $pythonExe)) {
    Write-Error ".venv not found at $pythonExe — run 'uv sync' first."
}

$action = New-ScheduledTaskAction -Execute $pythonExe -Argument $args -WorkingDirectory $repo
$trigger = New-ScheduledTaskTrigger -Daily -At 8:00am
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 2)
$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive

Register-ScheduledTask `
  -TaskName 'FindMeAHouse-DailyScrape' `
  -Action $action `
  -Trigger $trigger `
  -Settings $settings `
  -Principal $principal `
  -Description 'Daily real-estate scrape for find-me-a-house' `
  -Force | Out-Null

Write-Host "Registered scheduled task 'FindMeAHouse-DailyScrape' (daily 08:00, runs at next boot if missed)."
