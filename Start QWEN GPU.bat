@echo off
setlocal
title QWEN Audio Books - AMD GPU Vulkan
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo The project Python environment is missing. See README.md.
    pause
    exit /b 1
)
if not exist "models\gpu\conversion.json" (
    call "Setup QWEN GPU.bat"
    if errorlevel 1 exit /b 1
)
".venv\Scripts\python.exe" "scripts\start_gpu.py" %*
if errorlevel 1 (
    echo.
    echo GPU startup failed. See data-gpu\runtime.log for runtime details.
    pause
    exit /b 1
)
endlocal
