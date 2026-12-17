@echo off
setlocal
cd /d "%~dp0"
title Instalando BuscaChamba
echo.
echo ===============================================
echo   Instalando BuscaChamba (puede tardar un rato)
echo ===============================================
echo.

REM ---------- 1. Python ----------
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY (
    echo [1/5] Instalando Python 3.12...
    winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements
    set "PY=py -3"
) else (
    echo [1/5] Python ya esta instalado.
)

REM ---------- 2. Ollama ----------
set "OLLAMA=ollama"
where ollama >nul 2>nul || (
    if exist "%LOCALAPPDATA%\Programs\Ollama\ollama.exe" (
        set "OLLAMA=%LOCALAPPDATA%\Programs\Ollama\ollama.exe"
    ) else (
        echo [2/5] Instalando Ollama...
        winget install -e --id Ollama.Ollama --accept-source-agreements --accept-package-agreements
        set "OLLAMA=%LOCALAPPDATA%\Programs\Ollama\ollama.exe"
    )
)
echo [2/5] Ollama listo.

REM ---------- 3. Modelo de IA ----------
echo [3/5] Descargando el modelo qwen2.5:14b (unos 9 GB, paciencia)...
start "" /min "%OLLAMA%" serve
timeout /t 5 /nobreak >nul
"%OLLAMA%" pull qwen2.5:14b
if errorlevel 1 (
    echo.
    echo No se pudo descargar el modelo. Revisa tu internet y vuelve a correr instalar.bat
    pause
    exit /b 1
)

REM ---------- 4. Entorno de Python ----------
echo [4/5] Preparando el entorno de Python...
if not exist .venv %PY% -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip >nul
pip install -r requirements.txt
if errorlevel 1 (
    echo Fallo la instalacion de librerias.
    pause
    exit /b 1
)

REM ---------- 5. Pruebas ----------
echo [5/5] Corriendo pruebas...
python -m pytest -q

if not exist .env copy .env.example .env >nul

echo.
echo ===============================================
echo   Listo. Ahora abre configurar_telegram.bat
echo ===============================================
pause
