@echo off
setlocal
cd /d "%~dp0"

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" "main.py"
    if errorlevel 1 pause
    exit /b %errorlevel%
)

if exist "venv\Scripts\python.exe" (
    "venv\Scripts\python.exe" "main.py"
    if errorlevel 1 pause
    exit /b %errorlevel%
)

where python >nul 2>&1
if %errorlevel%==0 (
    python "main.py"
    if errorlevel 1 pause
    exit /b %errorlevel%
)

echo Python nao encontrado no PATH. Instale o Python 3 e tente novamente.
pause
exit /b 1
