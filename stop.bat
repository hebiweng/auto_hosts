@echo off
title Stop Auto Hosts

net session >nul 2>&1
if errorlevel 1 (
    powershell -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit
)

for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":5678" ^| findstr "LISTENING"') do (
    echo Killing process %%a on port 5678...
    taskkill /PID %%a /F
)

echo Done.
pause
