#!/usr/bin/env bash
# 在主机上编译并运行 LittleFS 挂载自检
set -euo pipefail

IMG="${1:?usage: check_fs.sh <image>}"
MPY_DIR="${MPY_DIR:-$(cd "$(dirname "$0")/.." && pwd)/micropython}"
LFS="$MPY_DIR/lib/littlefs"
OUT="${TMPDIR:-/tmp}/lfs_mount_test"

gcc -O2 -o "$OUT" \
    "$(dirname "$0")/lfs_mount_test.c" \
    "$LFS/lfs2.c" "$LFS/lfs2_util.c" \
    -I "$LFS"

exec "$OUT" "$IMG"
