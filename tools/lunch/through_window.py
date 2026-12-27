"""借桥穿窗。过拱时水乡已在对面；掠水借风，拐进临河的一扇敞窗。"""
from functools import lru_cache
from math import cos, sin, pi

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import glaze as g

W, H = g.W, g.H
X, Y = g.X, g.Y
ease = g.ease


def _spline(t, keys):
    """带时间的三次 Hermite。各条摄影轨道在关键姿态处保有速度。"""
    i = min(len(keys)-2, max(0, np.searchsorted(keys[:, 0], t)-1))
    a, b = keys[i:i+2]
    dt = b[0]-a[0]
    u = min(1., max(0., (t-a[0])/dt))

    def slope(j):
        prev, nxt = keys[max(0, j-1)], keys[min(len(keys)-1, j+1)]
        return (nxt[1:]-prev[1:])/(nxt[0]-prev[0])

    return (a[1:]+u*u*(3-2*u)*(b[1:]-a[1:])
            + dt*u*(1-u)*((1-u)*slope(i)-u*slope(i+1)))


# 水线切过叶腹，右梢被风托起，绕过左扇；穿过槛后先远离再顺风落向桌心。
LEAF = np.array([
    (4.04, *g.flight(4.04)), (4.16, *g.flight(4.16)),
    (4.32, 356, 740, 91, 353, .41),
    (4.39, 362, 747, 99, 344, .36),
    (4.54, 315, 649, 127, 287, .88),
    (4.66, 296, 550, 122, 237, .76),
    (4.78, 187, 505, 116, 190, .63),
    (4.91, 222, 505, 90, 154, .42),
    (5.12, 316, 606, 76, 87, .89),
    (5.32, 333, 650, 89, 22, .49),
    (5.57, 239, 618, 85, -38, .87),
    (5.75, 254, 643, 67, -52, .57),
    (5.91, 317.2, 704.2, 55, -28, .72),
    (6., 346, 733, 54, -16, .78),
    (6.1, 378, 765, 53, -3, .83),
])


def flight(t):
    if t <= 4.16:
        return g.flight(t)
    return _spline(t, LEAF)


def _portal(t):
    """在桥背截面投射同一条视线。水下虚像也用釉里原来的波峰偏移。"""
    near = 1.4+(3.66-t)*5.75
    horizon = 532+35*sin(3*t-8)+94*ease(t, 3.88, 4.58)
    cx = 270+28*sin((t-1.68)*3.25)
    eye = .56*sin((t-1.68)*2.35)
    height = .80+.25*sin(3.5*t)
    p = g.F/(near+3.94)
    paper, waves = g.wash()
    y = Y-horizon
    chop = cv2.remap(waves, X+4*np.cos(.06*y+t*3), Y+60*t-5*np.cos(X*.017+2*t),
                     cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    phase = np.log(1+np.maximum(0, y)*.004)*212+chop*2.1+10*t
    ripple = (chop + .57*np.sin(phase+.6*np.sin(.019*X+t*5)))*g.clip(y/490)
    u = (X+27*ripple+paper*.042) - (cx-eye*p)
    v = (y+16*ripple+paper*.061) - height*p
    inside = g.R*p-np.hypot(u, v)
    if t >= 3.89:
        return Image.fromarray(g.byte(255*g.clip((inside+2)/5)))
    # 彩色从最深的河岔沿两岸先后显露，不让颜色越过拱腹或漫上近景。
    bank = 1.38*abs(u+.29*v)+.74*abs(v)-.15*v+2*paper+13*chop
    front = 740*ease(t, 3.10, 3.89)-64
    return Image.fromarray(g.byte(255*g.clip((inside+2)/5)*g.clip((front-bank)/75)))


# 实景的取景中心横向转过河道，远山、近楼和水面分速；最终与午餐母景对准。
VIEW = np.array([
    (3.09, 211, 547, .81), (3.64, 246, 554, .869),
    (3.96, 293, 526, .946), (4.33, 396, 524, 1.042),
    (4.59, 511, 622, 1.115), (4.92, 629, 587, 1.159),
    (5.18, 646, 468, 1.118), (5.45, 572, 338, 1.078),
    (5.89, 505, 247, 1.058),
])


def _camera(t):
    # 入窗前桌沿被窗槛挡住。入窗后桌边升过画心、漆纹向下铺开。
    travel = 1-ease(t, 4.82, 6)
    pan = 79*travel - 28*sin(travel*pi)
    zoom = 1.20-.19*travel
    tilt = -122 + 341*travel - 135*(1-ease(t, 4.42, 5.04))
    return pan, tilt, zoom


def _river(studio, t):
    pan, tilt, zoom = _camera(t)
    cx, water, scale = map(float, _spline(t, VIEW))
    settle = ease(t, 5.13, 5.86)
    base_scale = 1.+(zoom-1)*.29
    scale += settle*(base_scale-scale)
    cx += settle*(505-pan*.26/base_scale-cx)
    water += settle*(600+tilt*.32-315+166*base_scale-water)
    y = (Y-water)/scale+656
    x = (X-270)/scale+cx
    river = g.clip((y-666-.127*(x-250))/75)
    # 低机位处近水加速掠过。远岸原画的水面在景深方向延拓，不镜像房子。
    sun = 1-ease(t, 4.55, 5.13)
    y += (1-settle)*(242*(1-np.exp(-np.maximum(y-765, 0)/242))-np.maximum(y-765, 0))
    depth = g.clip((y-310)/390)
    sx = x + (depth-.7)*sun*42*sin(3.1*t+1)
    sy = y + np.sin(y*.16+2*t+np.sin(.042*sx+2*t))*g.clip((y-493)/180)*2.4
    if sun:
        # 细水纹只吃倒影；檐口和远山不跟着波动。
        chop = cv2.remap(g.wash()[1], X+40*t+np.sin(Y*.043+t), Y+90*t+X*.08,
                         cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
        sx += river*chop*(sun*6)
        sy += river*chop*(sun*8)
    rgb = cv2.remap(studio.bg, sx, sy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    im = Image.fromarray(rgb)
    if sun:
        wash = np.exp(-((sx-225)/108)**2)*river*g.clip((chop-.59)*2.4)
        im.paste((255, 243, 178), (0, 0, W, H), Image.fromarray(g.byte(wash*sun*186)))
    if t > 4.30:
        im.paste((255, 229, 167), (0, 0, W, H),
                 studio.light.point(lambda v: round(v*ease(t, 4.3, 5.24))))
    blur = (.4+2.7*ease(t, 4.32, 5.36)+abs(zoom-1)*2)
    im = im.filter(ImageFilter.GaussianBlur(blur))
    return im


def _room(studio, t):
    """厅内背光，穿过卷帘下的缝隙只能看到远山。桌沿始终在近窗之后。"""
    pan, tilt, zoom = _camera(t)
    if t >= 5.65:
        return studio.base(t, pan=pan, tilt=tilt, zoom=zoom,
                           bowl=False, spoon=False, props=False)
    enter = 1-ease(t, 4.54, 5.65)
    scenery = studio.horizon(t, pan*.26+196*enter, tilt*.32-315+210*enter,
                             1.+(zoom-1)*.29+.18*enter)
    if t < 5.33:
        # 隔一进的竹帘。离前窗越近，上沿视差越大，穿过时已摇出上框。
        d = ImageDraw.Draw(scenery, "RGBA")
        low = 529-611*ease(t, 4.64, 5.33)
        slope = .09*(1-ease(t, 4.54, 5.28))
        def slat(a, b, color):
            d.polygon([(0, a), (W, a-W*slope), (W, b-W*slope), (0, b)], color)
        slat(-12, low, (47, 35, 29, 209))
        for j in range(75):
            y = low-j*9
            if y < 0:
                break
            slat(y-7, y, (149, 94, 49, 180))
            slat(y-7, y-6, (245, 193, 110, 217))
        for j in range(8):
            x = 540-j*111+117*enter
            d.line((x, -10, x, low-x*slope), (41, 32, 28, 240), 4)
        slat(low-7, low+10, (54, 32, 27, 255))
        slat(low+6, low+9, (180, 115, 56, 255))
    im = scenery.filter(ImageFilter.GaussianBlur(3.1+abs(zoom-1)*2))
    studio._table(im, t, 700+tilt*.82-151*zoom, pan, zoom, tilt)
    return im


def _willow(im, t):
    """桥畔垂柳的梢先被拂向左，叶尖随后吃到同一阵风。"""
    d = ImageDraw.Draw(im, "RGBA")
    gust = ease(t, 4.06, 4.52)
    x0 = 790 - 395*ease(t, 3.53, 4.14) - 998*ease(t, 4.12, 4.98)
    k = .62 + .8*ease(t, 3.58, 4.94)
    for j in range(13):
        x = x0 + k*(j*36+32*sin(j*4))
        h = (563+168*sin(j*1.85))*k
        bend = (87*sin(3*t+j*.2)+18*cos(j*17)-203*gust)*k
        pts = []
        for i in range(24):
            v = i/23
            pts.append((x+v*v*bend+19*sin(v*7+j), v*h))
        d.line(pts, (47, 72, 37, 195), max(1, round(2*k)))
        for i, (u, v) in enumerate(pts):
            a = (i%2-.5)*1.32 + .25*sin(i*21+j) - .83*gust
            dx = (44+13*cos(j*5+i))*sin(a)*k
            dy = (48+12*sin(i*7+j))*cos(a)*k
            light = (1+cos(i*13+j*34))*.5
            color = (int(44+99*light), int(86+92*light), 41, 237)
            d.polygon([(u, v), (u+dx*.45+6*k, v+dy*.36), (u+dx, v+dy),
                       (u+dx*.32-4*k, v+dy*.6)], color)
            d.line((u, v, u+dx*.85, v+dy*.82), (229, 225, 112, 96), 1)


# 以窗洞半宽为 1。前后两排榫格、进深和向河面伸出的窗台共用一架摄影机。
UNIT, OX, OY = 204, 510, 1428
LEFT, RIGHT, TOP, SILL = -1., 1., -1.43, 1.10


@lru_cache(1)
def _joinery():
    """半透灯笼锦。整扇落地，不用一张孤立漂浮的框。"""
    w, h = OX+4*UNIT, OY*2
    art = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(art)

    def p(x, y):
        return round(OX+x*UNIT), round(OY+y*UNIT)

    def panel(x, y, r, b, color):
        d.rectangle((*p(x, y), *p(r, b)), color)

    def beam(x, y, r, b, light=False):
        # 退台、榫缝和迎光窄边。粗细构件的线宽随材宽走。
        m = min((r-x)/8, (b-y)/8, .016)
        panel(x, y, r, b, "#341f1b")
        panel(x+m, y+m, r-m, b-m, "#c68449" if light else "#ad5b30")
        panel(x+2*m, y+2*m, r-m, b-m, "#91502a" if light else "#70331f")
        panel(x+2*m, y+m, r-m, y+1.5*m, "#f0ae62")
        if m >= .012:
            panel(x+3*m, y+3*m, r-2*m, b-2*m, "#794127")
            panel(x+4*m, y+4*m, r-3*m, b-3*m, "#8b4928")

    # 临水立柱以外仍能看见岸边。檐下与槛下是同一面粉墙。
    panel(-2.306, -7, 4., -2.56, "#ad9f88")
    panel(-2.306, SILL, 4., 7., "#e9dab0")
    panel(-2.31, SILL+.18, 4., SILL+.64, "#9a816b")
    panel(-2.31, -2.63, 4., SILL, "#32504bf0")
    panel(LEFT, TOP, RIGHT, SILL, (0, 0, 0, 0))
    for j in range(-2, 4):
        x = j*1.0
        if j not in (-1, 0):
            beam(x-.038, -2.58, x+.038, 1.26)
        for i in range(-3, 1):
            y = i+.5
            if j in (-1, 0) and i != -3:
                continue
            # 竖梃、双横枨、中间一枚透空海棠菱。
            for dx in (.23, .77):
                beam(x+dx-.025, y, x+dx+.025, y+1, True)
            for dy in (0, .23, .77):
                beam(x, y+dy-.025, x+1, y+dy+.025, True)
            mid = x+.5, y+.5
            for radius, color, lw in ((.27, "#2c1b16", 15), (.27, "#a85b31", 10),
                                      (.27, "#e69a51", 3), (.19, "#c68449", 4)):
                d.line([p(mid[0]+radius*a, mid[1]+radius*b)
                        for a, b in ((0, -1), (1, 0), (0, 1), (-1, 0), (0, -1))],
                       color, lw, joint="curve")

    # 槛下嵌板和檐下短柱把立面分成实木、灰墙两种材质。
    for j in range(-2, 4):
        beam(j+.045, 1.74, j+.955, 3.19)
        panel(j+.114, 1.82, j+.886, 3.11, "#572d22")
        panel(j+.147, 1.855, j+.853, 3.08, "#6d3926")
        for y in (1.92, 3.01):
            panel(j+.198, y, j+.802, y+.015, "#d49451")
    for x in (-2.33, -1.17, 1., 2.08, 3.16):
        beam(x, -3.27, x+.17, 3.32)
        beam(x-.045, -2.98, x+.215, -2.63)
    for y in (-3.22, -2.68, TOP-.16, SILL, 1.49, 3.26):
        beam(-2.33, y, 4., y+.16, True)
    # 紧贴门梃内缘的步步锦折角，过门时从画面两侧剥离。
    for sign in (-1, 1):
        beam(min(sign, sign*.973), TOP, max(sign, sign*.973), SILL)
        for y, dy in ((TOP, 1), (SILL, -1)):
            for pts in (((0, .53), (.19, .53), (.19, .19), (.53, .19), (.53, 0)),
                        ((0, .39), (.32, .39), (.32, .32), (.39, .32), (.39, 0))):
                line = [p(sign*(1-a), y+dy*b) for a, b in pts]
                for color, thick in (("#371f1b", 14), ("#9a4c23", 10), ("#e0a252", 3)):
                    d.line(line, color, thick, joint="curve")
            d.ellipse((*p(sign*1.083-.037, y+dy*.31-.037),
                       *p(sign*1.083+.037, y+dy*.31+.037)), "#d99045", "#43251b", 2)
    # 木理、反光和檐影固定在模型上，不随画幅滑动。
    grain = np.random.default_rng(298)
    raw = np.array(art)
    u, v = np.arange(w, dtype="f")[None, :], np.arange(h, dtype="f")[:, None]
    wood = (raw[:, :, 2] < 103).astype("f")
    rays = .038*np.cos(u*.19+2*np.sin(v*.018+u*.025)) + .048*np.sin(u*.91+v*.021)
    sun = np.clip(.44+(u-.74*v+806)/550, 0., 1.)
    # 软化檐下遮蔽和槛影，砖灰粉墙不吃直向木理。
    awning = np.clip((v-OY+3.05*UNIT)/167., 0, 1)
    shadow = np.clip((v-OY-1.28*UNIT)/126., 0, 1)
    light = .68+.37*sun + rays*wood + .045*np.cos(u*.019+v*.033)
    light *= .62+.38*awning
    light *= np.where(v>OY+1.2*UNIT, .54+.46*shadow, 1.).astype("f")
    light += grain.standard_normal((h, w), dtype="f")*.045
    raw[:, :, :3] = g.byte(raw[:, :, :3]*light[..., None])
    # 裁成预乘纹理以免洞口开出白边。
    raw[:, :, :3] = g.byte(raw[:, :, :3]*(raw[:, :, 3:]/np.float32(255)))
    return raw


# 窗洞主点、正交距离、偏航和机身倾斜（弧度）。偏航随拐入而收，近柱先掠镜。
DOLLY = np.array([
    (4.15, 1047, 618, 6.36, .58, -.034),
    (4.35, 718, 619, 5.42, .55, -.063),
    (4.56, 445, 634, 4.47, .46, -.090),
    (4.76, 293, 608, 3.46, .34, -.047),
    (4.98, 226, 548, 2.32, .185, .030),
    (5.16, 235, 507, 1.36, .066, .056),
    (5.36, 272, 484, .397, .01, .019),
])


def _window(im, room, t):
    """把纹理及四个内侧面同时投到镜头中，窗台另有向水面探出的挑檐。"""
    x, y, distance, yaw, roll = _spline(t, DOLLY)
    f = 639.
    c, s = cos(yaw), sin(yaw)
    rot = np.array([[cos(roll), -sin(roll), x], [sin(roll), cos(roll), y], [0, 0, 1.]])

    def plane(depth):
        # 摄影机不在窗中轴时，窗近边和远边有不同的消失位置。
        return rot @ np.array([[f*c, 0, depth*(f*s+(270-x)*c)],
                               [0, f, depth*(600-y)*c],
                               [-s, 0, distance+depth*c]])

    def project(a, b, depth):
        u, v, q = plane(depth) @ (a, b, 1)
        return round(u/q), round(v/q)

    def face(a, b, z, far, color):
        d.polygon([project(*a, z), project(*b, z), project(*b, far), project(*a, far)], color)

    def texture(depth, brightness):
        m = plane(depth) @ np.array([[1/UNIT, 0, -OX/UNIT],
                                     [0, 1/UNIT, -OY/UNIT], [0, 0, 1]])
        layer = cv2.warpPerspective(_joinery(), m, (W, H), flags=cv2.INTER_LINEAR,
                                    borderMode=cv2.BORDER_REPLICATE)
        if brightness < 1:
            layer[:, :, :3] = g.byte(layer[:, :, :3]*brightness)
        window.alpha_composite(Image.frombytes("RGBa", (W, H), layer.tobytes()).convert("RGBA"))

    window = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(window)
    # 门后暗边，再画四面进深和亮边。实拍过槛时，前缘比后缘早出画。
    deep = .32
    aperture = Image.new("L", (W, H))
    ImageDraw.Draw(aperture).polygon([project(u, v, deep) for u, v in
        ((-1.04, TOP-.04), (1.04, TOP-.04), (1.04, SILL+.04), (-1.04, SILL+.04))], 255)
    im.paste(room, (0, 0), aperture)
    texture(deep, .54)
    for xedge, color in ((LEFT, "#532e29"), (RIGHT, "#af6739")):
        face((xedge, TOP), (xedge, SILL), 0, deep, color)
        face((xedge, TOP), (xedge, SILL), .04, .06, "#d3945b")
    face((LEFT, TOP), (RIGHT, TOP), 0, deep, "#351f1d")
    face((LEFT, SILL), (RIGHT, SILL), 0, deep, "#ae6741")
    texture(0., 1.)
    # 探入画面的深檐。檐板底面和椽头与扇面的消失线一致。
    face((-2.39, -2.74), (2.4, -2.74), 0, -.41, "#48261f")
    for k in range(-5, 6):
        u = k*.42
        face((u, -2.70), (u+.082, -2.70), 0., -.41, "#80442c")
        face((u, -2.74), (u, -2.70), 0., -.41, "#b57140")
    for bottom, top, color in ((-2.74, -2.835, "#6e3926"), (-2.835, -2.91, "#85492c"),
                               (-2.91, -2.93, "#f2b068"), (-2.93, -3.12, "#202a2a")):
        d.polygon([project(u, v, -.41) for u, v in
                   ((-2.43, bottom), (2.5, bottom), (2.5, top), (-2.43, top))], color)
    # 挑出的长窗台——可见的平面宽度来自进深而非描边。
    for a, b, color in ((0, -.11, "#c28353"), (-.11, -.25, "#dc9b58"),
                        (-.25, -.28, "#ffe398")):
        face((-2.36, SILL), (2.5, SILL), a, b, color)
    for top, bottom, color in ((0, .021, "#b56837"), (.021, .078, "#8d3f22"),
                               (.078, .11, "#522415")):
        d.polygon([project(u, SILL+v, -.28) for u, v in
                   ((-2.36, top), (2.5, top), (2.5, bottom), (-2.36, bottom))], color)
    # 焦点跟叶。出窗时近木格先失焦，午餐桌同时接住视线。
    blur = .63 + .75*(1-ease(t, 4.41, 4.66)) + 6.4*ease(t, 4.92, 5.34)
    layer = cv2.GaussianBlur(np.asarray(window.convert("RGBa")), (0, 0), blur)
    window = Image.frombytes("RGBa", (W, H), layer.tobytes()).convert("RGBA")
    im.paste(window, (0, 0), window)


def _spray(im, t):
    """风先压出一列向左的细浪，再挑起叶梢。水珠落回原水面，不粘着飞叶。"""
    d = ImageDraw.Draw(im, "RGBA")
    for j in range(6):
        u = (t-4.082-.038*j)/.37
        if 0 <= u < 1:
            v = 699+j*14+96*u*u
            a = 594-279*u-j*23
            k = sin(u*pi)
            d.arc((a-186, v-22, a+126, v+10), 191, 279,
                  (252, 251, 216, int(191*k)), 2)
            d.arc((a-190, v-24, a+133, v+7), 203, 284,
                  (220, 255, 248, int(120*k)), 1)
    if t < 4.37:
        return
    u = (t-4.37)/.49
    for j in range(36):
        v = u-.098*(j%4)/3
        if 0 < v < .80:
            x = 347+30*sin(j*3.52)+v*(196*cos(j*1.93)-110)
            y = 766-v*(267+157*cos(j*17))+v*v*668
            r = (1-v)*(.84+3.5*(.5+.5*cos(j*13)))
            alpha = int(212*(1-v/.8))
            d.ellipse((x-r, y-1.3*r, x+r, y+1.3*r), (217, 254, 252, alpha))
            d.line((x-r, y-r, x, y-r*1.5), (255, 203, 85, alpha), 1)


def render(t, studio):
    """3.10–6.00 秒，独立采样。落盘由公共摄影机在本帧之上完成。"""
    t = float(t)
    if t <= 3.1:
        im = g.canal(t)
        g.wake(im, t)
        g.petal(im, t)
        return im

    if t >= 5.36:
        im = _room(studio, t)
    else:
        im = _river(studio, t)
        if 3.68 < t < 4.98:
            _willow(im, t)
        if t < 4.49:
            bridge = g.canal(t)
            bridge.paste(im, (0, 0), _portal(t))
            im = bridge
        if t < 4.47:
            g.wake(im, t)
        if 4.08 < t < 4.83:
            _spray(im, t)
        if 4.15 <= t < 5.36:
            # 左梃擦过叶尖。叶心在 4.65 秒先越过窗框的前平面，镜头稍后才到。
            room = _room(studio, t)
            if t >= 4.65:
                g.draw_petal(room, *flight(t))
                _window(im, room, t)
                return im
            _window(im, room, t)

    g.draw_petal(im, *flight(t), shadow=.3*ease(t, 5.69, 6))
    return im
