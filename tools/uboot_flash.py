#!/usr/bin/env python3
"""U-Boot 阶段：抢提示符 -> 设 IP -> ping -> TFTP 载入 -> bootm

依赖：pip install pyserial

示例（本专用固件，纯 FIT）：
  python uboot_flash.py --port COM6 --serverip 192.168.1.40 \
      --file d840n.itb --bootm "0x88000000#conf@133"

示例（带 480 字节 ZTE 封装头的旧过渡固件）：
  python uboot_flash.py --port COM6 --serverip 192.168.1.40 \
      --file transition.itb --addr 0x88000000 \
      --bootm "0x880001e0#conf@00080002"

⚠️ 用哪种 bootm 取决于 itb 偏移 0 是不是 d00dfeed，先 hexdump -C -n 16 看一眼。
⚠️ 本脚本只做「载入内存并启动」，不写 flash；失败断电即可回到原系统。
"""
import argparse
import datetime
import os
import sys
import time

import serial


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", required=True)
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--device-ip", default="192.168.1.1")
    ap.add_argument("--serverip", required=True, help="电脑 TFTP 服务端 IP")
    ap.add_argument("--addr", default="0x88000000", help="tftpboot 载入地址")
    ap.add_argument("--file", required=True, help="TFTP 根目录里的英文短文件名")
    ap.add_argument("--bootm", required=True, help='如 "0x88000000#conf@133"')
    ap.add_argument("--grab", type=float, default=50.0, help="抢提示符的秒数")
    ap.add_argument("--boot-wait", type=float, default=75.0, help="bootm 后读日志秒数")
    args = ap.parse_args()

    log_path = os.path.join(
        os.getcwd(),
        "uboot_flash_%s.log" % datetime.datetime.now().strftime("%Y%m%d_%H%M%S"),
    )
    s = serial.Serial(args.port, args.baud, bytesize=8, parity="N",
                      stopbits=1, timeout=0.05)
    s.dtr = False
    s.rts = False
    buf = bytearray()

    def drain(seconds, key=False, stop=None):
        end = time.time() + seconds
        last = 0.0
        while time.time() < end:
            n = s.in_waiting
            if n:
                buf.extend(s.read(n))
                if stop and stop.encode() in bytes(buf[-400:]):
                    return True
            else:
                if key and time.time() - last > 0.18:
                    s.write(b"\r")
                    last = time.time()
                time.sleep(0.02)
        return False

    def cmd(c, wait_for="=>", timeout=10):
        s.reset_input_buffer()
        s.write((c + "\r").encode())
        local = bytearray()
        end = time.time() + timeout
        while time.time() < end:
            n = s.in_waiting
            if n:
                d = s.read(n)
                buf.extend(d)
                local.extend(d)
                if wait_for and wait_for.encode() in bytes(local[-400:]):
                    return True
            time.sleep(0.02)
        return False

    try:
        time.sleep(0.3)
        s.reset_input_buffer()
        s.write(b"\r")
        drain(0.6)

        print(">> 发送 reboot", flush=True)
        s.write(b"reboot\n")
        print(">> 等待 U-Boot 提示符（最多 %.0f 秒）" % args.grab, flush=True)
        hit = drain(args.grab, key=True, stop="=>")
        print(">> U-Boot 提示符:", "已捕获" if hit else "未捕获", flush=True)
        if not hit:
            print(buf.decode("utf-8", errors="replace")[-1500:])
            sys.exit("FAILED: 没抢到 => 提示符，断电重试")
        drain(0.4)

        for c in [
            "setenv ipaddr %s" % args.device_ip,
            "setenv serverip %s" % args.serverip,
            "ping %s" % args.serverip,
        ]:
            print(">>", c, flush=True)
            cmd(c, timeout=8)

        t = buf.decode("utf-8", errors="replace")
        if "is alive" not in t:
            print(t[-800:])
            print("⚠️ 没看到 'is alive'，请检查网线 / IP / TFTP 服务端", flush=True)

        tf = "tftpboot %s %s" % (args.addr, args.file)
        print(">>", tf, flush=True)
        cmd(tf, timeout=180)
        t = buf.decode("utf-8", errors="replace")
        print(t[-1200:], flush=True)
        if "Bytes transferred" not in t:
            sys.exit("FAILED: TFTP 没传成功（端口 69？英文短名？防火墙？）")

        print(">> bootm %s" % args.bootm, flush=True)
        s.write(("bootm %s\r" % args.bootm).encode())
        drain(args.boot_wait)

        text = buf.decode("utf-8", errors="replace")
        with open(log_path, "w", encoding="utf-8") as f:
            f.write(text)
        print("=== 日志尾部 ===", flush=True)
        print(text[-3500:], flush=True)
        print("=== 完整日志: %s ===" % log_path, flush=True)
    finally:
        s.close()


if __name__ == "__main__":
    main()
