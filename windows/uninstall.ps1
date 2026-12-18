<#
Removes BBG from this PC. Settings > Apps > BBG > Uninstall runs this.

Removes the Start menu and Desktop shortcuts, the Settings > Apps entry, BBG's
folder and its log, and (if you say so) the downloaded SAM 3 model. Videos,
and the .bbg project folders next to them, are left alone.

-Quiet: no questions (keeps the model).
#>
param([switch]$Quiet)

$ErrorActionPreference = 'Stop'
$bbgHome = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path

Write-Host ""
Write-Host "This removes BBG from this PC." -ForegroundColor Cyan
Write-Host "Your videos, and the .bbg project folders next to them, are not touched."
Write-Host ""
if (-not $Quiet) {
    $answer = Read-Host "Remove BBG? [Y/n]"
    if ($answer -match '^[nN]') { exit 1 }
}

# BBG must be closed: its files are in use while it runs.
$open = Get-CimInstance Win32_Process -Filter "Name = 'pythonw.exe' OR Name = 'python.exe'" |
    Where-Object { $_.CommandLine -match '-m bbg(\s|$)' }
if ($open) {
    if (-not $Quiet) {
        $answer = Read-Host "BBG is open. Close it now? Unsaved changes are lost. [Y/n]"
        if ($answer -match '^[nN]') { exit 1 }
    }
    $open | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Start-Sleep -Seconds 1
}

# Shortcuts and the Settings > Apps entry.
$venvPy = Join-Path $bbgHome '.venv\Scripts\python.exe'
$ErrorActionPreference = 'Continue'
$done = $false
if (Test-Path $venvPy) {
    & $venvPy -m bbg.windows uninstall | Out-Null
    $done = $LASTEXITCODE -eq 0
}
$ErrorActionPreference = 'Stop'
if (-not $done) {  # BBG's Python is broken: remove them directly
    $links = @(
        (Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\BBG.lnk'),
        (Join-Path ([Environment]::GetFolderPath('Desktop')) 'BBG.lnk'))
    foreach ($link in $links) { Remove-Item $link -Force -ErrorAction SilentlyContinue }
    Remove-Item 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\BBG' -Recurse -Force -ErrorAction SilentlyContinue
}
Write-Host "  OK  Removed BBG from the Start menu, the Desktop and Settings > Apps" -ForegroundColor Green

# The model (several GB), only if asked.
$hub = if ($env:HF_HOME) { Join-Path $env:HF_HOME 'hub' } else { Join-Path $env:USERPROFILE '.cache\huggingface\hub' }
$model = Join-Path $hub 'models--facebook--sam3'
if ((Test-Path $model) -and -not $Quiet) {
    $answer = Read-Host "Also delete the downloaded SAM 3 model (about 3.5 GB)? [y/N]"
    if ($answer -match '^[yY]') {
        Remove-Item -Recurse -Force $model -ErrorAction SilentlyContinue
        Write-Host "  OK  Deleted the model" -ForegroundColor Green
    }
}

# The log.
Remove-Item -Recurse -Force (Join-Path $env:LOCALAPPDATA 'BBG') -ErrorAction SilentlyContinue

# BBG's folder. This script runs from inside it, so step out first; anything
# Windows still holds open is deleted once this window has closed.
Set-Location $env:TEMP
try {
    Remove-Item -Recurse -Force $bbgHome
} catch {
    Start-Process -FilePath cmd.exe -WindowStyle Hidden -ArgumentList '/c', "timeout /t 3 /nobreak >nul & rmdir /s /q `"$bbgHome`""
}
Write-Host "  OK  BBG has been removed." -ForegroundColor Green
Write-Host ""
if (-not $Quiet) { Read-Host "Press Enter to close" | Out-Null }
