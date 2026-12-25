@echo off
cd /d "%~dp0"

title PrivateMind AI

if not exist ".venv311\Scripts\python.exe" (
    echo Python environment not found.
    echo Complete the installation instructions first.
    pause
    exit /b 1
)

if not exist "desktop\dist\index.html" (
    echo Frontend production build not found.
    echo Run npm run build inside the desktop folder.
    pause
    exit /b 1
)

".venv311\Scripts\python.exe" -m scripts.initialize_vault

if errorlevel 1 (
    pause
    exit /b 1
)

echo.
echo Starting PrivateMind AI...
echo Open http://127.0.0.1:8001/workspace
echo Press Ctrl+C to stop the local server.
echo.

".venv311\Scripts\python.exe" -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8001 --workers 1

pause