@echo off
REM ===================================================================
REM Launch Web UI for Kotak Neo Trading CLI
REM ===================================================================

echo.
echo ===================================================================
echo  KOTAK NEO TRADING - WEB UI LAUNCHER
echo ===================================================================
echo.

REM Check if Flask is installed
python -c "import flask" 2>nul
if errorlevel 1 (
    echo [1/2] Installing Flask...
    pip install flask --quiet
    echo       Flask installed successfully
) else (
    echo [1/2] Flask already installed
)

echo.
echo [2/2] Starting web server...
echo.
echo ===================================================================
echo  Dashboard URL: http://localhost:5000
echo ===================================================================
echo.
echo  Press Ctrl+C to stop the server
echo.

REM Start the web server
python web_ui.py

pause
