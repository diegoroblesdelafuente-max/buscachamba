@echo off
setlocal
cd /d "%~dp0"
title Configurar Telegram - BuscaChamba
call .venv\Scripts\activate.bat || (echo Primero corre instalar.bat & pause & exit /b 1)
python scripts\configurar_telegram.py || (pause & exit /b 1)
echo.
python main.py probar
echo.
set /p AUTO="Quieres que BuscaChamba arranque solo al prender la PC? (s/n): "
if /i "%AUTO%"=="s" (
    > "%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\BuscaChamba.bat" (
        echo @echo off
        echo start "" /min "%LOCALAPPDATA%\Programs\Ollama\ollama app.exe"
        echo start "BuscaChamba" /min cmd /c "%~dp0iniciar_windows.bat"
    )
    echo Listo, arrancara al iniciar sesion.
)
set /p ENERGIA="Quieres que la PC NO se suspenda cuando esta conectada (necesario para 24/7)? (s/n): "
if /i "%ENERGIA%"=="s" (
    powercfg /change standby-timeout-ac 0
    echo Listo, ya no se suspende conectada.
)
echo.
set /p YA="Arranco BuscaChamba ahorita? (s/n): "
if /i "%YA%"=="s" start "BuscaChamba" cmd /c "%~dp0iniciar_windows.bat"
pause
