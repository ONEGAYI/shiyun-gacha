"""V27.1《坠阳拉灯》——从窗外借一轮落日，把它的重量交给灯绳。

动作按 30 格排：F48 挂住，F120 压珠，F141 脱扣，F149 光触桌，F210 碗足落稳。
房间与绳使用墙面坐标；脱扣后镜头下俯，光浪转入桌面的透视椭圆。
"""
from dataclasses import dataclass
from math import sin, cos, pi

import cv2
import numpy as np


W, H = 720, 1280
CAP = 77
REST = 1635
HIT, SNAP, DOWN = 120, 141, 210
AA = cv2.LINE_AA


def _ease(x, a, b):
    u = min(1., max(0., (x-a)/(b-a)))
    return u*u*(3-2*u)


def _track(f, keys):
    """位置、格速度。冲击前后的两段单独给切线，以免抹平撞击。"""
    if f <= keys[0][0]:
        return keys[0][1]
    for (i, a, v), (j, b, w) in zip(keys, keys[1:]):
        if f <= j:
            u = (f-i)/(j-i)
            return a+(b-a)*u*u*(3-2*u)+(j-i)*u*(1-u)*((1-u)*v-u*w)
    return keys[-1][1]


@dataclass(frozen=True)
class _Pose:
    x: float
    y: float
    rx: float
    ry: float
    bead_y: float
    cx: float
    cy: float
    zoom: float

    def screen(self, x, y):
        return 360 + (x-self.cx)*self.zoom, 640 + (y-self.cy)*self.zoom


def _pose(f):
    cy = _track(f, [(0, 630, 0), (48, 700, 4), (68, 826, 9), (97, 1140, 14),
                    (120, 1515, 7), (129, 1552, 2), (141, 1576, 3),
                    (150, 1741, 30), (177, 2420, 0)])
    cx = _track(f, [(0, 356, 0), (45, 378, 1.7), (80, 487, 2.1), (101, 504, 0),
                    (133, 456, -1.1), (147, 450, 0)])
    zoom = 1.02+.16*_ease(f, 17, 115)+.08*_ease(f, 116, 141)-.26*_ease(f, 141, 179)
    # 松绳横向吃力：由压弯到摆回垂线，绳上折点跟着光球走。
    x = _track(f, [(0, 181, 1.9), (31, 316, 6.6), (48, 456, 8),
                   (56, 492, 0), (76, 419, 0), (99, 467, 0), (120, 446, 0),
                   (133, 450, 0)])
    y = _track(f, [(0, 211, 1.4), (34, 409, 8.5), (48, 542, 9),
                   (57, 586, 1), (76, 703, 11), (101, 1043, 17), (HIT, 1440, 25)])
    ry = _track(f, [(0, 96, 0), (38, 99, .3), (50, 112, 0), (60, 91, 0),
                    (76, 103, .55), (HIT, 118, .3),
                    (124, 76, 0), (130, 94, 0), (138, 69, -1), (SNAP, 63, -3)])
    bead = _track(f, [(HIT, REST, 20), (131, REST+150, 7), (138, REST+174, 2),
                      (SNAP, REST+199, 11), (143, REST+143, -55), (149, REST-109, 0),
                      (156, REST+40, 0), (163, REST-14, 0), (171, REST, 0)])
    if f >= HIT:
        y = bead - CAP - ry if f <= SNAP else REST+199-CAP-63
    rx = 96*(96/ry)**.72
    return _Pose(x, y, rx, ry, bead, cx, cy, zoom)


def _byte(a):
    return np.clip(a, 0, 255).astype(np.uint8)


def _poly(im, points, color):
    cv2.fillPoly(im, [np.int32(points)], color, AA)


def _line(im, points, color, width=1):
    cv2.polylines(im, [np.int32(points)], False, color, width, AA)


def _wash(im, points, color, alpha):
    # 留一层薄釉，不抹掉下层纹理。
    x, y, w, h = cv2.boundingRect(np.int32(points))
    x, y, right, bottom = max(x, 0), max(y, 0), x+w, y+h
    if right <= x or bottom <= y or x >= im.shape[1] or y >= im.shape[0]:
        return
    sub = im[y:bottom, x:right]
    paint = sub.copy()
    _poly(paint, np.asarray(points)-(x, y), color)
    cv2.addWeighted(sub, 1-alpha, paint, alpha, 0, sub)


def _grain(rng, h, w, sy, sx):
    return cv2.resize(rng.standard_normal((sy, sx), dtype=np.float32),
                      (w, h), interpolation=cv2.INTER_CUBIC)


def _window(im, rng):
    """暮色从山坳最窄的一线透进来；近檐、树梢先入蓝。"""
    sky = im[:1232, :358]
    stops = [0, 155, 296, 376, 450, 620, 1010, 1231]
    colors = [(115, 57, 38), (165, 107, 97), (162, 117, 174), (115, 121, 207),
              (115, 112, 212), (133, 80, 134), (88, 40, 33), (53, 22, 16)]
    for c in range(3):
        sky[..., c] = np.interp(np.arange(len(sky)), stops, np.array(colors)[:, c])[:, None]
    # 云层、细长的暖色反光，沿水平铺色。
    for _ in range(72):
        x, y = rng.uniform((-110, 42), (375, 455))
        w, h = rng.uniform((40, 1), (299, 19))
        arch = x+w*.5
        _wash(sky, [(x, y), (arch, y-h*.6), (arch+w*.12, y-h), (x+w, y-h*.2),
                    (x+w*.6, y+3)], (112, 66, 103) if y < 255 else (98, 187, 255), .26)
    for k, col in enumerate([(131, 99, 173), (132, 80, 106), (114, 65, 73), (87, 49, 42)]):
        edge = [(i, 447+68*k+42*sin(.016*i+1.7*k)+10*sin(i/15)+rng.normal(0, 3))
                for i in range(-5, 371, 6)]
        _poly(sky, edge+[(370, 870), (0, 870)], col)
        _line(sky, edge, (142, 131-16*k, 186-25*k), 2)
    for n, (x, y, width) in enumerate([(300, 562, 134), (158, 622, 190), (315, 718, 192),
                                       (48, 729, 300), (280, 849, 292), (47, 947, 358)]):
        col = (95-8*n, 55-5*n, 53-6*n)
        cv2.rectangle(sky, (x-width//2, y), (x+width//2, 1231), col, -1)
        for a in range(x-width//2+14, x+width//2-10, 26):
            if rng.random() < .4:
                cv2.rectangle(sky, (a, y+21), (a+13, y+43),
                              (72, 131+n*5, 204+n*9), -1)
                _line(sky, [(a+6, y+20), (a+6, y+44)], col, 2)
        # 飞檐的两端高于中段，瓦当只留斜边。
        roof = [(x+d*width, y+5-58*abs(d)**3) for d in np.linspace(-.70, .70, 35)]
        roof += [(x+.42*width, y-14), (x+.23*width, y-42),
                 (x-.26*width, y-42), (x-.42*width, y-14)]
        _poly(sky, roof, (col[0]-12, col[1]-10, col[2]-12))
        _line(sky, roof[34:]+[roof[0]], (130, 99, 126), 2)
    # 窗格与窗台。
    for y in (540, 1127, 1231):
        cv2.rectangle(im, (0, y), (373, y+24), (41, 23, 23), -1)
        _line(im, [(0, y), (367, y)], (111, 102, 128), 3)
    for x, w in ((39, 17), (331, 8), (351, 34), (392, 9)):
        cv2.rectangle(im, (x, 0), (x+w, 1270), (43, 24, 22), -1)
        _line(im, [(x, 0), (x, 1242)], (131, 108, 142), 3)
        _line(im, [(x+6, 0), (x+6, 1242)], (69, 43, 35), 3)
    for x, d in ((53, 1), (334, -1)):
        for y, v in ((540, -1), (564, 1), (1133, -1)):
            _line(im, [(x, y+110*v), (x+25*d, y+110*v), (x+25*d, y+40*v),
                       (x+87*d, y+40*v), (x+87*d, y)], (49, 28, 26), 8)
    cv2.rectangle(im, (0, 1236), (443, 1287), (42, 21, 20), -1)
    _line(im, [(0, 1236), (442, 1236), (442, 1247)], (98, 69, 72), 5)
    # 窗前的几枝兰草。叶片先铺暗面，再挑出细的迎光侧。
    for x, y in [(97, 1132), (54, 1119), (128, 1122)]:
        for _ in range(11):
            dx, dy, bend = rng.uniform((-210, -340, 35), (189, -85, 192))
            u = np.linspace(0, 1, 19)
            pts = np.c_[x+dx*u, y+dy*u-bend*np.sin(pi*u)]
            side = np.c_[np.diff(pts[:, 1], prepend=y), -np.diff(pts[:, 0], prepend=x)]
            back = pts + .62*side*np.sin(pi*u)[:, None]
            _poly(im, np.vstack([pts, back[::-1]]), (47, 33, 21))
            _line(im, pts, (72, 65, 37), 2)
    _poly(im, [(-1, 1103), (191, 1103), (166, 1234), (0, 1234)], (33, 18, 18))
    _line(im, [(0, 1103), (190, 1103), (186, 1127), (0, 1127)], (73, 45, 43), 6)


def _clock(im):
    """木壳挂钟，六点。蓝玻璃内保留金摆的空间。"""
    x, y = 707, 1010
    for dx, dy, width, h, col in ((21, 18, 134, 351, (44, 25, 18)),
                                  (0, 0, 127, 346, (32, 19, 19)),
                                  (0, 0, 117, 335, (77, 53, 45)),
                                  (0, 0, 112, 331, (43, 28, 25)),
                                  (0, 0, 90, 307, (68, 50, 53)),
                                  (0, 0, 86, 303, (37, 21, 14))):
        _poly(im, [(x+dx+a*width, y+dy+b*h) for a, b in
                   [(-1, 0), (-1, .89), (-.52, 1), (.52, 1), (1, .89), (1, 0)]], col)
    for r, col in ((175, (32, 19, 16)), (169, (78, 59, 60)), (164, (50, 35, 33)),
                   (148, (27, 17, 17)), (143, (76, 64, 77)), (139, (37, 24, 24)),
                   (129, (102, 82, 73)), (123, (121, 104, 97))):
        cv2.circle(im, (x, y), r, col, -1, AA)
    for r in (141, 165, 170):
        cv2.ellipse(im, (x, y), (r, r), 0, 116, 240, (135, 117, 122), 2, AA)
    for i in range(60):
        a = pi*i/30
        _line(im, [(x+cos(a)*r, y+sin(a)*r) for r in (115, 96 if i%5 == 0 else 111)],
              (45, 28, 25), 6 if i%5 == 0 else 2)
    # 刚过六点，时针和分针略微错开。
    for a, length, w in ((pi*.53, 72, 9), (-pi*.36, 100, 6)):
        _poly(im, [(x+cos(a)*r-sin(a)*d, y+sin(a)*r+cos(a)*d)
                   for r, d in [(-17, -3), (.7*length, -w), (length, 0),
                                (.7*length, w), (-17, 3)]], (31, 17, 17))
    cv2.circle(im, (x, y), 11, (58, 41, 31), -1, AA)
    cv2.circle(im, (x-2, y-2), 5, (132, 138, 151), -1, AA)
    _wash(im, [(x-120, y-25), (x-74, y-99), (x, y-121),
               (x+48, y-111), (x-90, y+82)], (217, 185, 170), .29)


def _room():
    rng = np.random.default_rng(27)
    h, w = 2390, 1010
    y, x = np.ogrid[:h, :w]
    shade = (1.2-.78*x/w)*(.91+.11*np.cos(y/227))
    im = _byte(shade[..., None]*(95, 55, 32))
    for i in range(432, w, 137):
        _line(im, [(i, 0), (i, h)], (51, 28, 20), 5)
        _line(im, [(i+6, 0), (i+6, h)], (92, 52, 37), 2)
    _window(im, rng)
    for y in (25, 608, 1130):
        _wash(im, [(402, y), (1009, y+217), (1009, y+623), (402, y+400)],
              (198, 120, 97), .17)
    _clock(im)
    for i in (0, 8, 37):
        _line(im, [(0, 1430+i), (1010, 1430+i)], (34, 22, 20), 10)
    # 干笔拖痕，轻微扰动轮廓；纸纹随景运动，不作逐帧随机闪烁。
    g = _grain(rng, h, w, 103, 41)*6 + _grain(rng, h, w, 280, 360)*4
    g += _grain(rng, h, w, 1510, 141)*3
    im = _byte(im + g[..., None])
    y, x = np.indices((h, w), dtype=np.float32)
    im = cv2.remap(im, x+_grain(rng, h, w, 390, 340)*1.18,
                   y+_grain(rng, h, w, 430, 300)*1.18, cv2.INTER_LINEAR,
                   borderMode=cv2.BORDER_REFLECT)
    return cv2.GaussianBlur(im, (7, 7), 1.35)


def _color(v, bgr):
    return v[..., None] * np.float32(bgr)


def _bloom(im, x, y, w, h, color):
    # 柔光没有细节，在四分之一分辨率算。
    u = (np.arange(2, W, 4, dtype=np.float32)-x)/w
    v = (np.arange(2, H, 4, dtype=np.float32)-y)/h
    alpha = np.exp(-v*v)[:, None]*np.exp(-u*u)
    cv2.add(im, cv2.resize(_byte(_color(alpha, color)), (W, H)), im)


def _back(f, p, room, table, dim):
    if f >= 181:
        return table.copy()
    z = 1+.48*(p.zoom-1)
    x = 360-(.86*p.cx+50)*z
    y = 640-(.88*p.cy+72)*z
    im = cv2.warpAffine(room, np.float32([[z, 0, x], [0, z, y]]),
                        (W, H), borderMode=cv2.BORDER_REPLICATE)
    # 摆锤一秒走半程；其背光在擦身而过时变暖。
    bob = sin((f-22)*pi/30)
    bx, by = round(x+(707+37*bob)*z), round(y+(1265-3*bob*bob)*z)
    _line(im, [(x+(707+21*bob)*z, y+1181*z), (bx, by)], (90, 85, 97), 6)
    for r, col in [(36, (33, 19, 21)), (32, (91, 91, 117)), (28, (59, 49, 64))]:
        cv2.circle(im, (bx, by), round(r*z), col, -1, AA)
    cv2.ellipse(im, (bx, by), (30, 30), 0, 145, 242, (159, 168, 183), 4, AA)
    lintel = y+1463*z
    if lintel < H+4:
        tilt = _ease(f, 141, 181)
        # 下窗的楣木贴着钟下横梁。镜头越过梁后才舒展桌面的纵深。
        offset = _track(f, [(141, 644, -3), (149, 429, -31), (161, 123, -17),
                            (181, 0, 0)]) if f >= SNAP else lintel
        lit = _ease(f, 150, 181)
        tx, ty = 1+.16*(1-tilt), max(1-offset/H, .74+.26*tilt)
        src = cv2.addWeighted(dim, 1-lit, table, lit, 0)
        plane = cv2.warpAffine(src, np.float32([[tx, 0, 360*(1-tx)], [0, ty, offset]]),
                               (W, H), borderMode=cv2.BORDER_REFLECT_101)
        mix = np.clip((np.arange(H)-lintel+4)/13, 0, 1).astype(np.float32)
        mix = mix*mix*(3-2*mix)
        im = _byte(im+(plane.astype(np.float32)-im)*mix[:, None, None])
    return im


def _cord(f, p, y):
    """受冲击的一段追着球，其下悬垂。脱扣余波由珠子向上传，随距离衰减。"""
    swing = 14*np.sin((y/590)+.061*f)*(1-_ease(f, 35, 49))
    bend = (p.x-450)*_ease(f, 43, 48)*np.exp(-np.abs(y-p.y)/426)
    slack = 24*np.sin((y-p.y)*.0057)*_ease(f, 44, 54)*(1-_ease(f, 87, 120))
    phase = f-SNAP-(p.bead_y-y)/59
    kick = 82*np.sin(phase*.49)*np.exp(-np.maximum(0, phase)*.098)*(phase > 0)
    return 450+swing+bend+slack+kick


def _pull(im, f, p):
    z = p.zoom
    x, y = p.screen(_cord(f, p, p.bead_y), p.bead_y)
    if y < -100:
        return
    # 捻线沿物体空间取样，拉动时整段绳的线纹也要随动。
    ys = np.arange(p.bead_y-52, p.cy-685/z, -3.)
    if len(ys):
        xs, ys = p.screen(_cord(f, p, ys), ys)
        line = np.c_[xs, ys]
        for dx, width, col in ((2, 20, (34, 16, 15)), (0, 16, (56, 64, 102)),
                               (-3, 10, (100, 138, 188)), (-6, 3, (158, 184, 225))):
            _line(im, line+(dx*z, 0), col, round(width*z))
        for i in range(0, len(line)-3, 5):
            _line(im, line[i:i+4]+np.c_[[-8, -1, 4, 8], [0, 0, 0, 0]]*z,
                  (43, 43, 69), round(3*z))
            _line(im, [line[i]+(-6, -5), line[i+1]+(-1, -5)], (181, 209, 247), 2)

    if y-110 > H:
        return
    # 木珠为车削体。黄铜压盖和底钉卡住红绳，日光从上掠到下。
    top, bottom = max(0, int(y-93*z)), min(H, int(y+85*z))
    left, right = int(x-74*z), int(x+75*z)
    if top >= bottom:
        return
    u = (np.arange(left, right, dtype=np.float32)-x)/z
    v = (np.arange(top, bottom, dtype=np.float32)[:, None]-y)/z
    r = np.interp(v, [-90, -77, -73, -70, -60, -56, -52, -47, -43, -39, -32, -24, -14,
                      0, 12, 29, 42, 52, 56, 60, 63, 69, 73, 77],
                  [0, 17, 18, 15, 15, 26, 28, 28, 23, 33, 45, 53, 59,
                   62, 61, 54, 43, 25, 19, 25, 25, 18, 13, 0]).astype(np.float32)
    a = np.clip(u/np.maximum(r, .5), -1, 1)
    depth = np.sqrt(1-a*a)
    edge = np.clip((np.minimum(r-abs(u), np.minimum(v+77, 77-v))+1.2)*.65, 0, 1)
    wood = v + 9*depth + 2.8*np.sin(.15*u+.05*v) + 3*np.sin(.14*v)
    grain = .93 + .085*np.sin(wood*1.35) + .07*np.sin(wood*.6)
    bright = .35+.65*_ease(f, 99, 120)
    light = np.clip(.74*depth-.42*a - v/111 + .37, .15, 1.42)
    glint = np.exp(-((a+.49)*10)**2-((v+23)/14)**2)
    brass = (v < -42) | (v > 54)
    base = np.where(brass[..., None], np.float32([51, 121, 163]), np.float32([32, 53, 142]))
    paint = base * (grain*light*bright)[..., None] + _color(glint+.38*brass*depth, (91, 123, 133))
    paint += _color((1-depth)**2*bright, (51, 84, 142))
    paint += _color(np.exp(-((v-52)/25)**2)*_ease(f, 141, 146), (35, 72, 156))
    sub = im[top:bottom, left:right]
    sub[:] = _byte(sub+(paint-sub)*edge[..., None])
    for h, radius in ((-74, 16), (-53, 26), (-46, 24), (60, 23)):
        cv2.ellipse(im, (round(x), round(y+h*z)), (round(radius*z), 4),
                    0, 0, 180, (95, 159, 219), 2, AA)


def _sun(im, f, p, grain):
    """在窗边还是圆日。接住绳子后，纹理仍水平，外沿被重力抻长。"""
    x, y = p.screen(p.x, p.y)
    rx, ry = p.rx*p.zoom, p.ry*p.zoom
    _bloom(im, x, y, 296, 306, (2, 31, 82))
    _bloom(im, x, y, rx*1.54, ry*1.6, (15, 73, 139))
    # 抹一撇薄云状的金边：刚出窗时横向，滑行时往绳上收。
    fly = _ease(f, 7, 45)*(1-_ease(f, 117, 130))
    if fly > 0:
        u = np.linspace(0, 1, 63)
        tail = [p.screen(k.x, k.y) for k in (_pose(f-19*v*fly) for v in u)]
        for i in (-1, 1):
            pts = np.array(tail)
            pts[:, 0] += i*rx*(1-u)**2 + 29*np.sin(7*u+i+f*.17)*u
            pts[:, 1] -= u*(91+32*i)
            thin = pts - np.c_[i*28*(1-u)**2*fly, np.zeros_like(u)]
            _wash(im, np.vstack([pts, thin[::-1]]), (42, 149, 255), fly*.56)
            _line(im, pts[:round(62*fly)], (86, 206, 255), 2)

    left, top = int(x-rx-34), int(y-ry-26)
    w, h = int(2*rx)+68, int(2*ry)+52
    u = (np.arange(w, dtype=np.float32)+left-x)/rx
    v = (np.arange(h, dtype=np.float32)[:, None]+top-y)/ry
    n = grain[:h, :w]
    r = np.sqrt(u*u+v*v) + n*.004
    alpha = np.clip((1.017-r)*37, 0, 1)
    rim = np.exp(-((r-.975)/.046)**2)
    hot = np.clip(.87-.5*v-.28*r*r + .02*n + .16*_ease(f, 113, 141), 0, 1)
    paint = np.float32([13, 78, 255])+_color(hot, (124, 165, 0))
    paint += _color(rim, (100, 112, 0))
    sub = im[top:top+h, left:left+w]
    sub[:] = _byte(sub+(paint-sub)*alpha[..., None])
    for j, (a, b, d) in enumerate(((145, 227, 6), (245, 268, 9), (320, 397, 5), (54, 107, -9))):
        cv2.ellipse(im, (round(x), round(y)), (round(rx)+d, round(ry)+d),
                    0, a+f*.53, b+f*.53, (106, 210, 255), 2+j%2, AA)
    for i, (v, a, b, depth) in enumerate(((.27, -1.9, .35, 8), (.55, -.35, 1.75, 7),
                                         (.47, -1.65, -.12, 5), (.69, -.69, 1.08, 3))):
        xa = x+a*rx+10*sin(f*.078+i)
        xb = x+b*rx-14*sin(f*.08-i)
        yy = y+ry*v
        _wash(im, [(xa, yy), (xa+48, yy-depth), (xb, yy), ((xb+xa)/2, yy+3)],
              (108, 129, 253), .76-.48*_ease(f, 25, 67))
    _bloom(im, x, y+ry*.44, 202, 9, (16, 33, 56))


def _spray(im, f, y):
    """浪尖两瓣先向上翻，细丝比厚的浪腹迟一拍下落。"""
    for side in (-1, 1):
        t = (f-SNAP)/(19+side)
        if not 0 < t < 1:
            continue
        for i in range(3):
            swing = sin(t*pi)
            u = np.linspace(0, 1, 56)
            off = (162+412*t+41*i)*u
            height = (154-28*i+32*side)*swing
            xc = 360+side*(off+53*t+13*np.sin(7*u+t*6)*swing)
            yc = y+19*i-35-height*(u**2+.28*sin(t*9)*np.sin(u*6.1))
            yc += 2.5*np.sin(u*50+f*.35)*swing
            head = np.c_[xc, yc]
            tail = np.c_[xc, yc+(40-14*i)*np.sin(pi*u)**1.4*swing]
            _wash(im, np.vstack([head, tail[::-1]]),
                  [(77, 170, 255), (64, 196, 255), (137, 221, 255)][i], .79*swing)
            _line(im, head[16:], (155, 232, 255), max(1, round(swing*(6-i))))
            for k in (0, 1):
                px = 360 + side*(155+(301+41*i+48*k)*t)
                py = y+31*i-(203+22*side+64*k-48*i)*swing
                cv2.ellipse(im, (round(px), round(py)),
                            (round((10+4*k)*swing), round((3+3*k)*swing)),
                            side*(t-.42)*136, 0, 360, (81, 193, 255), -1, AA)


def _surge(im, f, grain):
    """球心离开反弹的木珠，铺扁成近乎水平的浪；前沿和回波分两程走。"""
    y = _track(f, [(SNAP, 789, 4), (149, 878, 13), (154, 899, 0), (182, 870, 0)])
    rx = _track(f, [(SNAP, 164, 2), (149, 291, 21), (160, 513, 16), (183, 733, 3)])
    ry = _track(f, [(SNAP, 79, 0), (147, 49, 0), (154, 144, 12), (183, 357, 1)])
    strength = 1-_ease(f, 161, 184)
    burst = _ease(f, 141, 155)
    _bloom(im, 360, y, rx*1.6, ry+116, np.float32([27, 88, 155])*strength)
    _bloom(im, 360, y, 387, 481, np.float32([3, 32, 68])*strength)
    u = (np.arange(W, dtype=np.float32)-360)/rx
    v = (np.arange(410, H, dtype=np.float32)[:, None]-y)/ry
    # 视线落低，光在木纹上是断断续续的。
    r = np.sqrt(u*u+v*v) + .013*grain
    r += (.026*np.sin(u*8+v*3-f*.4)+.041*np.cos(9*v+u*4+f*.26))*burst
    ring = np.exp(-((r-.94)/.13)**2)
    hot = np.exp(-((r-.88)/.058)**2)
    wake = np.exp(-((r-.71)/.023)**2)
    inside = np.clip((1.05-r)*9, 0, 1)
    intensity = inside*(1-.91*burst)
    paint = _color(intensity, (96, 164, 235))+_color(ring, (24, 112, 229))
    paint += _color(hot+.36*wake, (128, 141, 127))
    im[410:] = _byte(im[410:] + paint*strength)
    if f < 164:
        _spray(im, f, y)


def _pool(im, f, grain):
    # 桌面的光池是向内收的回波；暖心保留木纹，边缘随视角变近圆。
    arrive = _ease(f, 150, 177)
    peak = _ease(f, 178, 194)*(1-_ease(f, 196, 211))
    radius = _track(f, [(150, 176, 9), (172, 399, 0), (194, 292, 0),
                        (210, 319, 2), (216, 333, 0), (230, 326, 0)])
    aspect = .27+.19*_ease(f, 150, 180)
    u = np.arange(-360, 360, dtype=np.float32)
    v = (np.arange(410, H, dtype=np.float32)[:, None]-870)/aspect
    r = np.sqrt(u*u+v*v) + 2.4*grain
    inside = np.clip((radius+64-r)/116, 0, 1)
    ring = np.exp(-((r-radius)/22)**2)
    hot = np.exp(-((r-radius)/4)**2)
    glow = inside*(.84+.045*grain)
    spill = np.exp(-(r/(radius*1.13))**2)
    fade = 1-.86*_ease(f, 194, 223)
    paint = _color(glow+spill, (6, 32, 43))+_color(ring*fade, (32, 84, 146))
    paint += _color(hot*fade, (96, 147, 137))
    paint += _color(peak*spill, (97, 137, 175))
    im[410:] = _byte(im[410:]+paint*arrive)
    if 169 < f < 216:
        _bloom(im, 360, 774, 360, 266, np.float32([47, 96, 145])*peak)


def _serve(im, full, f):
    # 从光里端下来，不变焦。先托出一层薄胎透光，再落座压暗桌面。
    lift = _track(f, [(191, 116, 0), (202, 89, -4), (DOWN, 0, -15)])
    if f > DOWN:
        lift = _track(f, [(DOWN, 0, 4), (212, 4, 0), (215, 0, 0)])
    take = _ease(f, 191, 203)
    solid = _ease(f, 195, 207)
    x = np.arange(-360, 360, dtype=np.float32)
    y = np.arange(-254, 326, dtype=np.float32)[:, None]
    shade = .58*np.exp(-(x/224)**2-((y+11)/67)**2)
    contact = .81*np.exp(-(x/140)**2-((y+3)/22)**2)
    shadow = (1-shade*take*(1-lift/194))*(1-contact*take*(1-lift/116))
    im[700:] = _byte(im[700:]*shadow[..., None])
    top = round(540-lift)
    sub = im[top:top+460, 40:680]
    bowl = full[..., :3]*np.float32(solid) + np.float32([125, 227, 255])*(1-solid)
    rise = (np.arange(460, dtype=np.float32)[:, None, None]-460)/190
    mask = np.clip(rise+(f-191)*.29, 0, 1)
    alpha = full[..., 3:]*(mask*mask*(3-2*mask)/255)
    sub[:] = _byte(sub+(bowl-sub)*alpha)
    if f > 201:
        # 两缕白汽在余光里消散，根部不横穿饭面。
        steam = np.zeros((240, 180), np.uint8)
        for i in (0, 1):
            u = np.linspace(0, 1, 96)
            v = (f-200)*.109+i*2.74-7*u
            width = (2+7*u)*(1.1+.46*np.cos(9*u+.13*f))
            xx = 76+i*31-23*u+15*np.sin(v)*(u+.21)
            yy = 230-u*191
            _poly(steam, np.c_[np.r_[xx-width, (xx+width)[::-1]], np.r_[yy, yy[::-1]]], 161)
        a = cv2.GaussianBlur(steam, (27, 27), 6)*np.sin(np.arange(240)*pi/240)[:, None]
        a = cv2.resize(a.astype(np.float32), (328, 441))
        cv2.add(im[215:656, 196:524], _byte(_color(a*_ease(f, 201, 223), (.28, .31, .35))),
                im[215:656, 196:524])


def build(table, empty, full):
    room = _room()
    rng = np.random.default_rng(150)
    grain = _grain(rng, H-410, W, 531, 127)+.59*_grain(rng, H-410, W, 314, 21)
    dim = _byte(table*np.float32([.67, .43, .32])+np.float32([23, 13, 6]))
    vin = np.linspace(-1, 1, W, dtype=np.float32)**2 + np.linspace(-1, 1, H, dtype=np.float32)[:, None]**2
    ink = np.repeat((1-.16*vin)[..., None], 3, axis=2)

    def frame(t):
        f = t*30
        p = _pose(f)
        im = _back(f, p, room, table, dim)
        if f > SNAP and f < 184:
            _surge(im, f, grain)
        if f > 150:
            _pool(im, f, grain)
        if f < 177:
            _pull(im, f, p)
        if f < 181:
            lit = _ease(f, 145, 181)
            cv2.multiply(im, ink*(1-lit)+lit, im, dtype=cv2.CV_8U)
        if f <= SNAP:
            _sun(im, f, p, grain)
        if f > 191:
            _serve(im, full, f)
        return im

    return frame


def foley(m):
    from foley import TIP, KNOCK, STICK, RUB, BODY
    m.air(0., 8.92, -39, (108, 626), -.4, flutter=1.8)
    m.air(.18, 1.76, -25, (192, 1350), (-.54, .24), .74)
    m.cut(RUB, 48/30, -24, .84, .24)
    for tick in (37, 67, 97):
        m.cut(TIP, tick/30, -34 if tick == 37 else -30, .74, .58)
    m.air(2.04, 2.05, -21, (191, 1985), (.23, -.10), .87, flutter=17)
    m.cut(BODY, HIT/30, -16, .76)
    m.cut(RUB, 4.39, -22, .53)
    m.cut(STICK, SNAP/30, -10, 1.14)
    m.cut(KNOCK, (SNAP+2)/30, -12, .86)
    m.air(4.69, .51, -19, (450, 2850), (.15, -.16), .24)
    for pan in (-.83, .83):
        m.air(4.81, 1.51, -20, (88, 740), (0., pan), .23)
    m.air(5.93, 1.08, -25, (308, 1170), (-.24, .08), .61)
    m.cut(BODY, DOWN/30, -16, .7)
    m.china(DOWN/30, -13, size=1.36, ring=.14)
