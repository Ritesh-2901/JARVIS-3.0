@echo off
cd /d "%~dp0"
echo ======================================================
echo   JARVIS 3.0 — One-Click Setup Launcher
echo ======================================================
echo.

where python >nul 2>nul
if errorlevel 1 (
    if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
        set "PYEXE=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
    ) else (
        echo [ERROR] Python 3.10+ not found! Install Python from python.org with "Add Python to PATH".
        pause
        exit /b 1
    )
) else (
    set "PYEXE=python"
)

if not exist ".venv\Scripts\python.exe" (
    echo [1/4] Creating virtual environment (.venv)...
    "%PYEXE%" -m venv .venv
)

echo [2/4] Installing required packages...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt

echo [3/4] Running hardware compatibility check...
".venv\Scripts\python.exe" -m jarvis.hardware_check

echo.
echo [4/4] Setup complete! Run START-JARVIS.bat to launch JARVIS 3.0.
pause
