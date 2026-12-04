#!/bin/sh
# SK-D840N PON 身份配置模板
#
# 用法：
#   1) 把下面所有 <...> 换成【你自己原光猫】里读出来的值
#   2) scp 到设备，或在串口/SSH 里逐条执行
#   3) 执行后 zte-ponctl status 检查 O5
#
# ⚠️ 不要照抄任何别人的 SN / MAC / LOID / VLAN。
# ⚠️ mode 必须按你线路的实际制式；本教程实测线路为 XG-PON。

set -e

PON_MODE='<PON制式>'          # xgpon / gpon / 10gepon，按你线路实测
PON_SN='<原光猫SN>'
PON_MAC='<原光猫MAC>'
PON_VENDOR='<厂商ID>'
PON_MODEL='<原光猫型号>'
PON_LOID='<LOID>'
PON_LOID_PW='<LOID密码>'      # 没有就留空 ''

uci set pon.main.enabled='1'
uci set pon.main.mode="$PON_MODE"
uci set pon.main.device='pon'
uci set pon.main.serial_number="$PON_SN"
uci set pon.main.macaddr="$PON_MAC"
uci set pon.main.loid="$PON_LOID"
uci set pon.main.loid_password="$PON_LOID_PW"
uci set pon.main.registration_id="$PON_LOID"
uci set pon.main.vendor_id="$PON_VENDOR"
uci set pon.main.onu_model="$PON_MODEL"
uci commit pon

zte-ponctl apply --reinit
sleep 3
zte-ponctl status

echo "期望：O5 (Operation) / auth=authenticated"
echo "若卡 O1，按 docs/04 的因果链排查：rx los -> DDM -> calib_status -> mode"
