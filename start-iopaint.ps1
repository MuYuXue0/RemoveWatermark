param([int]$Port = 8080)

$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot
$pythonCommand = Get-Command python -ErrorAction SilentlyContinue
if ($null -eq $pythonCommand) { throw "Python was not found. Install Python and reopen PowerShell." }

$venvDir = Join-Path $PSScriptRoot ".iopaint-venv"
$venvPython = Join-Path $venvDir "Scripts\python.exe"
$iopaintExe = Join-Path $venvDir "Scripts\iopaint.exe"
if (-not (Test-Path -LiteralPath $venvPython)) {
    Write-Host "Creating local AI environment..."
    & $pythonCommand.Source -m venv $venvDir
    if ($LASTEXITCODE -ne 0) { throw "Failed to create the virtual environment." }
}

if (-not (Test-Path -LiteralPath $iopaintExe)) {
    Write-Host "Installing IOPaint. This only happens on first launch..."
    & $venvPython -m pip install --upgrade pip
    & $venvPython -m pip install iopaint pillow
    if ($LASTEXITCODE -ne 0) { throw "Failed to install IOPaint." }
}

$server = Start-Process -FilePath $venvPython -ArgumentList @("local_app.py", "--port", $Port) -NoNewWindow -PassThru
$url = "http://127.0.0.1:$Port"
for ($attempt = 0; $attempt -lt 60; $attempt++) {
    Start-Sleep -Milliseconds 500
    try {
        Invoke-WebRequest -UseBasicParsing -Uri $url -TimeoutSec 1 | Out-Null
        Start-Process $url
        break
    } catch {
        if ($server.HasExited) { throw "The local server stopped unexpectedly." }
    }
}
Wait-Process -Id $server.Id
