"""《瓷匙捞日》：桌面坐标排戏，摄影机跟拍。t 为绝对秒，F195 在浪里换底。"""
from bisect import bisect_right
from functools import lru_cache
from math import cos, sin, radians, pi

import cv2
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

REVEAL = 6.5


def _ease(a, b, t):
    u = min(1., max(0., (t-a)/(b-a)))
    return u*u*(3.-2.*u)


def _curve(t, keys):
    """逐轴单调三次插值。滑行过点不停；瞬时反向、停顿和静止端点不用手配切线。"""
    if t <= keys[0][0]:
        return keys[0][1:]
    if t >= keys[-1][0]:
        return keys[-1][1:]
    i = bisect_right(keys, (t, float("inf")))-1
    a, b = keys[i:i+2]
    dt = b[0]-a[0]
    u = (t-a[0])/dt
    f = u*u*(3-2*u)

    def tangent(k, j):
        if k == 0 or k == len(keys)-1:
            return 0.
        p, q, r = keys[k-1:k+2]
        left = (q[j]-p[j])/(q[0]-p[0])
        right = (r[j]-q[j])/(r[0]-q[0])
        return 2*left*right/(left+right) if left*right > 0 else 0.

    return tuple(a[j]+(b[j]-a[j])*f + dt*u*(1-u)*(
        tangent(i, j)*(1-u)-tangent(i+1, j)*u) for j in range(1, len(a)))


# 时间、取景中心（桌面空间）、倍率、离焦。视线先走，瓷匙下一拍才追上来。
_CAMERA = [
    (.20, 270, 700, 1., 0.),
    (.80, 231, 655, 1.10, .15),
    (1.30, 188, 823, 1.28, .20),
    (1.98, 312, 901, 1.52, .55),
    (2.39, 325, 910, 1.62, .58),
    (2.95, 196, 954, 1.67, 0.),
    (3.40, 193, 963, 1.78, 0.),
    (3.91, 236, 942, 1.74, .26),
    (4.21, 273, 932, 1.72, .40),
    (4.52, 293, 937, 1.97, 1.30),
    (4.65, 308, 958, 2.08, 1.65),
    (5.24, 310, 906, 2.79, 5.20),
    (5.60, 302, 843, 2.53, 8.20),
    (5.97, 291, 838, 2.05, 9.20),
    (6.33, 270, 892, 1.86, 7.80),
    (6.50, 270, 929, 2.10, 1.80),
]

# 时间、匙心 x y、柄向、俯角、侧滚、离桌。瓷腹贴桌，改变的是整个刚体而非贴图比例。
_SPOON = [
    (1.84, 417, 910, -55, 42, 0, 0),
    (1.92, 416, 908, -59, 39, -3, 2),
    (1.99, 417, 910, -53, 43, 2, 0),
    (2.12, 406, 903, -78, 30, 11, 6),
    (2.22, 404, 908, -72, 35, 6, 0),
    (2.39, 428, 911, -51, 28, -14, 2),
    (2.54, 365, 920, -27, 34, -9, 29),
    (2.72, 271, 956, -9, 40, 6, 12),
    (2.83, 229, 977, 10, 40, 20, 0),
    (2.86, 244, 1005, 26, 35, 25, 9),
    (2.92, 228, 1041, 56, 33, 27, 7),
    (2.98, 189, 1061, 94, 35, 13, 2),
    (3.13, 140, 1071, 143, 46, -12, 0),
    (3.22, 143, 1069, 124, 40, 8, 0),
    (3.33, 143, 1069, 134, 42, -2, 0),
    (3.43, 143, 1069, 131, 42, 0, 0),
    (3.62, 143, 1069, 131, 42, 0, 0),
    (3.83, 161, 1058, 97, 30, 28, 10),
    (4.01, 197, 1059, 118, 37, 20, 2),
    (4.19, 212, 1061, 139, 31, -8, 1),
    (4.35, 254, 997, 156, 34, -13, 17),
    (4.47, 297, 922, 178, 62, -7, 19),
    (4.60, 321, 976, 204, 48, 9, 0),
    (4.72, 326, 948, 213, 60, 1, 22),
    (4.81, 327, 955, 217, 58, -3, 15),
    (4.96, 324, 900, 247, 64, 6, 68),
    (5.05, 324, 911, 234, 56, -4, 57),
    (5.16, 326, 880, 256, 63, 4, 88),
    (5.32, 323, 905, 245, 55, -7, 65),
    (5.61, 322, 720, 285, 56, -5, 250),
    (5.76, 330, 695, 316, 60, 5, 275),
    (5.97, 335, 721, 325, 39, 31, 249),
    (6.17, 341, 734, 313, 19, 45, 236),
    (6.37, 382, 768, 299, 26, 26, 202),
    (6.50, 407, 823, 295, 32, 6, 147),
]

# 时间、鱼身中点、鱼吻朝向、相对体幅。鱼不与瓷匙共用缓动：两次急反身都先于匙头。
_FISH = [
    (.26, 204, 480, 193, .25),
    (.59, 162, 459, 211, .52),
    (.84, 87, 365, 154, .82),
    (1.05, 50, 554, 85, .92),
    (1.25, 75, 842, 61, .95),
    (1.42, 118, 927, 58, .92),
    (1.54, 171, 999, 21, .92),
    (1.61, 211, 1015, -9, 1.),
    (1.71, 261, 969, -39, 1.),
    (1.84, 306, 925, -16, 1.03),
    (2.07, 332, 918, -2, 1.06),
    (2.21, 340, 934, 109, 1.),
    (2.37, 314, 966, 183, 1.03),
    (2.55, 282, 957, 190, 1.),
    (2.68, 201, 940, 207, 1.),
    (2.77, 157, 883, 253, .95),
    (2.91, 181, 833, 342, .92),
    (3.13, 229, 825, 362, .94),
    (3.58, 232, 824, 355, .94),
    (3.85, 286, 844, 375, .98),
    (4.06, 347, 876, 396, 1.),
    (4.23, 373, 914, 452, 1.03),
    (4.36, 349, 930, 536, 1.),
    (4.47, 299, 916, 549, .82),
    (4.59, 320, 966, 577, .20),
]


def _on_table(camera, x, y):
    cx, cy, z, _ = camera
    return 270+(x-cx)*z, 700+(y-cy)*z


@lru_cache(maxsize=1)
def _willow(studio):
    """母景原画的柳梢同时投在漆面和被捞起的正午里。天偏蓝，叶偏绿。"""
    _, g, b = studio.horizon(0.).crop((0, 0, 300, 316)).split()
    return np.asarray(ImageChops.subtract(g, b, scale=.29).filter(ImageFilter.GaussianBlur(2)))


def _shade(im, cam, t, studio):
    x, y = _on_table(cam, 120, 694)
    z = cam[2]
    # 斜投到桌面，枝梢的影子比枝根多摇半寸。
    offset = 20*sin(3.1*t)
    matrix = np.float32([[1.12*z, (.28+.05*sin(2*t))*z, x+offset],
                         [.088*z, .57*z, y+offset*.3]])
    mask = cv2.warpAffine(_willow(studio), matrix, im.size)
    k = _ease(.33, 1.08, t)*_ease(4.62, 4.09, t)
    im.paste((3, 29, 33), (0, 0, *im.size), Image.fromarray(mask).point(lambda v: v*.55*k))
    _glow(im, *_on_table(cam, 215, 817), 154*z, 84*z, (3, 24, 36), 195*k)


def _glow(im, x, y, rx, ry, color, power):
    """椭圆高光，只访问包围盒。"""
    if power <= 0 or min(rx, ry) < 1:
        return
    x0, y0 = int(x-rx), int(y-ry)
    u = (np.arange(round(rx*2), dtype=np.float32)+x0-x)/rx
    v = (np.arange(round(ry*2), dtype=np.float32)+y0-y)/ry
    alpha = np.maximum(0., 1-u*u-v[:, None]**2)**3
    im.paste(color, (x0, y0, x0+u.size, y0+v.size),
             Image.fromarray((alpha*power).astype(np.uint8)))


def _caustic(u, v, t):
    """两束相交波面；鱼鳞、匙中光、瀑布使用同一组流动焦线。"""
    a = np.sin(u+np.sin(v*.83+t*2.1)*1.45+t*3.2)
    b = np.sin(v*1.28+np.sin(u*.84-t*2.7)+a*.65)
    return 1./(1.+28*(a+b*.84)**2)


def _fleck(im, x, y, radius):
    if radius < 1:
        return
    _glow(im, x, y, radius*2.7, radius*2.7, (255, 186, 26), 98)
    _glow(im, x, y, radius*2.7, radius*.22, (255, 254, 206), 228)
    _glow(im, x, y, radius*.26, radius*1.7, (255, 255, 229), 250)


def _koi(t, scale, angle):
    """俯视金鱼。尾根、两叶长尾与胸鳍不同相，光纹随背脊传导。"""
    # 在自己的小画布上超采样。鱼头朝右，所有画笔随同一条弯曲的脊线游动。
    phase = 17*t + 1.2*sin(t*6)
    beat = (1-.68*_ease(2.85, 3.22, t)*_ease(3.83, 3.53, t))
    size = 144*3
    tile = Image.new("RGBA", (size, size))
    brush = ImageDraw.Draw(tile)
    a = radians(angle)
    c, s = cos(a), sin(a)

    def xy(x, y):
        lag = max(0, (24-x)/85)
        y += (1+16*lag**2)*sin(phase-x*.060)*beat
        return (216+3*(c*x-s*y), 216+3*(s*x+c*y))

    def line(points, col, width=1.):
        brush.line([xy(x, y) for x, y in points], fill=col,
                   width=round(width*3), joint="curve")

    def spot(x, y, r, col):
        u, v = xy(x, y)
        brush.ellipse((u-r*3, v-r*3, u+r*3, v+r*3), fill=col)

    def arc(p, q, r, end):
        out = []
        for i in range(19):
            u = i/18
            v = 1-u
            out.append(tuple(v**3*p[j]+3*v*v*u*q[j]+3*v*u*u*r[j]+u**3*end[j]
                             for j in (0, 1)))
        return out

    def fin(edge, inside, pigment):
        brush.polygon([xy(x, y) for x, y in edge+inside[::-1]], fill=pigment)
        for k in range(1, 6):
            f = k/6
            line([((1-f)*x+f*u, (1-f)*y+f*v) for (x, y), (u, v) in
                  zip(edge, inside)], (255, 222, 99, 210), .51)
        line(edge, (255, 255, 204, 248), 1.25)
        line(inside, (255, 212, 91, 224), .7)

    # 丝绸般的尾扇闭合时仍能辨认出中间的 V 形缺口。
    for side in (-1, 1):
        w = side*(20+4.6*sin(phase*.77+side*.82))
        tip = (-53+4*sin(phase*.8+side), w)
        fin(arc((-19, 1), (-33, side*3), (-34, 1.17*w), tip),
            arc((-21, 0), (-42, -side*4), (-42, .48*w), tip),
            (255, 163, 22, 157))
        v = side*(24+2.1*sin(phase+side*.85))
        tip = (-12+4*sin(phase*.66), v)
        fin(arc((11, side*9), (15, v), (-4, v*1.25), tip),
            arc((9, side*6), (-4, side*12), (-6, v*.68), tip),
            (255, 185, 19, 175))

    edges = []
    for side in (-1, 1):
        edges.append(arc((-28, side*2), (-12, side*3), (-10, side*16),
                         (9, side*15)) +
                     arc((9, side*15), (26, side*15), (34, side*6), (34, 0)))
    brush.polygon([xy(x, y) for x, y in edges[0]+edges[1][::-1]], fill=(255, 149, 11, 225))
    for side, edge in zip((-1, 1), edges):
        for k, col in ((.90, (255, 199, 34, 225)), (.71, (255, 233, 97, 239)),
                       (.49, (255, 247, 163, 237)), (.27, (255, 254, 225, 250))):
            line([(x, y*k) for x, y in edge], col, 3.8)
        line(edge, (255, 254, 167, 255), 1.1)
        line(arc((17, 0), (11, side*4), (10, side*12), (19, side*13)),
             (255, 253, 192, 253), 1.45)
        line(arc((31, 5*side), (38, side*10), (37, side*15), (31, side*17)),
             (255, 244, 144, 224), .62)
        for row in range(1, 4):
            for j in range(5-row):
                x, y = 9-j*5-row%2*2, side*row*3.4
                line(arc((x, y-1.95), (x-4, y-1), (x-4, y+1), (x, y+1.95)),
                     (233, 135, 8, 186), .67)
        spot(24, side*8, 4.1, (255, 255, 210))
        spot(24, side*8, 3., (118, 69, 6))
        spot(24.6, side*8, 2.45, (12, 55, 50))
        spot(25.3, side*8-.8, .95, (255, 255, 245))
    spot(15, 0, 5.5, (255, 125, 16, 241))
    spot(16, 0, 3.5, (255, 183, 24, 252))
    line(arc((-26, 0), (-19, -1), (-8, 0), (7, 0)), (255, 255, 230), 1.65)

    n = max(2, round(scale*144))
    rgba = np.array(tile.resize((n, n), Image.Resampling.LANCZOS))
    u = (np.arange(n, dtype=np.float32)-n*.5)/scale
    light = _caustic(u*.179, u[:, None]*.24, t)
    light *= rgba[:, :, 0]/255.
    rgb = rgba[:, :, :3]
    rgb[:] = np.minimum(255., rgb+light[:, :, None]*np.array([32, 104, 163], np.float32))
    return Image.fromarray(rgba)


def _sunfish(im, t, cam):
    if not .24 < t < 4.59:
        return
    x, y, angle, length = _curve(t, _FISH)
    x, y = _on_table(cam, x, y)
    z = cam[2]
    # 先是河光。收拢两叶尾扇，从光斑里蹿出。
    if t < .84:
        r = _ease(.24, .50, t)*_ease(.84, .58, t)
        _glow(im, x, y, 92*r, 51*r, (255, 203, 35), 157)
        _glow(im, x, y, 39*r, 16*r, (255, 252, 174), 244)
        if r > .08:
            _fleck(im, x, y, 23*r)
    k = _ease(.39, .71, t)*_ease(4.59, 4.46, t)
    if k <= 0:
        return
    size = length*z
    shade = _ease(2.76, 3.16, t)*_ease(3.93, 3.62, t)
    _glow(im, x, y+9*size, 68*size, 39*size, (7, 59, 55), 145*k)
    _glow(im, x, y, 82*size, 55*size, (241, 199, 41), (93-68*shade)*k)
    fish = _koi(t, size, angle)
    at = round(x-fish.width*.5), round(y-fish.height*.5)
    alpha = fish.getchannel("A")
    if shade or k < 1:
        # 进荫时金光变浅，保留鱼吻与眼睛，给观众先看到它从哪一侧钻出来。
        alpha = alpha.point(lambda v: v*k*(1-.22*shade))
    aura = alpha.filter(ImageFilter.GaussianBlur(4.5*size)).point(lambda v: v*.54)
    im.paste((255, 197, 18), (*at, at[0]+fish.width, at[1]+fish.height), aura)
    im.paste(fish, at, alpha)
    _fleck(im, x+8*size*cos(radians(angle)), y+8*size*sin(radians(angle)),
           size*(4+3*sin(19*t))*k*(1-.9*shade))


def _ripple(im, t, x, y, radius, spray):
    """接触点不跟着道具走。外圈先行，内圈被溅起又回落的水滴追上。"""
    if not 0 < t < 1:
        return
    d = ImageDraw.Draw(im, "RGBA")
    for j in range(3):
        age = t-.117*j
        if age <= 0:
            continue
        r = radius*(age*(2-age))**.78
        for i in range(6):
            a = 60*i+9*sin(i+7*age)+j*22
            k = (1-age)**1.6*(.72+.28*cos(i*3+j))
            box = x-r, y-r*.35, x+r, y+r*.35
            d.arc(box, a, a+40+15*sin(i+age*6), (255, 222, 116, int(k*216)),
                  width=1+int(.012*k*radius))
    for j in range(spray):
        a = 2.4*j
        age = min(1., t*(1.37+.48*sin(j*8)))
        r = radius*(.48+.32*sin(j*1.7))*age
        dx = x+r*cos(a)
        dy = y+.37*r*sin(a)-radius*age*(1-age)*(.87+.79*cos(j*7))
        w = radius*.018*(1-age)*(.9+.48*sin(j*1.9))
        if w > .48:
            d.ellipse((dx-w, dy-w*1.45, dx+w, dy+w*1.45), (255, 203, 67, 201))
            d.ellipse((dx-w*.5, dy-w, dx+w*.43, dy+w*.15), (255, 255, 222, 236))


def _wake(im, t, cam):
    z = cam[2]
    for start, duration, x, y, r, drops in (
        (.57, .48, 162, 459, 67, 11), (1.25, .56, 75, 842, 107, 17),
        (2.18, .45, 340, 934, 68, 6), (2.83, .40, 218, 991, 47, 5),
        (4.47, .55, 297, 952, 112, 18), (4.60, .55, 321, 995, 74, 7),
        (6.08, .68, 267, 945, 312, 31)):
        _ripple(im, (t-start)/duration, *_on_table(cam, x, y), r*z, drops)
    if not .65 < t < 4.53:
        return
    d = ImageDraw.Draw(im, "RGBA")
    for i in (-1, 0, 1):
        last = None
        for j in range(11):
            age = j/10
            x, y, a, length = _curve(t-.010-j*.018, _FISH)
            a = radians(a)
            offset = i*(4+18*age)*length+3*sin(t*24+j*.48)
            point = _on_table(cam, x-21*length*cos(a)-offset*sin(a),
                              y-21*length*sin(a)+offset*cos(a))
            if last:
                k = (1-age)**1.4*_ease(4.53, 4.40, t)*_ease(.65, 1., t)
                d.line([last, point], (255, 226, 106, int(132*k)),
                       width=1+int(k*z*(1.7 if i else 3.)))
            last = point


def _sunlight(u, v, t, shine):
    """由湖水绿、琥珀到亮白。保留较暗的折射区，而非白场闪切。"""
    light = _caustic(u, v, t)
    k = np.clip(shine+.37*light, 0., 1.6)
    return np.stack((np.minimum(255., 38+412*k),
                     np.minimum(255., 119-15*np.sin(u*.45)+134*k),
                     np.clip(94-75*k+np.maximum(k-.56, 0)*277, 40, 247)), -1).astype(np.uint8)


def _pool(im, t, x, y, scale, angle, pitch, roll, studio):
    """反投影到匙口所在平面。液面先撞远壁，回荡两次才从低唇泼出。"""
    fill = _ease(4.43, 4.62, t)*_ease(6.19, 5.94, t)
    if not fill:
        return
    a, p, r = map(radians, (angle+90, pitch, roll))
    half = int(.32*scale)
    x0, y0 = round(x)-half, round(y)-half
    grid = np.arange(-half, half, dtype=np.float32)/scale
    u = grid*cos(a)+grid[:, None]*sin(a)
    v = grid[:, None]*cos(a)-grid*sin(a)
    h = .027+.011*fill
    across = (u+h*sin(r))/cos(r)
    along = (v+(across*sin(r)+h*cos(r))*cos(p))/sin(p)
    phase = 19*(t-4.47)
    pour = _ease(5.79, 6.12, t)
    fx = across/.146 + .13*sin(phase) + .23*pour
    fy = (along-.023)/.181 + .12*cos(phase*1.32) - .51*pour
    rho = np.hypot(fx, fy)
    ripple = .029*np.sin(phase+5*fx)*np.cos(phase*.73+6*fy)
    alpha = np.clip((fill**.46-rho+ripple)*scale*.12, 0, 1)
    leaf = cv2.remap(_willow(studio), 144+135*fx+12*np.sin(phase*.4+fy*6),
                     161+175*fy+10*np.cos(fx*6+phase*.48), cv2.INTER_LINEAR)
    sheen = .53+.25*np.sin(6*fy+2*fx+phase*.5)+.17*np.cos(7*fx-3*fy-phase*.4)
    sheen -= leaf*.0018
    color = _sunlight(5*fx, 6*fy, t, sheen+.48*(1-rho)+.73*np.maximum(rho-.81, 0)*4)
    _glow(im, x, y, .38*scale, .33*scale, (255, 197, 22), 110*fill)
    im.paste(Image.fromarray(color), (x0, y0), Image.fromarray((246*alpha).astype(np.uint8)))
    _fleck(im, x+.038*scale*sin(phase*.6), y-.043*scale, .045*scale*fill)


def _stream(im, t, cam, x, y, scale, angle, pitch, roll):
    if not 5.82 < t < 6.36:
        return
    # 从倾斜的匙唇投影出发，水柱前沿加速，收尾处只余一根被拉长的金丝。
    a, p, r = map(radians, (angle+90, pitch, roll))
    u = -.064*cos(r)-.044*sin(r)
    v = .173*sin(p)-(.044*cos(r)-.064*sin(r))*cos(p)
    x += scale*(u*cos(a)-v*sin(a))
    y += scale*(u*sin(a)+v*cos(a))
    end, floor = _on_table(cam, 267, 945)
    lo = _ease(6.11, 6.36, t)**1.8
    hi = min(1., ((t-5.82)/.28)**1.74)
    top, bottom = round(y+(floor-y)*lo), round(y+(floor-y)*hi)
    if bottom <= top:
        return
    z = cam[2]
    f = (np.arange(top, bottom, dtype=np.float32)[:, None]-y)/(floor-y)
    center = x+(end-x)*f-23*z*np.sin(pi*f)
    radius = z*(11+6*np.cos(f*5+1)+9*f*f+1.7*np.sin(f*17+t*21))
    neck = np.sqrt(np.clip((f-lo)*21+.64-3*lo, 0, 1)*np.clip((hi-f)*23, 0, 1))
    radius = np.maximum(1, 4+radius*neck*_ease(6.36, 6.05, t))
    sx = (np.arange(540, dtype=np.float32)-center)/radius
    depth = f*8-t*15
    shine = .68+.22*np.sin(8*sx+depth)+.32*np.cos(4*sx-depth*.57)
    rgb = _sunlight(sx*4, depth, t, shine+.52*np.abs(sx)**2)
    mask = np.clip((1.-np.abs(sx))*radius*.42, 0., 1.)
    mask *= np.clip(f*28, 0., 1.)
    mask = Image.fromarray((mask*245).astype(np.uint8))
    _glow(im, end, floor, z*163, z*74, (255, 183, 32), 165*_ease(6., 6.12, t))
    halo = Image.new("L", (540, mask.height+48))
    halo.paste(mask, (0, 24))
    im.paste((255, 201, 65), (0, top-24, 540, bottom+24), halo.filter(ImageFilter.GaussianBlur(10)))
    im.paste(Image.fromarray(rgb), (0, top), mask)
    _fleck(im, x, y, 9*z*_ease(5.84, 5.94, t)*_ease(6.17, 6.08, t))
    # 两侧溅出短促的小水舌，脱离大股后按同一抛物线落下。
    d = ImageDraw.Draw(im, "RGBA")
    for i in range(9):
        k = (t-5.88-.023*i)/.24
        if 0 < k < 1:
            dx = x+(end-x)*k-23*z*sin(pi*k)+(-1)**i*z*sin(pi*k)*(17+2*i)
            dy = y+(floor-y)*k**1.62
            size = z*(1.7+.64*sin(8*i))*sin(pi*k)
            d.ellipse((dx-size, dy-2*size, dx+size, dy+2*size), (255, 244, 132, 229))


def _flood(im, t, cam, studio):
    """水面漫上镜头，涟漪从中间剥开；194、195 帧间完全不透底。"""
    if t <= 6.10 or t >= 7.04:
        return
    x, y = _on_table(cam, 267, 945)
    y -= 125*_ease(6.49, 6.77, t)
    # 散焦的近景水幕按半分辨率求值；匙和首盘仍用原分辨率。
    u = np.arange(0, 540, 2, dtype=np.float32)-x
    v = (np.arange(0, 1200, 2, dtype=np.float32)-y)[:, None]
    # 碰桌时扁、扑到镜前时圆，水缘被波峰扯出参差的舌尖。
    lift = _ease(6.12, 6.49, t)
    height = .32+.71*lift
    front = 1090*min(1., (t-6.10)/.36)**1.43
    hole = 1110*_ease(6.51, 7.04, t)-40
    depth = np.hypot(u, v/height)
    r = depth*(1+.04*np.sin(.035*u+t*8+.026*v)+.038*np.cos(.046*v-t*11-.02*u))
    rim = np.minimum(front-r, r-hole)
    alpha = np.clip(rim*.033, 0., 1.)
    a = .012*(u+.33*v)+.72*np.sin(.029*v+t*8)
    b = .020*v+np.cos(.022*u-t*6)+.88*np.sin(a+t*7)
    ridge = np.cos(.046*depth-17*t+.91*np.sin(b))
    window = np.sin(a*.83+t*3)+.46*np.sin(b*.67-t*9)
    leaf = cv2.remap(_willow(studio), (u+272)*.46+8*np.cos(b)+4*ridge,
                     (v+656)*.35+7*np.sin(2*a)+6*ridge, cv2.INTER_LINEAR)
    sheen = .77+.21*window+.14*ridge+.10*np.sin(3*a-b+9*t)-leaf*.0029
    sheen += .64*np.exp(-((rim-32)*.034)**2)+.096*np.sin(depth*.13+b-t*23)
    rgb = _sunlight(a+ridge*.56, b+.62*ridge, t, sheen)
    im.paste(Image.fromarray(rgb).resize(im.size, Image.Resampling.BILINEAR),
             (0, 0), Image.fromarray((alpha*255).astype(np.uint8)).resize(im.size))


def _return_spoon(im, studio, s):
    # 先沿右侧让出主盘，再落回桌面；落定后随母景镜头一同升高。
    x, y, angle, pitch, roll, lift = _curve(s, [
        (0., 434, 537, -49, 34, 7, 405),
        (.32, 506, 787, -67, 39, -12, 224),
        (.60, 472, 982, -69, 43, -3, 46),
        (.74, 429, 1028, -56, 42, 0, 0),
        (.80, 425, 1021, -60, 41, 3, 7),
        (.90, 421, 1028, -58, 42, 0, 0),
    ])
    k = _ease(.68, 2.06, s)
    z = 1+.58*k/1.48
    x, y = 270+(x-270)*z, 398+(y-398)*z-320*k
    _ripple(im, (s-.74)/.44, x, y+19, z*62, 3)
    studio.spoon(im, x, y, length=182*z, angle=angle, pitch=pitch, roll=roll, lift=lift)


def render(t, studio):
    """540×1200，RGB；无需上帧，可乱序逐帧出图。"""
    cam = _curve(t, _CAMERA)
    if t >= REVEAL:
        im = studio.final(t-REVEAL)
        _return_spoon(im, studio, t-REVEAL)
    else:
        cx, cy, z, blur = cam
        pan, tilt = (270-cx)*z, (700-cy)*z
        shadow = .33 < t < 4.62
        behind = 2.73 < t < 4.04
        im = studio.base(t, pan=pan, tilt=tilt, zoom=z, bowl=not shadow,
                         spoon=False, blur=0 if shadow else blur)
        if shadow:
            _shade(im, cam, t, studio)
        sticks = im.copy() if 1.32 < t < 1.84 else None
        _wake(im, t, cam)
        if behind:
            _sunfish(im, t, cam)
        if shadow:
            # 与 Studio.base 同位的真碗置于鱼前面，碗足是实遮挡，不减淡整条鱼。
            studio.bowl(im, 270+pan, 700+tilt, 385*z, pitch=24.-tilt*.021, yaw=-pan*.019)
            if blur > 0:
                im = im.filter(ImageFilter.GaussianBlur(blur))
        if t > 4.67:
            # 从桌面收光到匙心。远处面碗略收曝光，白瓷逆光的轮廓不粘在面条上。
            im = Image.blend(im, Image.new("RGB", im.size, (12, 40, 52)),
                             .32*_ease(4.67, 5.67, t))
        x, y, angle, pitch, roll, lift = _curve(t, _SPOON)
        x, y = _on_table(cam, x, y)
        # 保持瓷匙模型的物方寸法，俯仰时只有柄的投影缩短。
        scale = 180*z/(.74*sin(radians(42))+.34)
        length = scale*(.74*sin(radians(pitch))+.34)
        studio.spoon(im, x, y, length=length, angle=angle, pitch=pitch, roll=roll,
                     lift=lift*z)
        if not behind:
            _sunfish(im, t, cam)
        if sticks is not None:
            # 取回实景上筷的遮挡，鱼尾从另一枝上掠过。切线取自 atlunch 两个端面投影。
            tip = [(0, 892), (166, 978), (210, 1001), (213, 1007),
                   (207, 1016), (202, 1015), (0, 900)]
            mask = Image.new("L", im.size)
            ImageDraw.Draw(mask).polygon([_on_table(cam, *p) for p in tip], fill=255)
            im.paste(sticks, (0, 0), mask.filter(ImageFilter.GaussianBlur(.65)))
        _pool(im, t, x, y, scale, angle, pitch, roll, studio)
        _stream(im, t, cam, x, y, scale, angle, pitch, roll)
    _flood(im, t, cam, studio)
    return im
