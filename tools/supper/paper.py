"""折夜成席 · 一张描金夜游图，合成月封食匣，再铺成席。"""
from math import cos, pi, sin

import cv2 as cv
import numpy as np


def _step(t, a, b):
    u = min(1., max(0., (t - a) / (b - a)))
    return u * u * (3 - 2 * u)


def _over(dst, src, alpha):
    a = alpha[:, :, None]
    dst[:] = dst * (1 - a) + src * a


# 纸面以匣底半宽为一，沿两道平行折痕先立壁、再收盖。
# 正面是一整张连续灯市图，反面是压花海水纹；金边沿纸口走。
_ORIGIN = 1100
_UNIT = 400
_GILT = (114, 197, 241)
_AA = cv.LINE_AA


def _fibres(sheet, rng):
    h, w = sheet.shape[:2]
    relief = rng.normal(0., 4., (h, w)).astype('f')
    for r, amount in ((76, 11), (23, 5), (8, 3), (3, 2)):
        field = cv.resize(rng.normal(size=(h//r, w//r)).astype('f'),
                          (w, h), interpolation=cv.INTER_CUBIC)
        crease = cv.Sobel(np.abs(field), cv.CV_32F, 1, 0)
        relief += crease * (amount / crease.std())
    # 纸白不匀，颜色越深吃墨越重。
    return np.clip(sheet.astype('f') + .52 * relief[:, :, None], 0, 255).astype('uint8')


def _wash(h, w, palette):
    inks = np.array(palette)
    rows = np.array([np.interp(np.arange(h), inks[:, 0], c) for c in inks.T[1:]])
    return np.repeat(rows.T[:, None].astype('uint8'), w, axis=1)


def _night(rng):
    """从深靛的天顶落到胭脂云，下接水乡瓦脊与碎金倒影。"""
    n, o = 2 * _ORIGIN, _ORIGIN
    im = _wash(n, n, [(0, 79, 42, 20), (512, 111, 55, 31),
                      (670, 152, 91, 48), (785, 174, 128, 109),
                      (910, 161, 149, 242), (1020, 135, 196, 255),
                      (1130, 149, 126, 153), (1220, 130, 77, 46),
                      (1450, 79, 38, 23), (2200, 97, 55, 29)])
    lamps = np.zeros((n, n), 'uint8')

    # 矿彩云带。每一道用不对称的笔肚，干笔处散作金粉。
    for _ in range(92):
        x = int(rng.uniform(0, n))
        y = int(rng.uniform(685, 938)) + round(36 * sin(x / 135))
        w = rng.uniform(18, 255)
        h = rng.uniform(1, 14)
        u = np.linspace(-1, 1, 48)
        cx = x + u * w
        cy = y - 12 * u + 8 * np.sin(4 * u + x / 142)
        d = h * (1 - u*u) * (1 + .3 * np.sin(14 * u + x))
        color = (149, 148, 231) if y > 797 else (166, 132, 146)
        if rng.random() < .18:
            color = (132, 184, 248)
        edge = np.int32(np.c_[np.r_[cx, cx[::-1]], np.r_[cy - d, (cy + d)[::-1]]])
        cv.fillPoly(im, [edge], color, _AA)
        cv.polylines(im, [edge[:42]], False, (166, 188, 244), 1, _AA)
    for _ in range(1180):
        x, y = int(rng.uniform(n * .08, n * .92)), int(rng.uniform(41, 812))
        r = 1 + int(rng.random()**8 * 3)
        cv.ellipse(im, (x, y), (1, r), 39, 0, 360, _GILT, -1, _AA)
        if r > 1:
            cv.circle(lamps, (x, y), r, 164, -1)
    # 叠染的峰峦，近处描金；只在山腰有一层薄雾。
    x = np.arange(n)
    for j, color in enumerate(((154, 127, 171), (145, 100, 116), (112, 77, 75))):
        y = 981 + j * 44 - 35 * np.cos(x / 119 + 2 * j) - 21 * np.sin(x / 57 + j)
        for r, a in ((23, 12), (8, 5), (2, 2)):
            y += np.interp(x, x[::r], rng.normal(size=len(x[::r]))) * a
        ridge = np.int32(np.c_[x, y])
        cv.fillPoly(im, [np.vstack([ridge, [[n, 1130], [0, 1130]]]).astype('i')], color, _AA)
        cv.polylines(im, [ridge], False, (116, 168, 222), 1, _AA)

    # 江南瓦脊；小窗内留出灯芯。水面只拾金线，不映整片楼群。
    for j, ink in enumerate(((95, 64, 72), (78, 47, 36), (53, 27, 21))):
        x = -30
        while x < n:
            w = int(rng.uniform(27, 53) * (1 + j * .66))
            y = 1041 + j * 33 + round(13 * sin(x / 128)) + int(rng.uniform(-28, 21))
            h = round(w * rng.uniform(.46, .84))
            cv.rectangle(im, (x, y), (x+w, 1130), ink, -1)
            ridge = [(x - w//5, y-5), (x, y-2), (x+w//3, y-h//2),
                     (x + 2*w//3, y-h//2), (x+w, y-2), (x + w + w//5, y-7)]
            cv.fillPoly(im, [np.int32(ridge + [(x+w, y+4), (x, y+4)])], ink, _AA)
            cv.polylines(im, [np.int32(ridge)], False, _GILT, 1, _AA)
            for ix in range(x+4, x+w-5, 6 + 3*j):
                if rng.random() < .52:
                    cv.rectangle(im, (ix, y+9), (ix+3+j, y+14+3*j), (90, 162, 255), -1)
                    cv.circle(lamps, (ix, y+12), 3+j, 207, -1)
            x += w - 2

    # 亮着灯的楼阁，远近挑檐错层。
    for x0, y0, w in ((o+163, 1040, 69), (o-218, 1090, 91)):
        for floor in range(3):
            a = w - floor * 15
            y = y0 - 43 * floor
            cv.rectangle(im, (x0-a//2, y-8), (x0+a//2, y+38), (74, 44, 41), -1)
            for xi in range(x0-a//2+4, x0+a//2-3, 7):
                cv.rectangle(im, (xi, y+6), (xi+3, y+20), (119, 206, 254), -1)
                cv.circle(lamps, (xi, y+12), 5, 219, -1)
            roof = np.int32([(x0 + a*u, y - 30*(1-abs(u))**2 - 12*u**12)
                            for u in np.linspace(-1, 1, 51)])
            cv.fillPoly(im, [np.vstack([roof, np.int32([(x0+a//2, y+5), (x0-a//2, y+5)])])],
                        (70, 47, 45), _AA)
            cv.polylines(im, [roof], False, _GILT, 2, _AA)
        cv.line(im, (x0, y-30), (x0, y-66), (48, 42, 55), 2, _AA)
        cv.circle(im, (x0, y-66), 3, (125, 218, 255), -1, _AA)
    for _ in range(3400):
        x, y = rng.integers([0, 1132], [n, n]).tolist()
        ink = (131, 86, 61) if rng.random() < .8 else (105, 61, 39)
        if y < 1440 and sin(x / 33 + .12 * sin(y * .32)) > .79:
            ink = _GILT
        cv.line(im, (x, y), (x + int(rng.exponential(17)), y), ink, 1, _AA)
    # 两侧河岸的近景檐灯。
    for side in (-1, 1):
        for j in range(6):
            x = o + side * (278 + j * 87)
            y = 1109 - 56*j + round(21 * sin(j * 8 + side))
            pts = np.int32([(x, y), (x+side*77, y-22), (x+side*180, y-128),
                            (x+side*180, 1307+j*113), (x+side*56, 1210+j*94),
                            (x+side*56, y+25)])
            cv.fillPoly(im, [pts], (59, 35, 23), _AA)
            cv.polylines(im, [pts[:3]], False, _GILT, 3, _AA)
            cx, cy = x + side * 29, y + 57
            cv.line(im, (cx, y+4), (cx, cy+41), (78, 105, 180), 2)
            cv.ellipse(im, (cx, cy), (13, 19), 0, 0, 360, (44, 99, 244), -1, _AA)
            cv.ellipse(im, (cx, cy), (8, 17), 0, 0, 360, (101, 192, 255), -1, _AA)
            cv.circle(lamps, (cx, cy), 17, 255, -1)

    halo = cv.GaussianBlur(cv.resize(lamps, (550, 550), interpolation=cv.INTER_AREA),
                           (0, 0), 4.5)
    light = cv.addWeighted(cv.resize(halo, (n, n)), 1., cv.GaussianBlur(lamps, (9, 9), 3),
                           .23, 0)
    im = cv.add(im, cv.merge([light // 8, light // 2, light]))
    for delta in (-_UNIT, _UNIT):
        for p in (o+delta, round(o+1.62*delta)):
            cv.line(im, (p-1, 0), (p-1, n), (101, 66, 55), 1)
            cv.line(im, (0, p-1), (n, p-1), (106, 68, 51), 1)
            cv.line(im, (p, 0), (p, n), (146, 138, 143), 1)
            cv.line(im, (0, p), (n, p), (146, 138, 143), 1)
    return _fibres(im, rng)


def _brocade(rng):
    back = _wash(540, 900, [(0, 74, 37, 24), (160, 143, 85, 44), (370, 120, 67, 41),
                            (510, 82, 42, 30), (540, 107, 65, 41)])
    for j in range(16):
        for k in range(13):
            pos = (76*k + j%2 * 38, 40*j + 26)
            for r in [9, 19, 28, 36]:
                cv.ellipse(back, pos, (r, r), 180, 0, 180, (145, 112, 76), 1, _AA)
    # 金粉远山横贯匣壁，随相邻面共用的纸口转向。
    x = np.arange(900)
    for j in range(3):
        y = 341 + 50*j + 59 * np.sin(x/93 + j + 3) + 25 * np.sin(x/49 + j*4)
        y += np.interp(x, x[::7], rng.normal(0, 8, len(x[::7])))
        ridge = np.int32(np.c_[x, y])
        cv.fillPoly(back, [np.vstack([ridge, np.int32([(900, 540), (0, 540)])])],
                    [(141, 118, 72), (129, 81, 43), (81, 47, 31)][j], _AA)
        cv.polylines(back, [ridge], False, _GILT, 3, _AA)
    for x, y in rng.integers([0, 0], [900, 540], size=(850, 2)):
        cv.circle(back, (int(x), int(y)), int(rng.random()**6 * 4), _GILT, -1, _AA)
    return _fibres(back, rng)


class _Lens:
    """从画内抽到悬匣的三分之四侧，展席前回正，视线跟到桌面就锁住。"""
    def __init__(self, t):
        back = _step(t, .14, 2.97)
        orbit = _step(t, 1.02, 4.94)
        fall = _step(t, 5.00, 6.)
        press = sin(pi * _step(t, 4.16, 4.43))
        self.scale = 518 - 350*back + 38*orbit - 17*fall
        self.pitch = .04 + .64*orbit + .18*fall
        self.yaw = -.48*orbit + .48*fall + .065*sin(pi*back)
        self.cy = 855 - 184 * back + 114*fall + 14*press - 15*sin(pi*orbit)
        self.lift = (1 - fall) * (1.37 - .28*orbit - .13*press)

    def project(self, points):
        x, y, z = np.float32(points).T
        u = x*cos(self.yaw) - y*sin(self.yaw)
        v = x*sin(self.yaw) + y*cos(self.yaw)
        w = self.scale / (1 - (v*sin(self.pitch) + z*cos(self.pitch)) / 11.)
        return np.float32([360 + u*w, self.cy + (v*cos(self.pitch) - z*sin(self.pitch))*w]).T


def _petals(t):
    """墙和盖共铰链。横向两扇先吞去霞光，折信的两尖再依次覆住它。"""
    timing = [((-1, 0), .72, 2.40), ((1, 0), 1.15, 2.79),
              ((0, 1), 2.28, 3.47), ((0, -1), 3.05, 4.23)]
    up = np.float32([0, 0, 1])
    for i, ((x, y), start, end) in enumerate(timing):
        length = end - start
        # 匣开时四边同拍。盖先绷直，四壁追赶，在纸口触桌时吃掉一小次回弹。
        a = (_step(t, start, end - length*.29) - _step(t, 5.41, 6.))*pi/2
        b = (_step(t, start + length*.40, end) - _step(t, 5.13, 5.78))*pi/2
        b += .07 * sin(pi*_step(t, 6., 6.15))
        d = np.float32([x, y, 0])
        u = np.float32([-y, x, 0])
        w = .61 + i*.008
        hinge = d + w * (cos(a)*d + sin(a)*up)
        point = hinge + (cos(a+b)*d + sin(a+b)*up)
        width = 1. if x else .045
        root = [d-u, d+u]
        wall = np.float32([*root, hinge+u, hinge-u])
        flap = np.float32([hinge-u, hinge+u, point+width*u, point-width*u])
        flat = d * (1 + w)
        uv_wall = np.float32([*root, flat+u, flat-u])
        uv_flap = np.float32([flat-u, flat+u, flat+d+width*u, flat+d-width*u])
        yield wall, uv_wall, a, flap, uv_flap, a+b


def _paint_face(im, xy, uv, paper, gain, gold):
    # 亚像素描边压住共边的采样缝；只重采样当前面占到的矩形。
    left, top = np.maximum(0, np.floor(xy.min(0)).astype(int))
    right, bottom = np.minimum((720, 1280), np.ceil(xy.max(0)).astype(int) + 1)
    w, h = int(right-left), int(bottom-top)
    if w <= 0 or h <= 0 or abs(cv.contourArea(xy)) < 1:
        return
    dst = im[top:bottom, left:right]
    q = xy - np.float32([left, top])
    matrix = cv.getPerspectiveTransform(uv, q)
    image = cv.warpPerspective(paper, matrix, (w, h), borderMode=cv.BORDER_REPLICATE)
    poly = np.int32(np.rint(q * 16))
    mask = np.zeros((h, w), 'uint8')
    cv.fillConvexPoly(mask, poly, 255, shift=4)
    cv.copyTo(cv.convertScaleAbs(image, alpha=gain), mask, dst)
    edge = np.int32(np.rint(xy * 16))
    if gold > .01:
        ink = tuple(round((1-gold)*v + gold*a) for a,v in zip(_GILT, (96, 58, 36)))
        cv.polylines(im, [edge], True, ink, 2, _AA, 4)
        inner = np.int32(np.rint((xy*.95 + xy.mean(0)*.05)*16))
        cv.polylines(im, [inner], True, ink, 1, _AA, 4)


def _ground(im, lens, faces):
    # 纸片高悬投下的影子，着桌时被压成紧贴纸口的暗线。
    mask = np.zeros((320, 180), 'uint8')
    for q in faces:
        floor = q.copy()
        dz = q[:, 2] + lens.lift
        floor[:, 0] += .29*dz + .014
        floor[:, 1] += .18*dz + .03
        floor[:, 2] = -lens.lift
        cv.fillConvexPoly(mask, np.int32(lens.project(floor)*4), 151, shift=4)
    mask = cv.GaussianBlur(mask, (0, 0), 1.25 + 7*lens.lift)
    shadow = cv.cvtColor(cv.resize(mask, (720, 1280)), cv.COLOR_GRAY2BGR)
    cv.multiply(im, 255 - shadow, im, scale=1/255)


def _shimmer(im, lens, t):
    """霞片、灯火的碎倒影都跟着纸面远去，收进左右两片盖底。"""
    if t >= 2.4:
        return
    veil = np.zeros((640, 360), 'uint8')
    for index, x in enumerate((-.55, .407, .12, -.23)):
        for j in range(21):
            phase = 17.4*j + index*6 + 4*t
            dx = .041 * sin(phase*.61) + .012*sin(7*t+j)
            length = .013 + .041*(.5+.5*sin(phase))
            y = .113 + j*.029 + .008*sin(phase)
            points = lens.project([(x+dx-length, y, 0), (x+dx+length, y, 0)])
            value = (sin(phase*.8)*.38 + .62) * (1 - .037*j)
            cv.line(veil, *np.int32(points*8), 225*value, 2, _AA, 4)
    for j in range(16):
        phase = 5.8*j + t*2.2
        x = .65*sin(43*j) + .078*t
        y = -.68 + .16*sin(28*j) + .052*cos(phase)
        size = .047 + .02*sin(phase*.5)
        length, width = size*cos(phase), size*.26
        points = lens.project([(x-length, y+width, .03), (x, y-width, .03),
                               (x+length, y-width*1.3, .03), (x+.4*length, y, .03)])
        cv.fillConvexPoly(veil, np.int32(points * 8), 198, _AA, 4)
    halo = cv.addWeighted(veil, 1., cv.GaussianBlur(veil, (0, 0), 5), 2.2, 0)
    light = cv.resize(halo, (720, 1280))
    cv.addWeighted(im, 1., cv.merge([light//6, light//2, light]), 1-_step(t, 1.5, 2.4), 0, im)


def _fold(im, lens, front, verso, t):
    base = np.float32([[-1, -1, 0], [1, -1, 0], [1, 1, 0], [-1, 1, 0]])
    sides = list(_petals(t))
    _ground(im, lens, [base] + [face[i] for face in sides for i in (0, 3)])
    edge = .9 * _step(t, .62, 1.65)
    nightfall = _step(t, 5.21, 6.03)
    cover = _step(t, 1.21, 2.57) - _step(t, 5.25, 5.79)
    _paint_face(im, lens.project(base), base[:, :2]*_UNIT + _ORIGIN, front,
                1 - .52*cover - .38*nightfall, edge*.66)
    _shimmer(im, lens, t)

    # 铰链背向镜头时，墙面会盖住内侧的盖瓣。近壁在最后合上。
    far, lids, near = [], [], []
    for wall, uw, a, flap, uf, b in sides:
        for outer, xyz, net, angle in [(False, wall, uw, a), (True, flap, uf, b)]:
            xy = lens.project(xyz)
            reverse = cv.contourArea(xy, oriented=True) > 0
            paper = verso if reverse else front
            if reverse:
                trim = (1 - np.linalg.norm(net[3] - net[2])/2) * .5
                uv = np.float32([[0, 0], [1, 0], [1-trim, 1], [trim, 1]]) * [899., 539.]
            else:
                uv = net[:, :2]*_UNIT + _ORIGIN
            dx, dy, _ = uw[:2].mean(0)
            # 上方偏左的金色桌灯。纸面掠过灯下，暗面变冷，纸口先闪光。
            dot = .82*cos(angle) + (.55*dx + .19*dy)*sin(angle)
            light = max(0, -dot if reverse else dot)
            gain = .55 + .55*light - .24*nightfall
            if reverse:
                gain += .14
            layers = lids if outer else (near if reverse else far)
            layers.append((xy, np.float32(uv), paper, gain, edge * (.48 + light*.63)))
    for args in far + lids + near:
        _paint_face(im, *args)
    return sides[-1][3][2:].mean(0)


def _moon(im, lens, tip, t):
    """月牙从纸上浮起，随顶角扣下，背后的蜡在落印的一瞬才推开。"""
    if t > 5.72:
        return
    float_up = _step(t, .2, 3.04)
    seal = _step(t, 4.12, 4.33)
    release = _step(t, 5.10, 5.59)
    catch = _step(t, 3.98, 4.25)
    pos = (1-float_up) * np.float32([.05, -1.295, .01]) + float_up*tip
    pos[2] += (1-catch) * (.18*float_up + .08*sin(pi*float_up))
    pos[2] += .02*catch
    pos = pos * (1-release) + np.float32([0, 0, 1.])*release
    cx, cy = lens.project([pos])[0]
    radius = lens.scale * (.177 + .039*float_up + .01*seal)
    tilt = 1 - catch * (1 - cos(lens.pitch))
    # 月牙、压花都用同一个局部坐标，扣下前始终迎向观众。
    r = int(radius*4.1)
    x0, x1, y0, y1 = max(0, int(cx)-r), min(720, int(cx)+r), max(0, int(cy)-r), min(1280, int(cy)+r)
    if y1 <= y0 or x1 <= x0:
        return
    dst = im[y0:y1, x0:x1]
    sx = (np.arange(x0, x1, dtype='f')[None, :] - cx)/radius
    sy = (np.arange(y0, y1, dtype='f')[:, None] - cy)/(radius*tilt)
    x = sx*cos(lens.yaw*catch) + sy*sin(lens.yaw*catch)
    y = sy*cos(lens.yaw*catch) - sx*sin(lens.yaw*catch)
    d = np.hypot(x, y)
    alpha = 1-release
    flare = sin(pi*_step(t, 4.104, 4.55)) + sin(pi*release)
    # 月牙离纸，纸上的描金折线不应贯穿月心。
    penumbra = np.clip((1.18 - d) * 3., 0, 1)
    _over(dst, (76, 37, 21), penumbra * (.78 - .42*seal) * alpha)
    halo = np.exp(-d*d*.62) * (.42 + .72*flare) * alpha
    cv.add(dst, np.uint8(halo[:, :, None] * [32, 112, 178]), dst)

    if seal:
        a = np.arctan2(y, x)
        lip = 1.2 + .058*np.sin(a*5) + .035*np.sin(a*12+1) + .021*np.cos(a*19)
        lip *= seal + .1*sin(pi*seal)
        spec = np.exp(-((d - lip + .082)*14)**2)
        edge = np.exp(-((d - .96)*31)**2)
        gloss = (.59 - .21*y + spec*.45 - edge*.42 - .38*np.exp(-((d-lip)*21)**2))
        gold = np.clip(gloss[:, :, None] * [73, 192, 255] + [4, 11, 50], 0, 255)
        _over(dst, (42, 22, 12), np.clip((lip+.17-np.hypot(x-.08, y-.14))*7, 0, .65)*alpha)
        _over(dst, gold, np.clip((lip-d)*radius, 0, 1)*alpha)

    k = 1 - .28*seal
    curve = np.minimum(k - d, np.hypot(x-.39*k, y+.31*k) - .89*k)
    body = np.clip(curve * radius, 0, 1)
    _over(dst, (98, 188, 245), body * alpha)
    _over(dst, (167, 245, 255), np.clip(curve*radius - 2, 0, 1) * alpha)
    # 一颗四芒星落在月牙内凹处。
    star = np.sqrt(np.abs(x - .27*k)) + np.sqrt(np.abs(y + .17*k))
    _over(dst, (181, 245, 255), np.clip((.58*k-star)*radius, 0, 1) * alpha)


def _foil(im, t, seeds):
    # 金屑在席面弹开并翻到暗面，风过后只留桌上暖光。
    if not 5.34 < t < 7.38:
        return
    pulse = _step(t, 5.34, 5.97)
    radius = 57 + 236 * pulse + 76 * _step(t, 5.91, 6.76)
    cy = 540 + 244 * _step(t, 5.36, 6.04)
    envelope = _step(t, 5.34, 5.73) * (1 - _step(t, 6.05, 7.28))
    fog = np.zeros((320, 180), 'uint8')
    cv.ellipse(fog, (90, round(cy/4)), (round(radius/4), round(radius*.166)),
               0, 0, 360, 195, 15, _AA)
    fog = cv.GaussianBlur(fog, (0, 0), 8)
    glow = cv.resize(fog, (720, 1280))
    cv.addWeighted(im, 1., cv.merge([glow//4, glow//2, glow]), .86*envelope, 0, im)
    for a, distance, spin, delay, size in seeds:
        u = _step(t - delay*.18, 5.46, 7.16)
        if u == 0 or u == 1:
            continue
        swing = sin(pi*u)
        r = radius * (.94 + distance * .17) + 52 * swing
        theta = a*2*pi + (u-.25)*.52
        xx = 360 + r*cos(theta)
        yy = cy + r*.625*sin(theta) - swing*(25 + size*49)
        angle = theta + 12*u*(spin-.5)
        h = (3 + size*9)*sin(pi*u**.43)
        w = (1 + size*2.8) * abs(cos(22*u + 11*spin))
        v = np.array([cos(angle), sin(angle)]) * h
        n = np.array([-sin(angle), cos(angle)]) * w
        poly = np.int32((np.array([xx, yy]) + np.array([-v, -n, v, .86*n]))*16)
        cv.fillConvexPoly(im, poly, (91+40*spin, 162+86*size, 255), _AA, shift=4)


def _serve(im, full, t):
    emerge = _step(t, 6.03, 6.67)
    if not emerge:
        return
    # 同一只食器在金雾里合焦，沿垂线落座，外轮廓不推近。
    drop = 1 - min(1., max(0., (t - 6.40) / .50))**2
    y = round(540 - 42 * drop + 3 * sin(pi * _step(t, 6.9, 7.06)))
    shadow = np.zeros((360, 720), np.uint8)
    cv.ellipse(shadow, (373, 185), (214, 94), 0, 0, 360, 162, -1)
    shadow = cv.GaussianBlur(shadow, (0, 0), 18 + 12 * drop)
    _over(im[688:1048], (28, 10, 14), shadow.astype('f') * (.0038 * emerge))
    rgb, alpha = full[:, :, :3], full[:, :, 3].astype('f') / 255
    if emerge < 1:
        # 只对预乘颜色散焦，透明区的底色不能漏到釉边。
        sigma = .1 + (1 - emerge) * 19
        alpha = cv.GaussianBlur(alpha, (0, 0), sigma)
        rgb = cv.GaussianBlur(rgb * (full[:, :, 3:].astype('f') / 255), (0, 0), sigma)
        rgb = rgb / np.maximum(alpha[:, :, None], .0001)
        rgb = rgb * emerge + np.array([155, 221, 255], 'f') * (1 - emerge)
    _over(im[y:y + 460, 40:680], rgb, alpha * emerge)

    steam = np.zeros((145, 240), np.uint8)
    for i in range(3):
        u = ((t - 6.3) * .55 + i * .31) % 1
        path = [(round(69 + i * 50 + 8 * sin(7 * k - t * 3 + i) + 13 * k),
                 round(133 - 89 * u - 35 * k)) for k in np.linspace(0., 1., 18)]
        cv.polylines(steam, [np.int32(path)], False,
                     round(76 * sin(pi * u)**2), 6, cv.LINE_AA)
    wisp = cv.resize(cv.GaussianBlur(steam, (0, 0), 6), (480, 290))
    cv.addWeighted(im[468:758, 120:600], 1, cv.cvtColor(wisp, cv.COLOR_GRAY2BGR),
                   .61 * emerge, 0, im[468:758, 120:600])


def build(table, empty, full):
    rng = np.random.default_rng(272)
    front = _night(rng)
    back = _brocade(rng)
    fragments = rng.random((107, 5))
    room = cv.GaussianBlur(table, (0, 0), 7)
    room = cv.addWeighted(room, .42, np.full_like(room, (24, 11, 7)), 1, 0)

    def frame(t):
        light = _step(t, 4.88, 6.22)
        im = cv.addWeighted(room, 1-light, table, light, 0)
        lens = _Lens(t)
        tip = _fold(im, lens, front, back, t)
        _moon(im, lens, tip, t)
        _foil(im, t, fragments)
        _serve(im, full, t)
        return im

    return frame


def foley(m):
    from foley import BODY, RUB, STICK

    # 海风渐收，左右各一声纸，近处的角折回，远处的角落印。
    m.air(0, 3.02, -32, (110, 720), (.3, -.25), .24, 4)
    for end, pan in ((2.40, -.68), (2.79, .69), (3.47, -.14), (4.23, .12)):
        m.air(end-.81, .77, -23, (260, 2800), (pan, .1*pan), .54, 18)
        m.air(end-.45, .42, -22, (1700, 9200), (pan*.6, 0), .67, 61)
        m.cut(RUB, end-.12, -23, 1.23 + .14*pan, pan*.23)
    m.cut(BODY, 4.23, -13, .59)
    m.cut(STICK, 4.24, -21, .76)
    # 屏息一拍，四瓣只给一个共同的低频冲击，不数四次。
    m.air(5.15, .96, -15, (130, 1250), peak=.72)
    for pan in (-.71, .71):
        m.air(5.42, .75, -22, (930, 7900), (0., pan), .65, 53)
    m.cut(BODY, 6., -12, .49)
    m.air(5.94, .42, -14, (84, 640), peak=.14)
    m.air(6., .76, -28, (2100, 8600), peak=.22, flutter=17)
    m.china(6.90, -13, size=1.32, ring=.14)
