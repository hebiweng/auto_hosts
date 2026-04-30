@echo off
setlocal enabledelayedexpansion
title Auto Hosts

set "SCRIPT_DIR=%~dp0"
pushd "%SCRIPT_DIR%"

net session >nul 2>&1
if errorlevel 1 (
    echo Requesting admin privileges...
    powershell -Command "Start-Process -FilePath '%SCRIPT_DIR%run.bat' -Verb RunAs"
    exit
)

for /f "tokens=5" %%a in ('netstat -ano ^| findstr /rc:":5678.*LISTENING"') do (
    echo Killing old server on port 5678 (PID %%a)...
    taskkill /PID %%a /F >nul 2>&1
)

set "PYTHON=%SCRIPT_DIR%.venv\Scripts\python.exe"

if not exist "%PYTHON%" (
    echo Creating virtual environment...
    python -m venv "%SCRIPT_DIR%.venv"
    if errorlevel 1 (
        echo Failed to create venv. Is Python installed and in PATH?
        pause
        exit /b 1
    )
    echo Installing dependencies...
    "%PYTHON%" -m pip install -r "%SCRIPT_DIR%requirements.txt" -q
    if errorlevel 1 (
        echo Failed to install dependencies.
        pause
        exit /b 1
    )
)

echo Starting server at http://127.0.0.1:5678
echo.
"%PYTHON%" "%SCRIPT_DIR%run.py"
pause
