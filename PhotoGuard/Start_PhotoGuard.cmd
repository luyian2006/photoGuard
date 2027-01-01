@echo off
cd /d "%~dp0"
if not exist "C\.venv\Scripts\python.exe" (
    echo Run python run.py --setup first.
    pause
    exit /b 1
)
"C\.venv\Scripts\python.exe" -B run.py %*
if errorlevel 1 pause
