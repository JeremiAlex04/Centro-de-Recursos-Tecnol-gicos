@echo off
chcp 65001 >nul
cd /d "%~dp0"
python main.py
if errorlevel 1 (
    echo.
    echo [!] No se pudo ejecutar Python. Verifica que Python 3 este instalado en el PATH.
    pause
)
