#!/bin/sh
# SK-D840N WAN 配置模板：PPPoE over PON 业务 VLAN
#
# 用法：把 <...> 换成你自己的值后，在设备上执行。
# ⚠️ VLAN / 账号 / 密码各地不同，从原光猫或运营商工单里抄，别照抄别人的。

set -e

WAN_VLAN='<运营商VLAN>'
PPPOE_USER='<宽带账号>'
PPPOE_PASS='<宽带密码>'

VLAN_IF="pon.$WAN_VLAN"

uci set network.ponwan=device
uci set network.ponwan.name="$VLAN_IF"
uci set network.ponwan.type='8021q'
uci set network.ponwan.ifname='pon'
uci set network.ponwan.vid="$WAN_VLAN"

uci set network.wan=interface
uci set network.wan.device="$VLAN_IF"
uci set network.wan.proto='pppoe'
uci set network.wan.username="$PPPOE_USER"
uci set network.wan.password="$PPPOE_PASS"
uci set network.wan.peerdns='1'
uci set network.wan.ipv6='0'
uci set network.wan.metric='0'
uci commit network

/etc/init.d/network restart
sleep 5

echo "=== WAN 状态 ==="
ifstatus wan 2>/dev/null || ip addr show "$VLAN_IF"
echo "期望：拿到公网 IP / 网关 / DNS，ping 公网 IP 与域名 0% 丢包"
