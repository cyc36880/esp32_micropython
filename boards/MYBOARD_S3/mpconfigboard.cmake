# ---------------------------------------------------------------------------
# MYBOARD_S3 板级 CMake 配置（适配 MicroPython v1.24.x）
#
# v1.24 的 esp32 端口没有 1.29 的 mpconfigboard_esp32s3_common.cmake，
# 板级 cmake 需要自己列出 SDKCONFIG_DEFAULTS（对照 v1.24.1 的
# boards/ESP32_GENERIC_S3/mpconfigboard.cmake）。
#
# 相对路径（boards/...）以 micropython/ports/esp32 为当前源码目录解析，
# 所以本板子放在仓库外也能用。
# ---------------------------------------------------------------------------

set(IDF_TARGET esp32s3)

set(SDKCONFIG_DEFAULTS
    boards/sdkconfig.base
    ${SDKCONFIG_IDF_VERSION_SPECIFIC}
    boards/sdkconfig.usb
    boards/sdkconfig.ble
    boards/sdkconfig.spiram_sx
)

# 板子目录里自带的额外配置（如果有）
if(EXISTS ${MICROPY_BOARD_DIR}/sdkconfig.board)
    list(APPEND SDKCONFIG_DEFAULTS ${MICROPY_BOARD_DIR}/sdkconfig.board)
endif()

# Flash 大小 / 模式 / PSRAM / 分区表：由 tools/gen_sdkconfig.py 生成，
# 通过环境变量 MYBOARD_SDKCONFIG 传进来，追加在最后以覆盖前面的默认值。
if(DEFINED MYBOARD_SDKCONFIG AND EXISTS ${MYBOARD_SDKCONFIG})
    list(APPEND SDKCONFIG_DEFAULTS ${MYBOARD_SDKCONFIG})
elseif(DEFINED ENV{MYBOARD_SDKCONFIG} AND EXISTS "$ENV{MYBOARD_SDKCONFIG}")
    list(APPEND SDKCONFIG_DEFAULTS $ENV{MYBOARD_SDKCONFIG})
endif()

# 冻结清单
set(MICROPY_FROZEN_MANIFEST ${MICROPY_BOARD_DIR}/manifest.py)
