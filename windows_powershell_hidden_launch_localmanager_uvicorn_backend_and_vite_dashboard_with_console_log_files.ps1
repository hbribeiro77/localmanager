# Inicia Uvicorn e Vite sem janelas visiveis; stdout/stderr vao para arquivos em .\logs\
# Chamado pelo .bat na raiz do repositorio.

#requires -Version 5.1
$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

$venvPy = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $venvPy)) {
    Write-Error "Ambiente virtual nao encontrado: $venvPy"
    exit 1
}

$front = Join-Path $root "frontend_browser_dashboard_vite_react"
$pkg = Join-Path $front "package.json"
if (-not (Test-Path -LiteralPath $pkg)) {
    Write-Error "Pasta do frontend nao encontrada: $pkg"
    exit 1
}

$logs = Join-Path $root "logs"
New-Item -ItemType Directory -Force -Path $logs | Out-Null

$logUvicorn = Join-Path $logs "localmanager_uvicorn_backend_console.log"
$logVite = Join-Path $logs "localmanager_vite_dashboard_dev_console.log"

# Dashboard em dev: Vite na 5173 (proxy /api -> backend na 8787 por padrao)
# localhost costuma abrir melhor no navegador que 127.0.0.1 no Windows
$dashboardBrowserUrl = "http://localhost:5173/"

$runPy = Join-Path $root "run_localmanager_uvicorn_main_entrypoint.py"
# Forcar cwd do processo (Start-Process -WorkingDirectory nem sempre aplica ao filho do cmd /c)
$cmdBackend = "cd /d `"$root`" && `"$venvPy`" `"$runPy`" > `"$logUvicorn`" 2>&1"
Start-Process -FilePath "cmd.exe" -ArgumentList @("/c", $cmdBackend) -WorkingDirectory $root -WindowStyle Hidden

Start-Sleep -Seconds 2

$cmdFront = "cd /d `"$front`" && npm run dev > `"$logVite`" 2>&1"
Start-Process -FilePath "cmd.exe" -ArgumentList @("/c", $cmdFront) -WorkingDirectory $front -WindowStyle Hidden

Start-Sleep -Seconds 3
Start-Process $dashboardBrowserUrl

exit 0
