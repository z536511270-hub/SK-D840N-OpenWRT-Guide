# SK-D840N 刷 ZWRT / ImmortalWrt 并保留 PON 光口完整实录

> 创维 SK-D840N（中兴 ZX279133）从原厂系统刷成 OpenWrt 系固件，**光口照常注册、照常拨号上网**的一份可复现记录。
> 实测结果：XG-PON 注册到 **O5 (Operation)**、PPPoE 拨号成功、断电重启后自动完成「光模块校准 → O5 → 拨号 → 上网」，无需人工干预。

---

## ⚠️ 先看这三条，比教程本身更重要

**1. 本文所有身份与宽带参数都是占位符，必须从你自己的原光猫里抄。**

```
<原光猫SN>  <原光猫MAC>  <原光猫型号>  <LOID>
<宽带账号>  <宽带密码>  <运营商VLAN>
```

不同省市、不同运营商的 LOID、VLAN、认证方式（LOID / SN / Password / 双向认证）都不一样，**照抄别人的值一定注册不上**。请先拆下原光猫、拍照留存标签，或从原厂系统的 `paramtag` / telnet 里读出这些值，再动手刷机。

**2. 刷机有变砖风险，第一步永远是全分区备份，并校验 SHA256。**

刷机过程中原厂 `wlan` / `usercfg` 分区里的**光模块 BOSA 校准数据会被覆盖丢失**，这是本教程第 04 章要专门解决的问题。没有备份就等于没有退路。

**3. 分区表、bootcmd、FIT 配置名会随固件版本变，一律以你自己设备的实测输出为准。**

本文给出的地址、分区、命令都标注了对应的固件阶段。看到「以实测为准」的地方，请不要跳过——照抄一个不匹配的 `bootm` 地址或 `bootargs`，最直接的结果就是起不来。

> 另：把自有设备接入运营商网络请遵守当地规定与宽带合约。本文只记录自有设备的刷机与配置过程，不提供任何绕过认证、盗用他人线路的方法。

---

## 这台机器是什么

| 项目 | 规格 |
|---|---|
| 型号 | 创维 SK-D840N（中国移动无 WiFi ONU） |
| SoC | 中兴 ZX279133 |
| 内存 / 闪存 | 512 MB RAM / 256 MB SPI NAND |
| 网口 | 1 × 2.5G（LAN1 / eth0）+ 3 × GE（LAN2~4） |
| 光口 | GPON / XG-PON / 10G-EPON 自适应，BOSA 常见 GN28L95 / UX3361 |
| 其他 | **无 WiFi、无语音 POTS 口** |
| 目标固件 | ZWRT（ImmortalWrt 系）`skyworth_sk-d840n` profile，Linux 7.3.x |

**为什么值得刷**：原厂系统是封闭的光猫；刷成 OpenWrt 系后能自己管 DNS、去广告、端口转发，同时 PON 光口仍然作为 WAN 使用，不需要再外接一台光猫。

---

## 成果与验证判据

刷完并配置完成后，以下每一条都应在设备上实测到：

| 检查项 | 期望结果 |
|---|---|
| PON 状态 | `O5 (Operation)`，`auth=authenticated` |
| 光模块 DDM | RX / TX / Bias 是**真实读数**（如 RX ≈ -13 dBm、TX ≈ 3.7 dBm、Bias ≈ 16 mA），不是 -40 dBm / 0 mA 的假值 |
| 校准 | `calib_status=applied`、`calib_bytes≈870` |
| OMCI | `backend_state=ready`、`service_ready=1`、业务流由 OLT 下发 |
| WAN | PPPoE 取得公网 IP / 网关 / DNS |
| 上网 | ping 公网 IP 与域名均 0% 丢包 |
| **断电回归** | 拔电再上电，自动完成「校准 → O5 → 拨号 → 上网」，全程无需人工干预 |

---

## 快速流程（十步）

| 步 | 做什么 | 详见 |
|---|---|---|
| 1 | 记下原光猫的 SN / MAC / 型号 / LOID / 宽带账号密码 / VLAN | 01 |
| 2 | 接 TTL 串口，确认能进 U-Boot 与原厂 shell | 01 |
| 3 | **全分区备份 + SHA256 校验**（含 `wlan`、`usercfg`） | 01 |
| 4 | 云端编译 `skyworth_sk-d840n` 专用固件，拿到 initramfs 与 sysupgrade 包 | 02 |
| 5 | TFTP 载入 initramfs（纯内存，不写 flash，失败断电即可回退） | 03 |
| 6 | `sysupgrade -n` 写正式固件，**不要擦 parameter tags 分区** | 03 |
| 7 | 按新固件实测分区表固化 `bootcmd` / `bootargs` | 03 |
| 8 | 配 PON 身份与宽带，模式保持 `xgpon` | 04 |
| 9 | 恢复光模块校准数据（本教程最关键的一步） | 04 |
| 10 | 配 WAN / DHCP / 去广告 / 接路由器，做断电回归 | 05 |

---

## 三个最容易翻车的坑（先看，能省一整晚）

**坑一：用了别的机型的固件或 DTB。**
之前试过 SG350H 的固件，光口一直红灯。根因是 PON 控制器基地址不同：SG350H 是 `0x19000000`，SK-D840N 原厂是 `0x17000000`，芯片级外设映射不一样，改配置救不回来。**必须用 `skyworth_sk-d840n` 这个专属 profile**。

**坑二：切了 GPON。**
本线路实测是 10G XG-PON，固件默认 `mode=xgpon`（内核 mode=7）就是对的。误切成 `gpon`（mode=6）后虽有光功率，但 PLOAM 只收到 4 个、`tx=0`，**永远卡 O1**。**不要动 `pon.main.mode`**。

**坑三：刷完机光模块校准丢了，而且写不回 flash。**
新固件的 DTB 把 `mtd0/3/4/5/6/7` 标成 `read-only`，`mtd write` 打不开设备、`dd` 报 EPERM。表现为 `calib_status=missing`、光功率全是假值、PLOAM 全 0 → 注册不上。解法是用固件内置的 `ZTE_CALIB_MOCK_DIR` 机制从持久目录加载校准，**详见 04 章，这是全文最核心的一节**。

---

## 文档目录

| 文件 | 内容 |
|---|---|
| [01-准备与备份.md](docs/01-准备与备份.md) | 工具清单、TTL/CH340 排障、静态 ARP 坑、全分区备份 |
| [02-固件获取与编译.md](docs/02-固件获取与编译.md) | 为什么必须专用固件、GitHub Actions 云编译、产物格式与校验 |
| [03-刷机全流程.md](docs/03-刷机全流程.md) | TFTP → initramfs → sysupgrade → 固化启动参数 → 回退 |
| [04-PON注册与校准.md](docs/04-PON注册与校准.md) | **核心**：身份配置、O1→O5、校准数据恢复与开机自动重校准 |
| [05-上网与去广告.md](docs/05-上网与去广告.md) | WAN/DHCP/NAT、接路由器、AdGuard 不抢端口方案、Clash 为何装不上 |
| [06-踩坑与回退.md](docs/06-踩坑与回退.md) | 症状→原因→解法速查表、回退方案、FAQ |
| [恩山发帖稿.md](恩山发帖稿.md) | 可直接粘贴的论坛帖子全文 |
| [tools/](tools/) | 云编译 workflow、批处理、配置模板、校准补丁、开机自检片段 |

---

## 项目地址与固件下载

- **教程仓库**：https://github.com/z536511270-hub/SK-D840N-OpenWRT-Guide
- **固件 Release（v1.0）**：https://github.com/z536511270-hub/SK-D840N-OpenWRT-Guide/releases/tag/v1.0
- **固件直链**：https://github.com/z536511270-hub/SK-D840N-OpenWRT-Guide/releases/download/v1.0/ZWRT-SK-D840N-firmware.zip
- **全套文档工具 ZIP（23 个文件）**：https://github.com/z536511270-hub/SK-D840N-OpenWRT-Guide/releases/download/v1.0/SK-D840N-OpenWRT-Guide-v1.0.zip
- 固件打包 zip SHA256：`7950c53527d8865c3c985e4ab1e5eaa1a7ae668d682fcf85f196227667ce93f9`（下载后先校验）

> 该固件是本次云端编译的产物，只对应 SK-D840N 的 `skyworth_sk-d840n` profile。不同硬件批次或不同源码版本，请按 [02-固件获取与编译.md](docs/02-固件获取与编译.md) 自己编译一次，别直接拿别人的包刷。

---

## 固件产物校验值（仅本次构建参考）

不同时间编译的产物哈希会变，**只用来确认「你下载的包没坏」，不要拿它去比对别人的构建**。

| 文件 | 大小 (B) | SHA256 |
|---|---|---|
| `...-initramfs.itb` | 14,798,272 | `e31e6658f99fe862cf763e1a9c201d96244ff9746615016999b3db8be700fa6b` |
| `...-squashfs-sysupgrade.bin` | 15,360,274 | `0a9c4864e0edd989539cfb7a6d3bc2e596469c4df40c90583ff1d08735b4a3fa` |
| 打包 zip | 42,423,868 | `7950c53527d8865c3c985e4ab1e5eaa1a7ae668d682fcf85f196227667ce93f9` |

关键格式结论（真机产物实测，不是猜的）：

- `initramfs.itb` **偏移 0 就是 FIT magic `d00dfeed`，没有 ZTE 封装头** → `bootm` 地址**不要加 `0x1e0`**
- FIT 解析：`/configurations/default = conf@133`，节点 `conf@133` 存在 → 用 `#conf@133`（它就是 default，省略亦可）
- `sysupgrade.bin` 实际是 tar：`CONTROL`（`BOARD=skyworth_sk-d840n`）+ `kernel` + `root`
- 镜像内 PON 用户态栈齐全：`zte-core`、`zte-pon-tools`、`luci-app-zte-pon`、`kmod-zte-npu-pon`、`/usr/sbin/zte-pon-mgr`、`/usr/bin/zte-onu-diag`、`/etc/config/pon`、`/etc/init.d/zte-pond`、`npu-pon.ko` —— **这正是通用固件缺的「把 SN 下发给内核」的那一环**

> ⚠️ 注意区分：早期某些过渡固件带 **480 字节 ZTE 封装头**，FIT 起点在 `0x1e0`，配置节点叫 `conf@00080002`，要用 `bootm 0x880001e0#conf@00080002`。**本专用固件是纯 FIT，不要加 `0x1e0`**。用哪条取决于你手上那个 `.itb` 的偏移 0 是不是 `d00dfeed`，自己 `hexdump -C -n 16` 看一眼最保险。

---

## 来源与致谢

- ZWRT / ImmortalWrt 及其 `skyworth_sk-d840n` device profile
- `huxiangjs/SK-D840N-OpenWRT`（原厂内核路线，本教程用它做过过渡与排障）
- 恩山无线论坛、chinadsl 上关于 ZTE PON、`paramtag`、`sismac` 的公开讨论

本教程由一次真实刷机过程的记录整理而成，命令与判据均来自真机输出。若你的硬件批次或固件版本不同，请以实测为准，并欢迎提 Issue 补充你的分区表与 bootcmd。
