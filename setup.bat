@echo off
REM ===================================================================
REM Quick Setup Script for Kotak Neo OCO CLI
REM ===================================================================

echo.
echo ===================================================================
echo  KOTAK NEO TRADING CLI - QUICK SETUP
echo ===================================================================
echo.

REM Check Python installation
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found! Please install Python 3.8+
    pause
    exit /b 1
)

echo [1/5] Python detected
python --version

REM Create virtual environment (optional)
echo.
echo [2/5] Creating virtual environment (optional)...
python -m venv venv 2>nul
if exist venv\Scripts\activate.bat (
    echo       Virtual environment created
    echo       To activate: venv\Scripts\activate
) else (
    echo       Skipping virtual environment
)

REM Install dependencies
echo.
echo [3/5] Installing dependencies...
pip install python-dotenv --quiet
echo       Dependencies installed

REM Copy .env.example if .env doesn't exist
echo.
echo [4/5] Setting up configuration...
if not exist .env (
    copy .env.example .env >nul
    echo       Created .env file
) else (
    echo       .env already exists
)

REM Test mock API
echo.
echo [5/5] Testing mock API...
python mock_neo_api.py
if errorlevel 1 (
    echo       [WARNING] Mock API test failed
) else (
    echo       Mock API working correctly
)

REM Done
echo.
echo ===================================================================
echo  SETUP COMPLETE!
echo ===================================================================
echo.
echo  Quick Start:
echo    python neo_oco_cli.py    - Launch interactive CLI
echo    python demo.py           - Run automated demo
echo    python test_cli.py       - Run unit tests
echo.
echo  Documentation: README.md
echo ===================================================================
echo.

pause
