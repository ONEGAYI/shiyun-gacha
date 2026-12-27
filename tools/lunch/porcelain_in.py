"""贴釉入画。卷在午餐碗腹上的河巷和镜头穿过的桥共用一次透视投影。"""
from math import cos, exp, radians, sin

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import glaze as g
from glaze import X, Y, byte, clip, ease


# 取自 noon 碗身外侧的车削母线（只取两根弦纹之间）。中心取旧桥脚
# wrap=883、h=256；保持在同一条经线上降机位，不让釉下纹样滑过碗腹。
_LEVELS = (.159, .215, .286, .382, .502, .64, .742, .794)
_RADII = (.627, .706, .777, .838, .889, .933, .968, .988)
_MERIDIAN = radians(12.58)
_FOOT = .375
_RADIUS = float(np.interp(_FOOT, _LEVELS, _RADII))
_JOIN = 2.45


def _distance(t):
    """以画面里拱孔半径匀加速推近；末端在距离和速度上相切于公共河道。"""
    if t >= _JOIN:
        return 1.4+(3.66-t)*5.75
    end = 1.4+(3.66-_JOIN)*5.75
    dt = _JOIN-.22
    # r=F*R/z，末端 r'/r=5.75/end。直接反解 z 使两岸与拱券共用同一个眼点。
    u = max(0., t-.22)/dt
    return end/(1.-.5*dt*(5.75/end)*(1-u*u))


def _river(t, cx, foot, height):
    """距桥越近，近岸掠得越快；洞顶和桥面用同一把深度尺。"""
    near = _distance(t)
    p = g.F/near
    eye = .56*sin((t-1.68)*2.35)*ease(t, 1.7, 2.16)
    horizon = foot-height*p
    scene = g.sky(t, cx, horizon)
    # 沿旧纹样先把近岸排到桥肩之外。入河后近岸退框，下一排屋舍
    # 恰好回到公共镜头的位置，不让两栋楼先立在桥孔前面。
    margin = 3.9*(1-ease(t, .42, 1.90))

    def shores(far):
        shift = margin*g.F/(near+(2 if far else -4))
        if not shift:
            g.shores(scene, t, cx, horizon, eye, height, near, far)
            return
        for side in (-1, 1):
            center = cx+side*shift
            a, b = (0, round(center)) if side < 0 else (round(center), g.W)
            layer = scene.copy()
            g.shores(layer, t, center, horizon, eye, height, near, far)
            scene.paste(layer.crop((a, 0, b, g.H)), (a, 0))

    shores(True)

    def fringe(side, z):
        f = g.F/(near+z)
        x = cx+(side*(4.21+margin)-eye)*f + 9*sin(t*4+side)
        g.stamp(scene, g.willow(side+1), x, horizon-.9*f, 5.45*f, 7.36*f, side > 0)

    fringe(-1, 4.5)
    fringe(1, 6.2)
    if t > 1.66:
        g.underpass(scene, t, cx, horizon, eye, height, near)
    for sign in (1, -1):
        g.stamp(scene, g.bridge(), cx-eye*p, foot, 14*p, sign*785/132*p)
    shores(False)
    fringe(-1, -6.4)
    fringe(1, -3.)
    return g.reflections(scene, t, horizon, 0.)


def _porcelain(t, studio, x, y, width, pitch, yaw):
    scale = width/385
    im = studio.base(t, pan=x-270, tilt=y-700, zoom=scale,
                     bowl=False, spoon=scale < 3.8, props=scale < 3.8,
                     blur=3.8*ease(t, .27, .89))
    # 桌上第二片不动，只拿走刚刚起飞的那一片。
    if t > .21:
        px, py = round(x+scale*36), round(y+scale*199)
        r = round(12*scale)
        if py-r < g.H:
            im.paste(im.crop((px-3*r, py-r, px-r, py+r)), (px-r, py-r))
    studio.bowl(im, x, y, width, pitch=pitch, yaw=yaw)
    return im


def _surface(x, y, width, angle):
    """用与 Studio.bowl 一致的 5.65 视距反求视线落在釉面上的经度、高度。"""
    c, s = cos(angle), sin(angle)
    # 母线低频，半分辨率求交即可；最后仍在原始分辨率采样青花细线。
    u, v = (X[:, ::2]-x)/(.48*width), (y-Y[::2])/(.48*width)
    z = .8
    for _ in range(5):
        depth = c*z+v*s*(1-z/5.65)
        k = 1-depth/5.65
        h = .49+v*k*c+depth*s
        r = np.interp(h, _LEVELS, _RADII).astype("f")
        z = np.sqrt(np.maximum(0., r*r-(u*k)**2))
    longitude = np.arctan2(u*k, z)
    return tuple(cv2.resize(a, (g.W, g.H)) for a in (longitude, h))


def eye(t):
    lower = ease(t, .22, .84)
    pitch, yaw = 24*(1-lower), -12.58*lower
    b, a = radians(pitch), radians(yaw)+_MERIDIAN
    # 跟叶片俯冲到釉面。F026 时下弦纹已随碗体越过下框，不裁去碗底。
    width = 385*exp(3.23*ease(t, .18, .95)**1.18)
    depth = _RADIUS*cos(a)*cos(b)+(_FOOT-.49)*sin(b)
    p = .48*width/(1-depth/5.65)
    dx = p*_RADIUS*sin(a)
    dy = p*((.49-_FOOT)*cos(b)+_RADIUS*cos(a)*sin(b))

    # 镜头起初还围着碗心转，逐渐跟住桥脚；垂柳上掠后，视平线接河中船眼。
    follow = ease(t, .18, .44)
    ax = 270 + dx*(1-follow) + 38*(1-lower)*follow
    ay = (700+dy)*(1-follow) + (620+171*(1-ease(t, .24, 1.18)))*follow
    height = 1.34-.54*ease(t, 1.78, 3.)+.25*sin(3.5*t)
    waterline = 532+35*sin(3*t-8)+height*g.F/_distance(t)
    ax += 28*sin((t-1.68)*3.25)*ease(t, 1.01, 1.58)
    ay += (waterline-ay)*ease(t, 1.01, 1.58)
    return ax, ay, height, width, pitch, yaw, dx, dy, a, b, p


def _enter(t, studio):
    ax, ay, height, width, pitch, yaw, dx, dy, a, b, p = eye(t)
    river = _river(t, ax, ay, height)
    if t >= 1.52:
        return river

    # 收走碗足后再放平弧面。弧度作用在整条河上，不在叶片四周抠第二幅画。
    bx, by = ax-dx, ay-dy
    theta, h = _surface(bx, by, width, b)
    bend = 1-ease(t, .67, 1.43)
    mx = X + (ax+p*_RADIUS*(theta-a)-X)*bend
    # 车削碗上拱顶至桥脚为 56 个墨版像素。把原来卧着的拱券
    # 逐渐扶起，保持两脚压在同一条弧形水线上。
    rise = .46+.54*ease(t, .23, .97)
    my = Y + (ay+p*(_FOOT-h)/rise-Y)*bend
    # 弦纹刚离开上缘时，弯釉会向画外取样。只收回天空一侧的余量，
    # 使柳梢从顶边垂下而不在边框上倒折；桥脚处的位移、导数均为零。
    my += clip((ay-Y)/ay)**2 * np.maximum(0., -my[:1])
    # 叶尖贴釉，水纹沿曲面跑。只折射水里原有的明暗，保留桥身轮廓。
    if .75 < t < 1.38:
        dt = t-.75
        radius = np.hypot((mx-ax)*.46, my-ay-13)
        phase = radius-288*dt
        k = ease(dt, 0, .08)*(1-ease(dt, .23, .63))
        wave = k*np.exp(-(phase/35)**2)*np.sin(phase*.27)
        my += 5.6*wave
        mx += 2.2*wave*(mx-ax)/(radius+10)
    src = np.asarray(river)
    ink = cv2.remap(src, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)

    # 水里原有的颜料从薄釉下浮起。压暗背光面，保留高处暖白胎与沿壁窗光。
    glass = 1-ease(t, .54, 1.52)
    light = clip(.50+.45*h+.11*theta-.24*theta*theta)
    gain = 1-glass*(1-.79*light)
    pigment = ink*gain[..., None]+glass*light[..., None]*np.array([69, 59, 43], "f")
    u = theta + .48-.88*ease(t, .31, 1.15) + .24*(h-.38)
    gleam = np.exp(-(u/.105)**2)*np.exp(-((h-.51)/.23)**2)
    window = clip((abs(np.sin(42*u))-.1)*4)*clip((abs(np.sin(37*h))-.14)*4)
    spec = glass*gleam*(.12+.21*window)
    pigment += spec[..., None]*(np.array([254, 249, 224], "f")-pigment)
    mural = Image.fromarray(byte(pigment))
    if t >= .86:
        return mural

    im = _porcelain(t, studio, bx, by, width, pitch, yaw)
    band = clip((h-.204)/.032)*clip((.759-h)/.035)
    band *= clip((1.16-abs(theta))/.21)
    if t < .42:
        # 先吃墨的是深釉，飞白最后透亮；原碗的桥拱已在同一条经线上。
        density = 1-ink[:, :, 1].astype("f")/255
        band *= clip((t-.12)*5 + .52*density-.45+.15*theta)
    im.paste(mural, (0, 0), Image.fromarray(byte(band*255)))
    return im


# 绝对秒，中心，瓣长，平面角，翻面。第一次贴釉和第二次沾水都让宽面朝镜。
_KEYS = np.array([
    (.21, 306, 899, 20, -21, .47), (.35, 325, 852, 44, 13, .66),
    (.49, 269, 746, 88, 79, .72), (.60, 214, 669, 109, 141, .96),
    (.75, 264, 705, 75, 196, .55), (.98, 304, 735, 106, 169, .88),
    (1.32, 286, 712, 105, 163, .89), (1.63, 255, 680, 96, 175, .76),
    (1.86, 243, 659, 91, 186, .88), (2.06, 231, 695, 104, 193, .51),
    (2.24, 236, 702, 97, 196, .77), (2.46, 276, 669, 85, 177, .84),
])


def _leaf(t):
    if t >= 2.46:
        return g.flight(t)
    i = np.clip(np.searchsorted(_KEYS[:, 0], t), 1, len(_KEYS)-1)
    a, b = _KEYS[i-1:i+1]
    dt = b[0]-a[0]
    f = max(0., (t-a[0])/dt)

    def tangent(j):
        if j == 0 or j == len(_KEYS)-1:
            return 0.
        prev, nxt = _KEYS[j-1], _KEYS[j+1]
        return (nxt[1:]-prev[1:])/(nxt[0]-prev[0])

    pose = (a[1:]+(b[1:]-a[1:])*f*f*(3-2*f)
            + dt*f*(1-f)*((1-f)*tangent(i-1)-f*tangent(i)))
    pose[3] += 360
    if t > 2.20:
        pose += (g.flight(t)-pose)*ease(t, 2.20, 2.46)
    return pose


def _bow_wave(im, t, x, y, width):
    """叶侧的短浪展开成两支水线，船头先走、尾纹顺着来路向下掠过。"""
    strength = ease(t, .74, .97)*(1-ease(t, 1.87, 2.25))
    if strength <= 0:
        return
    d = ImageDraw.Draw(im, "RGBA")
    for side in (-1, 1):
        px, py = x+side*.21*width, y+10
        for j in range(1, 34):
            u = j/33
            past_x = _leaf(t-.24*u)[0]
            phase = 29*u-19*t+side
            qx = past_x + side*(.21*width+157*u+3*sin(phase))
            qy = y + 10 + 26*u + 124*u*u + 2*sin(phase+.9)
            alpha = round(216*strength*(1-u)**1.55*(.78+.22*cos(phase)))
            d.line((px, py+2, qx, qy+2), (15, 68, 109, alpha//2), 4)
            d.line((px, py, qx, qy), (254, 233, 159, alpha), 2)
            if j % 3 == 0:
                d.line((qx-6, qy+4, qx+6, qy+4), (255, 249, 208, alpha), 2)
            px, py = qx, qy


def _reflection(im, t, pose):
    x, y, width, angle, roll = pose
    # 釉上短暂的虚像贴向瓣尖，接着被水面的碎光拉成条纹。
    k = ease(t, .45, .59)*(1-ease(t, 1.67, 2.03))
    if k > 0:
        gap = 14+91*(1-ease(t, .54, .75))+13*ease(t, .76, 1.16)
        l, top = round(x)-95, round(y+gap)-76
        layer = Image.new("RGB", (190, 152))
        g.draw_petal(layer, 95, 76, width*.94, -angle, roll*.80)
        rgb = np.asarray(layer.filter(ImageFilter.GaussianBlur(1.7)))
        xx, yy = X[:, :190], Y[:152]
        jitter = 8*ease(t, .75, 1.23)*np.sin(yy*.73+t*17)
        patch = cv2.remap(rgb, xx+jitter, yy+xx*0, cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_REFLECT_101)
        opacity = .68-.26*ease(t, .65, .98)
        gold = Image.fromarray(patch[:, :, 0]).point(lambda v: round(opacity*k*v))
        im.paste((255, 176, 45), (l, top, l+190, top+152), gold)
    _bow_wave(im, t, x, y, width)
    if t >= 1.73:
        # 原片的水花和碎金追随新的触水点，交接前归回公共轨迹。
        dx, dy = g.flight(t)[:2]-pose[:2]
        u, v = round(dx), round(dy)
        patch = im.crop((-u, -v, g.W-u, g.H-v))
        g.wake(patch, t)
        im.paste(patch, (-u, -v))


def render(t, studio):
    t = float(t)
    if t <= .12:
        return studio.base(t)
    im = _enter(t, studio) if t < _JOIN else g.canal(t)
    if t > .21:
        pose = _leaf(t)
        _reflection(im, t, pose)
        g.draw_petal(im, *pose, shadow=1-ease(t, .21, .37))
    return im
