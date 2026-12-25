@echo off
setlocal
cd /d "%~dp0"
title PrivateMind AI v0.2.0

if not exist ".venv311\.setup-complete-v020" (
    echo Setting up Python dependencies...
    py -3.11 -m venv .venv311
    if errorlevel 1 goto failed

    ".venv311\Scripts\python.exe" -m pip install -r backend\requirements.txt
    if errorlevel 1 goto failed

    echo ready > ".venv311\.setup-complete-v020"
)

if not exist ".venv311\Scripts\python.exe" goto failed

where ollama >nul 2>&1
if errorlevel 1 (
    set "PATH=%LOCALAPPDATA%\Programs\Ollama;%PATH%"
)

ollama list >nul 2>&1
if errorlevel 1 (
    echo Please install and start Ollama, then retry.
    goto failed
)

for %%M in (qwen2.5:1.5b qwen2.5:3b all-minilm:22m) do (
    call :ensure_model %%M
    if errorlevel 1 goto failed
)

".venv311\Scripts\python.exe" -m scripts.initialize_vault
if errorlevel 1 goto failed

echo.
echo PrivateMind AI is starting...
echo Open http://127.0.0.1:8001/workspace
echo Press Ctrl+C to stop the server.
echo.

".venv311\Scripts\python.exe" -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8001 --workers 1
pause
exit /b

:ensure_model
ollama show %1 >nul 2>&1
if not errorlevel 1 exit /b 0

echo Required model missing: %1
choice /C YN /M "Download this model now"
if errorlevel 2 exit /b 1

ollama pull %1
exit /b %errorlevel%

:failed
echo Setup or startup failed. Check the message above.
pause
exit /b 1
