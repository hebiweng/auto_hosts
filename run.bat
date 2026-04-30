@echo off
title Hosts 自动生成工具
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo 虚拟环境未创建，请先运行以下命令：
    echo   python -m venv .venv
    echo   .venv\Scripts\python.exe -m pip install -r requirements.txt
    pause
    exit /b 1
)
echo 正在启动服务... http://127.0.0.1:5678
.venv\Scripts\python.exe run.py
pause
