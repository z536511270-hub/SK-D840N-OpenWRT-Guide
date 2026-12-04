# tools/ 说明

这里的脚本都是**通用模板**：COM 口、IP、文件名、账号密码全部通过参数或占位符传入，**不含任何真实凭据**，也不写死本机路径。

| 文件 | 用途 | 依赖 |
|---|---|---|
| `.github/workflows/build-d840n.yml` | 放进你 fork 的 ZWRT 仓库，手动触发云编译 | GitHub Actions |
| `tftp_server.py` | 极简 TFTP 服务端（UDP 69），供 U-Boot 取固件 | `pip install tftpy` |
| `1_启动TFTP.bat` | 启动上面的服务（自动找 `python` / `py -3`） | Python 3 + tftpy |
| `2_设置电脑IP.bat` | 设电脑静态 IP（可自定义，默认 `192.168.1.40`） | 管理员权限 |
| `3_恢复自动IP.bat` | 刷完恢复 DHCP | 管理员权限 |
| `uboot_flash.py` | 抢 U-Boot 提示符 → 设 IP → ping → TFTP → bootm | `pip install pyserial` |
| `serial_shell.py` | TTL 串口批量执行命令 / 抓日志，`--noecho` 可保护含密码的命令 | `pip install pyserial` |
| `setup_pon.sh` | PON 身份配置模板（全占位符） | 设备上 `uci` |
| `setup_wan.sh` | WAN PPPoE 配置模板（全占位符） | 设备上 `uci` |
| `zte-pond-calib.patch` | 光模块校准补丁**位置示意** | 手工插入 |
| `adguard/` | 最小 yaml、开机自检片段、部署说明 | `apk add adguardhome` |

## 使用约定

**1. 所有 `<...>` 都是占位符，必须换成你自己从原光猫读出来的值。**
包括 SN、MAC、型号、LOID、宽带账号密码、运营商 VLAN、PON 制式。**照抄别人的一定注册不上。**

**2. 网段前后要一致。**
`2_设置电脑IP.bat` 设的值 = U-Boot 的 `serverip` = `uboot_flash.py --serverip` = HTTP 服务地址。本文示例统一用 `192.168.1.40/24`，你换成别的值也行，只要四处一致。

**3. 固件文件名用英文短名。**
U-Boot 的 TFTP 对中文名 / 长名不友好（实测传不了），统一 `d840n.itb` / `d840n.tar`。

**4. `bootm` 地址看固件格式，别猜。**

```bash
hexdump -C -n 16 your-initramfs.itb
```

| 偏移 0 | 写法 |
|---|---|
| `d00dfeed`（纯 FIT，本专用固件） | `bootm 0x88000000#conf@133`，**不加 0x1e0** |
| 其他（带 480B ZTE 封装头） | `bootm 0x880001e0#conf@00080002` |

## 常用命令示例

```bash
# 1) 起 TFTP 服务（保持窗口开着）
python tftp_server.py --root ./firmware

# 2) 抢 U-Boot 并载入过渡系统
python uboot_flash.py --port COM6 --serverip 192.168.1.40 \
    --file d840n.itb --bootm "0x88000000#conf@133"

# 3) 过渡系统起来后，电脑另起 HTTP
python -m http.server 8080
# 设备侧：
#   wget -q -O /tmp/d840n.tar http://192.168.1.40:8080/d840n.tar
#   sysupgrade -T /tmp/d840n.tar && sysupgrade -n /tmp/d840n.tar

# 4) 串口批量查状态（--noecho 防止密码回显）
python serial_shell.py --port COM6 "zte-ponctl status" "zte-ponctl ddm"
```

## 安全提醒

- 本目录**不含**、也**不应加入**任何真实宽带账号、LOID、SN、MAC、SSH / 网页密码
- 全分区备份、`*_out_*.txt`、`bootlog_*.txt`、标签 / SN / 二维码截图已在根目录 `.gitignore` 里排除
- 校准数据（`UX3361.ini` / `BOB_CHIP_SELECT`）是你设备专属，**别外传，也别用别人的**
- `zte-pond-calib.patch` 是位置示意，不是能直接 `patch -p1` 的严格 diff，请对照设备上实际文件手工插入
