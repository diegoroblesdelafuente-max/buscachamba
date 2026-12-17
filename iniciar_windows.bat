@echo off
REM Arranca BuscaChamba y lo reinicia solo si se cae.
cd /d "%~dp0"
if exist .venv\Scripts\activate.bat call .venv\Scripts\activate.bat
:loop
python main.py correr
echo BuscaChamba se detuvo. Reiniciando en 30 segundos...
timeout /t 30 /nobreak >nul
goto loop
