# main.py —— 上电后自动执行的应用入口
#
# 硬件：ILI9341 320x240 SPI 屏 + XPT2046 触摸（共用 SPI）
# 图形库：LVGL 9（冻结在固件里，lv_binding_micropython 绑定）
# 驱动：/lib/ili9xxx.py + /lib/st77xx.py（显示）、/lib/touch.py（触摸+校准）

import sys

if "/lib" not in sys.path:
    sys.path.append("/lib")

BANNER = r"""
  __  __ __   __ ____   ___  ____  ____       ____ _____
 |  \/  |\ \ / /| __ ) / _ \|  _ \|  _ \     / ___|___ /
 | |\/| | \ V / |  _ \| | | | |_) | | | |____\___ \ |_ \
 | |  | |  | |  | |_) | |_| |  _ <| |_| |_____|___) |__) |
 |_|  |_|  |_|  |____/ \___/|_| \_\____/     |____/____/
"""

print(BANNER)

# ---------------------------------------------------------------------------
# 接线（按实际修改）
#   ILI9341 : SCK=G12  MOSI=G11  CS=G10  DC=G9  RST=G8  BL=G7
#   XPT2046 : T_CLK=G12(共用SCK) T_DIN=G11(共用MOSI) T_DO=G13(MISO) T_CS=G6
# ---------------------------------------------------------------------------
TFT_SCK = 12
TFT_MOSI = 11
TFT_MISO = 13
TFT_CS = 10
TFT_DC = 9
TFT_RST = 8
TFT_BL = 7
TOUCH_CS = 6

try:
    import machine
    import lvgl as lv
    import lv_utils
    import ili9xxx
    import touch as touch_mod
    import fs_driver

    # 1) 共用 SPI 总线（显示 40MHz；触摸读取时驱动会临时降到 1MHz）
    spi = machine.SPI(
        1, baudrate=40_000_000, polarity=0, phase=0,
        sck=machine.Pin(TFT_SCK), mosi=machine.Pin(TFT_MOSI),
        miso=machine.Pin(TFT_MISO),
    )

    # 2) ILI9341 + LVGL（构造函数内部完成 lv.init / 事件循环 / display 注册）
    lcd = ili9xxx.Ili9341(
        spi=spi,
        cs=TFT_CS,
        dc=TFT_DC,
        rst=TFT_RST,
        bl=TFT_BL,
        rot=ili9xxx.ILI9XXX_LANDSCAPE,   # 320x240
        factor=4,
    )
    if TFT_BL is not None:
        lcd.set_backlight(100)

    # 3) 触摸（XPT2046）+ 校准数据
    tp = touch_mod.Touch(
        spi=spi, cs=TOUCH_CS, spi_rate=40_000_000,
        width=320, height=240, cal_file="/touch_cal.json",
    )

    touch_active = [True]

    def _touch_read(indev_drv, data):
        if not touch_active[0]:
            data.state = 0
            return
        pos = tp.poll()
        if pos is None:
            data.state = 0
        else:
            data.point.x, data.point.y = pos
            data.state = 1

    indev = lv.indev_create()
    indev.set_type(lv.INDEV_TYPE.POINTER)
    indev.set_read_cb(_touch_read)

    # REPL 里输入 calibrate() 可重新校准
    def calibrate():
        touch_active[0] = False
        print("[main] calibration: tap the 4 red dots")
        try:
            touch_mod.calibrate(lv, tp)
            print("[main] calibration saved to /touch_cal.json")
        finally:
            touch_active[0] = True

    if not tp.calibrated:
        calibrate()

    # 4) 主界面：标题 + GIF 动画 + 状态 + 按钮
    scr = lv.obj()
    scr.set_style_bg_color(lv.color_hex3(0x000), lv.PART.MAIN)
    scr.set_style_bg_opa(255, lv.PART.MAIN)
    scr.set_style_border_width(0, lv.PART.MAIN)
    scr.set_style_pad_all(0, lv.PART.MAIN)

    title = lv.label(scr)
    title.set_text("MYBOARD-S3")
    title.set_style_text_color(lv.color_hex3(0xFFF), lv.PART.MAIN)
    title.set_pos(8, 2)

    # 注册 LVGL 文件系统驱动（'S:' -> MicroPython 的 open()），然后播放 GIF
    fs_drv = lv.fs_drv_t()
    fs_driver.fs_register(fs_drv, 'S')

    gif = lv.gif(scr)
    gif.set_src("S:/打墙火柴人.gif")
    gif.set_pos(80, 20)

    status = lv.label(scr)
    status.set_text("Tap the button")
    status.set_style_text_color(lv.color_hex3(0x0FF), lv.PART.MAIN)
    status.set_pos(8, 144)

    btn = lv.button(scr)
    btn.set_size(140, 40)
    btn.set_pos(90, 170)
    btn_lbl = lv.label(btn)
    btn_lbl.set_text("PRESS ME")
    btn_lbl.center()

    counter = [0]

    def on_click(event):
        counter[0] += 1
        status.set_text("Button pressed: %d" % counter[0])
        btn_lbl.set_text("PRESSED!")

    btn.add_event_cb(on_click, lv.EVENT.CLICKED, None)

    lv.screen_load(scr)
    lv.task_handler()
    print("[main] ILI9341 + LVGL + XPT2046 + GIF ready (calibrated=%s)" % tp.calibrated)
except Exception as e:  # noqa: BLE001
    print("[main] init failed:", repr(e))

