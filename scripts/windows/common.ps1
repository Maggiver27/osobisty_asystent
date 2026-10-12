# Wspólne funkcje instalatora (Windows PowerShell 5.1 i PowerShell 7).

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

$ServiceId = 'OsobistyAsystent'
$WinSWUrl = 'https://github.com/winsw/winsw/releases/download/v2.12.0/WinSW-x64.exe'
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path

function Write-Step([string]$Text) { Write-Host "`n==> $Text" -ForegroundColor Cyan }
function Write-Ok([string]$Text) { Write-Host "    $Text" -ForegroundColor Green }
function Write-Note([string]$Text) { Write-Host "    $Text" -ForegroundColor Yellow }

function Assert-Admin {
    $principal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
    if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        throw 'Uruchom PowerShell jako administrator (prawy przycisk -> Uruchom jako administrator).'
    }
}

function Update-SessionPath {
    $machine = [Environment]::GetEnvironmentVariable('Path', 'Machine')
    $user = [Environment]::GetEnvironmentVariable('Path', 'User')
    $extra = @("$env:USERPROFILE\.local\bin", "$env:LOCALAPPDATA\Microsoft\WinGet\Links")
    $env:Path = (@($machine, $user) + $extra | Where-Object { $_ }) -join ';'
}

function Test-Command([string]$Name) {
    return [bool](Get-Command $Name -ErrorAction SilentlyContinue)
}

function Invoke-Native([string]$File, [string[]]$Arguments) {
    # Windows PowerShell 5.1 zamienia wpisy programów na stderr (np. postęp uv) w błędy;
    # tu wypisujemy je jako zwykły tekst i oceniamy wyłącznie kod wyjścia.
    $previous = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        & $File @Arguments 2>&1 | ForEach-Object { Write-Host "    $_" }
        return $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $previous
    }
}

function Invoke-Checked([string]$File, [string[]]$Arguments) {
    $code = Invoke-Native $File $Arguments
    if ($code -ne 0) { throw "Polecenie nie powiodło się ($code): $File $($Arguments -join ' ')" }
}

function Install-WithWinget([string]$Id) {
    if (-not (Test-Command 'winget')) { return $false }
    Invoke-Native 'winget' @('install', '--id', $Id, '-e', '--silent', '--accept-source-agreements', '--accept-package-agreements') | Out-Null
    Update-SessionPath
    return $true
}

function Ensure-Uv {
    if (Test-Command 'uv') { return }
    Write-Step 'Instaluję uv (menedżer Pythona)'
    if (-not (Install-WithWinget 'astral-sh.uv') -or -not (Test-Command 'uv')) {
        Invoke-RestMethod 'https://astral.sh/uv/install.ps1' | Invoke-Expression
        Update-SessionPath
    }
    if (-not (Test-Command 'uv')) { throw 'Nie udało się zainstalować uv.' }
}

function Ensure-Node {
    if (Test-Command 'npm') { return }
    Write-Step 'Instaluję Node.js LTS (tylko do zbudowania panelu)'
    Install-WithWinget 'OpenJS.NodeJS.LTS' | Out-Null
    if (-not (Test-Command 'npm')) { throw 'Nie znaleziono npm. Zainstaluj Node.js LTS z https://nodejs.org i uruchom instalator ponownie.' }
}

function Get-VenvPython { return (Join-Path $RepoRoot '.venv\Scripts\python.exe') }

function Install-Backend([string]$PythonDir) {
    Write-Step 'Instaluję backend (Python 3.12 + zależności)'
    $env:UV_PYTHON_INSTALL_DIR = $PythonDir
    Invoke-Checked 'uv' @('python', 'install', '3.12')
    Push-Location $RepoRoot
    try {
        if (-not (Test-Path (Get-VenvPython))) { Invoke-Checked 'uv' @('venv', '.venv', '--python', '3.12') }
        Invoke-Checked 'uv' @('pip', 'install', '--python', (Get-VenvPython), '-e', '.')
    } finally { Pop-Location }
    Write-Ok 'Backend gotowy.'
}

function Build-Frontend {
    Write-Step 'Buduję panel'
    Push-Location (Join-Path $RepoRoot 'frontend')
    try {
        $env:PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD = '1'
        Invoke-Checked 'npm' @('ci', '--no-audit', '--no-fund')
        Invoke-Checked 'npm' @('run', 'build')
    } finally { Pop-Location }
    Write-Ok 'Panel zbudowany.'
}

function Invoke-Asystent([string]$DataDir, [string[]]$Arguments) {
    $env:ASYSTENT_DATA_DIR = $DataDir
    Push-Location $RepoRoot
    try { Invoke-Checked (Get-VenvPython) (@('-m', 'asystent') + $Arguments) } finally { Pop-Location }
}

function Protect-DataDir([string]$DataDir) {
    # Dostęp tylko dla SYSTEM (*S-1-5-18) i Administratorów (*S-1-5-32-544); identyfikatory SID działają w każdym języku Windows.
    New-Item -ItemType Directory -Force -Path $DataDir | Out-Null
    Invoke-Checked 'icacls' @($DataDir, '/inheritance:r', '/grant:r', '*S-1-5-18:(OI)(CI)F', '*S-1-5-32-544:(OI)(CI)F', '/Q')
}

function Get-ServiceExe([string]$DataDir) { return (Join-Path $DataDir "service\$ServiceId.exe") }

function Install-Service([string]$DataDir, [int]$Port) {
    Write-Step 'Rejestruję usługę Windows (start razem z systemem)'
    $serviceDir = Join-Path $DataDir 'service'
    New-Item -ItemType Directory -Force -Path $serviceDir, (Join-Path $DataDir 'logs') | Out-Null
    $exe = Get-ServiceExe $DataDir
    if (-not (Test-Path $exe)) { Invoke-WebRequest -Uri $WinSWUrl -OutFile $exe -UseBasicParsing }
    Remove-ServiceIfPresent $DataDir
    $python = [Security.SecurityElement]::Escape((Get-VenvPython))
    $repo = [Security.SecurityElement]::Escape($RepoRoot)
    $data = [Security.SecurityElement]::Escape($DataDir)
    $xml = @"
<service>
  <id>$ServiceId</id>
  <name>Osobisty asystent</name>
  <description>Osobisty asystent: panel, grafik i kalendarz (http://127.0.0.1:$Port)</description>
  <executable>$python</executable>
  <arguments>-m asystent serve</arguments>
  <workingdirectory>$repo</workingdirectory>
  <env name="ASYSTENT_DATA_DIR" value="$data"/>
  <env name="ASYSTENT_PORT" value="$Port"/>
  <env name="PYTHONUTF8" value="1"/>
  <startmode>Automatic</startmode>
  <onfailure action="restart" delay="10 sec"/>
  <onfailure action="restart" delay="30 sec"/>
  <resetfailure>1 hour</resetfailure>
  <logpath>$data\logs</logpath>
  <log mode="roll-by-size">
    <sizeThreshold>10240</sizeThreshold>
    <keepFiles>8</keepFiles>
  </log>
</service>
"@
    [IO.File]::WriteAllText((Join-Path $serviceDir "$ServiceId.xml"), $xml, (New-Object Text.UTF8Encoding($false)))
    Invoke-Checked $exe @('install')
    Invoke-Checked $exe @('start')
    Write-Ok "Usługa $ServiceId zainstalowana i uruchomiona."
}

function Remove-ServiceIfPresent([string]$DataDir) {
    if (-not (Get-Service -Name $ServiceId -ErrorAction SilentlyContinue)) { return }
    $exe = Get-ServiceExe $DataDir
    Stop-Service -Name $ServiceId -Force -ErrorAction SilentlyContinue
    if (Test-Path $exe) { Invoke-Native $exe @('uninstall') | Out-Null } else { Invoke-Native 'sc.exe' @('delete', $ServiceId) | Out-Null }
    Start-Sleep -Seconds 2
}

function Wait-Healthy([int]$Port, [int]$Seconds = 60) {
    $url = "http://127.0.0.1:$Port/api/health/live"
    $deadline = (Get-Date).AddSeconds($Seconds)
    while ((Get-Date) -lt $deadline) {
        try {
            $response = Invoke-RestMethod -Uri $url -TimeoutSec 3
            if ($response.ok) { return $true }
        } catch { Start-Sleep -Seconds 1 }
    }
    return $false
}

function New-AppShortcut([int]$Port) {
    # Skrót otwiera panel w osobnym oknie Edge (bez paska przeglądarki), jak aplikację.
    $edge = Join-Path ${env:ProgramFiles(x86)} 'Microsoft\Edge\Application\msedge.exe'
    if (-not (Test-Path $edge)) { $edge = Join-Path $env:ProgramFiles 'Microsoft\Edge\Application\msedge.exe' }
    $shell = New-Object -ComObject WScript.Shell
    foreach ($folder in @([Environment]::GetFolderPath('CommonDesktopDirectory'), [Environment]::GetFolderPath('CommonPrograms'))) {
        $link = $shell.CreateShortcut((Join-Path $folder 'Osobisty asystent.lnk'))
        if (Test-Path $edge) {
            $link.TargetPath = $edge
            $link.Arguments = "--app=http://127.0.0.1:$Port"
        } else {
            $link.TargetPath = "http://127.0.0.1:$Port"
        }
        $link.IconLocation = Join-Path $RepoRoot 'scripts\windows\asystent.ico'
        $link.Description = 'Osobisty asystent'
        $link.Save()
    }
    Write-Ok 'Skrót "Osobisty asystent" na pulpicie i w menu Start.'
}

function Test-BitLocker {
    # Tylko ostrzeżenie: włączenie szyfrowania to Twoja decyzja (Ustawienia > Prywatność i zabezpieczenia > Szyfrowanie urządzenia).
    try {
        $volume = Get-BitLockerVolume -MountPoint $env:SystemDrive -ErrorAction Stop
        if ($volume.ProtectionStatus -eq 'On') { Write-Ok "BitLocker szyfruje dysk $env:SystemDrive." }
        else { Write-Note "BitLocker jest wyłączony na $env:SystemDrive. Włącz go, żeby baza i kopie były zaszyfrowane na wypadek kradzieży komputera." }
    } catch {
        Write-Note 'Nie udało się sprawdzić BitLockera (sprawdź ręcznie: manage-bde -status).'
    }
}

function Enable-TailscaleServe([int]$Port) {
    if (-not (Test-Command 'tailscale')) {
        Write-Note 'Tailscale nie jest zainstalowany: dostęp z telefonu skonfigurujesz później (README).'
        return
    }
    Write-Step 'Udostępniam panel w Twojej sieci Tailscale (HTTPS, tylko Twoje urządzenia)'
    $code = Invoke-Native 'tailscale' @('serve', '--bg', "$Port")
    if ($code -ne 0) { Write-Note 'tailscale serve się nie udało: sprawdź, czy w panelu Tailscale włączone są MagicDNS i HTTPS.' }
}
