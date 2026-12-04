#!/usr/bin/env python3
"""通用 TTL 串口命令批量执行器（无硬编码 COM 口 / 密码 / 凭据）

依赖：pip install pyserial

用法：
  python serial_shell.py --port COM6 "uci show pon" "zte-ponctl status"
  python serial_shell.py --port /dev/ttyUSB0 --baud 115200 --file cmds.txt
  python serial_shell.py --port COM6 --file cmds.txt --noecho
      # --noecho 关闭终端回显，命令文本（可能含密码）不会出现在输出与日志里

输出同时打印并保存到 shell_out_<时间戳>.txt。
"""
import argparse
import datetime
import os
import sys
import time

import serial

SENTINEL = b"__SHELLDONE__"


def read_cmd(s, idle=0.45, hard_timeout=12.0, sentinel=None):
    buf = bytearray()
    last = time.time()
    end = time.time() + hard_timeout
    while time.time() < end:
        n = s.in_waiting
        if n:
            buf += s.read(n)
            last = time.time()
            if sentinel and sentinel in buf:
                time.sleep(0.05)
                n2 = s.in_waiting
                if n2:
                    buf += s.read(n2)
                break
        else:
            time.sleep(0.02)
            if buf and time.time() - last > idle:
                break
    return buf.decode("utf-8", errors="replace")


def run(args, cmds):
    s = serial.Serial(args.port, args.baud, bytesize=8, parity="N",
                      stopbits=1, timeout=0.1)
    s.dtr = False
    s.rts = False
    time.sleep(0.25)
    s.reset_input_buffer()
    s.write(b"\r")
    time.sleep(0.25)
    s.reset_input_buffer()

    if args.noecho:
        s.write(b"stty -echo\n")
        time.sleep(0.2)
        s.reset_input_buffer()

    chunks = []
    try:
        for i, cmd in enumerate(cmds, 1):
            if args.noecho:
                s.write((cmd + "; echo __SHELLDONE__\n").encode())
                time.sleep(0.05)
                txt = read_cmd(s, args.idle, args.hard, SENTINEL)
                txt = txt.replace("__SHELLDONE__", "").strip("\r\n ")
            else:
                s.write((cmd + "\n").encode())
                time.sleep(args.lead)
                txt = read_cmd(s, args.idle, args.hard)
            label = "[%d]" % i if args.noecho else cmd
            chunks.append("===== %s =====\n%s" % (label, txt))
            sys.stdout.write(chunks[-1] + "\n")
            sys.stdout.flush()
    finally:
        if args.noecho:
            s.write(b"\nstty echo\n")
            time.sleep(0.15)
        s.close()

    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    fn = os.path.join(os.getcwd(), "shell_out_%s.txt" % ts)
    with open(fn, "w", encoding="utf-8") as f:
        f.write("\n".join(chunks))
    print("\n[已保存 %s]" % fn)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", required=True, help="COM6 / /dev/ttyUSB0")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--file", help="命令文件，一行一条，# 开头为注释")
    ap.add_argument("--noecho", action="store_true", help="关闭回显，保护含密码的命令")
    ap.add_argument("--lead", type=float, default=0.8)
    ap.add_argument("--idle", type=float, default=0.45)
    ap.add_argument("--hard", type=float, default=12.0)
    ap.add_argument("cmds", nargs="*")
    args = ap.parse_args()

    if args.file:
        with open(args.file, encoding="utf-8") as f:
            cmds = [l.rstrip("\n") for l in f
                    if l.strip() and not l.lstrip().startswith("#")]
    else:
        cmds = args.cmds
    if not cmds:
        ap.print_help()
        return
    run(args, cmds)


if __name__ == "__main__":
    main()
