@echo off
chcp 65001 >nul
title 作业批改助手 - 本地服务
cd /d %~dp0server

conda env list | findstr /C:"pigai" >nul
if errorlevel 1 (
  echo [首次运行] 正在创建 conda 环境 pigai（约 1~3 分钟）……
  call conda env create -f environment.yml
  if errorlevel 1 (
    echo.
    echo 环境创建失败：请确认已安装 Anaconda/Miniconda，并已加入系统 PATH。
    pause
    exit /b 1
  )
)

echo.
echo 启动中…… 手机请与电脑连接同一 WiFi，然后访问下方显示的地址。
echo 提示：手机打不开时请放行 Windows 防火墙 8000 端口（见 README）。
echo.
call conda run --no-capture-output -n pigai python -m uvicorn app:app --host 0.0.0.0 --port 8000
pause
