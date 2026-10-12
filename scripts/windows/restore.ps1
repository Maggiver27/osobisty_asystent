<#
.SYNOPSIS
    Przywraca bazę asystenta z kopii zapasowej: zatrzymuje usługę, podmienia bazę (bieżąca trafia
    najpierw do kopii „przed-przywroceniem”), uruchamia usługę i sprawdza, czy działa.
.EXAMPLE
    scripts\windows\restore.ps1                       # lista ostatnich kopii
    scripts\windows\restore.ps1 -Backup asystent-20261012-030000-auto.db
#>
param(
    [string]$Backup,
    [string]$DataDir = (Join-Path $env:ProgramData 'OsobistyAsystent'),
    [int]$Port = 8765
)

. (Join-Path $PSScriptRoot 'common.ps1')

Assert-Admin
$backups = Join-Path $DataDir 'backups'
if (-not $Backup) {
    Write-Step "Ostatnie kopie w $backups"
    Get-ChildItem $backups -Filter 'asystent-*.db' -ErrorAction SilentlyContinue |
        Sort-Object Name -Descending | Select-Object -First 15 |
        ForEach-Object { Write-Host "    $($_.Name)" }
    Write-Note 'Wybierz plik: scripts\windows\restore.ps1 -Backup NAZWA_PLIKU'
    exit 1
}

$env:ASYSTENT_DATA_DIR = $DataDir
$env:ASYSTENT_PORT = "$Port"
$service = Get-Service -Name $ServiceId -ErrorAction SilentlyContinue
if ($service -and $service.Status -ne 'Stopped') {
    Write-Step 'Zatrzymuję usługę'
    Stop-Service -Name $ServiceId -Force
    Start-Sleep -Seconds 2
}

Write-Step "Przywracam bazę z $Backup"
$code = Invoke-Native (Get-VenvPython) @('-m', 'asystent', 'restore', $Backup)

if ($service) {
    Write-Step 'Uruchamiam usługę'
    Start-Service -Name $ServiceId
    if (-not (Wait-Healthy $Port)) { throw "Asystent nie odpowiada po przywróceniu. Logi: $DataDir\logs" }
}
if ($code -ne 0) { throw 'Przywracanie nie powiodło się (szczegóły powyżej); baza została bez zmian.' }
Write-Host "`nPrzywrócono." -ForegroundColor Green
