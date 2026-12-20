"""XPT2046 触摸驱动 + 四点校准（供 LVGL 使用）。

原理：
  * 通过共享 SPI（SCK/MOSI/MISO）读 XPT2046 的 X/Y 通道（12-bit 原始值），
    读取时临时把 SPI 降到 1MHz（芯片限制），读完恢复。
  * 校准：屏幕四角各点一次，记录 (像素坐标 -> 原始值) 的对应关系，
    拟合仿射变换 raw = M * pixel + C，再求逆得到 raw -> pixel 的变换，
    保存到 /touch_cal.json（断电不丢，写在 LittleFS 上）。
  * poll() 返回 (px, py) 或 None，直接给 LVGL indev 的 read_cb 使用。
"""

import machine
import struct
import time
import json


class Touch:
    # 默认映射：等价于 lv_binding xpt2046 默认 ranges=((100,1900),(200,1950)), rot=1
    DEFAULT_M = [
        0.0, -320.0 / 1750.0,          # px = m00*rx + m01*ry + ox
        240.0 / 1800.0, 0.0,           # py = m10*rx + m11*ry + oy
        320.0 + 200.0 * 320.0 / 1750.0,
        -100.0 * 240.0 / 1800.0,
    ]

    def __init__(self, spi, cs, spi_rate=40_000_000, width=320, height=240,
                 cal_file="/touch_cal.json"):
        self.spi = spi
        self.spi_rate = spi_rate
        self.cs = cs if not isinstance(cs, int) else machine.Pin(cs, machine.Pin.OUT)
        self.cs.value(1)
        self.buf = bytearray(3)
        self.width = width
        self.height = height
        self.cal_file = cal_file
        self.m = list(self.DEFAULT_M)
        self.calibrated = False
        self._load()

    # ------------------------------------------------------------------
    # 标定文件
    # ------------------------------------------------------------------
    def _load(self):
        try:
            with open(self.cal_file) as f:
                data = json.load(f)
            m = data["m"]
            if len(m) == 6:
                self.m = [float(v) for v in m]
                self.calibrated = True
        except Exception:
            pass

    def save(self):
        with open(self.cal_file, "w") as f:
            json.dump({"m": self.m}, f)

    # ------------------------------------------------------------------
    # XPT2046 原始读数
    # ------------------------------------------------------------------
    def _chan(self, chan):
        self.cs.value(0)
        self.buf[0] = 0x80 | chan
        self.buf[1] = 0
        self.buf[2] = 0
        self.spi.write_readinto(self.buf, self.buf)
        self.cs.value(1)
        return (self.buf[1] << 4) | (self.buf[2] >> 4)

    def read_raw(self, samples=3):
        """返回 (rx, ry)；未按下/数据不稳定时返回 None。"""
        self.spi.init(baudrate=1_000_000)
        sx = sy = 0
        xmin = ymin = 4096
        xmax = ymax = -1
        for _ in range(samples):
            x = self._chan(0x50)   # X
            y = self._chan(0x10)   # Y
            sx += x
            sy += y
            if x < xmin:
                xmin = x
            if x > xmax:
                xmax = x
            if y < ymin:
                ymin = y
            if y > ymax:
                ymax = y
        self.spi.init(baudrate=self.spi_rate)

        rx = sx / samples
        ry = sy / samples
        # 未按下时 XPT2046 通常输出接近 0 或 4095 的值；数据抖动大也视为无效
        if rx < 100 or rx > 4000 or ry < 100 or ry > 4000:
            return None
        if (xmax - xmin) > 400 or (ymax - ymin) > 400:
            return None
        return rx, ry

    # ------------------------------------------------------------------
    # 原始值 -> 像素坐标
    # ------------------------------------------------------------------
    def poll(self):
        r = self.read_raw(2)
        if r is None:
            return None
        rx, ry = r
        m = self.m
        x = m[0] * rx + m[1] * ry + m[4]
        y = m[2] * rx + m[3] * ry + m[5]
        if x < 0:
            x = 0
        elif x >= self.width:
            x = self.width - 1
        if y < 0:
            y = 0
        elif y >= self.height:
            y = self.height - 1
        return int(x), int(y)


# ----------------------------------------------------------------------
# 四点校准向导（需要屏幕和 LVGL 已初始化）
# ----------------------------------------------------------------------
def calibrate(lv, touch):
    W, H = touch.width, touch.height
    # 四角向内留 20 像素，避免贴边不好按
    pts = [(20, 20), (W - 21, 20), (20, H - 21), (W - 21, H - 21)]
    results = []
    perv_src = None
    for idx, (tx, ty) in enumerate(pts):
        scr = lv.obj()
        scr.set_style_bg_color(lv.color_hex3(0x000), lv.PART.MAIN)
        scr.set_style_bg_opa(255, lv.PART.MAIN)

        lbl = lv.label(scr)
        lbl.set_text("Touch red dot %d/4" % (idx + 1))
        lbl.set_style_text_color(lv.color_hex3(0xFFF), lv.PART.MAIN)
        lbl.align(lv.ALIGN.TOP_MID, 0, 4)

        dot = lv.obj(scr)
        dot.set_size(16, 16)
        dot.set_pos(tx - 8, ty - 8)
        dot.set_style_bg_color(lv.color_hex3(0xF00), lv.PART.MAIN)
        dot.set_style_border_width(0, lv.PART.MAIN)

        lv.screen_load(scr)
        if perv_src is not None:
            perv_src.delete()
        lv.task_handler()
        perv_src = scr
        # 等待按下（连续两次稳定读数）
        while True:
            r1 = touch.read_raw(3)
            if r1 is not None:
                r2 = touch.read_raw(3)
                if r2 is not None:
                    rx = (r1[0] + r2[0]) / 2
                    ry = (r1[1] + r2[1]) / 2
                    results.append((tx, ty, rx, ry))
                    break
            time.sleep_ms(20)

        # 等待松手
        released = 0
        while released < 3:
            if touch.read_raw(2) is None:
                released += 1
            else:
                released = 0
            time.sleep_ms(20)

    # px,py -> raw 的仿射拟合（四点顺序：TL, TR, BL, BR）
    x0p, y0p, rx_tl, ry_tl = results[0]
    x1p, _, rx_tr, ry_tr = results[1]
    _, y1p, rx_bl, ry_bl = results[2]
    _, _, rx_br, ry_br = results[3]

    xmid = (x0p + x1p) / 2.0
    ymid = (y0p + y1p) / 2.0
    rxL = (rx_tl + rx_bl) / 2.0
    rxR = (rx_tr + rx_br) / 2.0
    ryL = (ry_tl + ry_bl) / 2.0
    ryR = (ry_tr + ry_br) / 2.0
    rxT = (rx_tl + rx_tr) / 2.0
    rxB = (rx_bl + rx_br) / 2.0
    ryT = (ry_tl + ry_tr) / 2.0
    ryB = (ry_bl + ry_br) / 2.0

    # raw_x = A*px + B*py + C
    A = (rxR - rxL) / (x1p - x0p)
    B = (rxB - rxT) / (y1p - y0p)
    C = rxT - A * xmid - B * y0p
    # raw_y = D*px + E*py + F
    D = (ryR - ryL) / (x1p - x0p)
    E = (ryB - ryT) / (y1p - y0p)
    F = ryT - D * xmid - E * y0p

    det = A * E - B * D
    if abs(det) < 1e-6:
        raise ValueError("touch calibration failed (singular)")

    # 逆变换 raw -> px,py
    m = [
        E / det, -B / det,               # px
        -D / det, A / det,               # py
        (-E * C + B * F) / det,          # ox
        (D * C - A * F) / det,           # oy
    ]
    touch.m = m
    touch.calibrated = True
    touch.save()

    # 校准完成提示
    scr = lv.obj()
    scr.set_style_bg_color(lv.color_hex3(0x000), lv.PART.MAIN)
    scr.set_style_bg_opa(255, lv.PART.MAIN)
    lbl = lv.label(scr)
    lbl.set_text("Calibration OK")
    lbl.set_style_text_color(lv.color_hex3(0xFFF), lv.PART.MAIN)
    lbl.center()
    lv.screen_load(scr)
    lv.task_handler()
    time.sleep_ms(600)
    return m

