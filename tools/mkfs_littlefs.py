#!/usr/bin/env python3
"""把 fs/ 目录打包成 LittleFS2 镜像，用于烧录进 vfs 分区。

生成的镜像与 MicroPython 的 esp32 端口完全兼容：
  * block_size  = 4096      （esp32_partition 的原生块大小）
  * disk_format = littlefs2, disk_version = 0x00020001（= 2.1，
                  与 MicroPython lib/littlefs 的 LFS2_DISK_VERSION 一致）

烧录后，板子启动时 esp32 端口的 _boot.py 会把 vfs 分区挂载到 "/"，
于是 /main.py、/boot.py 等文件开箱即用。
"""

import argparse
import os
import sys

try:
    from littlefs import LittleFS
except ImportError:
    sys.exit("缺少 littlefs-python：请先执行 `make deps`（会创建 .venv 并安装）")

BLOCK_SIZE = 4096
DISK_VERSION = 0x00020001  # littlefs 2.1


def find_partition(csv_path, label="vfs"):
    with open(csv_path) as f:
        for line in f:
            line = line.split("#", 1)[0].strip()
            if not line:
                continue
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 5 and parts[0] == label:
                return int(parts[3], 0), int(parts[4], 0)
    raise SystemExit("分区表 %s 里找不到 %r 分区" % (csv_path, label))


def add_tree(fs, src, dst="/"):
    for name in sorted(os.listdir(src)):
        path = os.path.join(src, name)
        target = dst.rstrip("/") + "/" + name
        if os.path.isdir(path):
            if target != "/":
                fs.mkdir(target)
            add_tree(fs, path, target)
        else:
            with open(path, "rb") as f:
                data = f.read()
            with fs.open(target, "wb") as f:
                f.write(data)
            print("  + %s (%d bytes)" % (target, len(data)))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--src", required=True, help="要打包的源目录（内容成为文件系统根）")
    ap.add_argument("--partitions", required=True, help="分区表 csv，用于读取 vfs 大小")
    ap.add_argument("--out", required=True)
    ap.add_argument("--block-size", type=int, default=BLOCK_SIZE)
    args = ap.parse_args()

    offset, size = find_partition(args.partitions)
    block_count = size // args.block_size
    if block_count < 2:
        raise SystemExit("vfs 分区太小")

    fs = LittleFS(block_size=args.block_size, block_count=block_count,
                  disk_version=DISK_VERSION)
    add_tree(fs, os.path.abspath(args.src))

    image = fs.context.buffer
    if len(image) != size:
        # 让镜像长度和分区大小严格一致
        if len(image) > size:
            raise SystemExit("镜像比分区大：%d > %d" % (len(image), size))
        image = image + b"\xff" * (size - len(image))

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "wb") as f:
        f.write(image)

    print("LittleFS image -> %s" % args.out)
    print("  partition : offset=0x%x size=0x%x (%d KiB)" % (offset, size, size // 1024))
    print("  block     : %d x %d B, disk_version=0x%08x" %
          (block_count, args.block_size, DISK_VERSION))
    print("  contents  : %s" % (fs.listdir("/"),))


if __name__ == "__main__":
    main()
