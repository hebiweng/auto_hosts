@echo off
title Auto Hosts
cd /d "%~dp0"

net session >nul 2>&1
if errorlevel 1 (
    powershell -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)

for /f "tokens=5" %%a in ('netstat -ano 2^>nul ^| find ":5678" ^| find "LISTENING"') do (
    taskkill /PID %%a /F >nul 2>&1
)

if not exist ".venv\Scripts\python.exe" (
    echo Creating venv...
    python -m venv .venv
    if errorlevel 1 (
        echo ERROR: Failed to create venv. Is Python installed?
        pause
        exit /b 1
    )
    echo Installing packages...
    .venv\Scripts\python.exe -m pip install -r requirements.txt -q
)

echo Starting server at http://127.0.0.1:5678
echo.
.venv\Scripts\python.exe run.py
pause
