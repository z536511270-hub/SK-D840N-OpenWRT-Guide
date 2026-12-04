@echo off
chcp 65001 >nul
title SK-D840N 刷机 - TFTP 服务器
cd /d "%~dp0"
echo ============================================
echo   SK-D840N 刷机 TFTP 服务器 (UDP 69)
echo   保持这个窗口开着，别关！
echo   网线连光猫 LAN 口，电脑 IP 与 U-Boot serverip 一致
echo   固件请放进 firmware\ 目录，并改成英文短名
echo ============================================
echo.
where python >nul 2>nul
if %errorlevel%==0 (
  python tftp_server.py
) else (
  where py >nul 2>nul
  if %errorlevel%==0 (
    py -3 tftp_server.py
  ) else (
    echo [错误] 没找到 Python。请先安装 Python 3 并执行: pip install tftpy
  )
)
pause
