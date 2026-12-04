# 04 · PON 注册与光模块校准（本教程核心）

> 前面几章只是「把 OpenWrt 装进去」。这一章才是「让光口真的能注册、能上网」。
> 本次刷完后卡了很久的「注册不上」，根因**不在 SN、不在 LOID、也不在光模块坏了**，而是**光模块 BOSA 校准数据被刷丢了**。

## 1. PON 注册到底看什么

状态机 `O1 → O2 → O3 → O4 → O5 (Operation)`。**卡 O1** 的常见原因：

| 原因 | 判据 |
|---|---|
| SN / LOID 没设或设错 | `pstate` 里 SN 是默认值、REGID 空 |
| PON 制式不对 | 有光功率但 PLOAM 只收几个、`tx=0` |
| **光模块校准丢失** | `calib_status=missing`、RX/TX 全是 -40 dBm / 0 mA 假值、PLOAM 全 0 |
| 光链路本身问题 | `rx los=1`、收不到下行光 |

先分清是哪一类，再动手：

```bash
zte-ponctl status          # 状态、SN、LOID、auth
zte-ponctl ddm             # 光功率 / Bias / 温度
zte-ponctl apply --reinit  # 重新下发配置
zte-ponctl reregister      # 重新注册
zte-ponctl calibrate       # 光模块校准
```

原厂内核路线下还可以看 `/proc/gpon_sdk/debug`（写 `pstate` 读状态，写 `help` 看全部命令），以及 `pstate` 输出的 `SN=...`、`STATE=O1`、`REGID=`。

## 2. 配身份（占位符，填你自己的值）

```bash
uci set pon.main.enabled='1'
uci set pon.main.mode='xgpon'                       # ★ 别改，见第 5 节
uci set pon.main.device='pon'
uci set pon.main.serial_number='<原光猫SN>'
uci set pon.main.macaddr='<原光猫MAC>'
uci set pon.main.loid='<LOID>'
uci set pon.main.registration_id='<LOID>'
uci set pon.main.vendor_id='<厂商ID>'              # 从原光猫读
uci set pon.main.onu_model='<原光猫型号>'
uci commit pon
zte-ponctl apply --reinit
```

`tools/setup_pon.sh` 是可以直接改了在设备上跑的模板。

> 有些地区还要 `loid_password` / `equipment_id` / `hardware_version` / `omcc_version` / `operator_id`。**以你原光猫 `paramtag` 里读出来的为准**，别猜、别照抄别人的。

## 3. ★ 校准数据丢失：症状、根因、解法

### 症状

刷完机后 `zte-ponctl status` / `zte-pond` 日志里出现：

```text
zte-pon-calibrate: no matching calibration data found
  (BOB_CHIP_SELECT=-1, live_chip=2)
calib_status = missing
```

DDM 读数全是假值（RX/TX ≈ -40 dBm、Bias ≈ 0 mA），PLOAM 计数全 0，光口一直卡 O1、红灯。

### 根因

刷过渡固件时重排 / 覆盖了原厂 `wlan` 分区，而**光模块 BOSA 校准数据只存在两个地方**：

| 来源 | 内容 |
|---|---|
| 原厂 `wlan` 分区（JFFS2） | `GN28L95_datas/UX3361.ini` —— 校准主数据 |
| 原厂 `usercfg` 分区 | `GN28L95_datas_backup/BOB_CHIP_SELECT`（本例值 `2`，正好与 `live_chip=2` 匹配） |

> 顺带纠正一个曾经踩过的误读：DTB 里 `partition@gn25l95 @0xc007c0` 里的 `\x07\xc0\x00\x00` 是**大端 `0x07c00000`**，属于 128 MiB 布局；本机是 256 MiB 布局，根本没有那个分区。备份里对应位置全是 `FF`，**那里从来没有过校准数据**。别在 `0xc00000` 上浪费时间。

### 从备份里把校准解出来

`wlan` 分区是 JFFS2，用 `jefferson` 解。**有个坑**：分区开头全是 `FF`，jefferson 按镜像首 2 字节判字节序，会误判成大端、扫出 0 个节点。必须**强制小端**：

```python
import jefferson.jffs2 as j
j.set_endianness("<")
fs = j.scan_fs(open("mtd8_wlan.bin", "rb").read(), "<")
j.dump_fs(fs, "calib_extract/")
```

解出 `calib_extract/GN28L95_datas/UX3361.ini`，再从 `usercfg` 里找到 `BOB_CHIP_SELECT`（本例 `2`）。

### 为什么写不回 flash

新固件的 DTB 把 `mtd0/3/4/5/6/7` 标成了 **read-only**（`flags=0x0`，`/sys/block/mtdblockN/ro=1`）：

```bash
mtd write ...      # Could not open mtd device
dd if=... of=/dev/mtdblockN   # EPERM: Operation not permitted
```

**别在这儿死磕，写不回去的。**

### ✅ 解法：固件内置的 `ZTE_CALIB_MOCK_DIR`

`zte-core` 支持在校准时从一个目录读取模拟 / 外部校准数据。把校准放到**持久化路径**，再让 `zte-pond` 每次开机都重新校准：

**① 放文件**

```bash
mkdir -p /etc/zte-pon-calib/GN28L95_datas/
# 把 UX3361.ini 放进去（从你的备份解出）
# BOB_CHIP_SELECT 也放到 /etc/zte-pon-calib/GN28L95_datas/ 或对应目录
```

**② 改 `/etc/init.d/zte-pond`**（两处，缺一不可）

在文件**顶部**（`#!/bin/sh /etc/rc.common` 之后）加：

```sh
export ZTE_CALIB_MOCK_DIR=/etc/zte-pon-calib
```

在 `start_service()` **开头**加：

```sh
rm -f "$CALIB_STATE"          # 清掉上次状态，强制重校准
zte-pon-calibrate --force
```

`tools/zte-pond-calib.patch` 给了补丁示例。**注意是往你设备上实际的文件里插入这两处，别整段覆盖** —— 不同版本的 init 脚本变量名可能不同。

> ⚠️ 这两处补丁以后**不要删**。系统升级 / 重刷后如果注册不上，第一件事就是检查它们还在不在。

**③ 验证**

```bash
/etc/init.d/zte-pond restart
zte-ponctl status
zte-ponctl ddm
```

期望：

```text
calib_status = applied
calib_bytes  ≈ 870
RX ≈ -13 dBm / TX ≈ 3.7 dBm / Bias ≈ 16 mA   ← 真实读数，不是 -40/0 的假值
```

### 断电回归才算数

`/var` 是 tmpfs，任何放在 `/var` 里的状态或缓存**断电就归零**。所以校准文件必须放在 `/etc/zte-pon-calib/` 这类持久路径，并且 `start_service()` 里要 `rm -f "$CALIB_STATE"` 强制每次开机重来一遍。

拔电 → 等 10 秒 → 上电，确认自动完成「校准 → O5 → 拨号 → 上网」，无需人工干预。

## 4. 验收判据

| 检查项 | 期望 |
|---|---|
| PON 状态 | `O5 (Operation)`、`auth=authenticated` |
| OLT / ONU-ID | 能读到 OLT 厂商标识、分配到 ONU-ID |
| 光模块 | `calib_status=applied`，DDM 是真实读数 |
| OMCI | `backend_state=ready`、`service_ready=1`、业务流由 OLT 下发 |
| VLAN | 业务 VLAN 由 OMCI 下发（本例是 `pon.<VLAN>`） |
| 断电 | 重启后自动恢复上述全部状态 |

## 5. ⚠️ 永远别切 GPON

线路是 **10G XG-PON**，固件默认 `mode=xgpon`（内核 mode=7）就是对的。实测误切成 `gpon`（mode=6）之后：

- 有光功率（所以看起来「光是好的」）
- 但 PLOAM 只收到 4 个、`tx=0`
- **永远卡 O1**

切回 `xgpon` 立刻 O5。**不要动 `pon.main.mode`**。

> 原厂系统里切模式可用 `sismac 1 40960 6`(XG) / `5`(XE) 一类命令，但那是原厂固件的事，刷完 OpenWrt 后不用、也不要混着来。

## 6. 这一章的因果链

值得记住的不是命令，是这个推理顺序：

```text
红灯 / 卡 O1
  → 先看 rx los：=0 说明光链路没问题，别去擦光纤
  → 再看 DDM：-40 dBm / 0 mA 说明是「校准没生效」，不是光模块坏
  → 再看 calib_status：missing 说明校准数据丢了
  → 想写回 flash：DTB read-only，写不进 → 换路子
  → ZTE_CALIB_MOCK_DIR 从持久目录加载 + 开机强制重校准 → applied
  → 再看 mode：必须是 xgpon，别被「有光功率」骗去切 gpon
  → O5
```

先定位再动手，比挨个试参数快得多。

## 7. 下一步

PON 到 O5 之后，进 [05-上网与去广告.md](05-上网与去广告.md) 配 WAN、DHCP、去广告和接路由器。
