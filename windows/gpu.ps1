<#
Which PyTorch build suits this PC's graphics. install.ps1 dot-sources this.
Run on its own, it prints what it found as JSON (the CI tests do):
    powershell -NoProfile -ExecutionPolicy Bypass -File windows\gpu.ps1

NVIDIA: the driver itself (nvcuda.dll, which every NVIDIA driver installs)
says which CUDA version it supports and which card it drives, and the
card's compute capability. Nothing depends on nvidia-smi being on the PATH
or on the layout of its output; it is only a fallback.

Written for Windows PowerShell 5.1. Keep this file ASCII: 5.1 reads a .ps1
without a byte order mark in the PC's own code page.
#>

$script:CudaApi = @'
[DllImport("nvcuda.dll")] public static extern int cuDriverGetVersion(out int version);
[DllImport("nvcuda.dll")] public static extern int cuInit(uint flags);
[DllImport("nvcuda.dll")] public static extern int cuDeviceGetCount(out int count);
[DllImport("nvcuda.dll")] public static extern int cuDeviceGet(out int device, int ordinal);
[DllImport("nvcuda.dll", CharSet = CharSet.Ansi)] public static extern int cuDeviceGetName(System.Text.StringBuilder name, int length, int device);
[DllImport("nvcuda.dll")] public static extern int cuDeviceGetAttribute(out int value, int attribute, int device);
'@

# CUDA builds of PyTorch for Windows, in order of the newest PyTorch each has
# (checked 2026-12-19: cu132 2.16, cu130 2.14.1, cu126 2.14.1, cu128 2.11;
# cu129 stopped at 2.9). The number is the CUDA version times ten.
$script:CudaBuilds = @('cu132', 'cu130', 'cu126', 'cu128')

function Test-CudaApiCompiles {
    try {
        if (-not ('BBG.Cuda' -as [type])) {
            Add-Type -Namespace BBG -Name Cuda -MemberDefinition $script:CudaApi -ErrorAction Stop
        }
        return $true
    } catch {
        return $false
    }
}

# The first NVIDIA card: @{ name; cuda (13.2 -> 132); cc (compute capability, 8.9 -> 89, or $null); source },
# or $null when there is no NVIDIA driver to ask.
function Get-NvidiaGpu {
    if (Test-CudaApiCompiles) {
        try {
            $v = 0
            if ([BBG.Cuda]::cuDriverGetVersion([ref]$v) -eq 0 -and $v -gt 0) {
                $gpu = @{ name = 'NVIDIA graphics'; cc = $null; source = 'driver'
                          cuda = [int]([math]::Floor($v / 1000) * 10 + [math]::Floor(($v % 1000) / 10)) }
                $n = 0; $dev = 0; $major = 0; $minor = 0
                if ([BBG.Cuda]::cuInit(0) -eq 0 -and [BBG.Cuda]::cuDeviceGetCount([ref]$n) -eq 0 -and $n -gt 0 -and
                    [BBG.Cuda]::cuDeviceGet([ref]$dev, 0) -eq 0) {
                    $sb = New-Object System.Text.StringBuilder 256
                    if ([BBG.Cuda]::cuDeviceGetName($sb, 256, $dev) -eq 0 -and $sb.Length -gt 0) { $gpu.name = $sb.ToString() }
                    # 75 and 76: CU_DEVICE_ATTRIBUTE_COMPUTE_CAPABILITY_MAJOR and _MINOR
                    if ([BBG.Cuda]::cuDeviceGetAttribute([ref]$major, 75, $dev) -eq 0 -and
                        [BBG.Cuda]::cuDeviceGetAttribute([ref]$minor, 76, $dev) -eq 0 -and $major -gt 0) {
                        $gpu.cc = $major * 10 + $minor
                    }
                }
                return $gpu
            }
        } catch { }  # no NVIDIA driver (DllNotFoundException), or it didn't answer
    }

    # Fallback: nvidia-smi, wherever it is.
    $smi = @(@((Get-Command nvidia-smi -All -ErrorAction SilentlyContinue).Source) +
             "$env:SystemRoot\System32\nvidia-smi.exe" +
             "$env:ProgramFiles\NVIDIA Corporation\NVSMI\nvidia-smi.exe") |
           Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -First 1
    if (-not $smi) { return $null }
    $ErrorActionPreference = 'Continue'
    $report = (@(& $smi 2>$null) -join "`n")
    if ($report -notmatch 'CUDA Version:\s*([0-9]+)\.([0-9]+)') { return $null }
    $gpu = @{ name = 'NVIDIA graphics'; cc = $null; source = 'nvidia-smi'
              cuda = [int]$Matches[1] * 10 + [int]$Matches[2] }
    $line = @(& $smi --query-gpu=name,compute_cap --format=csv,noheader 2>$null) | Select-Object -First 1
    if ($line -match '^\s*(.+?)\s*,\s*([0-9]+)\.([0-9]+)\s*$') {
        $gpu.name = $Matches[1]
        $gpu.cc = [int]$Matches[2] * 10 + [int]$Matches[3]
    } elseif ($line) {
        $gpu.name = ($line -split ',')[0].Trim()
    }
    return $gpu
}

# The CUDA builds the driver supports, then the ones that run on the card:
# CUDA 13 builds start at Turing (compute capability 7.5), PyTorch's CUDA
# 12.8 builds at Volta (7.0), its CUDA 12.6 builds at Maxwell (5.0), and
# Blackwell (10.0 and up, e.g. RTX 50) needs CUDA 12.8 or newer.
function Select-CudaBuilds($gpu, [switch]$IgnoreCard) {
    $builds = @($script:CudaBuilds | Where-Object { [int]$_.Substring(2) -le $gpu.cuda })
    if ($gpu.cc -and -not $IgnoreCard) {
        if ($gpu.cc -lt 75) { $builds = @($builds | Where-Object { $_ -notin @('cu130', 'cu132') }) }
        if ($gpu.cc -lt 70) { $builds = @($builds | Where-Object { $_ -ne 'cu128' }) }
        if ($gpu.cc -lt 50) { $builds = @() }
        if ($gpu.cc -ge 100) { $builds = @($builds | Where-Object { $_ -ne 'cu126' }) }
    }
    return $builds
}

function Format-Cuda([int]$cuda) { return "$([math]::Floor($cuda / 10)).$($cuda % 10)" }

if ($MyInvocation.InvocationName -ne '.') {
    $gpu = Get-NvidiaGpu
    $names = @((Get-CimInstance Win32_VideoController).Name) -join ', '
    $out = [ordered]@{
        compiled = (Test-CudaApiCompiles)
        video_controllers = $names
        nvidia = $gpu
        builds = if ($gpu) { @(Select-CudaBuilds $gpu) } else { @() }
    }
    $out | ConvertTo-Json -Depth 4
}
