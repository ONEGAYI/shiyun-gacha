"""《穿柳泊席》：从窗台跟到水面。时间、投影均取绝对值，允许乱序采样。"""
from functools import cache
from math import cos, exp, pi, sin
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

if __package__:
    from .studio import shade
else:
    from studio import shade


W, H = 540, 1200
T = 5.8
RAD = pi / 180
X = np.arange(W, dtype=np.float32)[None, :]
Y = np.arange(H, dtype=np.float32)[:, None]


def ramp(a, b, t):
    u = min(1., max(0., (t-a)/(b-a)))
    return u*u*(3-2*u)


def track(t, points):
    """有速度的关键帧；进弯时跟焦继续后撤，不在每个弯心停一次。"""
    p = np.array(points, float)
    i = np.searchsorted(p[:, 0], t)
    if i == 0 or i == len(p):
        return p[0 if not i else -1, 1:]
    a, b, c, d = p[max(i-2, 0)], p[i-1], p[i], p[min(i+1, len(p)-1)]
    dt = c[0]-b[0]
    u = (t-b[0])/dt
    v = (c-a) * (dt/(c[0]-a[0]))
    w = (d-b) * (dt/(d[0]-b[0]))
    return (b+(c-b)*u*u*(3-2*u)+u*(1-u)*((1-u)*v-u*w))[1:]


def turn(yaw=0., pitch=0., roll=0.):
    a, b, c = yaw*RAD, pitch*RAD, roll*RAD
    return np.array([[cos(c), sin(c), 0], [-sin(c), cos(c), 0], [0, 0, 1]]) @ \
        np.array([[1, 0, 0], [0, cos(b), sin(b)], [0, -sin(b), cos(b)]]) @ \
        np.array([[cos(a), 0, -sin(a)], [0, 1, 0], [sin(a), 0, cos(a)]])


def xyz(x, y, z):
    return np.stack(np.broadcast_arrays(x, y, z), axis=-1)


def hue(bright, color):
    return np.asarray(bright)[..., None] * np.asarray(color, np.float32)


def unit(p):
    return p / np.maximum(np.linalg.norm(p, axis=-1, keepdims=True), 1e-8)


class Mesh:
    """按横截面放样；顶点用船体坐标，+Y 向上，+Z 指向船头。"""
    def __init__(self):
        self.points, self.faces, self.rgb = [], [], []
        self.n = 0

    def cloth(self, p, colour):
        rows, cols = p.shape[:2]
        seq = np.arange(rows*cols, dtype=np.int32).reshape(rows, cols)
        start = seq[:-1, :-1, None] + self.n
        offsets = np.array([0, 1, cols, 1, cols+1, cols], np.int32)
        self.faces.append((start + offsets).reshape(-1, 3))
        self.points.append(p.reshape(-1, 3))
        self.rgb.append(np.broadcast_to(colour, p.shape).reshape(-1, 3))
        self.n += rows*cols

    def wire(self, path, radius, colour, sides=7):
        tangent = unit(np.gradient(path, axis=0))
        axis = np.eye(3)[np.argmin(np.abs(tangent).max(0))]
        x = unit(np.cross(tangent, axis))
        y = np.cross(tangent, x)
        a = np.linspace(0, 2*pi, sides+1)[None, :, None]
        n = x[:, None]*np.cos(a)+y[:, None]*np.sin(a)
        key = np.maximum(0, n @ [-.45, .73, .50])
        light = hue(.53+.55*key, colour)+hue(key**9, [91, 82, 64])
        self.cloth(path[:, None]+radius*n, light)

    def bead(self, center, scale, color):
        a, b = np.mgrid[-pi/2:pi/2:10j, 0:2*pi:15j]
        n = xyz(np.cos(b)*np.cos(a), np.sin(a), np.sin(b)*np.cos(a))
        key = np.clip(n @ [-.51, .79, .34], 0, 1)
        glint = np.clip(n @ [-.37, .58, .72], 0, 1)**12
        self.cloth(center+n*scale, hue(.42+.78*key, color)+hue(glint, [187, 180, 148]))

    def finish(self):
        return tuple(np.concatenate(x) for x in (self.points, self.faces, self.rgb))


GOLD = [247, 179, 73]
RED = [188, 38, 16]


def keel(a, height):
    # 漆舫水线收窄，艏艉上翘；金线与舷钉沿同一条船壳曲面。
    depth = np.cos(a)
    keel_y = 90+74*depth**6
    width = 144*np.sin(a)*(1-.41*depth**2)
    return xyz(width*(.80+.2*height), keel_y*height, depth*(246+58*height))


def rim(a, height):
    return xyz(np.sin(a)*146, 96+height, np.cos(a)*157)


@cache
def hull():
    m = Mesh()
    a = np.linspace(0., 2*pi, 177)
    h = np.linspace(0., 1., 70)[:, None]
    caulk = (.90+.07*np.sin(99*h+np.cos(9*a+17*h))+.03*np.sin(139*h-18*a))
    key = np.clip(.52-.42*np.sin(a)+.15*np.cos(a), .15, 1)
    gloss = np.exp(-((h-.61-.17*np.sin(a*3))/.047)**2)
    m.cloth(keel(a, h), [28, 14, 20]+hue(h**.65*caulk*key, [155, 28, 11])
            +hue(gloss*key, [57, 30, 22])+hue((1-h)**6, [6, 42, 37]))
    for z, radius, color in [(1, 11, [93, 28, 13]), (1.03, 4, GOLD),
                             (.90, 2, GOLD), (.32, 3, RED), (.27, 1.6, GOLD)]:
        m.wire(keel(a, z), radius, color)
    cover = np.array([[0], [1]])
    m.cloth(keel(a, 1)[None, :]*xyz(cover, 1, cover), [74, 29, 16])
    for s in [-1, 1]:
        for b in np.linspace(.12, pi-.12, 17):
            pin = keel(b*s, .78)
            m.bead(pin, 3.5, GOLD)
        # 回卷的水纹金嵌线。
        for b in np.arange(.08, pi-.16, .325):
            v = np.linspace(0, 1, 32)
            m.wire(keel((v*.32+b)*s, .53+.112*np.sin(2*pi*v)), 1.5, GOLD, 5)
            m.wire(keel((b+.095+v*.054*np.cos(9*v))*s,
                        .52+v*.10*np.sin(9*v)), 1.3, GOLD, 5)
    # 罩底竹屉、红绳和密编篾条。空舟也有实心托面。
    h = np.linspace(0., 1., 14)[:, None]
    m.cloth(rim(a, 51*h), hue((.82+.08*np.cos(a*77)+.09*np.sin(h*16))*key, [246, 166, 70]))
    for y, r, color in [(0, 8, RED), (11, 3, GOLD), (40, 4, RED), (51, 5, GOLD)]:
        m.wire(rim(a, y), r, color)
    m.cloth(rim(a, 51)[None, :]*xyz(h, 0*h+1, h), hue(.59+.07*np.cos(h*99), [154, 59, 21]))
    # 翘首横梁系着金环和挂牌。
    z = np.linspace(277, 343, 25)
    m.wire(xyz(0, 157+.011*(z-277)**2, z), 9, [127, 28, 14])
    m.wire(xyz(0, 166+.011*(z-277)**2, z), 2.5, GOLD)
    m.bead([0, 205, 343], 13, GOLD)
    return m.finish()


@cache
def tally():
    m = Mesh()
    m.wire(xyz(0, np.array([0, -30]), 0), 3.5, RED)
    a = np.linspace(0, 2*pi, 49)
    corner = lambda c: np.sign(c)*abs(c)**.29
    x, y = 23*corner(np.sin(a)), -62+37*corner(np.cos(a))
    d = np.linspace(-5, 5, 5)[:, None]
    m.cloth(xyz(x, y, d), [135, 68, 17])
    r = np.linspace(0, 1, 40)[:, None]
    m.cloth(xyz(x*r, (y+62)*r-62, 5), hue(.95+.046*np.cos(x*r*1.6+y*.016),
                                             [255, 198, 102]))
    m.wire(xyz(x*.88, (y+62)*.92-62, 5), 1.2, [151, 59, 24])
    # 五瓣朱梅，替代会提前泄露菜名的正文字牌。
    for k in range(5):
        b = 2*pi*k/5
        m.bead([9*sin(b), -62+9*cos(b), 5], [5.7, 6, 2], RED)
    m.bead([0, -62, 6], [4, 4, 3], GOLD)
    m.bead([0, -28, 5], 5, RED)
    m.bead([0, -102, 0], 7, RED)
    return m.finish()


def lotus(r, a):
    # 脉间下垂、叶沿反卷；叶柄在中心略陷处弯出来。
    fold = np.sin(8*a+.8*r)+.32*np.sin(17*a+2*r)
    edge = r*(1+.052*r*np.sin(5*a)+.022*r*np.sin(9*a))
    y = 313-172*r**1.74+13*r**1.5*fold+20*r**7*np.sin(4*a+.75)-18*np.exp(-100*r*r)
    return xyz(179*edge*np.sin(a), y, 190*edge*np.cos(a))


@cache
def hood():
    m = Mesh()
    r, a = np.mgrid[.0:1.:100j, .0:2*pi:345j]
    p = lotus(r, a)
    n = unit(np.cross(np.gradient(p, axis=0), np.gradient(p, axis=1)))
    vein = a*16 + .9*r
    key = np.clip(n @ [-.62, .77, -.10], 0, 1)
    lit = np.clip(.44+key*.48-.42*r*r-.13*np.sin(a+1), 0, 1)
    rib = np.exp(-60*(1-np.cos(vein)))
    branches = np.maximum(0., np.cos(112*r+2.5*np.abs(np.sin(.5*vein))+np.sin(2*a)))**11
    grain = np.random.default_rng(33).normal(0, 1, r.shape)
    shimmer = lit+.10*rib+.073*branches+.026*grain
    color = [7, 71, 45]+hue(shimmer, [86, 147, 4])+hue(shimmer**3, [135, 29, 7])
    m.cloth(p, color)
    m.wire(p[-1], 1.7, [223, 225, 99])
    rr = np.linspace(0, 1, 52)
    for b in np.arange(16)*pi/8:
        path = lotus(rr, b-.9*rr/16)
        m.wire(path+[0, .7, 0], 1.07, [224, 234, 101], 5)
        m.wire(path-[0, 4, 0], 2.7, [208, 165, 83], 5)
    m.wire(xyz(42*rr**2, 294+64*np.sin(rr*2.1), -6*rr), 6, [141, 181, 36])
    for u, v, radius in [(0., 0., 10), (.57, -.63, 7), (.62, -.60, 3),
                         (.9, .5, 6), (.8, 1.5, 4), (.7, 2., 6), (.83, -1.6, 4)]:
        m.bead(lotus(u, v)+[0, radius*.42, 0], radius, [213, 244, 145])
    return m.finish()


class Ferry:
    def __init__(self, t):
        # 水线中心、焦距比、船头朝向、侧倾。横刹时重心向岸继续走，艏已转过九十度。
        self.x, self.y, self.scale, self.yaw, bank = track(t, [
            (1.17, 117, 524, .023, 15, 1), (1.65, 188, 595, .18, 25, -5),
            (2.18, 309, 666, .43, 20, -6), (2.50, 340, 698, .56, -9, 4),
            (3.00, 226, 721, .65, -26, 8), (3.27, 199, 723, .68, -4, 1),
            (3.78, 297, 747, .78, 24, -8), (4.09, 344, 764, .83, 8, -3),
            (4.48, 283, 791, .88, -22, 7), (4.80, 203, 834, .93, -9, 3),
            (5.06, 207, 868, .835, 42, -11), (5.34, 251, 907, .735, 98, -5),
            (5.54, 226, 899, .72, 83, 5), (5.78, 275, 966, .76, 78, -2),
            (6.31, 269, 1080, .50, 70, 1), (6.87, 258, 1085, .44, 68, 0),
            (7.94, 245, 1078, .42, 65, 0), (8.37, 229, 1086, .41, 72, 6),
            (8.75, 150, 1074, .36, 100, -2), (9.43, -135, 1011, .25, 137, 0)])
        self.t = t
        lag = max(0, t-5.34)
        spring = exp(-lag*4.7)*sin(lag*19)
        self.camera = turn(pitch=11+6*sin(3*t)+18*ramp(4.48, 6.3, t))
        self.rot = turn(self.yaw, 1.65*sin(t*12)+4.5*spring, bank+1.2*sin(7*t))
        self.heave = 6*sin(t*13)+10*spring
        self.helm = turn(self.yaw)
        self.pieces = self.cargo()

    def cargo(self):
        t = self.t
        # 竹牌的悬点随船；牌绕环摆，惯性落后船身，短穗再慢一拍。
        phase = pi*np.interp(t, [1.40, 2.05, 2.68, 3.20, 3.62, 3.96, 4.24, 4.51, 4.78, 5.03],
                             np.arange(10))
        elapsed = max(t-5.03, 0)
        swing = 23*sin(phase)*min(1, self.scale*2) - 58*sin(9*elapsed)*exp(-1.9*elapsed)
        post = np.array([0, 205, 343])
        pivot = turn(-self.yaw*.63, 8*sin(phase+.3), swing)
        v, f, c = hull()
        parts = [(v @ self.rot, f, c)]
        drop = pivot @ self.rot
        v, f, c = tally()
        parts.append((v @ drop+post @ self.rot, f, c))
        tail = Mesh()
        u = np.linspace(0, 1, 12)
        for offset in range(-3, 4):
            tail.wire(xyz(u*(offset*3+20*np.sin(phase-u*2)), -102-u*36, u*8),
                      1.65, [225, 42+4*offset, 13], 5)
        v, f, c = tail.finish()
        parts.append((v @ drop+post @ self.rot, f, c))
        if t < T:
            v, f, c = hood()
            lean = 3*sin(t*12-.8)+14*sin(10*elapsed)*exp(-2.*elapsed)
            parts.append(((v-[0, 149, 0]) @ turn(roll=lean*.25) @ self.rot
                          +[0, 149, 0] @ self.rot+[lean, 0, 0], f, c))
        return parts

    def project(self, p):
        view = p @ self.camera
        z = 1 / (1-view[..., 2]*self.scale/1080)
        return xyz(self.x+view[..., 0]*z*self.scale, self.y-view[..., 1]*z*self.scale, z)

    def pixels(self, mirror=False):
        groups = []
        offset = 0
        for v, f, c in self.pieces:
            p = v+[0, self.heave, 0]
            if mirror:
                p[:, 1] *= -1
            groups.append((self.project(p), f+offset, c))
            offset += len(p)
        return raster(*(np.concatenate(a) for a in zip(*groups)), aa=1 if mirror else 2)


def raster(points, faces, colors, aa=2):
    # 与主盘共用透视校正和 Z 测试；只在可见包围盒超采样，输出预乘像素。
    layer = np.zeros((H, W, 4), np.uint8)
    x, y = np.maximum(0, np.floor(points[:, :2].min(0)-1)).astype(int)
    r, b = np.minimum([W, H], np.ceil(points[:, :2].max(0)+2)).astype(int)
    if r <= x or b <= y:
        return layer
    points[:, :2] = (points[:, :2]-[x, y])*aa
    top = np.zeros(((b-y)*aa, (r-x)*aa, 4), np.uint8)
    shade(points.astype(np.float32), faces, colors.astype(np.float32),
          np.zeros((1, 1, 3), np.uint8), False, top)
    layer[y:b, x:r] = cv2.resize(top, (r-x, b-y), interpolation=cv2.INTER_AREA)
    return layer


def over(bg, fg, alpha=1.):
    a = np.float32(alpha)
    return np.uint8(np.minimum(255, bg*(1-fg[..., 3:4]*(a/255.))+fg[..., :3]*a))


def launch(im, t):
    # 水幕后，镜头向上越过竹屉，掀起的盖子翻过来，露出米黄色的竹骨。
    u = ramp(5.919, 6.35, t)
    v, f, c = hood()
    pts = (v-[0, 230, 0]) @ turn(71+93*u, 28-189*u, -67*u)
    z = 1/(1-pts[:, 2]/1080)
    k = z*(1.17+.52*sin(pi*u))
    points = xyz(269+96*sin(u*4)+pts[:, 0]*k, 602-990*u-pts[:, 1]*k, z)
    return over(im, raster(points, f, c))


@cache
def scenery():
    # 与首页共用午景原画；以远处河湾为消失点，另投影两侧水际线。
    with Image.open(Path(__file__).resolve().parents[2]/"art/illustrations/horizons.png") as art:
        return np.array(art.crop((727, 3, 1445, 721)).convert("RGB"))


@cache
def slopes():
    rng = np.random.default_rng(614)
    surf = np.zeros((1024, 1024, 2), np.float32)
    for nx, ny, weight in ((16, 80, .5), (39, 192, .37), (96, 370, .17), (256, 512, .08)):
        tex = rng.standard_normal((ny, nx, 2), dtype=np.float32)
        surf += weight*cv2.resize(tex, (1024, 1024), interpolation=cv2.INTER_CUBIC)
    return surf


def sample(tex, x, y, border=cv2.BORDER_REFLECT_101):
    u, v = np.broadcast_arrays(x, y)
    return cv2.remap(tex, u.astype(np.float32, copy=False), v.astype(np.float32, copy=False),
                     cv2.INTER_LINEAR, borderMode=border)


def river(t, studio):
    up = ramp(.11, .97, t)
    pan, tilt, zoom = -270*up, 994*up, 1+.75*up
    base = studio.base(t, pan=pan, tilt=tilt, zoom=zoom) if up < 1 else None
    if t <= .24:
        return np.asarray(base)
    # 先对准母景相机的原图坐标，再独立拉焦：桌面从下边退出取景框。
    ax = 270+pan*.26+(119*1010/718-505)*(1+(zoom-1)*.29)
    ay = 285+tilt*.32+(463*1010/718-490)*(1+(zoom-1)*.29)
    past = ramp(.40, 1.21, t)
    tx, ty, zoom0 = track(t, [
        (.38, -29, 465, 1.35), (1.20, 119, 480, 1.24), (2.22, 155, 452, 1.29),
        (3.03, 115, 482, 1.2), (3.97, 152, 460, 1.16), (4.82, 105, 435, 1.10),
        (5.44, 158, 381, 1.16), (T, 218, 299, 1.3)])
    vx, vy = ax+(tx-ax)*past, ay+(ty-ay)*past
    mag = (1+(zoom-1)*.29)*(1010/718)*(1-past)+past*zoom0
    # 岸上建筑沿运河纵深消失：近处墙根横移快于河湾，山与天只跟随远焦。
    x = np.float32(X-vx)
    depth = np.float32(Y-vy)
    slope = (.00051-.00029*(t-1.6))*past
    z = (1/(1+np.maximum(0, x)*slope)).astype(np.float32)
    sx = 119+np.minimum(0, x)/max(mag, vx/117.)+np.maximum(0, x)/mag*z
    sy = 463+depth/mag*(1+(z-1)*.58)
    bank = np.interp(sx, [0, 70, 165, 259, 320, 468, 584, 716],
                     [553, 481, 478, 481, 491, 513, 532, 550]).astype(np.float32)
    ground = sample(scenery(), sx, sy)
    start = max(0, int(vy))
    wet = np.maximum(0, sy[start:]-bank).astype(np.float32)
    # 水平面的逆投影。倒飞时，水纹向远处消失；细碎波和长涌分开移动。
    dist = (235/(76+depth[start:])).astype(np.float32)
    q = sample(slopes(), x*dist+29*t, 535*dist-194*t+4*np.sin(.021*X+t))
    q += .54*sample(slopes(), x*dist*2+112*t, 880*dist-322*t-depth[start:]*1.22)
    swell, chop = q[..., 0], q[..., 1]
    bend = np.minimum(1, wet/69)
    dx, dy = (4+wet*.074)*swell*bend, (9+wet*.052)*chop*bend
    sky = sample(scenery(), sx+dx, bank-wet+dy)
    ry = bank+wet*(185/(185+wet))+.11*dy
    teal = sample(scenery(), sx+.53*dx, ry)
    water = cv2.addWeighted(teal, .59, sky, .38, 0).astype(np.float32)
    # 深水趋于饱和的青绿；晴窗里细小的碎金并非漂浮粒子。
    water += hue(np.minimum(1, wet/150), [-29, 10, 0])
    water += hue(chop, [19, 31, 26])
    lane = np.exp(-((x-17+dx)/(18+.19*wet))**2)
    gold = np.clip((swell+lane*.81-1.46)*2.6, 0, 1)
    water += hue(gold+.12*lane, [255, 217, 134])
    mix = (np.clip(wet/6, 0, 1)*past)[..., None]
    ground[start:] = np.clip(ground[start:]*(1-mix)+water*mix, 0, 255)
    # 低空贴水时合焦在船，前后各退一档。
    blur = (1-past)*(3.1+1.5*up)+past*(.35+.87*ramp(1.8, 4., t))
    ground = cv2.GaussianBlur(ground, (0, 0), blur)
    if base is not None:
        edge = round(700+tilt*.82-151*zoom)-4
        old = np.asarray(base)
        ground[:edge] = cv2.addWeighted(old[:edge], 1-ramp(.24, .40, t),
                                        ground[:edge], ramp(.24, .40, t), 0)
        ground[edge:] = old[edge:]
    return ground


def reflected(im, boat):
    # 几何绕水面镜像后重新做消隐，再让波斜率打碎色带；近船处留接触暗部。
    t, x, y, s = boat.t, boat.x, boat.y, boat.scale
    start = max(0, round(y-180*s))
    v = Y[start:]-y
    dx = (1+np.abs(v)*.105).astype(np.float32)
    n = sample(slopes(), X*.88+42*t, v*2.2-132*t)
    ref = sample(boat.pixels(True), X+dx*n[..., 0], Y[start:]+dx*n[..., 1], cv2.BORDER_CONSTANT)
    yr = (.92-.48*ramp(5.6, 6.3, t))*(1-.47*np.clip(v/(380*s), 0, 1))
    yr = np.float32(yr[..., None])
    dest = im[start:]
    ref[..., :3] = np.minimum(255, ref[..., :3]*np.float32([.78, .91, .85])
                              +ref[..., 3:4]*np.float32([0, .09, .078]))
    shadow = np.exp(-((X-x)/(235*s))**2-(v/(83*s))**2).astype(np.float32)
    dest[:] = dest*(1-.60*shadow[..., None])
    dest[:] = over(dest, ref, yr)


@cache
def seeds():
    return np.random.default_rng(197).random((9, 2304), dtype=np.float32)


def wake(im, boat):
    """两道从船头分开的白浪。用船壳处的切线起笔，离艉越远越保留入弯前的航向。"""
    s, t = boat.scale, boat.t
    froth = np.zeros_like(im)
    spray = np.zeros_like(im)
    for side in (-1, 1):
        a, b, c, d, e, _, g = seeds()[:7, ::side]
        u = (a+t*.93) % 1
        aft = u*1380.
        spread = 138*np.sqrt(np.clip(aft/202, 0, 1)) + aft*(.16+b**3*.23)
        z = 254-aft
        fade = np.maximum(0., 1-u**.5)
        x = side*spread*(.71+.43*c) + 47*np.sin(8*u)*u
        p = xyz(x, 0, z)
        wave = p @ boat.helm
        wave[:, 0] += u**2*964*sin(boat.yaw*RAD)
        pts = boat.project(wave)
        # 浪脊后面的碎泡沿两臂散开。
        sizes = np.rint(s*(2+9*e*g)*fade).astype(int)
        for (px, py), r in zip(np.rint(pts[:, :2]).astype(int), sizes):
            if r and -10 < px < W+10 and 0 <= py < H:
                cv2.ellipse(froth, (px, py), (r*2, r), side*9, 0, 360, (163, 221, 206), -1)
        for k in range(5):
            tail = np.linspace(.0, .98, 134)
            r = 1380*tail
            w = 138*np.sqrt(np.clip(r/202, 0, 1)) + r*(.12+.065*k)
            w += (3+13*tail)*np.sin(73*tail-19*t+k*4)+(k-2)*4
            edge = xyz(side*w, 6*np.sin(41*tail-21*t+k), 254-r) @ boat.helm
            edge[:, 0] += tail**2*964*sin(boat.yaw*RAD)
            path = np.int32(boat.project(edge)[:, :2])
            cv2.polylines(froth, [path], False, (204, 241, 222), max(1, round(s*3)), cv2.LINE_AA)
        # 小水珠是同一组抛物线，不按帧重抽；只有近舷几点越过船身。
        u = (c+t*(1.8+.64*d)) % 1
        run = u*365+a*90
        z = 260-run
        x = (110*np.minimum(1, np.sqrt(run/155))+(44+112*b)*u+12*g)*side
        arc = 4*u*(1-u)*(16+e**6*94+10*np.sin(19*t))
        xyz0 = xyz(x, arc, z) @ boat.helm
        pts = boat.project(xyz0)
        sizes = np.rint((1.3+g**5*4)*(1-u)*s).astype(int)
        for (px, py), r, front in zip(np.int32(pts[:, :2]), sizes, xyz0[:, 2]>72):
            if r and -6 < px < W+6 and 0 <= py < H:
                dest = spray if front else froth
                cv2.circle(dest, (px, py), r, (237, 255, 240), -1, cv2.LINE_AA)
    trace = .48-.25*ramp(4.89, 5.3, t)
    cv2.addWeighted(im, 1., cv2.GaussianBlur(froth, (0, 0), 6), .16, 0, dst=im)
    cv2.addWeighted(im, 1., froth, trace, 0, dst=im)
    fg = boat.pixels()
    im = over(im, fg)
    return cv2.addWeighted(im, 1., spray, .59, 0)


def blade(draw, x, y, angle, length, width, light):
    """一片柳叶，尖端沿弧线偏出去。"""
    ax, ay = cos(angle), sin(angle)
    def at(u, v):
        return (x+ax*length*u-ay*width*v, y+ay*length*u+ax*width*v)
    root, tip = at(0, 0), at(1, .84)
    spine = [root, at(.43, -.04), at(.75, .31), tip]
    a = 16+int(110*light)
    draw.polygon([root, at(.22, -.68), at(.46, -.91), at(.73, -.39), tip]+spine[::-1],
                 (a, 63+int(111*light), 23, 255))
    draw.polygon(spine+[at(.67, .67), at(.31, .88), at(.16, .57)],
                 (14+a//2, 70+int(61*light), 40, 255))
    draw.line(spine, fill=(109+a, 134+a//2, 48, 255), width=max(1, round(width*.102)))


def willow(im, t):
    # 柳条与淡远的岸线反向掠过；最后一枝先压上右舷，再被打向画外。
    for center, span, side, reach, blur in [
            (1.11, .46, -1, 310, 3.5), (2.04, .40, 1, 152, 3.1),
            (2.91, .43, -1, 104, 2.1), (3.68, .30, 1, 97, 4.3),
            (4.47, .46, 1, 139, 1.9)]:
        u = (t-center)/span
        if abs(u) >= 1:
            continue
        patch = Image.new("RGBA", (W, H))
        draw = ImageDraw.Draw(patch)
        rng = np.random.default_rng(round(center*100))
        stem = (1+side)*270 + side*(510*u*u-reach)
        for k in range(5):
            strand = []
            line = stem + side*(33*k+96*rng.random())
            low = 741+173*rng.random()-k*86+167*u
            for i in range(28):
                a = i/27
                x = line+side*(127*(1-a)**2-96*u*a+22*sin(6*a+12*t+k))
                y = -120+a*low
                strand.append((x, y))
                turn0 = pi*.5+(.21+.53*rng.random())*(-1)**i+.34*sin(5*a+6*t+k)-u*.32
                length = 62+61*rng.random()+21*u
                blade(draw, x, y, turn0, length, length*(.06+.062*rng.random()),
                      min(1., .38*rng.random()+.65*a))
            draw.line(strand, (85, 108, 30, 255), width=3)
        patch = patch.filter(ImageFilter.GaussianBlur(blur+3*abs(u)))
        im.paste(patch, (0, 0), patch)
    if 4.47 < t < 5.6:
        patch = Image.new("RGBA", im.size)
        draw = ImageDraw.Draw(patch)
        for i, (speed, loft) in enumerate(((384, 533), (537, 261), (241, 817), (719, 605))):
            u = t-4.47-i*.057
            if u > 0:
                blade(draw, 447-u*speed, 694+u*(u*773-loft),
                      3.3+u*(8+i), 62+27*u, 7, .92)
        patch = patch.filter(ImageFilter.GaussianBlur(1.2))
        im.paste(patch, (0, 0), patch)


def landing(im, studio, t):
    # 桌沿跟船的水线在同一高度相遇。露出的木纹取自实景母桌，再让水扇越过它。
    arrival = ramp(4.95, 5.34, t)
    edge = 1229-258*arrival+(X-270)*(.17-.13*arrival)
    top = int(np.floor(edge.min()))
    if top >= H:
        return
    table = studio.base(t, bowl=False, spoon=False, props=False)
    dist = Y[top:]-edge
    patch = sample(np.asarray(table), X, 547+dist*1.44)
    im[top:] = np.where(dist[..., None] >= 0, patch, im[top:])


def flight(t):
    lift = min(1., max(0., (t-4.86)/.90))**3.55
    fall = ramp(5.818, 6.119, t)
    return lift, fall


def crest(x, t, lift, fall):
    # 船尾从左向右甩开的弧。浪脊被撕成长短不一的薄片。
    dx = x-62-261*lift
    fray = 38*np.sin(dx*.032+12*t)+25*np.sin(dx*.071-t*7)+11*np.cos(.18*dx+t*21)
    return 873-1390*lift+2010*fall+.00224*dx**2+fray*min(1, 7*lift)


def fan(frame, t):
    lift, fall = flight(t)
    fx = ramp(4.94, 5.17, t)
    if fx == 0 or fall == 1:
        return frame
    lip = crest(X, t, lift, fall)
    foot = 922+lift*810+16*np.sin(.027*X-13*t)
    y0 = max(0, int(lip.min()-134))
    y1 = min(H, int(foot.max()+94))
    if y0 >= y1:
        return frame
    y = Y[y0:y1]
    # 以撞水点为极点，沿弧法线运送水膜纹理。掠镜最厚处只照见天与河，不透底。
    x = X-390
    angle = np.arctan2(x, 1500-y)
    radius = np.hypot(x, 1500-y)
    u = (radius-875*lift+545*fall-180*t).astype(np.float32)
    s = (angle*214+57*t+.02*u).astype(np.float32)
    a = sample(slopes(), .57*u, s)
    b = sample(slopes(), 1.15*u+16*a[..., 0], s*2.26+9*a[..., 1])
    warp = a[..., 0]*.86+.27*b[..., 0]
    tear = a[..., 1]+b[..., 1]*.41
    edge = np.minimum(y-lip, foot-y)
    wet = np.clip((edge+warp*32+5*tear)*.38, 0, 1).astype(np.float32)
    glaze = sample(scenery(), 230+X*.32+104*warp, 518+128*tear)
    shine = np.clip(1-np.abs(warp-.49)*6, 0, 1)
    stroke = np.exp(-np.abs(edge+warp*29)*.024)
    spray = np.clip((np.abs(tear)-.79)*3.1, 0, 1)
    glint = np.maximum(shine, spray)*(1+.54*stroke)
    glow = np.exp(-((X-355)/306)**2-((y-323)/438)**2)
    skin = glaze*.50+hue(.64+.13*tear, [67, 165, 193])+hue(.20+glow, [166, 87, 19])
    skin += hue(np.minimum(1., stroke+.79*glint), [234, 132, 66])
    skin += hue(shine**3+stroke**2, [131, 115, 126])
    # 水沫边线的色散。
    band = (np.hypot(X+96, y-917+210*lift)-829-262*(lift-fall-.7))/55
    rainbow = np.exp(-band**2)*.54
    skin += hue(rainbow, [106, 88, 91])*(1+np.cos(band[..., None]*2.4+np.float32([1, 3, 5])))
    wall = ramp(5.42, 5.71, t)*(1-ramp(5.86, 6.11, t))
    im = np.asarray(frame).copy()
    alpha = (wet*fx)[..., None]
    if wall < 1:
        refraction = sample(im, X+warp*21, y+29*tear)
        shimmer = np.clip(.19+.57*stroke+.50*glint+.10*warp, .11, 1)
        blend = (1-wall)*(1-shimmer)[..., None]
        skin = skin*(1-blend)+refraction*blend
    im[y0:y1] = np.clip(skin*alpha+im[y0:y1]*(1-alpha), 0, 255)
    # 从同一条浪脊抛出的水珠。弧外亮点有暗面与二次高光，不铺白雾。
    a, b, c, d, _, f = seeds()[:6, :870]
    xx = 540*a+(a-.5)*210*lift
    yy = crest(xx, t, lift, fall)-fx*(255*b**4+44*c-27)+fall*380*d
    radii = fx*(1.4+6*f**6)*(1-fall)
    for px, py, r in zip(np.int32(xx), np.int32(yy), np.int32(radii+.5)):
        if r > 0 and py < 940+lift*810 and -r < py < H+r and -r < px < W+r:
            if r >= 4:
                cv2.ellipse(im, (px, py), (r-1, r+1), 17, 0, 360, (122, 193, 189), -1, cv2.LINE_AA)
                cv2.ellipse(im, (px, py), (r-1, r+1), 17, 22, 132, (255, 246, 196), 2, cv2.LINE_AA)
            cv2.circle(im, (px-r//4, py-r//2), max(1, r//2), (255, 255, 239), -1, cv2.LINE_AA)
    return Image.fromarray(im)


def return_trip(im, boat):
    t = boat.t
    x, y, s = boat.x, boat.y, boat.scale
    reflected(im, boat)
    # 湿桌面溅开的尾波、空屉和留在船上的一片柳叶。
    rings = np.zeros_like(im)
    for i in range(4):
        u = (i/4+(t-T)*.67) % 1
        w = 246*s+168*u
        c = int((1-u)**1.8*90)
        cv2.ellipse(rings, (round(x+36*u), round(y)), (round(w), round(w*.29)), 4,
                    19+i*16, 190+i*32, (c, c, round(c*.7)), 1, cv2.LINE_AA)
    im = cv2.addWeighted(im, 1., rings, 1., 0)
    image = Image.fromarray(over(im, boat.pixels()))
    if t > 6.18:
        p = ramp(6.18, 7.66, t)
        sx, sy, _ = boat.project(np.array([-8, 164+boat.heave, 11]) @ boat.rot)
        ox = sx+(1-p)*(262+53*sin(p*11))
        oy = sy-(1-p)*53
        d = ImageDraw.Draw(image)
        blade(d, ox, oy, 2.91+(1-p)*10, 129*s, s*21, .92)
    return image


def render(t, studio):
    """返回 9.4 秒送餐镜头在绝对秒 t 的 RGB 帧，5.8 秒交给公用落盘。"""
    if t < T:
        im = river(t, studio)
        if t >= 1.17:
            boat = Ferry(t)
            reflected(im, boat)
            im = wake(im, boat)
            if 4.95 < t < 5.71:
                landing(im, studio, t)
        image = Image.fromarray(im)
        willow(image, t)
    else:
        image = studio.final(t-T)
        if t > 5.85:
            image = return_trip(np.array(image), Ferry(t))
            if t < 6.35:
                image = Image.fromarray(launch(np.asarray(image), t))
    return fan(image, t)
