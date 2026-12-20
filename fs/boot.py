# boot.py —— 每次上电 / 软复位最先执行（在 main.py 之前）
#
# 这个文件被固化在 LittleFS 镜像里（见 fs/ 目录），
# 出厂烧录后就已经存在，不需要手工拷贝。

import gc
import esp
import machine

# 关掉 ESP-IDF 的日志输出（调试时可以注释掉）
esp.osdebug(None)

print("[boot] boot.py (LittleFS) | cpu=%d MHz" % machine.freq())
gc.collect()
