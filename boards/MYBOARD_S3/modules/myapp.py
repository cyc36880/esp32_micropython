"""myapp —— 被冻结进固件的示例模块（import myapp 即可使用）。

它在固件里以字节码形式存在：
  * 不占用 LittleFS 空间
  * 启动/导入更快、更省 RAM
修改后需要重新 make 并烧录固件才会生效。
"""

import sys

# 导入我们自己写的 C 模块（见 cmodules/myboard/modmyboard.c）
import myboard

VERSION = "1.0.0"


def info():
    """返回字符串形式的环境信息。"""
    return "myapp {} | board={} | mpy={} | py={}".format(
        VERSION,
        myboard.info()["board"],
        myboard.info()["version"],
        sys.version.split("\n")[0],
    )


def greet(name="world"):
    """演示调用 C 模块。"""
    return myboard.hello(name)


def run():
    print("[myapp] frozen module running (from flash, no filesystem needed)")
    print("[myapp]", info())
    print("[myapp]", greet("MYBOARD"))

    # C 模块里的自定义类型
    c = myboard.Counter(10)
    for _ in range(3):
        c.incr()
    print("[myapp] Counter ->", c)
