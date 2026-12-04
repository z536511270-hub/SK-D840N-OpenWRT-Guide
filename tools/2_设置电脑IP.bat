@echo off
chcp 65001 >nul
title 设置电脑静态 IP
netsh interface show interface
echo.
echo 上面列出了所有网卡，请记下插光猫那块网卡的"接口名称"。
echo 常见叫法: 以太网 / Ethernet / 以太网 2
echo.
set /p NIC="请输入网卡名称(直接回车用默认的'以太网'): "
if "%NIC%"=="" set NIC=以太网
echo.
set /p PCIP="电脑静态 IP (直接回车用 192.168.1.40): "
if "%PCIP%"=="" set PCIP=192.168.1.40
echo.
echo 正在把 [%NIC%] 设为 %PCIP% ...
netsh interface ip set address name="%NIC%" static %PCIP% 255.255.255.0
echo.
if %errorlevel%==0 (
  echo 设置成功！请确认这个值就是 U-Boot 里的 serverip。
  echo 刷完机后想恢复自动获取 IP，运行 3_恢复自动IP.bat
) else (
  echo 设置失败。多半是网卡名字不对，照上面列表重新输一次；或右键以管理员身份运行。
)
echo.
pause
