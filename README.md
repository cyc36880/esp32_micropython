# myboard —— 不改动 MicroPython 源码的 ESP32-S3 自定义固件

这个工程把「我自己的板子」需要的东西全部放在一个自包含的仓库里（当前在
`~/esp32_micropython/myboard`）：MicroPython 和 lv_binding 用 git submodule 固定版本，
**一行 MicroPython 源码都不改**，就实现了：

| 需求 | 实现方式 | 位置 |
|---|---|---|
| 我自己的板子 | 仓库外板级定义，用 `BOARD_DIR=` 指给上游端口 | `boards/MYBOARD_S3/` |
| 我自己的 C 模块 | `USER_C_MODULES=` | `cmodules/` |
| 把我写的 .py 冻结进固件 | `FROZEN_MANIFEST=`（板级 cmake 里指定） | `boards/MYBOARD_S3/manifest.py` + `modules/` |
| 把我自己的文件系统固化进固件 | 预生成 LittleFS 镜像，烧到 `vfs` 分区 | `fs/` → `boards/MYBOARD_S3/build/fs.img` |

最终产物是**一个 .bin**：bootloader + 分区表 + MicroPython 固件 + 你的文件系统，
从 `0x0` 一次烧录，上电直接进你的 `main.py`（同时保住 REPL）。

### 仓库结构（可自包含提交到 GitHub）

* `micropython/`：git submodule，当前固定 **v1.24.1**；其所需的 `lib/micropython-lib`、
  `lib/berkeley-db-1.xx`、`lib/tinyusb` 也要 `git submodule update --init`。
* `third_party/lv_binding_micropython/`：git submodule（含嵌套 `lvgl` v9.3、`pycparser`）。
* 本仓库构建目录默认在板级目录内：`boards/MYBOARD_S3/build/`（`BUILD` 变量可覆盖）。
* 外部依赖：ESP-IDF **v5.2.2**（`~/.espressif/v5.2.2`，用 eim 安装），
  激活脚本默认 `~/.espressif/tools/activate_idf_v5.2.2.sh`，可用 `IDF_ACTIVATE=` 覆盖。
* 克隆后执行：`git submodule update --init --recursive`，再 `make deps && make`。

---

## 1. 先看别人是怎么做的

### micropython-microbit-v2

```
micropython-microbit-v2/
├── lib/micropython        # 上游 MicroPython（git submodule）
├── lib/codal              # CODAL 平台（submodule）
└── src/
    ├── Makefile
    ├── codal_port/        # 一整个 port 的实现（main.c、驱动、manifest.py）
    └── codal_app/
```

构建：`make -C lib/micropython/mpy-cross` → `cd src && make` → `MICROBIT.hex`。

它其实是**一个全新的 out-of-tree port**：把上游内核编译成 `libmicropython.a`，
再链接自己写的平台层。适合"换 CPU/换 RTOS"，跟你"ESP32-S3 上做个板子"不是一回事。

### uiflow-micropython

```
uiflow-micropython/
├── micropython/           # 上游（submodule）
├── m5stack/               # 整个 ports/esp32 的拷贝（fork）
│   ├── Makefile  CMakeLists.txt  esp32_common.cmake  main.c
│   ├── boards/M5STACK_xxx/{mpconfigboard.*, manifest.py, files/system, files/user}
│   ├── cmodules/          # 用户 C 模块
│   ├── fs/system  fs/user # 要打进文件系统的内容
│   ├── patches/           # 对 micropython 子模块打的补丁
│   └── tools/...
└── tools/                 # littlefs 工具、fs_packed.py、nvs_partition_gen.py
```

构建：

```bash
cd m5stack
make submodules      # 拉子模块
make patch           # ★ 给 micropython 子模块打补丁（源码被改了）
make littlefs        # 编译 littlefs 打包工具
make mpy-cross
make flash_all       # 生成并烧录单个 bin
```

关键点：
* `m5stack/` 是端口的**完整拷贝**，所以他们可以随便改 `main.c`、`esp32_common.cmake`；
* `make patch` 会修改上游源码；
* 文件系统用 `tools/fs_packed.py` + littlefs 工具把 `fs/system`、`boards/*/files/*`
  打成 `fs-system.bin` / `fs-user.bin`，最后 `makeimg.py` 合成一个 bin；
* C 模块走 `USER_C_MODULES=m5stack/cmodules/cmodules.cmake`；
* Python 冻结走 `manifest.py` + `MICROPY_FROZEN_MANIFEST`。

**本工程的区别**：不 fork 端口、不打补丁，直接利用上游 esp32 端口已经提供的
三个扩展点（见下一节）。代价是不能改端口 C 源码（你本来也不需要）。

---

## 2. 上游 esp32 端口提供的三个扩展点

| 扩展点 | 作用 | 本工程用法 |
|---|---|---|
| `BOARD_DIR=<dir>` | 指定仓库外的板级目录（`make` 会自动从目录名取 `BOARD`） | `BOARD_DIR=boards/MYBOARD_S3` |
| `USER_C_MODULES=<cmake>` | 追加 C 模块 | `cmodules/micropython.cmake` |
| `FROZEN_MANIFEST=<py>` | 冻结 Python 代码 | 板级 `mpconfigboard.cmake` 里 `set(MICROPY_FROZEN_MANIFEST ...)` |

板级目录里只需要和上游 `ESP32_GENERIC_S3` 一样的几个文件：

```
mpconfigboard.h      # 板名、引脚
mpconfigboard.cmake  # 芯片目标、SDKCONFIG、FROZEN_MANIFEST
board.json           # 元数据（可省）
manifest.py          # 冻结清单
modules/             # 要冻结的 .py
```

板级 `mpconfigboard.cmake` 里 `include(boards/mpconfigboard_esp32s3_common.cmake)`
这类相对路径是相对 `micropython/ports/esp32` 解析的，所以板子放在仓库外也成立。

---

## 3. 文件系统是怎么"固化"的

板子上的文件系统就是一个 **LittleFS2 分区**，名字叫 `vfs`：

* 上游 esp32 端口启动时，冻结的 `_boot.py` 会执行
  `Partition.find(..., label="vfs")` → `vfs.mount(bdev, "/")`；
* 如果 `vfs` 分区里没有合法文件系统，会调用 `inisetup.setup()` 格式化并生成空 `boot.py`；
* 本工程在编译时用 `tools/mkfs_littlefs.py` 把 `fs/` 目录打成**现成的 LittleFS 镜像**，
  和固件一起烧到 `vfs` 分区的偏移处。

于是新板子第一次上电，`/` 下就已经有 `boot.py`、`main.py`、`config.json`、`lib/`，
不需要再用 mpremote 拷任何东西。

镜像参数必须和固件一致（`tools/mkfs_littlefs.py` 已处理好）：

| 参数 | 值 | 原因 |
|---|---|---|
| block_size | 4096 | `esp32.Partition` 的原生块大小 |
| disk_version | 0x00020001 (littlefs 2.1) | 与 MicroPython `lib/littlefs` 的 `LFS2_DISK_VERSION` 一致 |
| block_count | vfs 分区大小 / 4096 | 镜像长度必须等于分区长度 |

`make check-fs` 会在 PC 上用**MicroPython 自己的 lfs2 源码**挂载这个镜像做验证，
不依赖硬件：

```
$ make check-fs
mounting build/fs.img: 8388608 bytes, 2048 blocks x 4096 B ...
OK: mounted (lfs2 2.11, disk 2.1, 2048 x 4096 B)
...
PASS: image is valid littlefs2
```

> 补充：MicroPython 1.29 还支持 **ROMFS**（只读、零拷贝、自动挂载到 `/rom`，
> 用 `mpremote romfs build/deploy` 生成和部署）。它是 LittleFS 的补充：
> 只读资源放 ROMFS，可写的应用/配置放 LittleFS。需要的话在
> `mpconfigboard.h` 里打开 `MICROPY_VFS_ROM` 并加一个 `romfs` 分区即可。

---

## 4. 快速开始

```bash
cd ~/esp32_micropython/myboard

git submodule update --init --recursive   # 首次：拉取 micropython / lv_binding 等
make deps          # 首次：创建 .venv 并安装 littlefs-python
make               # 编译固件 + 打文件系统 + 合成单文件镜像
make flash PORT=/dev/ttyACM0     # 烧录（首次建议先 make erase）
```

编译完成后：

```
boards/MYBOARD_S3/build/
├── firmware/                              # ESP-IDF 构建目录
├── fs.img                                 # LittleFS 文件系统镜像
├── myboard-MYBOARD_S3-16mb.bin            # ★ 最终单文件镜像
└── sdkconfig.board.generated
```

烧录后串口（115200 或 USB CDC）应该看到：

```
[boot] boot.py (LittleFS) | cpu=240 MHz
  __  __ __   __ ____ ...
 MicroPython v1.29.0 on 2026-...
------------------------------------------------------------
[myapp] frozen module running (from flash, no filesystem needed)
[myapp] myapp 1.0.0 | board=MYBOARD-S3 | mpy=v1.29.0 | py=...
Hello, MYBOARD! (from C module)
[myapp] Counter -> Counter(13)
[main] config.json -> {'board': 'MYBOARD-S3', ...}
[main] /lib/boardcfg.py -> cpu=240MHz fs=8192KiB free=...
[main] app finished, entering REPL
```

### 常用参数

```bash
make FLASH=8                 # 8 MiB Flash 的板子
make PSRAM=oct               # 8 线 PSRAM（如 ESP32-S3-WROOM-1 N16R8）
make PSRAM=none              # 完全没有 PSRAM
make FLASHMODE=qio           # Flash 用 QIO（默认 DIO 兼容性最好）
make FLASH=16 PSRAM=oct PORT=/dev/ttyUSB0
```

> **第一件事是确认你的板子**：Flash 大小、PSRAM 是 quad 还是 oct。
> 选错通常表现为上电后串口没输出或反复重启（PSRAM 配错时 IDF 会退回无 PSRAM，
> 但 Flash 大小/模式配错会起不来）。

改 `FLASH` / `PSRAM` / `FLASHMODE` 后不需要手动清理构建目录：这些值会写进
`build/sdkconfig.board.generated`，Makefile 通过内容比对发现变化后会删掉旧的
`build/firmware/sdkconfig` 并重新配置一次（否则 ESP-IDF 会沿用旧 sdkconfig，
生成错误 Flash 大小的固件）。

### 这些参数是怎么流进构建系统的

```
Makefile 变量 FLASH/PSRAM/FLASHMODE/PARTITIONS
   └─ tools/gen_sdkconfig.py  →  build/sdkconfig.board.generated
        └─ 环境变量 MYBOARD_SDKCONFIG（只在 firmware 这一条命令里生效）
             ├─ boards/MYBOARD_S3/mpconfigboard.cmake: $ENV{MYBOARD_SDKCONFIG}
             │      → list(APPEND SDKCONFIG_DEFAULTS ...)
             └─ ports/esp32/CMakeLists.txt: 把 SDKCONFIG_DEFAULTS 拼成
                   build/firmware/sdkconfig.combined → IDF 生成 sdkconfig

Makefile 变量 MPYCROSS
   └─ 环境变量 MICROPY_MPYCROSS
        ├─ py/mkrules.cmake: $ENV{MICROPY_MPYCROSS} → 有值就不再自动
        │      编译 mpy-cross（否则子 make 会继承 BUILD=... 污染构建目录）
        └─ tools/makemanifest.py: 用这个二进制把 .py 编译成冻结字节码
```

注意这两个变量都是**环境变量**（`VAR=值 命令` 前缀），不是 CMake 的 `-D` 变量，
因为上游 CMake 读取的是 `$ENV{...}`。

---

## 5. 我要改 XX，应该改哪里？

### 引脚 / 板名

`boards/MYBOARD_S3/mpconfigboard.h`：

```c
#define MICROPY_HW_BOARD_NAME   "MYBOARD-S3"
#define MICROPY_HW_I2C0_SCL     (9)
#define MICROPY_HW_I2C0_SDA     (8)
```

### 增加一个 C 模块

1. `cmodules/` 下新建目录，例如 `cmodules/led/`，放 `modled.c` + `micropython.cmake`；
2. 在 `cmodules/micropython.cmake` 里 `include(.../led/micropython.cmake)`；
3. Python 里 `import led`。

参考现成的 `cmodules/myboard/`：它演示了函数、dict 返回值、以及在 C 里定义
`myboard.Counter` 这样的 Python 类型。

### 接入 ESP-IDF 的驱动 / 组件

先说结论：**驱动代码由 IDF 提供，不需要拷进 `myboard`**；你要做的是在你的
usermod 的 `micropython.cmake` 里把对应的 IDF 组件**链接**进来，然后在 C 里
`#include` 它的头文件、在 Python 里暴露接口。

分三种情况：

**① IDF 自带的组件（`$IDF_PATH/components/` 下的）**

先查它是否已经在端口的默认依赖里：

```bash
grep -n "esp_driver_tsens" ~/micropython/ports/esp32/esp32_common.cmake
```

- 在 `IDF_COMPONENTS` 列表里 → 头文件和符号本来就可见，直接 `#include` 即可；
- 不在列表里 → 在你的 `micropython.cmake` 里加两行：

```cmake
idf_component_get_property(mylib esp_driver_tsens COMPONENT_LIB)
target_link_libraries(usermod_xxx INTERFACE ${mylib})
```

现成示例：[cmodules/tsens/](myboard/cmodules/tsens/modtsens.c)（片上温度传感器，
`import tsens; tsens.TempSensor().read()`），已编译验证通过。

**② 组件管理器里的托管组件（`espressif/xxx`）**

这类组件不在 IDF 源码里，要让它成为一个真正的 IDF 组件：

```
components/mydrv/
├── CMakeLists.txt        # idf_component_register(SRCS ... REQUIRES ...)
├── idf_component.yml     # dependencies: { espressif/ili9341: "^1.0" }
└── mydrv.c
```

然后在 Makefile 的 `IDF_FLAGS` 里把目录告诉 IDF：

```make
IDF_FLAGS := ... -DEXTRA_COMPONENT_DIRS=$(CURDIR)/components
```

首次配置会联网下载组件（我们之前遇到过一次 GitHub TLS 失败，就是组件管理器在
拉 git 依赖；重试或预先 `make submodules` 即可）。之后同样用
`idf_component_get_property(mylib mydrv COMPONENT_LIB)` 链进 usermod。

**③ 纯 C 库（没有 IDF 组件包装）**

比如某个只有 `.c/.h` 的驱动：把源码路径加进 usermod 即可，不需要 IDF 参与：

```cmake
target_sources(usermod_xxx INTERFACE ${CMAKE_CURRENT_LIST_DIR}/third_party/foo.c)
target_include_directories(usermod_xxx INTERFACE ${CMAKE_CURRENT_LIST_DIR}/third_party)
```

**注意**：`sdkconfig` / `menuconfig` 里的 `CONFIG_*` 只是打开 IDF 内部的编译选项，
不等于你能调用它的 API——API 能不能用，取决于组件有没有被链进来。

### 冻结更多 Python 代码

把 `.py` 放进 `boards/MYBOARD_S3/modules/`，`manifest.py` 里已有：

```python
include("$(PORT_DIR)/boards/manifest.py")   # 必保留，否则 _boot.py 等丢失
freeze("$(BOARD_DIR)/modules")
```

也可以冻结 `micropython-lib` 里的库：

```python
require("umqtt.simple")
```

> 冻结的代码**不会自动执行**：`boot.py` / `main.py` 仍然是从文件系统运行的。
> 常规做法是文件系统里放一个很小的 `main.py`，里面 `import myapp`。

### 改板子上的文件（文件系统内容）

改 `fs/` 目录，然后 `make`（只重打镜像并合成，不会重编译固件）。
想单独更新一台已经烧好的板子，可以只传文件：

```bash
mpremote connect /dev/ttyACM0 fs cp fs/main.py :main.py
```

### 改分区大小

编辑 `boards/MYBOARD_S3/partitions-16mb.csv`（或 `-8mb.csv`）。
Makefile 会从 csv 里读 `vfs` 的 offset/size，自动重算文件系统镜像大小和烧录偏移，
其它地方不用动。

### 换芯片 / 换板子

复制 `boards/MYBOARD_S3` 为 `boards/OTHER`，改
`include(boards/mpconfigboard_esp32s3_common.cmake)` 为对应芯片的 common 文件，
然后 `make BOARD=OTHER`。

---

## 6. 常用命令

```bash
make deps                 # 安装 littlefs-python 到 .venv
make firmware             # 只编译固件
make fs                   # 只重打文件系统镜像
make                      # = firmware + fs + image
make image                # 只重新合成单文件
make flash PORT=...       # 烧录
make erase PORT=...       # 擦除整片 Flash
make check-fs             # PC 上验证 LittleFS 镜像（不接板子）
make clean                # 删除 build/
```

只想看 make 实际执行了什么：

```bash
make -n firmware
```

---

## 7. 目录结构

```
myboard/
├── Makefile                     # 唯一入口，编排下面所有步骤
├── README.md
├── boards/MYBOARD_S3/           # 板级定义（仓库外，不动上游）
│   ├── mpconfigboard.h          # 板名 / 引脚
│   ├── mpconfigboard.cmake      # 芯片、SDKCONFIG、FROZEN_MANIFEST
│   ├── board.json
│   ├── manifest.py              # 冻结清单
│   ├── modules/myapp.py         # → 冻结进固件
│   ├── partitions-16mb.csv      # 分区表（含 vfs）
│   └── partitions-8mb.csv
├── cmodules/                    # 用户 C 模块（→ USER_C_MODULES）
│   ├── micropython.cmake
│   └── myboard/{micropython.cmake, modmyboard.c}
├── fs/                          # → 固化成 LittleFS 镜像
│   ├── boot.py
│   ├── main.py
│   ├── config.json
│   └── lib/boardcfg.py
├── tools/
│   ├── idf.sh                   # 自动 source ESP-IDF 环境
│   ├── gen_sdkconfig.py         # 生成 flash/psram/分区表相关 sdkconfig
│   ├── mkfs_littlefs.py         # fs/ → LittleFS 镜像
│   ├── make_image.py            # 合成单文件镜像
│   ├── lfs_mount_test.c         # 主机端 littlefs 挂载自检
│   └── check_fs.sh
├── .venv/                       # make deps 创建（不提交）
└── boards/MYBOARD_S3/build/     # 产物（不提交）
```

---

## 8. 故障排查

**上电没输出 / 反复重启**
1. 确认 `FLASH=` 和 `PSRAM=` 与板子一致；
2. 换 `FLASHMODE=dio`；
3. 先 `make erase` 再烧。

**串口提示 "Performing initial setup" 或文件没了**
说明 `vfs` 分区里的文件系统没被识别，固件把它重新格式化了。检查：
* 是否只烧了 `firmware.bin` 而没烧文件系统 —— 请用 `make flash` 烧 **合成后的单文件**；
* 是否用了自定义分区表但 `vfs` 分区名不叫 `vfs`（名字必须一致）。

**`make` 报找不到 idf.py / esptool**
`tools/idf.sh` 会自动 source ESP-IDF 环境。如果你的 IDF 不在
`~/.espressif/v5.4.2/esp-idf` 或激活脚本路径不同，覆盖变量：

```bash
make IDF_ACTIVATE=~/.espressif/tools/activate_idf_vX.Y.Z.sh
# 或者
make IDF_PATH=/path/to/esp-idf
```

**想确认文件系统镜像没问题**
`make check-fs`，它用 MicroPython 自己的 `lib/littlefs` 在 PC 上挂载。

**固件太大**
看 `build/firmware/*.map` 或 `idf.py size`；常见做法是关闭不用的功能、
减少冻结模块、`PSRAM=none` 省空间（不省 flash）等。

---

## 9. 设计取舍

* **为什么不用 ROMFS 当主文件系统？** ROMFS 只读且挂到 `/rom`，
  `boot.py`/`main.py` 必须来自可写文件系统；LittleFS 预置镜像更贴近“出厂即有内容”。
* **为什么不 fork 端口？** 上游三个扩展点足够；fork 后每次升级 MicroPython 都要合并补丁
  （uiflow 就是 `make patch` 的方式，维护成本高）。
* **为什么用 `.venv`？** Ubuntu 24.04 的 Python 是 externally-managed，
  直接用 `pip install` 会失败；`.venv` 干净且可删。

---

## 10. LCD 驱动示例（M5Stack CoreS3 屏幕）

板子上装了一块 **M5Stack CoreS3** 的 2.0" 320×240 **ILI9342C** 屏：

| 信号 | 引脚/芯片 |
|---|---|
| SPI MOSI / SCK / CS / DC | G37 / G36 / G3 / G35 |
| LCD RST | AW9523B（I2C 0x58）的 P1_1 |
| 背光 / 供电 | AXP2101（I2C 0x34）的 DLDO1 |
| 内部 I2C | SDA=G12，SCL=G11 |

上游 MicroPython 没有这块屏的驱动，所以 `fs/lib/` 里放了三个纯 Python 文件
（全部跑在文件系统上，改完 `make fs`/`make` 即可，不用重编固件）：

| 文件 | 来源 | 作用 |
|---|---|---|
| `aw9523.py` | uiflow-micropython（M5Stack，MIT） | AW9523B GPIO 扩展，控制 RST |
| `st77xx.py` + `ili9xxx.py` | lv_micropython 的 `lv_binding_micropython/driver/generic`（MIT） | `Ili9341_hw`，纯 `machine.SPI` 的 ILI9341 兼容驱动 |
| `cores3.py` | 本工程 | 把上电、复位、SPI、framebuf 封装成 `CoreS3LCD` |

```python
import cores3
lcd = cores3.CoreS3LCD()          # AXP2101 开 DLDO1 → AW9523B 释放 RST → 初始化面板
lcd.fb.fill(0x0000)               # framebuf（RGB565）
lcd.fb.text("Hello", 10, 10, 0xFFFF)
lcd.show()                        # 字节交换后整屏刷出
```

说明：
* ILI9342C 与 ILI9341 指令兼容，所以用 `Ili9341_hw` 的初始化序列；CoreS3 这块屏
  需要 `INVON`（颜色反显），`cores3.py` 里初始化后补了 `write_register(0x21)`。
* `framebuf` 的 RGB565 是小端，ILI9342C 要 MSB 先出，所以 `show()` 里做了字节交换。
* 纯 Python 刷屏约为 `SPI.write` 的 C 速度（40MHz 全屏 ~30ms）+ 字节交换开销，
  适合静态 UI；要更高帧率再换成 C 模块 + `esp_lcd`（DMA）。
* 若使用 CoreS3 的 ILI9342C+AW9523B 方案，PSRAM 需为 `quad`；当前 `Makefile` 默认
  `PSRAM=oct`（适配 N16R8 等 8 线 PSRAM 板），请按实际模组用 `PSRAM=oct|quad|none` 覆盖。
* 验证：`make check-fs` 能确认镜像里有这些文件；点亮情况看串口是否打印
  `[main] LCD init ok: 320x240`。
* 修改 `fs/` 后只更新文件系统即可：`make flash` 烧单文件镜像；
  或只把 `build/fs.img` 烧到 `0x300000`。

---

## 11. MicroPython 1.24.1 + LVGL 绑定（适配记录）

为了使用 `lv_binding_micropython`，仓库内 `micropython/` 子模块固定在 **v1.24.1**
（`lv_micropython` 分支基于 1.24.1），并配套安装了 **ESP-IDF v5.2.2**
（1.24.1 官方支持的最高版本，**MicroPython 源码零修改**）：

```
~/.espressif/v5.2.2/esp-idf                       # eim 安装的 IDF 5.2.2
~/.espressif/tools/activate_idf_v5.2.2.sh         # 激活脚本（tools/idf.sh 默认用它）
myboard/
├── third_party/lv_binding_micropython   # git submodule @ 032dda4（含 lvgl v9.3、pycparser）
├── lv_conf.h                            # LVGL 配置（来自绑定的默认 lv_conf.h）
└── components/myboard_deps/             # 仅含 idf_component.yml，约束 tinyusb 0.15.0~5
```

构建要点：

* `Makefile` 的 `LVGL ?= 1`：`USER_C_MODULES` 同时包含 `cmodules/micropython.cmake`
  和 `third_party/lv_binding_micropython/micropython.cmake`；`LVGL=0` 可关闭。
* `IDF_ACTIVATE` 默认指向 `~/.espressif/tools/activate_idf_v5.2.2.sh`，
  可用 `make IDF_ACTIVATE=/path/to/activate_idf_xxx.sh` 覆盖。
* 1.24.1 的 esp32 端口没有 `mpconfigboard_esp32s3_common.cmake`，板级 cmake
  自己列出 `SDKCONFIG_DEFAULTS`（base / idf52 / usb / ble / spiram_sx）。
* `esp_tinyusb 1.0.3` 需要 `tinyusb 0.15.x`（最新 0.21 删掉了它用的宏），
  由 `components/myboard_deps/idf_component.yml` 约束 `espressif/tinyusb: "0.15.0~5"`，
  不需要改 micropython。
* `cmodules/tsens` 在 IDF 5.2 下链接 `driver` 组件（5.4 才拆出 `esp_driver_tsens`）。
* 结果：固件含 LVGL 后 2.41 MB（3 MiB factory 分区内），
  ELF 中有 `lv_init`、`mp_module_lvgl`，Python 里 `import lvgl as lv` 可用。

安装 IDF 5.2.2：

```bash
# eim（本机用 GitHub 镜像，--config 里 idf_mirror/mirror=https://github.com）
eim install -i v5.2.2 -t esp32s3 -n true
```

显示驱动（`fs/main.py` 已实现）：用 `lv.display_create(128, 32)` 注册 flush 回调，
LVGL 以 RGB565 全屏缓冲渲染，回调里按亮度阈值转成 SSD1306 的 1-bit 页格式
（128×32 = 512 字节）写入 `oled.buffer`，再 `oled.show()` 走 I2C 发出；
事件循环用 `lv_utils.event_loop(freq=10)`（基于 `machine.Timer`）。

---

## 12. ILI9341 320×240 SPI 屏（LVGL）

`fs/main.py` 现在改为用 LVGL 驱动 ILI9341，使用的是 `lv_binding_micropython/driver/generic`
里的 `ili9xxx.Ili9341`（含 ILI9341 初始化序列与 LVGL display 注册），两个纯 Python
驱动文件拷在 `fs/lib/` 下（`st77xx.py`、`ili9xxx.py`），不需要重编固件。

示例接线（可在 `fs/main.py` 顶部修改）：

| ILI9341 | ESP32-S3 |
|---|---|
| SCK | GPIO12 |
| MOSI (SDI) | GPIO11 |
| CS | GPIO10 |
| DC | GPIO9 |
| RST | GPIO8 |
| LED/BL | GPIO7（或接 3.3V，把 `TFT_BL` 设为 `None`） |
| VCC | 3.3V |
| GND | GND |

`Ili9341` 内部会调用 `lv.init()`、创建 `lv_utils` 事件循环并注册显示驱动，
之后直接创建 LVGL 对象即可。若颜色不对可尝试改 `bgr` / `rot`，通信不稳定可降低
SPI 频率（默认 40MHz）。

---

## 13. XPT2046 触摸（与 ILI9341 共用 SPI）

驱动来自 `lv_binding_micropython/driver/generic/xpt2046.py`（已拷到 `fs/lib/`，
补了缺失的 `from micropython import const`），`Xpt2046` 类会自动创建 LVGL 输入设备。
接线（示例，可在 `fs/main.py` 顶部改）：

| XPT2046 | ESP32-S3 |
|---|---|
| T_CLK | GPIO12（与屏幕 SCK 共用） |
| T_DIN | GPIO11（与屏幕 MOSI 共用） |
| T_DO | **GPIO13**（SPI MISO，新增） |
| T_CS | **GPIO6**（新增） |
| T_IRQ | 不接（驱动轮询读取） |
| VCC / GND | 3.3V / GND |

`Xpt2046(spi=spi, spiRate=40_000_000, cs=TOUCH_CS, rot=1, width=240, height=320)`：
驱动读触摸时会临时把 SPI 降到 1MHz，读完恢复 40MHz；`rot` 必须与屏幕旋转一致。
`main.py` 里加了一个按钮，点按后文字变为 `Touched!`。

---

## 14. 触摸校准程序 + 屏幕按钮示例

`fs/main.py` 现在包含：

* **四点校准向导**（`fs/lib/touch.py`）：首次启动时若 `/touch_cal.json` 不存在，
  屏幕依次显示 4 个红色圆点（四角向内 20px），依次点按后拟合
  `raw = M * pixel + C` 的仿射变换并求逆，保存到 `/touch_cal.json`。
  之后 `Touch.poll()` 用标定参数把 XPT2046 原始值转成 320×240 像素坐标，
  通过 LVGL indev 回调提供给控件。
* **重新校准**：在 REPL 里输入 `calibrate()` 即可（会暂时屏蔽触摸 indev），
  或删除 `/touch_cal.json` 后复位。
* **按钮 Demo**：主界面有标题、状态文字和一个 160×56 的按钮
  `PRESS ME`，点按后状态变为 `Button pressed: N`，按钮文字变为 `PRESSED!`。
* 只改了文件系统（`fs/`），固件无需重烧；`make` 后烧 `build/fs.img` 到 0x300000
  或烧完整镜像 `build/myboard-MYBOARD_S3-16mb.bin` 到 0x0。

---

## 15. 播放文件系统中的 GIF（LVGL 内置 gif 解码器）

LVGL 9.3 自带 GIF 解码器（`lv_conf.h` 中 `LV_USE_GIF 1`），并且绑定已经导出
`lv.gif` 控件（`set_src/restart/pause/resume/is_loaded` 等）。要让它能读文件，
`fs_driver.py` 已随 `lv_utils.py` 一起从 `third_party/lv_binding_micropython/lib` 冻结进固件（见 manifest），在 Python 里注册一个 LVGL 文件系统驱动字母 `S:`：

```python
import fs_driver
fs_drv = lv.fs_drv_t()
fs_driver.fs_register(fs_drv, 'S')

gif = lv.gif(scr)
gif.set_src("S:/打墙火柴人.gif")
gif.set_pos(80, 20)
```

`fs_driver.py` 用 Python 的 `open()/read()/seek()` 实现 LVGL 的文件回调，
所以直接读 LittleFS 根目录的文件，不需要改 lv_conf 里的内置 FS 驱动。
`fs/打墙火柴人.gif`（160×120，870 KB）会被 `mkfs_littlefs.py` 打进 `fs.img`。
