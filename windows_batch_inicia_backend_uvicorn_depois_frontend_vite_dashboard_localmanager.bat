@echo off
rem Inicia Uvicorn + Vite sem janelas de console: saidas em logs\*.log
rem (implementacao via PowerShell Start-Process -WindowStyle Hidden).
rem Abre o navegador em http://localhost:5173/ apos subir backend + Vite (veja script .ps1).
rem Logs: logs\localmanager_uvicorn_backend_console.log e logs\localmanager_vite_dashboard_dev_console.log

cd /d "%~dp0"

powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "%~dp0windows_powershell_hidden_launch_localmanager_uvicorn_backend_and_vite_dashboard_with_console_log_files.ps1"
if errorlevel 1 exit /b 1

rem Opcional: reduzir flash deste proprio CMD ao dar duplo clique — crie um atalho com "Executar: Minimizado".
exit /b 0
