param(
    [ValidateSet("cpu", "cuda")]
    [string]$Device = "cpu",
    [string]$Model = "lama",
    [int]$Port = 8081
)

$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot

$venvDir = Join-Path $PSScriptRoot ".iopaint-venv"
$iopaintExe = Join-Path $venvDir "Scripts\iopaint.exe"
if (-not (Test-Path -LiteralPath $iopaintExe)) {
    throw "IOPaint has not been initialized. Double-click 启动中文去水印工具.bat once first."
}

$server = Start-Process -FilePath $iopaintExe -ArgumentList @("start", "--model=$Model", "--device=$Device", "--port=$Port") -NoNewWindow -PassThru
$url = "http://127.0.0.1:$Port"
for ($attempt = 0; $attempt -lt 60; $attempt++) {
    Start-Sleep -Milliseconds 500
    try {
        Invoke-WebRequest -UseBasicParsing -Uri $url -TimeoutSec 1 | Out-Null
        Start-Process $url
        break
    } catch {
        if ($server.HasExited) { throw "IOPaint stopped unexpectedly." }
    }
}
Wait-Process -Id $server.Id
