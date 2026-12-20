// ---------------------------------------------------------------------------
// MYBOARD_S3 : 你自己的 ESP32-S3 板子（out-of-tree 板级定义）
//
// 这个文件只描述“板子上有什么”，不包含任何 MicroPython 源码修改。
// 编译时通过 BOARD_DIR=<本目录> 让 micropython/ports/esp32 使用它。
// ---------------------------------------------------------------------------
#ifndef MICROPY_HW_BOARD_NAME
#define MICROPY_HW_BOARD_NAME               "MYBOARD-S3"
#endif
#define MICROPY_HW_MCU_NAME                 "ESP32-S3"

// 使能 UART REPL（通过外置 USB-UART 芯片）；如果只用原生 USB，把它改成 0
#define MICROPY_HW_ENABLE_UART_REPL         (1)

// ---------------------------------------------------------------------------
// 引脚定义：按你的实际硬件修改（不写则由 Python 里 machine.Pin 自己指定）
// ---------------------------------------------------------------------------
// #define MICROPY_HW_I2C0_SCL              (9)
// #define MICROPY_HW_I2C0_SDA              (8)

// 板载 LED（可选，定义后 machine.LED 可用；也可在 Python 里用 Pin 控制）
// #define MICROPY_HW_LED_PIN              (48)

// 板载 WS2812（可选）
// #define MICROPY_HW_NEOPIXEL             (48)
