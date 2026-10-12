<#
.SYNOPSIS
    Usuwa usługę i skróty. Dane (baza, kopie) zostają, chyba że podasz -RemoveData.
#>
param(
    [string]$DataDir = (Join-Path $env:ProgramData 'OsobistyAsystent'),
    [switch]$RemoveData
)

. (Join-Path $PSScriptRoot 'common.ps1')

Assert-Admin
Update-SessionPath
Write-Step 'Usuwam usługę'
Remove-ServiceIfPresent $DataDir
if (Test-Command 'tailscale') { Invoke-Native 'tailscale' @('serve', 'reset') | Out-Null }
foreach ($folder in @([Environment]::GetFolderPath('CommonDesktopDirectory'), [Environment]::GetFolderPath('CommonPrograms'))) {
    Remove-Item -Force -ErrorAction SilentlyContinue (Join-Path $folder 'Osobisty asystent.lnk')
}
if ($RemoveData) {
    Write-Step "Usuwam dane: $DataDir"
    Remove-Item -Recurse -Force $DataDir
} else {
    Write-Note "Dane zostały w $DataDir (baza i kopie zapasowe)."
}
Write-Host 'Odinstalowano.' -ForegroundColor Green
