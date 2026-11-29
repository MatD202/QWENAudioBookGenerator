@echo off
setlocal
title QWEN Audio Books
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo The project Python environment is missing.
    echo Follow the installation steps in README.md, then run this launcher again.
    echo.
    pause
    exit /b 1
)

".venv\Scripts\python.exe" "scripts\start_app.py" %*
if errorlevel 1 (
    echo.
    echo QWEN Audio Books could not start. See the message above.
    pause
    exit /b 1
)
endlocal
