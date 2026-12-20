#!/usr/bin/env bash
# 在 ESP-IDF 环境中执行命令，这样调用 make 之前不需要手动 source 激活脚本。
#
# 优先使用 Espressif EIM 生成的激活脚本（它会设置 IDF_PYTHON_ENV_PATH，
# 对 python 版本不匹配的机器更可靠），没有则退回到 esp-idf/export.sh。
set -e

ACTIVATE="${IDF_ACTIVATE:-$HOME/.espressif/tools/activate_idf_v5.2.2.sh}"

if [ -f "$ACTIVATE" ]; then
    # shellcheck disable=SC1090
    . "$ACTIVATE" >/dev/null
elif [ -n "$IDF_PATH" ] && [ -f "$IDF_PATH/export.sh" ]; then
    # shellcheck disable=SC1091
    . "$IDF_PATH/export.sh" >/dev/null
else
    echo "找不到 ESP-IDF 激活脚本。" >&2
    echo "请设置 IDF_ACTIVATE=/path/to/activate_idf_xxx.sh 或 IDF_PATH=/path/to/esp-idf" >&2
    exit 1
fi

"$@"
