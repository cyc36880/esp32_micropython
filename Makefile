# ===========================================================================
#  myboard —— 不改动 micropython 源码的 ESP32-S3 自定义固件
#
#  用法：
#     make deps            # 首次：创建 .venv 并安装 littlefs-python
#     make                 # 编译固件 + 打包文件系统 + 合成单文件镜像
#     make flash           # 烧录到板子
#     make erase           # 擦除整片 Flash
#     make check-fs        # 在 PC 上验证生成的 LittleFS 镜像能否被挂载
#
#  可选变量：
#     FLASH=16|8            Flash 大小 (MiB)，默认 16
#     PSRAM=quad|oct|none   PSRAM 模式，默认 oct（8 线 PSRAM，如 N16R8）
#     FLASHMODE=dio|qio     默认 dio（兼容性最好）
#     PORT=/dev/ttyACM0     串口
# ===========================================================================

MPY_DIR    ?= $(CURDIR)/micropython
PORT_DIR   ?= $(MPY_DIR)/ports/esp32
BOARD      ?= MYBOARD_S3
BOARD_DIR  ?= $(CURDIR)/boards/$(BOARD)

FLASH      ?= 16
FLASHMODE  ?= dio
PSRAM      ?= oct

PORT       ?= /dev/ttyACM0
BAUD       ?= 460800
JOBS       ?= $(shell nproc)

BUILD      ?= $(BOARD_DIR)/build
FW_BUILD   := $(BUILD)/firmware
FS_IMG     := $(BUILD)/fs.img
IMAGE      := $(BUILD)/myboard-$(BOARD)-$(FLASH)mb.bin
PARTITIONS := $(BOARD_DIR)/partitions-$(FLASH)mb.csv
SDKCONFIG  := $(BUILD)/sdkconfig.board.generated

# IDF_PATH   ?= $(HOME)/.espressif/v5.4.2/esp-idf
# IDF        := IDF_PATH=$(IDF_PATH) $(CURDIR)/tools/idf.sh
IDF        := $(CURDIR)/tools/idf.sh

VENV       := $(CURDIR)/.venv
PYTHON     ?= $(VENV)/bin/python
C_MODULES  := $(CURDIR)/cmodules/micropython.cmake
MPYCROSS   := $(MPY_DIR)/mpy-cross/build/mpy-cross

# LVGL / lv_binding_micropython（git submodule，默认启用；LVGL=0 可关掉）
LVGL           ?= 1
LV_BINDING_DIR := $(CURDIR)/third_party/lv_binding_micropython
USER_MODULES   := $(C_MODULES)
ifeq ($(LVGL),1)
USER_MODULES   := $(USER_MODULES);$(LV_BINDING_DIR)/micropython.cmake
endif
FS_FILES   := $(shell find fs -type f 2>/dev/null)

.DEFAULT_GOAL := all
.PHONY: all firmware fs image flash erase clean deps check-fs help mpy-cross submodules size uf2

all: image

help:
	@sed -n '2,20p' Makefile | sed 's/^# \{0,1\}//'

# ---------------------------------------------------------------------------
# 1) 生成板级 sdkconfig（Flash 大小 / 模式 / PSRAM / 分区表）
# ---------------------------------------------------------------------------
$(SDKCONFIG): tools/gen_sdkconfig.py $(PARTITIONS) Makefile
	@mkdir -p $(BUILD)
	$(PYTHON) tools/gen_sdkconfig.py \
		--flash $(FLASH) --flashmode $(FLASHMODE) --psram $(PSRAM) \
		--partitions $(PARTITIONS) --out $@

# ---------------------------------------------------------------------------
# 2) 编译固件：直接调用 idf.py（ESP-IDF 的 CMake 前端）
#    MICROPY_BOARD_DIR -> 仓库外的板级定义
#    USER_C_MODULES    -> 你自己的 C 模块
#    FROZEN_MANIFEST 由板级 mpconfigboard.cmake 指定
#
#    两个环境变量在这里注入，供 CMake 在“配置阶段”读取：
#      MYBOARD_SDKCONFIG -> boards/*/mpconfigboard.cmake 里的 $ENV{MYBOARD_SDKCONFIG}
#                           追加进 SDKCONFIG_DEFAULTS（决定 Flash/PSRAM/分区表）
#      MICROPY_MPYCROSS  -> py/mkrules.cmake 里的 $ENV{MICROPY_MPYCROSS}
#                           跳过“自动编译 mpy-cross”的子 make（也告诉
#                           tools/makemanifest.py 用哪个二进制编译冻结的 .py）
# ---------------------------------------------------------------------------
IDF_FLAGS := -DMICROPY_BOARD=$(BOARD) \
             -DMICROPY_BOARD_DIR=$(BOARD_DIR) \
             -DUSER_C_MODULES="$(USER_MODULES)" \
             -DLV_CONF_PATH=$(CURDIR)/lv_conf.h \
             -DEXTRA_COMPONENT_DIRS=$(CURDIR)/components

EXTRA_IDF_FLAGS ?=
IDF_ARGS  := -C $(PORT_DIR) -B $(FW_BUILD) $(IDF_FLAGS) $(EXTRA_IDF_FLAGS)

# MicroPython 1.24.1 对应 ESP-IDF v5.2.2（eim 安装后的激活脚本）
IDF_ACTIVATE ?= $(HOME)/.espressif/tools/activate_idf_v5.2.2.sh

IDF_ENV  := MYBOARD_SDKCONFIG=$(SDKCONFIG) MICROPY_MPYCROSS=$(MPYCROSS) \
            CMAKE_BUILD_PARALLEL_LEVEL=$(JOBS) \
            IDF_ACTIVATE=$(IDF_ACTIVATE)

# 这两个变量只在 CMake 的“配置阶段”被读取：如果只改 FLASH/PSRAM 而不重新配置，
# sdkconfig 不会更新（会烧出错误大小的固件）。这里用内容比对强制重新配置。
SDK_STAMP := $(BUILD)/.sdkconfig.stamp

firmware: $(SDKCONFIG) mpy-cross
	@if [ ! -f "$(SDK_STAMP)" ] || ! cmp -s "$(SDKCONFIG)" "$(SDK_STAMP)"; then \
		echo ">> 板级配置变化（FLASH/PSRAM/分区表），重新生成 sdkconfig 并配置 CMake"; \
		rm -f "$(FW_BUILD)/sdkconfig" "$(FW_BUILD)/sdkconfig.old"; \
		$(IDF_ENV) $(IDF) idf.py $(IDF_ARGS) reconfigure; \
		cp "$(SDKCONFIG)" "$(SDK_STAMP)"; \
	fi
	$(IDF_ENV) $(IDF) idf.py $(IDF_ARGS) build

# 一次性：拉取端口需要的子模块 / IDF 组件（对应 ports/esp32/Makefile 的 submodules）
submodules:
	$(IDF_ENV) $(IDF) idf.py -C $(PORT_DIR) -B $(FW_BUILD)/submodules \
		$(IDF_FLAGS) -D UPDATE_SUBMODULES=1 reconfigure

# 查看固件各段占用（对应 ports/esp32/Makefile 的 size）
size: $(SDKCONFIG)
	$(IDF_ENV) $(IDF) idf.py $(IDF_ARGS) size

# mpy-cross 必须先编译好，并显式通过 MICROPY_MPYCROSS 告诉构建系统直接用它，
# 否则 IDF 构建过程中的子 make 会继承 BUILD=... 从而把 mpy-cross 编译到
# 固件构建目录里（会互相污染）。
mpy-cross:
	@test -x $(MPYCROSS) || $(MAKE) -C $(MPY_DIR)/mpy-cross -j$(JOBS) CFLAGS_EXTRA="-Wno-error=unterminated-string-initialization"

# ---------------------------------------------------------------------------
# 3) 打包 LittleFS 文件系统镜像（fs/ 里的东西变成板子的 / 根目录）
# ---------------------------------------------------------------------------
fs: $(FS_IMG)

$(FS_IMG): tools/mkfs_littlefs.py $(PARTITIONS) $(FS_FILES)
	$(PYTHON) tools/mkfs_littlefs.py --src fs --partitions $(PARTITIONS) --out $@

# ---------------------------------------------------------------------------
# 4) 合成一个从 0x0 开始烧录的单文件（固件 + 文件系统）
# ---------------------------------------------------------------------------
image: $(IMAGE)

$(IMAGE): firmware fs tools/make_image.py
	$(PYTHON) tools/make_image.py \
		--build $(FW_BUILD) --fs $(FS_IMG) \
		--partitions $(PARTITIONS) --output $@
	@echo ""
	@echo "镜像已生成: $@"

# 可选：生成 UF2（仅当板子跑的是 UF2 bootloader，如 TinyUF2 时才有用）。
# 注意：UF2 里只有 application，不含 bootloader/分区表/文件系统，
# 而且标准 ESP32-S3 的 IDF bootloader 不认 UF2，一般用不到。
uf2: firmware
	$(IDF_ENV) $(IDF) python $(PORT_DIR)/makeimg.py \
		$(FW_BUILD)/sdkconfig \
		$(FW_BUILD)/bootloader/bootloader.bin \
		$(FW_BUILD)/partition_table/partition-table.bin \
		$(FW_BUILD)/micropython.bin \
		$(BUILD)/firmware-nofs.bin \
		$(BUILD)/micropython.uf2
	@ls -lh $(BUILD)/micropython.uf2

# ---------------------------------------------------------------------------
# 5) 烧录 / 擦除
# ---------------------------------------------------------------------------
flash: $(IMAGE)
	$(IDF) esptool.py --chip esp32s3 -p $(PORT) -b $(BAUD) \
		write_flash 0x0 $(IMAGE)

erase:
	$(IDF) esptool.py --chip esp32s3 -p $(PORT) erase_flash

# ---------------------------------------------------------------------------
# 6) 开发辅助
# ---------------------------------------------------------------------------
deps:
	@test -x $(PYTHON) || python3 -m venv $(VENV)
	$(PYTHON) -m pip -q install --upgrade pip littlefs-python
	@echo "Python 依赖就绪: $(PYTHON)"

# 在 PC 上用 MicroPython 自己的 lib/littlefs 验证镜像可挂载
check-fs: $(FS_IMG)
	MPY_DIR=$(MPY_DIR) $(CURDIR)/tools/check_fs.sh $(FS_IMG)

clean:
	rm -rf $(BUILD)
