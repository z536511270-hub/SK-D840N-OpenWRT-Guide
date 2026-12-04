#!/usr/bin/env python3
"""极简 TFTP 服务端，供 U-Boot 取固件用。

用法：
    python tftp_server.py                 # 监听 0.0.0.0:69，根目录 ./firmware
    python tftp_server.py --port 69 --root ./firmware

依赖：pip install tftpy
注意：U-Boot 固定用 UDP 69；端口 <1024 在部分系统需管理员权限。
"""
import argparse
import os
import tftpy


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=69)
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--root", default="./firmware")
    args = ap.parse_args()

    root = os.path.abspath(args.root)
    os.makedirs(root, exist_ok=True)
    print("TFTP root : %s" % root)
    print("Listening : %s:%d (UDP)" % (args.host, args.port))
    print("把 d840n.itb 放进该目录，U-Boot 里 tftpboot 0x88000000 d840n.itb")
    print("Ctrl+C 退出\n", flush=True)

    server = tftpy.TftpServer(root)
    try:
        server.listen(args.host, args.port)
    except KeyboardInterrupt:
        print("\n已停止")


if __name__ == "__main__":
    main()
