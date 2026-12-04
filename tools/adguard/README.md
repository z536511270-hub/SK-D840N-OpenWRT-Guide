# AdGuard Home 部署要点（不抢端口方案）

## 链路

```
设备 → dnsmasq(53，管 DHCP) → AdGuard(127.0.0.1:5353 过滤) → 运营商 DNS
```

**AdGuard 不占 53 端口，DHCP 完全没动。** 这样 AdGuard 挂了也不会让全家断网。

## 安装

这套固件用 `apk`（ImmortalWrt/ZWRT 新版本），不是 `opkg`：

```bash
apk update
apk add adguardhome luci-app-adguardhome
```

管理页 `http://192.168.1.1:3000`，网页自带中文（无需语言包）。
**账号密码自己设；AdGuard 要求密码至少 8 位，6 位会被拒绝。本文不含任何真实密码。**

安装前建议先备份配置：

```bash
mkdir -p /root/pre-install-bak/
cp /etc/config/network /etc/config/dhcp /etc/config/firewall /etc/config/pon /root/pre-install-bak/
```

## 配置

用 `adguardhome.yaml.minimal` 起步，**只写 `http.address` 和 `dns.port` 两段**，其余让程序自己生成。手写完整 yaml 踩过的坑：

| 坑 | 后果 |
|---|---|
| 时间字段类型写成字符串 | 启动失败 |
| shell 里 `\n` 被吃成 `/n` | 配置内容错误 |
| 迁移生成 `bootstrap_dns: - - 223.5.5.5` | yaml 非法 |
| 官方 init 的 `boot()` 跳过启动 | 开机不自启，需 `enable` + 修 boot() |
| 规则缓存放 `/var`（tmpfs） | **断电归零**，重启后去广告失效 |

规则缓存务必迁到持久分区：

```bash
mkdir -p /etc/adguardhome/work/
# 在 AdGuard 配置里把工作目录 / 数据目录指向它
```

## 安全阀（必做）

切 dnsmasq 上游前先确认 5353 在监听：

```bash
netstat -lntp | grep 5353 || echo "没起来，保持运营商 DNS 不动"
```

`rc.local-selfcheck` 是开机自检骨架：起来了才切，起不来自动回退运营商 DNS。

## 验收

```bash
nslookup <广告域名> 127.0.0.1    # 拦成 :: 或 0.0.0.0
nslookup www.baidu.com 127.0.0.1  # 正常解析
```

再拔电重启，确认：光模块校准 → XG-PON O5 → PPPoE → AdGuard 自启 → 自动切 DNS → 规则加载，全自动。

## 临时关闭

管理页点「暂停保护」即可，不用改配置。

## 相关

- 主教程 [docs/05-上网与去广告.md](../../docs/05-上网与去广告.md)
- Clash / OpenClash 在这台机器上装不上（缺 3 个内核模块、librt、专属源 404），别浪费时间
