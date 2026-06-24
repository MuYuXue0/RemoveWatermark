param(
    [Parameter(Mandatory = $true)] [string]$ImageFolder,
    [Parameter(Mandatory = $true)] [string]$Mask,
    [Parameter(Mandatory = $true)] [string]$OutputFolder
)

$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot

$venvDir = Join-Path $PSScriptRoot ".iopaint-venv"
$iopaintExe = Join-Path $venvDir "Scripts\iopaint.exe"

if (-not (Test-Path -LiteralPath $iopaintExe)) {
    throw "IOPaint is not installed. Run .\start-iopaint.ps1 once first."
}
if (-not (Test-Path -LiteralPath $ImageFolder)) { throw "Image folder was not found: $ImageFolder" }
if (-not (Test-Path -LiteralPath $Mask)) { throw "Mask file was not found: $Mask" }

New-Item -ItemType Directory -Force -Path $OutputFolder | Out-Null
& $iopaintExe run --image $ImageFolder --mask $Mask --output $OutputFolder
if ($LASTEXITCODE -ne 0) { throw "IOPaint batch processing failed." }
