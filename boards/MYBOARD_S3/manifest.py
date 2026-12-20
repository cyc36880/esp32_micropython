# ---------------------------------------------------------------------------
# 冻结清单（manifest）
#
# 这里列出的 .py / .mpy 会被 mpy-cross 编译成字节码并直接链接进固件，
# 运行时可以直接 import，不占文件系统空间（代码常量直接放在 Flash 里）。
#
# 路径规则：相对路径以“本 manifest.py 所在目录”为基准。
# 常用变量：$(PORT_DIR)  $(BOARD_DIR)  $(MPY_DIR)  $(MPY_LIB_DIR)
# ---------------------------------------------------------------------------

# 先继承 esp32 端口默认要冻结的东西（_boot.py、neopixel 等），否则板子起不来
include("$(PORT_DIR)/boards/manifest.py")

# 冻结本板 modules/ 目录下的所有 Python 文件
freeze("$(BOARD_DIR)/modules")

# 也可以只冻结单个文件/子目录：
# freeze("$(BOARD_DIR)/modules", "myapp.py")
# freeze("$(BOARD_DIR)/modules/lib")

# 冻结 micropython-lib 里的库（需要 lib/micropython-lib 子模块）：
# require("umqtt.simple")
# require("urequests")

# SSD1306 OLED 驱动：从 lib/micropython-lib 冻结进固件
# （micropython-lib/micropython/drivers/display/ssd1306/manifest.py）
require("ssd1306")

# LVGL 事件循环辅助、LVGL 文件系统驱动（来自 lv_binding_micropython 的 lib/）
freeze("../../third_party/lv_binding_micropython/lib", "lv_utils.py")
freeze("../../third_party/lv_binding_micropython/lib", "fs_driver.py")
