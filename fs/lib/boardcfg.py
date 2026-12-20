"""板级小工具，放在文件系统的 /lib 下（sys.path 默认包含 /lib）。"""

import machine
import os


def describe():
    fs = os.statvfs("/")
    total = fs[0] * fs[2] // 1024
    free = fs[0] * fs[3] // 1024
    return "cpu=%dMHz fs=%dKiB free=%dKiB" % (machine.freq() // 1000000, total, free)
