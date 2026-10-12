<#
.SYNOPSIS
    Instaluje Osobistego asystenta na Windows 11 jako usługę uruchamianą razem z systemem.
.EXAMPLE
    powershell -ExecutionPolicy Bypass -File scripts\windows\install.ps1
#>
param(
    [string]$DataDir = (Join-Path $env:ProgramData 'OsobistyAsystent'),
    [int]$Port = 8765,
    [switch]$NoService,
    [switch]$NoShortcut,
    [switch]$Tailscale
)

. (Join-Path $PSScriptRoot 'common.ps1')

Assert-Admin
Update-SessionPath
Write-Host "Osobisty asystent: instalacja z $RepoRoot" -ForegroundColor Cyan
Write-Host "Dane: $DataDir   Port: $Port"

Protect-DataDir $DataDir
Test-BitLocker
Ensure-Uv
Ensure-Node
Install-Backend (Join-Path $DataDir 'python')
Build-Frontend

Write-Step 'Przygotowuję bazę danych'
Invoke-Asystent $DataDir @('migrate')

if ($NoService) {
    Write-Note 'Pominięto usługę (-NoService). Uruchomienie ręczne: .venv\Scripts\python.exe -m asystent serve'
} else {
    Install-Service $DataDir $Port
    Write-Step 'Sprawdzam, czy asystent odpowiada'
    if (-not (Wait-Healthy $Port)) { throw "Asystent nie odpowiada na porcie $Port. Logi: $DataDir\logs" }
    Write-Ok "Działa: http://127.0.0.1:$Port"
}

if (-not $NoShortcut) { New-AppShortcut $Port }
if ($Tailscale) { Enable-TailscaleServe $Port }

Write-Host "`nGotowe. Otwórz http://127.0.0.1:$Port i ustaw hasło do panelu." -ForegroundColor Green
