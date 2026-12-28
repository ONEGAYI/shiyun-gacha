"""万灯择一。水面和釉面共用一组灯影，拉焦时只收窄光斑的径向。"""
from math import atan2, cos, exp, hypot, pi, sin, tau
from random import Random

import cv2
import numpy as np


W, H = 720, 1280
BANK = 756
# 满碗图的外沿与空器略不同：图内 y=128..305，扣除侧壁厚度取釉亮线。
CX, CY = 360, 756
RX, RY = 283, 89
LOCK = 6.6


def _s(t, a, b):
    u = max(0., min(1., (t - a) / (b - a)))
    return u * u * (3 - 2 * u)


def _byte(a):
    return np.clip(a, 0, 255).astype(np.uint8)


def _blur(a, sigma):
    """大焦外在低分辨率上扩散。"""
    h, w = a.shape[:2]
    k = max(1, int(sigma / 3))
    small = cv2.resize(a, (w // k, h // k), interpolation=cv2.INTER_AREA) if k > 1 else a
    out = cv2.GaussianBlur(small, (0, 0), sigma / k)
    return cv2.resize(out, (w, h), interpolation=cv2.INTER_LINEAR) if k > 1 else out


def _rack(still, stops):
    plates = [(0, still)] + [(sigma, _blur(still, sigma)) for sigma in stops]

    def sample(radius):
        if radius <= 0:
            return still
        for (lo, a), (hi, b) in zip(plates, plates[1:]):
            if radius <= hi:
                k = (radius - lo) / (hi - lo)
                return cv2.addWeighted(a, 1 - k, b, k, 0)
        return plates[-1][1]

    return sample


def _quay():
    """沿河的檐灯、七层塔和水上的金色碎笔。灯在两岸较密，远山留空。"""
    r = Random(147)
    rng = np.random.default_rng(147)
    bank, w, h = BANK, 1120, 1460
    x, y = np.arange(w, dtype='f')[None], np.arange(bank, dtype='f')[:, None]
    haze = np.exp(-((y - 594) / 224)**2 - ((x - 580) / 480)**2)
    clouds = cv2.resize(rng.normal(size=(77, 12)).astype('f'), (w, bank),
                        interpolation=cv2.INTER_CUBIC)
    town = _byte((haze * (1 + .07 * clouds))[..., None] * (118, 78, 46) + (42, 16, 9))
    for base, depth, tint in ((510, 60, (104, 60, 40)), (590, 65, (76, 35, 26)),
                              (634, 45, (49, 23, 18))):
        line = cv2.resize(rng.normal(size=(1, 23)).astype('f'), (w, 1),
                          interpolation=cv2.INTER_CUBIC) * 9
        line += base + depth * np.sin(.009 * x + base * .01) + 3 * np.sin(.047 * x)
        town[y > line] = tint
    fire = np.zeros_like(town)

    def eave(u, v, a):
        z = np.linspace(-1, 1, 31)
        edge = np.stack([u + a * z, v - a * .22 * z**6], 1).astype(np.int32)
        cv2.fillPoly(town, [np.vstack([edge, (u, v - a * .42)]).astype(np.int32)],
                     (38, 16, 16), cv2.LINE_AA)
        cv2.polylines(fire, [edge], False, (14, 46, 108), 2, cv2.LINE_AA)
        for pos in edge[::5]:
            cv2.circle(fire, pos, 2, (70, 174, 255), -1)

    # 塔身背光，脊角和各层檐口留一道金边。
    u = 676
    cv2.line(town, (u, 260), (u, 550), (39, 16, 14), 4)
    cv2.circle(fire, (u, 266), 3, (165, 228, 255), -1)
    for i in reversed(range(7)):
        a, v = 42 + i * 6, 335 + i * 50
        cv2.rectangle(town, (u - a//2, v - 7), (u + a//2, v + 47), (44, 22, 20), -1)
        for j in range(-2, 3):
            off = j * (a // 6)
            cv2.rectangle(fire, (u + off - 2, v + 7), (u + off + 1, v + 19), (58, 155, 235), -1)
        eave(u, v, a)

    for row in range(3):
        u = -40
        while u < w:
            a = r.randrange(24, 64) + 13 * row
            v = 593 + row * 55 + r.randrange(-30, 26) - int(abs(u - 542) * .1)
            cv2.rectangle(town, (u - a, v), (u + a, bank), (45 - 8*row, 16, 15), -1)
            eave(u, v, a)
            for j in range(u - a + 4, u + a, 10 + 2 * row):
                for k in range(v + 9, bank - 9, 30):
                    if r.random() < .52:
                        color = r.choice(((29, 92, 255), (84, 180, 255), (21, 36, 152),
                                          (47, 97, 166), (235, 157, 74)))
                        cv2.rectangle(fire, (j, k), (j + r.randint(1, 7), k + r.randint(2, 14)), color, -1)
            u += a + r.randrange(18, 67)
    cv2.line(fire, (0, bank - 12), (w, bank - 12), (10, 68, 174), 2)
    for sigma, strength in ((5, .98), (22, .78), (64, .62)):
        town = cv2.addWeighted(town, 1, _blur(fire, sigma), strength, 0)
    town = cv2.add(town, fire)

    # 倒影逐渐拉长、断开，向前景溶进靛蓝。
    y = np.arange(h - bank, dtype='f')[:, None]
    wave = cv2.resize(rng.normal(size=(386, 24)).astype('f'), (w, h - bank))
    reflected = cv2.remap(town, x + wave * (3 + .13 * y),
                          bank - 3 - y * .61 + wave * (6 + .065 * y),
                          cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    river = reflected * (.83 * np.exp(-y / 360))[..., None] + (38, 16, 9)
    return _rack(_blur(np.vstack((town, _byte(river))), 2.5), (8, 18, 38, 72))


# 胭脂、橘、蜡、月白、青。开场与收光使用同一光阑，不另画椭圆描边。
PALETTE = ((30, 48, 219), (26, 116, 248), (64, 173, 255),
           (183, 231, 255), (217, 165, 65))


def _apertures():
    """柔光中心、外缘的亮弧、偏红的晕染分开调。"""
    y, x = np.mgrid[-2:2:321j, -2:2:321j].astype('f')
    d = np.hypot(x, y)
    edge = np.exp(-((d - .92) / .087)**2) * (.31 - .13 * x + .06 * y)
    core = np.clip((1.09 - d) / .23, 0, 1) * (.55 + .08 * x - .08 * y)
    halo = .29 * np.exp(-1.2 * d**2)
    return [_byte((edge + core)[..., None] * c + halo[..., None] * (np.array(c) * (.36, .76, 1)))
            for c in PALETTE]


def _light(dst, sprite, x, y, radius, gain):
    # 亚像素移动使小光圈平稳滑过夜空；光加在局部，不随底片失焦两次。
    h, w = dst.shape[:2]
    size = radius * 2
    i, j = max(0, int(x - size)), max(0, int(y - size))
    a, b = min(w, int(x + size) + 1), min(h, int(y + size) + 1)
    if a <= i or b <= j or gain <= 0:
        return
    k = radius / 80
    mat = np.float32(((k, 0, x - size - i), (0, k, y - size - j)))
    stamp = cv2.warpAffine(sprite, mat, (a - i, b - j))
    patch = dst[j:b, i:a]
    cv2.addWeighted(patch, 1, stamp, gain, 0, dst=patch)


def _night(iris):
    city = _quay()
    r = Random(274)
    # 岸上、江面和镜头前的三层散景。冷斑留在镜头一侧，向四周退出。
    lamps = [(r.uniform(20, 1090), r.gauss(695, 81), r.uniform(3, 18),
              r.choice((0, 1, 1, 2, 3, 4)), r.uniform(.2, .85)) for _ in range(179)]
    lamps += [(r.uniform(20, 1090), r.uniform(797, 1270), r.uniform(6, 34),
               r.randrange(5), r.uniform(.11, .49)) for _ in range(87)]
    lamps += [(r.uniform(50, 1000), r.uniform(140, 820), r.uniform(13, 51),
               4, r.uniform(.08, .3)) for _ in range(33)]
    near = ((95, 330, 133, 4, .31), (30, 77, 61, 3, .24), (565, 965, 90, 4, .28),
            (664, 172, 43, 4, .35), (716, 566, 110, 0, .49), (181, 1056, 47, 4, .49),
            (0, 1220, 182, 1, .61), (744, 1102, 170, 3, .46), (286, 543, 49, 4, .26))

    def background(t):
        drift, pull = _s(t, -.7, 4.9), _s(t, 1, 4.4)
        k = 1 + .35 * drift
        a, b = 360 - (523 + 152 * drift) * k, 640 - (688 - 52 * drift) * k
        plate = city(72 * pull)
        img = cv2.warpAffine(plate, np.float32(((k, 0, a), (0, k, b))), (W, H))
        if pull < 1:
            # 岸线以下才折光，近水波幅最大。镜头离开江面后倒影不再可辨。
            edge = b + k * BANK
            shore = int(edge)
            y, x = np.ogrid[:H - shore, :W]
            y, x = y.astype('f'), x.astype('f')
            depth = y + (shore - edge)
            wave = np.sin(.19 * depth - 3.1 * t + .014 * x) + np.sin(.085 * depth + .024 * x + 2.7 * t)
            phase = wave * (1 - pull)**2 * depth * .015
            img[shore:] = cv2.remap(img[shore:], x + 1.8 * phase, y + phase,
                                    cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        for n, (x, y, radius, tint, g) in enumerate(lamps):
            u, v = a + k * x, b + k * y
            tide = sin(n * 2.8 + t * 1.9)
            scatter = pull * (2 if tint == 4 else .65)
            u += (u - 360) * scatter + (7 + radius) * tide
            v += (v - 630) * scatter + (8 + radius) * cos(n + t)
            _light(img, iris[tint], u, v, radius * (k + pull), g * (1 - .84 * pull) * (1 + .2 * tide))
        rush = .25 * t + 3 * pull
        for x, y, radius, tint, g in near:
            _light(img, iris[tint], x + rush * (x - 360), y + rush * (y - 640),
                   radius * (1 + rush * .38), g * (1 - pull))
        return img

    return background


# 从檐下、窗外、江面卷过来的十七团灯火。依起拍时的极角排队，
# 留下大小不一的空隙，合焦时才会在釉边上投出有明暗的断续金线。
# x, y, 散焦半径, 色号, 初亮度
LIGHTS = (
    (654, 609, 47, 2, .62), (457, 649, 23, 0, .65), (604, 828, 65, 1, .73),
    (528, 1000, 43, 0, .88), (401, 875, 69, 3, .86), (288, 970, 34, 2, .84),
    (229, 803, 39, 1, .77), (84, 805, 71, 0, .88), (147, 685, 33, 2, .7),
    (68, 540, 62, 1, .54), (102, 371, 49, 3, .42), (247, 340, 30, 0, .66),
    (347, 522, 29, 2, .76), (429, 187, 48, 1, .4), (522, 320, 21, 2, .83),
    (497, 504, 31, 0, .63), (604, 531, 54, 1, .45),
)


def _swirl(t, iris):
    """自由游移 → 两股错落的灯流 → 一圈釉光。先在正视圆面画，再倾向桌面。"""
    rise = _s(t, 1.1, 4.3)
    gather = _s(t, 1.5, 4.8)
    settle = _s(t, 3.9, 5.91)
    tilt = 1 - (1 - RY / RX) * _s(t, 3.79, 5.88)
    turn = .19 * _s(t, -.3, 2.2) + (tau + .64) * _s(t, 1.32, LOCK)
    squeeze = .62 * _s(t, 4.95, 6.39) + .351 * _s(t, 6.04, LOCK)
    # 镜头越过焦点再回正，实物始终不动。
    dt = max(0., t - LOCK)
    rebound = sin(dt * 22) * exp(-dt * 7)
    turn += .09 * rebound
    squeeze -= .063 * rebound**2
    center = 615 + (CY - 615) * rise
    if tilt == 1:
        plane = np.zeros((H, W, 3), np.uint8)
        u, v = CX, center
    else:
        plane = np.zeros((1160, 1160, 3), np.uint8)
        u, v = 580, 580
    for i, (x, y, r, tint, gain) in enumerate(LIGHTS):
        phi = atan2(y - 615, x - CX)
        phi += (1 - settle) * (.135 * sin(t * 1.35 + i) + .44 * gather * sin(i * 3.17))
        angle = phi + turn
        offset = 91 * cos(i * 2.9) + 33 * sin(t * 1.58 + i)
        radius = (1 - gather) * hypot(y - 615, x - CX) + gather * (RX + offset * (1 - settle))
        size = r * (1 + .34 * rise) + 22 * gather + 12 * settle
        # 近弧更明亮；金白倒影在最前面多留一拍。
        strength = gain + .21 * gather * sin(angle) + .08 * cos(i + t * 2)
        strength *= .89 - .13 * settle
        strength *= 1 - _s(t, 6.19, 6.66) * _s(-sin(angle), .04, .38)
        _light(plane, iris[tint], u + radius * cos(angle), v + radius * sin(angle),
               size, strength)
        if i == 4:
            d = RX + (radius - RX) * (1 - squeeze)
            pearl = (CX + d * cos(angle), center + d * tilt * sin(angle))
    # 推焦中段每帧最快约二十像素。半帧开角的快门，取中间和两端的旋转位置。
    if 1.32 < t < LOCK:
        sweep = (tau + .64) * (_s(t + 1/120, 1.32, LOCK) - _s(t, 1.32, LOCK))
        h, w = plane.shape[:2]
        sides = [cv2.warpAffine(plane, cv2.getRotationMatrix2D((u, v), a, 1), (w, h))
                 for a in (-sweep * 180/pi, sweep * 180/pi)]
        ends = cv2.addWeighted(sides[0], .5, sides[1], .5, 0)
        plane = cv2.addWeighted(plane, .6, ends, .4, 0)
    if tilt == 1:
        return plane, pearl
    y, x = np.ogrid[:H, :W]
    x = (x - CX).astype('f')
    y = (y - center).astype('f') / tilt
    # 对圆心的距离做逆映射。保留每盏灯的切向轮廓，包括相邻光斑的交叠；
    # 径向宽度从近两百像素收到数像素，成为与碗口同轴的弧光。
    d = np.hypot(x, y)
    scale = (d - RX * squeeze) / ((1 - squeeze) * np.maximum(1e-3, d))
    scale[scale < 0] = 0
    return cv2.remap(plane, 580 + x * scale, 580 + y * scale, cv2.INTER_LINEAR), pearl


def _glint(img, point, t):
    """倒影只在触釉的一瞬露出灯芯。窄亮线与散射的金雾都跟随同一盏灯。"""
    x0, y0 = point
    left, top = max(0, int(x0) - 210), int(y0) - 123
    patch = img[top:top + 246, left:int(x0) + 211]
    y, x = np.ogrid[:patch.shape[0], :patch.shape[1]]
    x, y = (x + left - x0).astype('f'), (y + top - y0).astype('f')
    d = np.hypot(x, y)
    pulse = _s(t, 6.23, LOCK) * (1 - _s(t, LOCK, 7.08))
    flare = np.exp(-d / 13) + .62 * np.exp(-abs(x) / 49 - abs(y) / 1.55)
    flare += .33 * np.exp(-abs(y) / 24 - abs(x + y * .27) / 1.8)
    haze = np.exp(-(d / 68)**2) * _s(t, 5.25, 6.22) * (1 - _s(t, 6.6, 7.23))
    shine = (pulse * flare)[..., None] * (177, 243, 255) + haze[..., None] * (12, 31, 54)
    cv2.add(patch, _byte(shine), dst=patch)


def _windows(img, iris, t):
    # 远处最后几盏灯落在原画的窗下，给明暗两次转折留一层深度。
    size = 1 - _s(t, 5.4, 6.74)
    intensity = _s(t, 3.04, 4.98) * (1 - _s(t, 6.33, 6.97))
    for i, (x, y) in enumerate(((120, 267), (455, 265), (495, 336), (340, 347),
                                (140, 363), (272, 369), (178, 387), (247, 416),
                                (444, 417), (565, 445), (616, 446))):
        u = x + size * ((x - 390) * .42 + 8 * sin(t + i))
        v = y - size * (620 - y) * .26
        _light(img, iris[(2, 1, 3, 1)[i % 4]], u, v, 4 + size * (17 + i % 3 * 11),
               intensity * (.22 + .077 * sin(i + t)))


def _meal(table, full):
    y, x = np.ogrid[:H, :W]
    penumbra = np.exp(-((x - 398) / 250)**2 - ((y - 941) / 86)**2)
    contact = np.exp(-((x - 360) / 153)**4 - ((y - 958) / 25)**2)
    depth = np.clip((563 - y) / 96, 0, 1)[..., None]
    room = (table * (1 - depth) + _blur(table, 1.7) * depth * (.97, .87, .75))
    result = _byte(room * (1 - .65 * penumbra - .28 * contact)[..., None])
    base = result[540:1000, 40:680]
    alpha = full[..., 3:4].astype('f') / 255
    base[:] = _byte(full[..., :3] * alpha + base * (1 - alpha))
    return _rack(result, (1, 3, 7, 16, 33, 63, 115))


def _steam(img, t):
    y, x = np.ogrid[:360, :366]
    u = 1 - y / 360
    vapor = np.zeros((360, 366), dtype='f')
    for i, base in enumerate((101, 166, 241)):
        phase = 8 * u - t * 2.8 + 4 * i
        center = base + (13 + 32 * u) * np.sin(phase) - 24 * u + 9 * np.cos(1.72 * phase)
        width = 7 + 22 * u + 5 * np.cos(phase)
        vapor += (.55 + .36 * np.sin(phase + i)) * np.exp(-((x - center) / width)**2)
    alpha = vapor * np.sin(pi * u) * _s(t, 6.43, 7.25)
    tile = img[350:710, 176:542]
    cv2.add(tile, _byte(alpha[..., None] * (24, 31, 38)), dst=tile)


def build(table, empty, full):
    """0–4.9s 眼离灯岸；4.9–6.6s 金环压扁，焦点落在碗沿；7.1s 起留饭香。"""
    iris = _apertures()
    night = _night(iris)
    meal = _meal(table, full)

    def frame(t):
        t = float(t)  # numpy 帧号也不能把 remap 坐标提升为双精度。
        reveal = _s(t, 3.75, 5.54)
        focus = _s(t, 5.27, LOCK)
        if reveal < 1:
            img = night(t)
        if reveal > 0:
            dt = max(0., t - LOCK)
            radius = 115 * (1 - focus)**1.3 + 4 * sin(18 * dt)**2 * exp(-dt * 7)
            if t >= 7.1:
                radius = 0
            food = meal(radius)
            light = reveal * (.43 + .57 * _s(t, 5.77, 6.73))
            if reveal < 1:
                img = cv2.addWeighted(img, 1 - reveal, food, light, 0)
            else:
                img = cv2.convertScaleAbs(food, alpha=light)
        if 3.04 < t < 6.97:
            _windows(img, iris, t)
        if t < 7.23:
            ring, pearl = _swirl(t, iris)
            bloom = _blur(ring, 26)
            level = 1 - _s(t, 6.42, 7.23)
            cv2.addWeighted(img, 1, bloom, (.22 + .27 * focus) * level, 0, dst=img)
            cv2.addWeighted(img, 1, ring, level, 0, dst=img)
            if t > 5.25:
                _glint(img, pearl, t)
        if t > 6.43:
            _steam(img, t)
        return img

    return frame


def foley(m):
    """远岸的晚风转过镜头，收成薄瓷的一次轻响。"""
    m.air(0, 4.85, -27, (110, 590), (.31, -.43), .28, 2)
    m.air(1.57, 2.96, -25, (220, 1520), (-.61, .56), .68, 7)
    m.air(3.64, 2.96, -21, (74, 582), (.55, -.34), .75)
    m.air(5.74, .89, -25, (570, 4700), (-.47, .02), .82)
    m.china(LOCK, -12, -.08, 1.27, .24)
