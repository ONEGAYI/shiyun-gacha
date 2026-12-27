"""午餐五案的拟音台。仅取项目纯拟音母带，水、风、汽和器物余振在此生成。"""
from pathlib import Path
import wave

import numpy as np


RATE = 48000
SOURCE = Path(__file__).resolve().parents[2] / "art/audio/foley.wav"

# 母带的入点、同步点、出点（秒）。只取一次接触，不把录音的回撞挪到下一拍。
TIP = (0, .0266, .125)
STICK = (.48, .5173, .66)
EDGE = (.92, .9424, 1.032)
CHINA = (1.796, 1.8303, 1.99)
RUB = (3.17, 3.3025, 3.51)
SLIP = (5.24, 5.3256, 5.49)
BODY = (6.52, 6.5447, 6.585)
KNOCK = (6.592, 6.6006, 6.744)


def _time(seconds):
    return np.arange(round(seconds * RATE)) / RATE


def _swell(size, peak):
    """峰位用时长比例表示，两端斜率归零。"""
    x = np.linspace(0, 1, size)
    return np.sin(.5 * np.pi * np.minimum(x / peak, (1 - x) / (1 - peak))) ** 2


class _Mix:
    def __init__(self, length, seed):
        self.rng = np.random.default_rng(seed)
        self.bus = np.zeros((round(length * RATE), 2))
        with wave.open(str(SOURCE), "rb") as f:
            if f.getparams()[:3] != (2, 2, RATE):
                raise ValueError("foley.wav 需要 48 kHz 双声道 PCM16")
            self.tape = np.frombuffer(f.readframes(f.getnframes()), "<i2").reshape(-1, 2).mean(1)

    def put(self, start, x, db, pan=0):
        """定点或运动的近场声源。声像在 -1（左）到 1（右），中间等功率。"""
        i = round(start * RATE)
        if isinstance(pan, tuple):
            pan = np.linspace(*pan, len(x))
        x = x * (10 ** (db / 20) / np.max(abs(x)))
        self.bus[i:i+len(x), 0] += x * np.sqrt(1 - pan)
        self.bus[i:i+len(x), 1] += x * np.sqrt(1 + pan)

    def cut(self, clip, at, db, speed=1., pan=0):
        start, cue, end = clip
        tape = self.tape[round(start * RATE):round(end * RATE)]
        x = np.interp(np.arange(0, len(tape), speed), np.arange(len(tape)), tape)
        x[:120] *= np.linspace(0, 1, 120)
        x[-720:] *= np.linspace(1, 0, 720)
        self.put(at - (cue - start) / speed, x, db, pan)

    def china(self, at, db, pan=0, size=1., ring=.10):
        # 瓷沿实录负责接触；不同寿命的几道非谐振动留下薄胎瓷尾音。
        self.cut(CHINA, at, db, .91 / size, pan)
        t = _time(6 * ring)
        modes = ((1660, 1, 1), (1687, .22, .64), (2964, .47, .56), (4721, .28, .22))
        tail = sum(g * np.sin(2 * np.pi * f / size * t) * np.exp(-t / (ring * life))
                   for f, g, life in modes)
        self.put(at, tail * np.minimum(1, t * 1400), db - 8, pan)

    def noise(self, duration, lo, hi):
        """按频带塑形的湍流；不同长度共用同一量级，供水花与气流叠合。"""
        count = round(duration * RATE)
        n = 1 << (count - 1).bit_length()
        hz = np.fft.rfftfreq(n, 1 / RATE)
        shape = 1 / np.sqrt((1 + (lo / np.maximum(1, hz)) ** 6) * (1 + (hz / hi) ** 6))
        z = self.rng.standard_normal(len(hz)) + 1j * self.rng.standard_normal(len(hz))
        x = np.fft.irfft(z * shape, n)[:count]
        return x / x.std()

    def air(self, start, duration, db, band, pan=0, peak=.5, flutter=0):
        x = self.noise(duration, *band)
        if flutter:
            # 柳梢、热汽和刮擦都不是均匀的白噪声。
            knots = self.rng.uniform(.18, 1., round(flutter * duration) + 2)
            x *= np.interp(np.linspace(0, 1, len(x)), np.linspace(0, 1, len(knots)), knots)
        if peak is not None:
            x *= _swell(len(x), peak)
        self.put(start, x, db, pan)

    def water(self, start, duration, db, scale=1., pan=0, peak=.28, density=450, foam=0):
        """一簇气泡破裂：大小决定频率与寿命。scale 大是滚汤，小是溅起的细珠。"""
        x = self.noise(duration, 200 / scale, 3400 / scale) * .24
        if foam:
            # 浪头撕裂时，宽频的水沫比单个泡声更近；短促成团，不铺恒定嘶声。
            spray = self.noise(duration, 740, 8700)
            chop = np.abs(self.noise(duration, 12, 88))
            x += foam * (.55 + chop) * (spray * .38 + self.noise(duration, 190, 2200))
        for i in self.rng.integers(0, len(x), round(duration * density)):
            freq = self.rng.lognormal(7.25, .68) / scale
            if not 95 < freq < 11000:
                continue
            cycles = self.rng.uniform(2.4, 8.5) / (1 + foam)
            length = min(len(x) - i, round(5 * cycles * RATE / freq))
            u = np.arange(length) * (freq / RATE)
            # 气泡缩小时短促上滑，液滴之间随机错开，不排成音阶。
            phase = 2 * np.pi * u * (1 + .03 * u / cycles)
            x[i:i+length] += self.rng.uniform(.4, 1.8) * np.sin(phase) * np.exp(-u / cycles)
        self.put(start, x * _swell(len(x), peak), db, pan)


def _shore(m, t):
    # 开场窗外的河湾与尾声相连。镜头钻进物件时，让近处的动作接手。
    length = len(m.bus) / RATE
    for side in (-.79, .79):
        m.air(0, length, -32, (95, 590), side, peak=None, flutter=2)
        m.air(0, length, -39, (500, 4200), side, peak=None, flutter=13)
        m.water(0, 2., -30, 1.3, side, .24, 350, foam=.29)
        m.water(t + .15, length - t - .15, -34, 1.4, side, .45, 340, foam=.23)
    m.bus *= np.interp(_time(length), [0, .08, 1., 2., t, t + .4, length - .52, length],
                       [0, 1, 1, .34, .34, 1, 1, 0])[:, None]


def _glaze(m, exit_path=None):
    m.air(.34, .7, -24, (700, 4300), (-.6, .18), .73, 28)
    m.china(.75 if exit_path else .92, -10, .06, 1.31, .34)
    m.air(.78 if exit_path else .98, 1.41, -14, (120, 1250), (.45, -.4), .33)
    m.water(1.36, 1.5, -16, .85, (-.4, .35), .47, foam=.14)
    m.water(2.01, 1.75, -20, 1.23, (.67, -.58), .59, foam=.27)
    m.air(2.53, 1.06, -22, (580, 3200), (-.75, .6), .74, 23)

    # 3.66 入桥，低频贴着拱顶走；水点在两壁间往返，4.29 重回亮处。
    m.air(3.29, 1.24, -13, (78, 370), (.32, -.3), .45)
    m.water(3.55, .68, -20, 2.6, (-.5, .3), .32)
    m.water(3.77, .15, -14, 1.38, -.44, .18, 90)
    arch = m.bus[round(3.60 * RATE):round(4.24 * RATE)].copy()
    arch *= _swell(len(arch), .41)[:, None]
    for j, gain in enumerate((.56, .39, .31, .21, .13), 1):
        i = round((3.60 + .061 * j) * RATE)
        m.bus[i:i+len(arch)] += gain * arch[:, ::-1 if j % 2 else 1]
    if exit_path == "bank":
        # 贴釉掠出：从右舷的细水声转成向左远去的瓷身余振。
        m.water(4.10, 1.06, -16, .83, (.1, .64), .33, foam=.17)
        m.air(4.24, 1.20, -17, (180, 1340), (.60, -.69), .58, 6)
        m.china(5.08, -16, -.53, 1.42, .18)
        m.air(5.09, .67, -26, (980, 6300), (-.72, .38), .5, 27)
        return
    if exit_path == "window":
        # 桥洞另一端不再封闭，从石拱的暗音里先听见柳风，再擦过窗框。
        m.water(3.96, 1.02, -18, 1.4, (-.6, .43), .41, foam=.30)
        m.air(4.24, 1.48, -14, (135, 1570), (.5, -.45), .61, 7)
        m.air(4.64, .96, -21, (920, 7340), (-.60, .41), .56, 32)
        m.cut(RUB, 4.79, -24, .74, -.53)
        m.cut(STICK, 4.82, -22, .65, -.67)
        return
    m.water(4.21, .9, -15, .72, (.64, -.35), .19, foam=.21)
    m.air(4.47, 1.6, -13, (170, 1800), (-.35, .2), .74)
    m.china(5.69, -9, .05, 1.31, .19)
    m.water(5.66, .75, -13, .73, (-.42, .72), .13, 980, foam=.38)
    m.air(6.43, .43, -25, (1300, 6800), (.4, -.6), .23, 16)


def _skiff(m):
    m.air(.25, 1.41, -15, (90, 980), (-.35, .42), .5)
    m.air(.86, .48, -18, (1200, 7500), (.74, -.81), .54, 49)
    # 吊牌从水声后面靠近。两舷破水一前一后，避免一整条不变的嘶声。
    for i, at in enumerate((2.05, 2.68, 3.20, 3.62, 3.96, 4.24)):
        m.cut(STICK if i % 2 else EDGE, at, -20 + i * 1.65, .91 - .03 * (i % 3), .16)
        m.cut(TIP, at + .046, -28 + i, .81, .12)
    m.air(1.14, 4.07, -14, (100, 660), .08, .76, 6)
    for i, side in enumerate((.66, -.71, .53, -.65)):
        m.water(1.17 + i * .79, 1.59, -20 + i * 1.8, 1.11, side, .54, 1100, foam=.63)
    m.air(4.29, .55, -16, (900, 5400), (.84, .23), .33, 31)
    m.air(4.72, 1.17, -12, (65, 540), (-.25, .53), .38)
    m.water(4.83, .88, -15, 1.88, (-.42, .71), .27, 1450, foam=.41)
    m.cut(BODY, 5.34, -8, .59, .28)
    m.cut(STICK, 5.346, -12, .49, .28)
    m.water(5.41, .96, -9, .88, (.76, -.8), .31, 3100, foam=.72)
    m.air(5.49, .63, -12, (250, 4700), (.63, -.5), .36, 52)
    m.air(5.90, .47, -13, (110, 1740), (-.16, .66), .25, 34)
    m.water(5.99, .81, -20, .92, -.42, .15, 290, foam=.17)
    m.water(8.33, .99, -23, 1.49, (.17, .65), .32, foam=.29)


def _wind(m):
    m.cut(SLIP, .74, -19, .47, (-.1, -.6))
    m.air(.49, 1.88, -14, (80, 980), (-.47, .49), .34)
    for at, pan in ((1.07, -.58), (1.14, .57)):
        m.cut(BODY, at, -12, .57, pan)
        m.cut(STICK, at + .006, -15, .54, pan)
    m.air(1.22, 3.23, -22, (320, 2100), (-.71, .67), .69, 12)
    # 牌链从廊下走到耳边。硬边、木心的强弱随远近变，不逐枚升调。
    flips = (1.54, 1.80, 2.04, 2.26, 2.47, 2.67, 2.86, 3.04, 3.21,
             3.37, 3.52, 3.66, 3.79, 3.91, 4.02, 4.12, 4.21, 4.30)
    for i, at in enumerate(flips):
        pan = -.71 + i * .08
        db = -19 + .55 * i + m.rng.uniform(-1.2, 1.2)
        m.cut((STICK, TIP, EDGE)[i % 3], at, db, m.rng.uniform(.56, .76), pan)
        m.cut(BODY, at + .002, db - 3, m.rng.uniform(.67, .87), pan)
        if i % 3 == 1:
            m.cut(EDGE, at + .054, db - 10, .58, pan)
    m.cut(KNOCK, 4.37, -12, .84, .42)
    m.air(4.36, .47, -21, (850, 5100), (.43, 0), .22, 26)
    m.china(5.02, -26, .17, .89, .065)
    m.air(5.29, .46, -12, (120, 1840), (.8, -.57), .79)
    m.cut(KNOCK, 5.70, -8, .72)
    m.cut(BODY, 5.705, -9, .41)
    m.cut(STICK, 5.707, -12, .61)


def _broth(m):
    m.china(.19, -18, .51)
    m.water(.67, .47, -13, 1.35, (.28, 0), .17, 810)
    m.water(.86, .42, -17, .78, .23, .24)
    m.water(1.26, .71, -12, .86, (.23, 0), .41, 1600)
    # 入汤后，空气高频换成贴身的大泡和汤底低鸣；葱、椒与晶珠交错掠过。
    m.air(1.49, 1.41, -15, (75, 360), 0, .26)
    m.water(1.51, 3.85, -22, 4.76, -.13, .56, 230)
    for i, at in enumerate((2.25, 2.94, 3.68)):
        side = (-.74, .71, -.59)[i]
        m.water(at - .62, 1.29, -16, 3.5, (side, -side), .46, 350)
        m.air(at - .27, .54, -21, (165, 1530), (-side, side), .44, 11)
    m.water(3.62, .32, -14, 1.05, .27, .22, 120)
    m.air(4.02, 1.44, -13, (65, 410), 0, .7)
    m.water(4.19, .94, -13, 2.31, (-.68, .71), .47, 1050)
    m.water(4.85, .57, -14, 1.38, (.68, -.71), .68, 1560)
    m.air(5.21, .93, -12, (390, 3830), 0, .21)
    m.air(5.24, 1.19, -19, (2500, 9400), (-.51, .64), .33, 74)
    m.water(6.29, .35, -26, .85, .29, .19, 140)
    m.china(7.25, -14, .56)


def _sunfish(m):
    m.water(.59, .35, -16, 1.24, -.62, .19, 260)
    m.air(.62, .66, -21, (740, 4900), (-.62, .29))
    m.water(1.21, .26, -13, 1.5, .17, .21, 155)
    m.china(1.92, -16, .57)
    m.cut(TIP, 2.12, -18, .9, .53)
    m.air(2.35, .54, -17, (240, 2500), (.62, -.62), .51, 34)
    m.cut(RUB, 2.64, -14, .75, (.56, -.51))
    m.cut(EDGE, 2.83, -10, .87, -.58)
    m.cut(BODY, 2.834, -16, .76, -.58)
    m.air(2.84, .31, -16, (680, 4200), (-.62, -.22), .28, 53)
    # 扑空，等待。探头只留一点匙背磨漆，第二扑短得多。
    m.air(3.78, .23, -27, (350, 1900), -.25, .31, 24)
    m.cut(SLIP, 4.33, -14, .97, (-.47, .36))
    m.water(4.44, .29, -11, 2.32, .28, .15, 750)
    m.cut(BODY, 4.60, -11, .52, .26)
    m.china(4.602, -18, .26, 1.15, .053)
    for at, pan in ((4.96, .4), (5.16, .15)):
        m.water(at - .03, .16, -21, 1.07, pan, .24, 250)
    m.air(5.36, .72, -17, (115, 1480), (.47, 0), .43)
    m.water(5.84, .91, -12, .78, (.17, -.43), .31, 1250, foam=.14)
    m.water(6.06, .87, -15, 1.83, (-.18, .67), .14, 720)
    m.china(7.24, -13, .62)


def _serve(m, t):
    # 盘足先抵木桌，随后薄沿余振；朱印只响一次，拖盘到位后收住。
    m.cut(BODY, t + .58, -8, .52)
    m.cut(EDGE, t + .601, -19, .52)
    m.china(t + .585, -12, size=1.29, ring=.13)
    m.air(t + .90, .22, -23, (950, 4900), (-.3, .28), .64, 43)
    m.cut(KNOCK, t + 1.10, -12, .82)
    m.cut(TIP, t + 1.104, -17, .84)
    m.air(t + 1.57, .46, -22, (205, 1650), (0, -.31), .68, 36)
    m.cut(STICK, t + 2.03, -13, .62, -.31)
    m.cut(BODY, t + 2.034, -14, .73, -.31)


_SHOTS = {
    "glaze": (5.9, 9.2, _glaze),
    "return_glaze": (6.12, 9., lambda m: _glaze(m, "bank")),
    "through_window": (6.12, 9., lambda m: _glaze(m, "window")),
    "skiff": (5.8, 9.4, _skiff),
    "wind": (5.7, 8.8, _wind),
    "broth": (5.7, 9., _broth),
    "sunfish": (6.5, 9.5, _sunfish),
}


def sound(name, rate=48000):
    """按片名生成全长双声道浮点 PCM，采样率只影响最终交付，不改变随机动作。"""
    t, length, scene = _SHOTS[name]
    m = _Mix(length, 202012)
    _shore(m, t)
    scene(m)
    if name in ("return_glaze","through_window"):
        # 同一次落桌；前段用过多少随机数都不能改变收势和整片归一化。
        m.rng = np.random.default_rng(2120)
        m.air(5.84,.86,-17,(92,830),(.84,-.08),.63)
        m.air(6.03,.53,-25,(900,5200),(.21,.69),.54,18)
        m.air(6.68,.45,-26,(1360,5800),(.47,.80),.34,20)
    _serve(m, t)
    # 短而偏侧的廊檐反射，保留近景瞬态和正中声像。
    x = m.bus.copy()
    for delay, gain in ((.013, .12), (.023, .08), (.041, .054), (.063, .03)):
        n = round(delay * RATE)
        x[n:] += gain * m.bus[:-n, ::-1]
    x[-2400:] *= np.linspace(1, 0, 2400)[:, None]
    if rate != RATE:
        n = round(length * rate)
        x = np.fft.irfft(np.fft.rfft(x, axis=0), n=n, axis=0) * (n / len(x))
    return (x * (.72 / np.max(abs(x)))).astype(np.float32)
