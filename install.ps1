<#
BBG installer for Windows 10 and 11.

The README's install line unpacks the downloaded ZIP and runs this. From an
unpacked copy it also runs as:
    powershell -NoProfile -ExecutionPolicy Bypass -File install.ps1

It checks the PC, finds Python (installing it with winget if needed), copies
BBG to %LOCALAPPDATA%\Programs\BBG (setting any older copy aside), builds
BBG's own Python environment there (.venv, so nothing is installed
system-wide) with the PyTorch build that suits this PC's graphics, adds BBG
to the Start menu, the Desktop and Settings > Apps, offers to download the
SAM 3 model, and opens BBG. Installing and updating are the same command.

Written for Windows PowerShell 5.1, the one every Windows 10 and 11 PC has.

BBG-Setup.exe (windows\BBG-Setup.iss) runs it with -AcceptModelLicence (its
wizard showed the SAM License and the user accepted it) and -FromSetup (keep
this window open on failure, so the message can be read).

For testing (environment variables): BBG_SKIP_PC_CHECK=1, BBG_SKIP_MODEL=1,
BBG_NO_OPEN=1, BBG_NO_DESKTOP=1, BBG_HOME (where BBG goes), BBG_TORCH (cpu,
xpu or a CUDA build such as cu128: skips graphics detection), BBG_EXTRAS
(default "[sam3,gui]").
#>

param([switch]$AcceptModelLicence, [switch]$FromSetup)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

# Started by BBG-Setup.exe, this window closes when the script ends: on a
# failure, wait so the message can be read.
function Pause-OnFailure {
    if ($FromSetup) { Read-Host "Press Enter to close this window" | Out-Null }
}

function Step([string]$text) { Write-Host ""; Write-Host $text -ForegroundColor Cyan }
function Ok([string]$text) { Write-Host "  OK  $text" -ForegroundColor Green }
function Warn([string]$text) { Write-Host "  !   $text" -ForegroundColor Yellow }
function Fail([string]$text, [string[]]$lines = @()) {
    Write-Host ""
    Write-Host "  X   $text" -ForegroundColor Red
    foreach ($line in $lines) { Write-Host "      $line" }
    Write-Host ""
    Pause-OnFailure
    exit 1
}
trap {
    Write-Host ""
    Write-Host "  X   Something went wrong: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "      Check the internet connection and run the same command again."
    Write-Host "      If it fails again, send the messages above to whoever looks after BBG."
    Write-Host ""
    Pause-OnFailure
    exit 1
}

# Native programs (python, pip) report failure through their exit code,
# which PowerShell doesn't turn into an error by itself.
function Run([string]$exe, [string[]]$arguments) {
    $ErrorActionPreference = 'Continue'
    & $exe @arguments
    if ($LASTEXITCODE -ne 0) { throw "$(Split-Path -Leaf $exe) $($arguments[0..1] -join ' ') failed (exit code $LASTEXITCODE)" }
}
# A native program's output. (With 'Stop', Windows PowerShell 5.1 treats
# anything such a program writes to its error stream as a fatal error.)
function Capture([string]$exe, [string[]]$arguments) {
    $ErrorActionPreference = 'Continue'
    $out = & $exe @arguments 2>$null
    return "$out".Trim()
}

$checkPc = $env:BBG_SKIP_PC_CHECK -ne '1'
$extras = if ($env:BBG_EXTRAS) { $env:BBG_EXTRAS } else { '[sam3,gui]' }
$here = (Resolve-Path $PSScriptRoot).Path

# -- 1. This PC -------------------------------------------------------------------

Step "1/5  Checking this PC"
if ($checkPc) {
    $arch = $env:PROCESSOR_ARCHITECTURE
    if ($env:PROCESSOR_ARCHITEW6432) { $arch = $env:PROCESSOR_ARCHITEW6432 }
    if ($arch -eq 'ARM64') {
        Fail "This PC has an ARM processor (such as Snapdragon)." @(
            "BBG needs a PC with an Intel or AMD processor for now.")
    }
    if (-not [Environment]::Is64BitOperatingSystem) { Fail "This is 32-bit Windows: BBG needs 64-bit Windows 10 or 11." }
    $os = [Environment]::OSVersion.Version
    if ($os.Major -lt 10) { Fail "BBG needs Windows 10 or 11." }
    $name = if ($os.Build -ge 22000) { 'Windows 11' } else { 'Windows 10' }
    $memGb = [math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB)
    Ok "$name, $memGb GB of memory"
    if ($memGb -lt 16) { Warn "BBG is designed for 16 GB of memory or more: it may be slow." }
    $drive = Get-PSDrive -Name $env:LOCALAPPDATA.Substring(0, 1)
    $freeGb = [math]::Round($drive.Free / 1GB)
    if ($freeGb -lt 12) {
        Fail "Only $freeGb GB free on drive $($drive.Name):, and BBG needs about 12 GB." @(
            "Free some space (empty the Recycle Bin, remove large files), then run this again.")
    }
}

# Which PyTorch build suits the graphics: NVIDIA (CUDA), Intel Arc (XPU) or CPU.
# windows\gpu.ps1 asks the NVIDIA driver itself.
. (Join-Path $PSScriptRoot 'windows\gpu.ps1')
function Get-TorchBuilds {
    if ($env:BBG_TORCH) { return @{ builds = @($env:BBG_TORCH); what = "set by BBG_TORCH" } }
    $names = @((Get-CimInstance Win32_VideoController).Name) -join ', '
    $gpu = Get-NvidiaGpu
    if ($gpu) {
        $builds = @(Select-CudaBuilds $gpu)
        if ($builds) { return @{ builds = $builds + 'cpu'; what = $gpu.name } }
        if (@(Select-CudaBuilds $gpu -IgnoreCard)) {
            Warn "$($gpu.name) is too old for today's PyTorch, so BBG will use the CPU (slow)."
            return @{ builds = @('cpu'); what = "CPU ($($gpu.name) is too old)" }
        }
        Warn "The NVIDIA driver is too old for PyTorch (it supports CUDA $(Format-Cuda $gpu.cuda))."
        Warn "Update it from nvidia.com/drivers, then run this again. Until then BBG uses the CPU (slow)."
        return @{ builds = @('cpu'); what = "CPU (NVIDIA driver too old)" }
    }
    if ($names -match 'NVIDIA') {
        Warn "This PC has NVIDIA graphics, but its driver didn't answer, so BBG will use the CPU (slow)."
        Warn "Install the latest driver from nvidia.com/drivers, then run this again."
        return @{ builds = @('cpu'); what = "CPU (the NVIDIA driver didn't answer)" }
    }
    if ($names -match 'Intel.*Arc') { return @{ builds = @('xpu', 'cpu'); what = $names } }
    return @{ builds = @('cpu'); what = "CPU ($names)" }
}

$torch = Get-TorchBuilds
if ($torch.builds[0] -eq 'cpu' -and $torch.what -like 'CPU (*' -and $torch.what -notmatch 'NVIDIA') {
    Warn "No graphics PyTorch can use were found ($($torch.what)): BBG will use the CPU."
    Warn "It works, but slowly. An NVIDIA graphics card, or Intel Arc graphics, makes it much faster."
} elseif ($torch.builds[0] -ne 'cpu') {
    Ok "Graphics: $($torch.what)"
}

# -- 2. Python --------------------------------------------------------------------

Step "2/5  Looking for Python"
function Test-Python([string]$exe) {
    if (-not $exe -or -not (Test-Path $exe)) { return $false }
    if ($exe -like '*\WindowsApps\*') { return $false }  # the Microsoft Store shortcut, not Python
    $ErrorActionPreference = 'Continue'
    $out = & $exe -c "import sys, struct; print(sys.version_info[0], sys.version_info[1], struct.calcsize('P') * 8)" 2>$null
    if ($LASTEXITCODE -ne 0 -or -not $out) { return $false }
    $major, $minor, $bits = "$out".Trim() -split ' '
    return ([int]$major -eq 3 -and [int]$minor -ge 11 -and [int]$minor -le 14 -and [int]$bits -eq 64)
}
function Find-Python {
    $found = @()
    $py = Get-Command py -ErrorAction SilentlyContinue
    if ($py) {
        foreach ($v in '3.12', '3.13', '3.11', '3.14') {
            $ErrorActionPreference = 'Continue'
            $exe = & $py.Source "-$v" -c "import sys; print(sys.executable)" 2>$null
            if ($LASTEXITCODE -eq 0 -and $exe) { $found += "$exe".Trim() }
        }
    }
    $found += @(Get-ChildItem "$env:LOCALAPPDATA\Programs\Python\Python3*\python.exe" -ErrorAction SilentlyContinue | ForEach-Object FullName)
    $found += @(Get-ChildItem "$env:ProgramFiles\Python3*\python.exe" -ErrorAction SilentlyContinue | ForEach-Object FullName)
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd) { $found += $cmd.Source }
    foreach ($exe in $found) { if (Test-Python $exe) { return $exe } }
    return $null
}

$python = Find-Python
if (-not $python) {
    $winget = Get-Command winget -ErrorAction SilentlyContinue
    if ($winget) {
        Write-Host "  Python isn't installed: installing Python 3.12 (a minute or two)..."
        $ErrorActionPreference = 'Continue'
        & $winget.Source install --exact --id Python.Python.3.12 --scope user --silent `
            --accept-package-agreements --accept-source-agreements | Out-Host
        $ErrorActionPreference = 'Stop'
        $python = Find-Python
    }
}
if (-not $python) {
    Start-Process "https://www.python.org/downloads/windows/"
    Fail "Python 3.11 or newer isn't installed, and it couldn't be installed automatically." @(
        "1. On the page that just opened (python.org), download the latest Python 3 for Windows.",
        "2. Run it. On its first screen, tick 'Add python.exe to PATH', then click Install Now.",
        "3. Paste the same install line into PowerShell again.")
}
Ok "$(Capture $python @('--version')) at $python"

# -- Into place -----------------------------------------------------------------------

$target = if ($env:BBG_HOME) { $env:BBG_HOME } else { Join-Path $env:LOCALAPPDATA 'Programs\BBG' }
$old = $null
if ($here -ne $target) {
    Step "Copying BBG to $target"
    if (Test-Path $target) {
        if ((Test-Path "$target\install.ps1") -and (Test-Path "$target\src\bbg")) {
            $open = Get-CimInstance Win32_Process -Filter "Name = 'pythonw.exe' OR Name = 'python.exe'" |
                Where-Object { $_.CommandLine -match '-m bbg(\s|$)' }
            if ($open) { Fail "BBG is open. Close it, then paste the same install line again." }
            $old = "$target-old-$(Get-Date -Format yyyyMMdd-HHmmss)"
            Rename-Item $target (Split-Path -Leaf $old)
            Ok "Set the previous version aside"
        } else {
            Fail "There is already a folder $target, and it isn't BBG." @(
                "Rename or move that folder, then paste the same install line again.")
        }
    }
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $target) | Out-Null
    Copy-Item -Recurse $here $target
    $here = (Resolve-Path $target).Path
    Ok "BBG is now in $here"
}
Set-Location $here
# Files from a downloaded ZIP can carry a "came from the internet" mark that
# makes Windows ask before running them; BBG's own files are now trusted.
Get-ChildItem -Recurse -File $here -ErrorAction SilentlyContinue |
    Where-Object { $_.FullName -notlike "$here\.venv\*" } |
    Unblock-File -ErrorAction SilentlyContinue
# When this copy was installed (and, from BBG-Setup.exe, which commit it is),
# for Help > Check for updates.
$buildInfo = Join-Path $here 'src\bbg\build_info.json'
$info = @{}
if (Test-Path $buildInfo) {
    try { (Get-Content $buildInfo -Raw | ConvertFrom-Json).PSObject.Properties | ForEach-Object { $info[$_.Name] = $_.Value } } catch { }
}
$info['installed'] = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')
[IO.File]::WriteAllText($buildInfo, ($info | ConvertTo-Json))

# -- 3. BBG -------------------------------------------------------------------------------

Step "3/5  Installing BBG and its libraries (5 to 15 minutes, about 4 GB)"
$venvPy = Join-Path $here '.venv\Scripts\python.exe'
$marker = Join-Path $here '.venv\.bbg-home'
if ((Test-Path "$here\.venv") -and (-not (Test-Path $venvPy) -or ((Get-Content $marker -ErrorAction SilentlyContinue) -ne $here))) {
    Warn "BBG's folder moved, or Python changed, since the last install: making a fresh environment"
    Remove-Item -Recurse -Force "$here\.venv"
}
if (-not (Test-Path $venvPy)) { Run $python @('-m', 'venv', "$here\.venv") }
Run $venvPy @('-m', 'pip', 'install', '--upgrade', '--quiet', 'pip')

# Each build in turn, until one computes on the graphics (windows\torch_check.py
# does a small sum there). A build already installed is replaced first if it
# is a different one: pip alone keeps, say, 2.16.0 (CPU) over 2.14.1+cu130.
$installed = $null
$device = 'cpu: not checked'
foreach ($build in $torch.builds) {
    if ($build -eq 'cpu' -and $installed) { break }  # a CUDA build runs on the CPU too
    $have = Capture $venvPy @('-c', 'import torch; print(torch.__version__)')
    $same = if ($build -eq 'cpu') { $have -match '^[0-9.]+(\+cpu)?$' } else { $have -like "*+$build" }
    if ($have -and -not $same) {
        Write-Host "  Replacing PyTorch $have..."
        Run $venvPy @('-m', 'pip', 'uninstall', '--yes', '--quiet', 'torch', 'torchvision')
    }
    Write-Host "  Installing PyTorch ($build)..."
    $pipArgs = @('-m', 'pip', 'install', '--upgrade', 'torch', 'torchvision')
    if ($build -ne 'cpu') { $pipArgs += @('--index-url', "https://download.pytorch.org/whl/$build") }
    $ErrorActionPreference = 'Continue'
    & $venvPy @pipArgs
    $ok = $LASTEXITCODE -eq 0
    $ErrorActionPreference = 'Stop'
    if (-not $ok) { Warn "PyTorch ($build) didn't install; trying the next option."; continue }
    $installed = $build
    if ($build -eq 'cpu') { break }
    $device = Capture $venvPy @("$here\windows\torch_check.py")
    if ($device -and $device -notlike 'cpu*') { break }
    Warn "PyTorch ($build) can't compute on the graphics ($($device -replace '^cpu: ', '')); trying the next option."
}
if (-not $installed) { throw "PyTorch couldn't be installed" }
Run $venvPy @('-m', 'pip', 'install', '--upgrade', '-e', ".$extras")
Set-Content -Path $marker -Value $here -Encoding UTF8

if ($installed -ne 'cpu' -and "$device" -like 'cpu*') {
    Warn "PyTorch can't compute on the graphics, so BBG will use the CPU (slow)."
    Warn "Install the latest driver from nvidia.com/drivers, then run this again."
} else {
    $device = Capture $venvPy @('-c', "from bbg.backends.sam3_torch import pick_device, device_name; d = pick_device(); print(d + ': ' + device_name(d))")
    Ok "BBG will compute on $device"
}
$version = Capture $venvPy @('-c', 'import bbg; print(bbg.__version__)')
Ok "BBG $version installed in $here\.venv"

# -- 4. Start menu, Desktop, Settings > Apps ------------------------------------------

Step "4/5  Adding BBG to the Start menu, the Desktop and Settings > Apps"
$winArgs = @('-m', 'bbg.windows', 'install', '--home', $here)
if ($env:BBG_NO_DESKTOP -eq '1') { $winArgs += '--no-desktop' }
Run $venvPy $winArgs
Ok "Done"

if ($old) {
    try { Remove-Item -Recurse -Force $old; Ok "Removed the previous version" }
    catch { Warn "The previous version is still in $old; delete it once BBG works." }
}

# -- 5. The model ----------------------------------------------------------------------

Step "5/5  The SAM 3 model"
if ($env:BBG_SKIP_MODEL -eq '1') {
    Warn "Skipped (BBG_SKIP_MODEL=1)"
} else {
    $ErrorActionPreference = 'Continue'
    if ($AcceptModelLicence) { & $venvPy -m bbg.cli download-model --yes } else { & $venvPy -m bbg.cli download-model }
    $modelOk = $LASTEXITCODE -eq 0
    $ErrorActionPreference = 'Stop'
    if (-not $modelOk) { Warn "The model wasn't downloaded. BBG will offer to download it when it starts." }
}

Step "Done: BBG is installed."
$pythonw = Join-Path $here '.venv\Scripts\pythonw.exe'
if ($env:BBG_NO_OPEN -ne '1') {
    Start-Process -FilePath $pythonw -ArgumentList '-m', 'bbg' -WorkingDirectory $here
    Write-Host "  BBG is opening now. You can close this PowerShell window: BBG doesn't need it."
}
Write-Host "  From now on, open BBG from the Start menu or the Desktop, like any other app."
Write-Host ""
if ($FromSetup) { Start-Sleep -Seconds 8 }
