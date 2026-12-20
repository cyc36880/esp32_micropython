#!/usr/bin/env python3
"""把 bootloader / 分区表 / 固件 / 文件系统镜像合成一个从 0x0 开始烧录的单文件。

不依赖 esptool：只是把每个文件按偏移放进一个 0xFF 填充的镜像里。
偏移来源：
  * 固件相关：build/firmware/flash_args（由 ESP-IDF 生成，权威来源）
  * 文件系统：分区表 csv 里 vfs 分区的 Offset
"""

import argparse
import os
import sys


def read_flash_args(build_dir):
    """返回 [(offset, abs_path), ...]"""
    entries = []
    args_file = os.path.join(build_dir, "flash_args")
    with open(args_file) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            if len(parts) < 2:
                continue
            if parts[0].startswith("-"):
                # flash_args 第一行是 "--flash_mode dio --flash_freq 80m ..."
                continue
            off, name = parts[0], " ".join(parts[1:])
            entries.append((int(off, 0), os.path.join(build_dir, name)))
    return entries


def find_partition(csv_path, label="vfs"):
    with open(csv_path) as f:
        for line in f:
            line = line.split("#", 1)[0].strip()
            if not line:
                continue
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 5 and parts[0] == label:
                return int(parts[3], 0), int(parts[4], 0)
    raise SystemExit("分区表里找不到 %r 分区" % label)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--build", required=True, help="固件构建目录（含 flash_args）")
    ap.add_argument("--fs", required=True, help="LittleFS 镜像")
    ap.add_argument("--partitions", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    entries = read_flash_args(args.build)
    vfs_off, vfs_size = find_partition(args.partitions)
    entries.append((vfs_off, args.fs))

    # 检查 fs 镜像不超过分区大小
    fs_size = os.path.getsize(args.fs)
    if fs_size > vfs_size:
        sys.exit("文件系统镜像 0x%x 超过分区大小 0x%x" % (fs_size, vfs_size))

    end = max(off + os.path.getsize(p) for off, p in entries)
    image = bytearray(b"\xff" * end)
    for off, path in entries:
        with open(path, "rb") as f:
            data = f.read()
        image[off:off + len(data)] = data
        print("  0x%06x  %-40s %8d bytes" % (off, os.path.relpath(path, args.build), len(data)))

    with open(args.output, "wb") as f:
        f.write(image)
    print("合并镜像 -> %s  (%.2f MiB)" % (args.output, len(image) / 1024 / 1024))


if __name__ == "__main__":
    main()
