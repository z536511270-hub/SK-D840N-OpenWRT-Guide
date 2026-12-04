@echo off
chcp 65001 >nul
title 恢复电脑自动获取 IP
echo 恢复网卡为自动获取 IP (DHCP)
echo.
set /p NIC="请输入网卡名称(直接回车用默认的'以太网'): "
if "%NIC%"=="" set NIC=以太网
netsh interface ip set address name="%NIC%" dhcp
netsh interface ip set dns name="%NIC%" dhcp
echo.
if %errorlevel%==0 (echo 已恢复自动获取 IP) else (echo 恢复失败，检查网卡名称或管理员权限)
echo.
pause
