@echo off
setlocal
chcp 65001 >nul 2>&1
set "PYTHONUTF8=1"

:: Vai para a pasta onde este iniciar.bat esta localizado
:: (funciona em qualquer diretorio, unidade ou caminho de rede UNC,
::  mesmo apos mover ou renomear a pasta do aplicativo)
pushd "%~dp0" >nul 2>&1
if errorlevel 1 goto :err_dir

if not exist "main.py" goto :err_main

set "READY_EXE="
set "READY_ARG="
set "BASE_EXE="
set "BASE_ARG="

:: 1) Procura um Python ja pronto (com Flask e psycopg2 instalados)
if exist ".venv\Scripts\python.exe" call :test_ready ".venv\Scripts\python.exe"
if defined READY_EXE goto :run

if exist "venv\Scripts\python.exe" call :test_ready "venv\Scripts\python.exe"
if defined READY_EXE goto :run

call :test_ready "python"
if defined READY_EXE goto :run

call :test_ready "py" "-3"
if defined READY_EXE goto :run

call :test_ready "python3"
if defined READY_EXE goto :run

if exist "%LOCALAPPDATA%\Python\bin\python.exe" call :test_ready "%LOCALAPPDATA%\Python\bin\python.exe"
if defined READY_EXE goto :run

for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do (
    if exist "%%~D\python.exe" call :test_ready "%%~D\python.exe"
)
if defined READY_EXE goto :run

for /d %%D in ("%ProgramFiles%\Python3*") do (
    if exist "%%~D\python.exe" call :test_ready "%%~D\python.exe"
)
if defined READY_EXE goto :run

:: 2) Nenhum Python tem as dependencias ainda; procura qualquer Python 3 valido
call :test_base "python"
if defined BASE_EXE goto :setup_env

call :test_base "py" "-3"
if defined BASE_EXE goto :setup_env

call :test_base "python3"
if defined BASE_EXE goto :setup_env

if exist "%LOCALAPPDATA%\Python\bin\python.exe" call :test_base "%LOCALAPPDATA%\Python\bin\python.exe"
if defined BASE_EXE goto :setup_env

for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do (
    if exist "%%~D\python.exe" call :test_base "%%~D\python.exe"
)
if defined BASE_EXE goto :setup_env

for /d %%D in ("%ProgramFiles%\Python3*") do (
    if exist "%%~D\python.exe" call :test_base "%%~D\python.exe"
)
if defined BASE_EXE goto :setup_env

echo Python 3 nao encontrado neste computador.
echo Instale o Python 3 em https://www.python.org/downloads/ (marque "Add python.exe to PATH") e tente novamente.
popd
pause
exit /b 1

:setup_env
echo Dependencias (Flask / psycopg2) nao encontradas. Preparando ambiente local...

:: Se existir uma .venv quebrada (ex: pasta movida de outro PC), recria
if not exist ".venv\Scripts\python.exe" goto :create_venv
".venv\Scripts\python.exe" -c "import sys" >nul 2>&1
if not errorlevel 1 goto :install_venv
echo Ambiente virtual anterior invalido apos mover a pasta. Recriando .venv...
rmdir /s /q ".venv" >nul 2>&1

:create_venv
if exist ".venv\Scripts\python.exe" goto :install_venv
echo Criando ambiente virtual em ".venv"...
if defined BASE_ARG goto :create_venv_arg
"%BASE_EXE%" -m venv ".venv"
goto :install_venv
:create_venv_arg
"%BASE_EXE%" %BASE_ARG% -m venv ".venv"

:install_venv
if not exist ".venv\Scripts\python.exe" goto :install_fallback
echo Instalando dependencias de requirements.txt...
".venv\Scripts\python.exe" -m pip install -r "requirements.txt"
if errorlevel 1 goto :install_fallback
set "READY_EXE=.venv\Scripts\python.exe"
set "READY_ARG="
goto :run

:install_fallback
echo Tentando instalar dependencias diretamente no Python do sistema...
if defined BASE_ARG goto :install_fallback_arg
"%BASE_EXE%" -m pip install -r "requirements.txt"
goto :install_fallback_check
:install_fallback_arg
"%BASE_EXE%" %BASE_ARG% -m pip install -r "requirements.txt"
:install_fallback_check
if errorlevel 1 goto :err_pip
set "READY_EXE=%BASE_EXE%"
set "READY_ARG=%BASE_ARG%"

:run
if defined READY_ARG goto :run_arg
"%READY_EXE%" "main.py"
goto :done
:run_arg
"%READY_EXE%" %READY_ARG% "main.py"

:done
set "EXIT_CODE=%errorlevel%"
popd
if not "%EXIT_CODE%"=="0" pause
exit /b %EXIT_CODE%

:err_dir
echo Nao foi possivel acessar a pasta do aplicativo: "%~dp0"
pause
exit /b 1

:err_main
echo Arquivo "main.py" nao encontrado na pasta atual:
echo %CD%
echo Mantenha o iniciar.bat dentro da pasta raiz do aplicativo.
popd
pause
exit /b 1

:err_pip
echo Falha ao instalar dependencias. Verifique sua conexao com a internet e tente novamente.
popd
pause
exit /b 1

:test_ready
if defined READY_EXE exit /b 0
set "CAND_EXE=%~1"
set "CAND_ARG=%~2"
if defined CAND_ARG goto :test_ready_arg
"%CAND_EXE%" -c "import flask, psycopg2" >nul 2>&1
goto :test_ready_check
:test_ready_arg
"%CAND_EXE%" %CAND_ARG% -c "import flask, psycopg2" >nul 2>&1
:test_ready_check
if errorlevel 1 exit /b 0
set "READY_EXE=%CAND_EXE%"
set "READY_ARG=%CAND_ARG%"
exit /b 0

:test_base
if defined BASE_EXE exit /b 0
set "CAND_EXE=%~1"
set "CAND_ARG=%~2"
if defined CAND_ARG goto :test_base_arg
"%CAND_EXE%" -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)" >nul 2>&1
goto :test_base_check
:test_base_arg
"%CAND_EXE%" %CAND_ARG% -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)" >nul 2>&1
:test_base_check
if errorlevel 1 exit /b 0
set "BASE_EXE=%CAND_EXE%"
set "BASE_ARG=%CAND_ARG%"
exit /b 0
