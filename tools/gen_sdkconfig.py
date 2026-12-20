#!/usr/bin/env python3
"""生成 myboard 使用的 ESP-IDF sdkconfig 片段。

这个文件会被 micropython/ports/esp32 的 mpconfigboard.cmake 通过环境变量
MYBOARD_SDKCONFIG 追加到 SDKCONFIG_DEFAULTS 的最后，从而覆盖前面的默认值。
"""

import argparse
import os


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--flash", default="16", choices=["4", "8", "16"], help="Flash 大小 (MiB)")
    ap.add_argument("--flashmode", default="dio", choices=["dio", "qio"])
    ap.add_argument("--flashfreq", default="80m", choices=["40m", "80m"])
    ap.add_argument("--psram", default="quad", choices=["none", "quad", "oct"])
    ap.add_argument("--partitions", required=True, help="自定义分区表 csv 路径")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    part = os.path.abspath(args.partitions)
    lines = [
        "# 由 tools/gen_sdkconfig.py 生成，请勿手工编辑",
        "",
        "# ---- Flash 大小（先全部取消，再打开所需的一项）----",
        "# CONFIG_ESPTOOLPY_FLASHSIZE_4MB is not set",
        "# CONFIG_ESPTOOLPY_FLASHSIZE_8MB is not set",
        "# CONFIG_ESPTOOLPY_FLASHSIZE_16MB is not set",
        "CONFIG_ESPTOOLPY_FLASHSIZE_%sMB=y" % args.flash,
        "",
        "# ---- Flash 模式 / 频率 ----",
        "# CONFIG_ESPTOOLPY_FLASHMODE_DIO is not set",
        "# CONFIG_ESPTOOLPY_FLASHMODE_QIO is not set",
        "CONFIG_ESPTOOLPY_FLASHMODE_%s=y" % args.flashmode.upper(),
        "# CONFIG_ESPTOOLPY_FLASHFREQ_40M is not set",
        "# CONFIG_ESPTOOLPY_FLASHFREQ_80M is not set",
        "CONFIG_ESPTOOLPY_FLASHFREQ_%s=y" % args.flashfreq.upper(),
        "",
        "# ---- 自定义分区表 ----",
        "CONFIG_PARTITION_TABLE_CUSTOM=y",
        'CONFIG_PARTITION_TABLE_CUSTOM_FILENAME="%s"' % part,
        "",
    ]

    if args.psram == "none":
        lines += [
            "# ---- 关闭 PSRAM ----",
            "# CONFIG_SPIRAM is not set",
        ]
    elif args.psram == "oct":
        lines += [
            "# ---- 8 线 (Octal) PSRAM，如 ESP32-S3-WROOM-1 N16R8 ----",
            "# CONFIG_SPIRAM_MODE_QUAD is not set",
            "CONFIG_SPIRAM_MODE_OCT=y",
        ]
    else:
        lines += [
            "# ---- 4 线 (Quad) PSRAM，如 N8R2 ----",
            "CONFIG_SPIRAM_MODE_QUAD=y",
            "# CONFIG_SPIRAM_MODE_OCT is not set",
        ]

    with open(args.out, "w") as f:
        f.write("\n".join(lines) + "\n")
    print("sdkconfig fragment -> %s" % args.out)


if __name__ == "__main__":
    main()
