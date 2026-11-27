@echo off
setlocal
cd /d "%~dp0"

if exist ".venv\Scripts\pythonw.exe" (
    start "" ".venv\Scripts\pythonw.exe" "main.py"
    exit /b 0
)

if exist "venv\Scripts\pythonw.exe" (
    start "" "venv\Scripts\pythonw.exe" "main.py"
    exit /b 0
)

where pythonw >nul 2>&1
if %errorlevel%==0 (
    start "" pythonw "main.py"
    exit /b 0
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
