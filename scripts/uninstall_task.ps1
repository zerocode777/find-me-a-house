#Requires -Version 5.1
$ErrorActionPreference = 'Stop'
Unregister-ScheduledTask -TaskName 'FindMeAHouse-DailyScrape' -Confirm:$false
Write-Host "Unregistered scheduled task 'FindMeAHouse-DailyScrape'."
