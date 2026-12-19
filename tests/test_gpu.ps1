<#
Tests for windows\gpu.ps1: which PyTorch build suits which NVIDIA card and
driver, the driver query compiling, and the nvidia-smi fallback (with a fake
nvidia-smi). The Windows CI job runs it under Windows PowerShell 5.1:
    powershell -NoProfile -ExecutionPolicy Bypass -File tests\test_gpu.ps1
It also runs under PowerShell 7 elsewhere (pwsh -File tests/test_gpu.ps1).
None of it needs a graphics card; what does is noted in the README.
#>
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '..\windows\gpu.ps1')
$script:fail = 0
function Expect($name, $got, $want) {
    $g = (@($got) -join ','); $w = (@($want) -join ',')
    if ($g -ne $w) { Write-Host "FAIL $name : got [$g], want [$w]"; $script:fail++ } else { Write-Host "ok   $name : [$g]" }
}

Expect 'the driver query compiles' (Test-CudaApiCompiles) $true
Expect 'RTX 4080, CUDA 13.2 driver' (Select-CudaBuilds @{ cuda = 132; cc = 89 }) @('cu132', 'cu130', 'cu126', 'cu128')
Expect 'RTX 4080, CUDA 13.0 driver' (Select-CudaBuilds @{ cuda = 130; cc = 89 }) @('cu130', 'cu126', 'cu128')
Expect 'RTX 4080, CUDA 12.9 driver' (Select-CudaBuilds @{ cuda = 129; cc = 89 }) @('cu126', 'cu128')
Expect 'RTX 5090, CUDA 12.9 driver' (Select-CudaBuilds @{ cuda = 129; cc = 120 }) @('cu128')
Expect 'RTX 5090, CUDA 13.2 driver' (Select-CudaBuilds @{ cuda = 132; cc = 120 }) @('cu132', 'cu130', 'cu128')
Expect 'GTX 1080, CUDA 13.2 driver' (Select-CudaBuilds @{ cuda = 132; cc = 61 }) @('cu126')
Expect 'Titan V, CUDA 13.0 driver' (Select-CudaBuilds @{ cuda = 130; cc = 70 }) @('cu126', 'cu128')
Expect 'card unknown, CUDA 13.0' (Select-CudaBuilds @{ cuda = 130; cc = $null }) @('cu130', 'cu126', 'cu128')
Expect 'driver too old (CUDA 12.4)' (Select-CudaBuilds @{ cuda = 124; cc = 89 }) @()
Expect 'GTX 680: card too old' (Select-CudaBuilds @{ cuda = 132; cc = 30 }) @()
Expect 'GTX 680, driver alone' (Select-CudaBuilds @{ cuda = 132; cc = 30 } -IgnoreCard) @('cu132', 'cu130', 'cu126', 'cu128')
Expect 'Format-Cuda' (Format-Cuda 132) '13.2'

# The nvidia-smi fallback, when the driver can't be asked directly (no
# NVIDIA driver on a test machine, so nvcuda.dll is missing).
$dir = Join-Path ([IO.Path]::GetTempPath()) ("bbg-smi-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $dir | Out-Null
if ($env:OS -eq 'Windows_NT') {
    Set-Content -Path (Join-Path $dir 'nvidia-smi.cmd') -Encoding ASCII -Value @(
        '@echo off',
        'if "%~1"=="" (echo ^| NVIDIA-SMI 581.80   Driver Version: 581.80   CUDA Version: 13.0 ^|) else (echo NVIDIA GeForce RTX 4080 SUPER, 8.9)')
} else {
    $fake = Join-Path $dir 'nvidia-smi'
    Set-Content -Path $fake -Value @(
        '#!/bin/sh',
        'if [ $# -eq 0 ]; then echo "| NVIDIA-SMI 581.80   Driver Version: 581.80   CUDA Version: 13.0 |"; else echo "NVIDIA GeForce RTX 4080 SUPER, 8.9"; fi')
    & chmod +x $fake
}
$oldPath = $env:PATH
$env:PATH = $dir + [IO.Path]::PathSeparator + $env:PATH
try {
    $gpu = Get-NvidiaGpu
    if ($gpu -and $gpu.source -eq 'driver') {
        Write-Host "skip nvidia-smi fallback: this machine has an NVIDIA driver"
    } else {
        Expect 'nvidia-smi: card' $gpu.name 'NVIDIA GeForce RTX 4080 SUPER'
        Expect 'nvidia-smi: CUDA' $gpu.cuda 130
        Expect 'nvidia-smi: compute capability' $gpu.cc 89
        Expect 'nvidia-smi: builds' (Select-CudaBuilds $gpu) @('cu130', 'cu126', 'cu128')
    }
} finally {
    $env:PATH = $oldPath
    Remove-Item -Recurse -Force $dir
}

if ($script:fail) { Write-Host "$($script:fail) failed"; exit 1 }
Write-Host "all passed"
