@echo off
cd /d "%~dp0"
echo ======================================================
echo   JARVIS Uninstall Helper
echo ======================================================
echo.
set /p DEL_VENV="Remove virtual environment (.venv)? [Y/N]: "
if /I "%DEL_VENV%"=="Y" (
    if exist ".venv" rmdir /s /q ".venv"
    echo Removed .venv.
)
echo.
set /p DEL_DATA="Remove your personal data (data\jarvis.db, backups, .env)? [Y/N]: "
if /I "%DEL_DATA%"=="Y" (
    if exist "data" rmdir /s /q "data"
    if exist ".env" del /f /q ".env"
    echo Personal data and .env removed.
) else (
    echo Personal data KEPT safely in data\ and .env.
)
echo.
echo Uninstall complete. You may delete this folder manually if desired.
pause
