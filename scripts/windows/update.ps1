<#
.SYNOPSIS
    Aktualizuje asystenta: kopia bazy, nowa wersja kodu, migracje, restart.
    Jeśli po aktualizacji asystent nie wstanie, wraca do poprzedniej wersji kodu i bazy.
#>
param(
    [string]$DataDir = (Join-Path $env:ProgramData 'OsobistyAsystent'),
    [int]$Port = 8765,
    [switch]$NoPull
)

. (Join-Path $PSScriptRoot 'common.ps1')

Assert-Admin
Update-SessionPath
$hasGit = (Test-Path (Join-Path $RepoRoot '.git')) -and (Test-Command 'git')
$previous = $null
if ($hasGit) { $previous = (& git -C $RepoRoot rev-parse HEAD).Trim() }

Write-Step 'Kopia bazy przed aktualizacją'
$env:ASYSTENT_DATA_DIR = $DataDir
$backup = (& (Get-VenvPython) -m asystent backup | Select-Object -Last 1).Trim()
Write-Ok $backup

$serviceExists = [bool](Get-Service -Name $ServiceId -ErrorAction SilentlyContinue)
if ($serviceExists) { Stop-Service -Name $ServiceId -Force }

function Update-Code {
    Install-Backend (Join-Path $DataDir 'python')
    Build-Frontend
    Invoke-Asystent $DataDir @('migrate')
}

try {
    if ($hasGit -and -not $NoPull) {
        Write-Step 'Pobieram nową wersję'
        Invoke-Checked 'git' @('-C', $RepoRoot, 'pull', '--ff-only')
    } elseif (-not $hasGit) {
        Write-Note 'Brak repozytorium git: aktualizuję z plików, które są na dysku.'
    }
    Update-Code
    if ($serviceExists) {
        Start-Service -Name $ServiceId
        if (-not (Wait-Healthy $Port)) { throw 'Asystent nie odpowiada po aktualizacji.' }
    }
    Write-Host "`nZaktualizowano." -ForegroundColor Green
} catch {
    Write-Host "`nAktualizacja nie powiodła się: $_" -ForegroundColor Red
    if ($serviceExists) { Stop-Service -Name $ServiceId -Force -ErrorAction SilentlyContinue }
    if ($previous) {
        Write-Step "Wracam do poprzedniej wersji ($previous)"
        Invoke-Checked 'git' @('-C', $RepoRoot, 'reset', '--hard', $previous)
        Copy-Item -Force $backup (Join-Path $DataDir 'asystent.db')
        Remove-Item -Force -ErrorAction SilentlyContinue (Join-Path $DataDir 'asystent.db-wal'), (Join-Path $DataDir 'asystent.db-shm')
        Update-Code
    }
    if ($serviceExists) { Start-Service -Name $ServiceId }
    exit 1
}
