@echo off
setlocal
title QWEN Audio Books - GPU setup
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Install the CPU application's Python environment first. See README.md.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -m pip install gguf==0.19.0
if errorlevel 1 goto failed
".venv\Scripts\python.exe" "scripts\setup_gpu.py"
if errorlevel 1 goto failed
echo.
echo GPU setup completed. Run Start QWEN GPU.bat.
exit /b 0
:failed
echo.
echo GPU setup failed. Review the error above. Your CPU setup is unchanged.
pause
exit /b 1
