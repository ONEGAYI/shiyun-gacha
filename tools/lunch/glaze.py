"""釉里行舟。先把整条河巷投在碗腹，贴到釉面时再把镜头送进拱券。"""
from functools import lru_cache
from math import exp, cos, sin, pi, radians
from pathlib import Path
from random import Random

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 540, 1200
CUT = 5.9
X = np.arange(W, dtype="f")[None, :]
Y = np.arange(H, dtype="f")[:, None]
F = 480  # 焦距，像素；以下河道世界单位为米
R = 2.85
BILINEAR = Image.Resampling.BILINEAR


def ease(t, a, b):
    u = min(1., max(0., (t-a)/(b-a)))
    return u*u*(3-2*u)


def clip(x):
    return np.clip(x, 0., 1.)


def byte(x):
    return np.clip(x, 0, 255).astype("uint8")


@lru_cache(None)
def wash():
    """釉下的窑变颗粒及不同尺度的波纹；保留细白的飞白。"""
    rng = np.random.default_rng(517)
    def noise(w, h):
        return np.array(Image.fromarray(rng.standard_normal((h, w), dtype="f"))
                        .resize((W, H), Image.Resampling.BICUBIC))

    paper = noise(W, H)*2 + noise(150, 340)*3 + noise(39, 86)*4 + noise(11, 26)*3
    waves = .48*noise(10, 189) + .32*noise(22, 356) + .17*noise(39, 768)
    return paper, waves


def paint(image, seed):
    """小尺度的分水斑，不把满版噪点带到镂空处。"""
    rng = np.random.default_rng(seed)
    w, h = image.size
    pigment, mask = image.split()
    a = np.array(pigment, "f")
    for scale, depth in ((4, 6), (14, 9), (65, 11)):
        n = rng.normal(0, depth, (h//scale+1, w//scale+1)).astype("f")
        a += np.asarray(Image.fromarray(n).resize((w, h), BILINEAR))
    return Image.merge("LA", (Image.fromarray(byte(a)), mask))


@lru_cache(None)
def bridge():
    # 湿墨勾缝，浅色剔出券石、望柱和栏板。水面以下在投影时镜像。
    k, mid, foot = 132, 924, 785
    image = Image.new("LA", (mid*2, foot))
    d = ImageDraw.Draw(image)
    rng = Random(781)
    def arch(r, a=0, b=pi):
        return [(mid+cos(v)*r*k, foot-sin(v)*r*k) for v in np.linspace(a, b, 111)]

    def crown(x):
        return foot-k*(.82+3.18*max(0, cos(x*.214))**1.6)

    def ridge(h):
        return [(mid+x*k, crown(x)-h) for x in np.linspace(-7, 7, 201)]

    d.polygon(ridge(0) + [(mid*2, foot), (0, foot)], (124, 255))
    for j in range(19):
        y = foot-j*28
        for i in range(27):
            x = i*72-36*(j%2)
            if y-28 > crown((x-mid)/k) - 4:
                d.rectangle((x, y-28, x+70, y), (rng.randint(99, 169), 255), (59, 255), 2)
                d.line((x+4, y-26, x+64, y-26), (199, 255), 3)
    # 桥孔下缘复用内拱半径，避免穿行时出现一线白边。
    for i in range(29):
        a, b = i*pi/29, (i+1)*pi/29
        d.polygon(arch(R, a, b)+arch(R+.47, a, b)[::-1],
                  (rng.randint(155, 214), 255), (38, 255), 4)
    for r, c, w in ((R+.5, 44, 11), (R+.55, 223, 5), (R+.39, 115, 3),
                    (R+.09, 82, 7), (R+.05, 229, 3), (R, 23, 9)):
        d.line(arch(r), (c, 255), w)
    d.polygon(arch(R-.016), (0, 0))
    d.polygon(ridge(25)+ridge(-15)[::-1], (166, 255))
    for h, color, width in ((-15, 34, 10), (0, 239, 9), (13, 51, 13), (23, 196, 6),
                            (44, 63, 9), (87, 31, 15), (91, 203, 4)):
        d.line(ridge(h), (color, 255), width)
    for i in range(-12, 13):
        a = i*7/12
        x, y = mid+a*k, crown(a)
        d.rectangle((x-9, y-104, x+9, y-15), (116, 255), (30, 255), 4)
        d.line((x+4, y-96, x+4, y-21), (214, 255), 4)
        d.rectangle((x-13, y-109, x+13, y-94), (62, 255))
        d.ellipse((x-11, y-127, x+11, y-104), (91, 255), (29, 255), 4)
        d.ellipse((x, y-123, x+7, y-116), (228, 255))
    for i in range(-35, 36):
        if i % 3:
            x, y = mid+i*7/36*k, crown(i*7/36)
            d.line((x, y-40, x, y-83), (82, 255), 5)
    return paint(image, 111)


@lru_cache(None)
def village(style):
    """粉墙、两坡硬山顶、木排窗、檐下阴影和临水埠头。"""
    r = Random(247+style)
    im = Image.new("LA", (590, 800))
    d = ImageDraw.Draw(im)
    eave = 266 + 43*(style%3)
    def line(points, value, w=3):
        d.line(points, (value, 255), w, joint="curve")

    def roof(x, y, width, height):
        # 瓦面不画成等色多边形，逐垄分水、露出一丝亮脊。
        def row(p):
            return [(x+width*(u*.64+.18 + (u-.5)*.48*p),
                     y+(p-1)*height - (2*u-1)**6*(33*p+18)) for u in np.linspace(0, 1, 55)]
        top, base = row(0), row(1)
        d.polygon(top+base[::-1], (46, 255))
        for a, b in zip(top, base):
            line([a, b], r.randrange(68, 125), 4)
        for v in (.3, .5, .7, .87):
            line(row(v), 56, 2)
        for pts in (base, top):
            line(pts, 24, 15)
            line([(u, v-6) for u, v in pts], 188, 4)
        for u, v in base:
            d.ellipse((u-4, v-2, u+4, v+6), (35, 255))
    d.rectangle((53, eave-57, 526, 780), (231, 255), (66, 255), 5)
    d.polygon([(52, eave-14), (526, eave-14), (486, eave+95), (53, eave+41)], (136, 255))
    for x in range(73, 511, 70):
        line([(x, eave-12), (x, 720)], 49, 11)
        for y, h in ((eave+37, 101), (eave+214, 488-eave)):
            d.rectangle((x+7, y, x+62, y+h), (30, 255), (83, 255), 6)
            for j in range(x+13, x+62, 12):
                line([(j, y+4), (j, y+h-3)], 122, 3)
            for j in (y+6, y+17, y+h-17, y+h-6):
                line([(x+12, j), (x+57, j)], 176, 2)
    if style % 2:
        d.rectangle((366, eave+6, 525, 737), (186, 255))
        d.rectangle((399, eave+66, 476, eave+153), (58, 255), (237, 255), 7)
        for x in range(414, 467, 10):
            line([(x, eave+76), (x, eave+143)], 169, 3)
    if style in (0, 3):
        # 山墙留白，别把整条巷子刷成窗棂。
        d.rectangle((62, eave+6, 511, 713), (228, 255))
        d.polygon([(62, eave+6), (511, eave+6), (490, eave+54),
                   (98, eave+86), (78, 713)], (135, 255))
        for x in (132, 349):
            y = eave+99
            d.rectangle((x, y-34, x+84, y+34), (34, 255), (157, 255), 5)
            for k in range(10, 80, 13):
                line([(x+k, y-31), (x+k, y+31)], 161, 3)
        d.rectangle((199, 566, 342, 713), (41, 255), (75, 255), 14)
        line([(270, 569), (270, 713)], 97, 6)
        for j in range(135):
            x, y = r.randrange(67, 498), r.randrange(672, 718)
            if not 191 < x < 357:
                line([(x, y), (x+6, y-5)], r.randrange(121, 200), r.randrange(1, 6))
    roof(48, eave+211, 484, 55)
    roof(37, eave, 501, 156)
    for y in range(717, 800, 28):
        for i in range(8):
            x = i*81 - r.randint(0, 25)
            d.rectangle((x, y, x+81, y+28), (r.randint(80, 155), 255), (43, 255), 3)
    for i in range(130):
        x, y = r.randrange(5, 115), r.randrange(674, 780)
        d.ellipse((x-6, y-4, x+6, y+4), (r.randrange(45, 174), 255))
    return paint(im, style)


@lru_cache(None)
def willow(style):
    r = Random(style+544)
    im = Image.new("LA", (680, 932))
    d = ImageDraw.Draw(im)
    for j in range(15):
        x0, y0 = r.uniform(18, 605), r.uniform(8, 238)
        d.line([(14, 566), (35, 282), (x0*.42, y0+62), (x0*.7, y0+21), (x0, y0)],
               (64, 255), 15-j, joint="curve")
        for n in range(91):
            u, v = r.gauss(x0*.78, 65), r.gauss(y0+24, 32)
            d.ellipse((u-8, v-5, u+8, v+5), (r.randrange(39, 149), 232))
        for i in range(8):
            x, y = x0+r.uniform(-28, 28), y0+r.uniform(-46, 33)
            length, a = r.randrange(230, 590), r.uniform(0, 7)
            c = r.randrange(21, 141)
            strand = [(x+.076*u+12*sin(a+u/71)+5*sin(u/42), y+u) for u in range(0, length, 15)]
            d.line(strand, (c, 246), 2)
            for u, v in strand:
                dx, dy = r.uniform(-19, 19), r.uniform(10, 29)
                d.polygon([(u, v), (u+dx*.6+4, v+dy*.42), (u+dx, v+dy),
                           (u+dx*.6-4, v+dy*.63)], (c+r.randrange(-12, 32), 242))
    return im


@lru_cache(None)
def bank():
    # 正午远岸原画的水天线；近处另作粉墙、拱桥和柳荫。
    with Image.open(Path(__file__).resolve().parents[2]/"art/illustrations/horizons.png") as im:
        ink = np.array(im.crop((727, 3, 1445, 721)).convert("L"), "f")
    return byte(ink*.64+86)


def sky(t, cx, horizon):
    x = 218 + (X-cx)*.55 + 14*sin(t*1.55)
    y = 478+(Y-horizon)*.63
    field = cv2.remap(bank(), *np.broadcast_arrays(x, y), cv2.INTER_LINEAR,
                      borderMode=cv2.BORDER_REFLECT_101).astype("f")
    # 拉高后露出的瓷白天光。
    field += (237-field)*clip((104-y)*.011) + 13*np.exp(-((X-350)/181)**2)
    scene = Image.fromarray(byte(field))
    d = ImageDraw.Draw(scene)
    for j in range(5):
        u, v = cx-126+39*j+98*(t-2), horizon-270+37*sin(j*3.6)-41*j
        a = 7*sin(t*10+j)
        d.line([(u-11, v-a), (u-4, v-.6*a), (u, v), (u+7, v-a), (u+11, v-a-2)], 64, 2)
    return scene


def stamp(canvas, image, x, y, width, height, mirror=False):
    """按投影尺寸只采样可见视口，y 为临水的下缘；负高画水中的倒影。"""
    l, r = max(0, int(x-width/2)), min(W, int(x+width/2+1))
    a, b = sorted((y-height, y))
    top, bottom = max(0, int(a)), min(H, int(b+1))
    if r <= l or bottom <= top:
        return
    sx = image.width / width * (-1 if mirror else 1)
    sy = image.height / height
    patch = image.transform((r-l, bottom-top), Image.Transform.AFFINE,
                            (sx, 0, image.width/2+(l-x)*sx, 0, sy, image.height+(top-y)*sy),
                            BILINEAR)
    canvas.paste(patch.getchannel(0), (l, top), patch.getchannel(1))


def shores(scene, t, cx, horizon, eye, height, near, far):
    for i in range(12, -1, -1):
        for side in (-1, 1):
            z = -7.8+4.34*i+.52*side
            distance = z + near
            if distance < 2 or (z > 0) != far:
                continue
            p = F/distance
            x = cx + ((5.55+.62*cos(i))*side-eye)*p
            y = horizon+height*p
            tall = (5.6+sin(i*3.9+side)*1.7)*p
            w = 4.22*p
            style = (i+side) % 4
            for sign in (1, -1):
                stamp(scene, village(style), x, y, w, tall*sign, side < 0)
            if i in (0, 2, 4, 6, 9) and ((i//2) % 2 == (side+1)//2):
                stamp(scene, willow(i%2), x-.67*p*side+8*sin(3*t), y-1.18*p,
                      5.28*p, 6.1*p, side > 0)


def underpass(scene, t, cx, horizon, eye, height, near, *, depth=3.94):
    """射线和筒拱相交。水面下按虚像延拓，券石的明暗随出洞距离变化。"""
    if near < -depth:
        return
    u, v = (X[:, ::2]-cx)/F, (horizon-Y[::2])/F
    a, b = u*u+v*v+1e-7, eye*u+height*v
    z = (np.sqrt(b*b+a*(R*R-eye*eye-height*height))-b)/a
    # 纵缝沿母线，横缝隔行错开。
    theta = np.arctan2(abs(height+v*z), eye+u*z)*9.55
    along = (z-near)*2.1
    seam = np.minimum(abs((theta+.5)%1-.5), abs((along+.5*(np.floor(theta)%2))%1-.5))
    light = 23+6*np.cos(np.floor(theta)*43 + np.floor(along)*4)
    light += 76*clip((z-near-2.1)*.54)**2-21*clip(1-seam*16)
    light += 17*clip(1-abs(seam-.085)*22)
    light += 13*np.sin(z*8+np.cos(theta*1.6+t*4)+t*4)**8
    mask = clip((near+depth-z)*48)*clip((z-near)*48)*ease(t, 1.66, 2.44)
    scene.paste(Image.fromarray(byte(light)).resize((W, H), BILINEAR), (0, 0),
                Image.fromarray(byte(mask*255)).resize((W, H), BILINEAR))


@lru_cache(None)
def cobalt():
    # 钴料由浓至淡，亮部是暖白胎。
    colors = [(4, 15, 47), (8, 44, 101), (16, 76, 145), (45, 117, 181),
              (109, 170, 209), (179, 216, 227), (232, 242, 236), (255, 250, 221)]
    lut = [np.interp(np.linspace(0, 7, 256), range(8), c) for c in zip(*colors)]
    return byte(np.array(lut).T)


def reflections(scene, t, horizon, shadow):
    paper, waves = wash()
    a = np.array(scene, "f")
    y = Y-horizon
    w = clip(y/490)
    chop = cv2.remap(waves, X+4*np.cos(.06*y+t*3), Y+60*t-5*np.cos(X*.017+2*t),
                     cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    phase = np.log(1+np.maximum(0, y)*.004)*212+chop*2.1+10*t
    cry = np.sin(phase+.6*np.sin(.019*X+t*5))
    ripple = (chop + .57*cry)*w
    # 两种折射尺度：远景仍可读出拱，近景逐渐被水纹打碎。
    field = cv2.remap(a, X + (27*ripple+paper*.042), Y + (16*ripple+paper*.061),
                      cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
    field += w*(129-field)*.49 + (11*cry+25*chop-19)*w
    stripe = np.exp(-((X-341-41*cry)/(39+85*w))**2)
    field += np.sqrt(w)*(43+99*stripe)*clip((cry+chop-.89)*1.65)
    field -= w*28*shadow
    value = field + paper*(.6+.21*w)
    rgb = cobalt()[byte(value)]
    gild = byte(clip((cry+chop-1.05)*2)*w*stripe*(1-shadow*.74)*234)
    result = Image.fromarray(rgb)
    result.paste((255, 225, 134), (0, 0, W, H), Image.fromarray(gild))
    return result


def canal(t, *, shift=0., rise=0., print_ink=False, depth=3.94):
    near = 1.4+(3.66-t)*5.75
    shadow = ease(t, 3.27, 3.86) * (1-ease(t, 4., 4.42))
    horizon = rise+532+35*sin(3*t-8)+94*ease(t, 3.88, 4.58)+910*ease(t, 4.55, 5.83)
    cx = 270+shift+28*sin((t-1.68)*3.25)
    eye = .56*sin((t-1.68)*2.35)*ease(t, 1.7, 2.16)
    height = 1.34-.54*ease(t, 1.78, 3.)+.25*sin(3.5*t)
    scene = sky(t, cx, horizon)
    shores(scene, t, cx, horizon, eye, height, near, True)
    def fringe(side, z):
        if near+z > 1.5:
            p = F/(near+z)
            x = cx+(side*4.21-eye)*p
            stamp(scene, willow(side+1), x+9*sin(t*4+side), horizon-.9*p, 5.45*p, 7.36*p, side > 0)

    fringe(-1, 4.5)
    fringe(1, 6.2)
    if not print_ink:
        underpass(scene, t, cx, horizon, eye, height, near, depth=depth)
    if near > .65:
        p = F/near
        for sign in (1, -1):
            stamp(scene, bridge(), cx-eye*p, horizon+height*p, 14*p, sign*785/132*p)
        shores(scene, t, cx, horizon, eye, height, near, False)
    # 垂到眼前的柳帘比埠头更快掠出视野。
    fringe(-1, -6.4)
    fringe(1, -3.)
    return reflections(scene, t, horizon, shadow)


@lru_cache(1)
def mural():
    return np.asarray(canal(1.65))


def opening(t, studio):
    """按 noon.glb 的轴心和转角追踪外壁上的原桥，不用第二个碗替换。"""
    lower = ease(t, .28, .97)
    pitch, yaw = 24-20*lower, -12.58*lower
    width = 385*exp(3.14*ease(t, .22, 1.9))
    scale = width/385
    # 对应 porcelain/glaze.py 的 wrap=883、h=260。
    a = radians(12.58+yaw)
    b = radians(pitch)
    depth = .83*cos(a)*cos(b)-.121*sin(b)
    p = width*.48*5.65/(5.65-depth)
    ax = 270+38*(1-lower)
    ay = 795-192*ease(t, .23, 1.26)
    bx, by = ax-p*.83*sin(a), ay-p*(.121*cos(b)+.83*cos(a)*sin(b))
    follow = ease(t, .22, .46)
    bx, by = 270+(bx-270)*follow, 700+(by-700)*follow
    if width > 5300:  # 此时上下边框都已落在碗壁内
        im = Image.new("RGB", (W, H))
    else:
        im = studio.base(t, zoom=scale, pan=bx-270, tilt=by-700, bowl=False,
                         spoon=scale < 3.45, props=scale < 3.45, blur=lower*3.4)
    # 让桌上第一瓣真的离开；取相邻的同一条漆纹补回去。
    px, py = round(bx+scale*36), round(by+scale*199)
    radius = int(12*scale)
    if py-radius < H:
        im.paste(im.crop((px-3*radius, py-radius, px-radius, py+radius)), (px-radius, py-radius))
    studio.bowl(im, bx, by, width, pitch=pitch, yaw=yaw)
    if t < .77:
        return im

    # 从瓣尖长出第一圈涟漪。并非两幅图混溶，窗格扫过时沿水纹揭开同心的桥孔。
    u, v = X-ax, Y-ay
    sag = u*u/width*(.13+.05*lower)
    dist = np.sqrt((u*.56)**2+(v+sag)**2)
    wave = dist-450*(t-.92)
    ripple = 7*np.sin(wave*.19)*np.exp(-((wave/52)**2))*ease(t, .85, .94)*(1-ease(t, 1.38, 1.76))
    field = cv2.remap(np.asarray(im), X+u*.002*ripple, Y+ripple, cv2.INTER_LINEAR,
                      borderMode=cv2.BORDER_REFLECT_101)
    frame = Image.fromarray(field)
    if t >= .9:
        unfold = ease(t, .91, 1.76)
        sx = min(1., width*.00056)
        sy = np.where(v < 0, min(1., width*.000331), min(1., width*.000185)).astype("f")
        texture = mural() if t <= 1.44 else np.asarray(canal(1.65+(t-1.65)*ease(t, 1.44, 1.77)))
        mx = 270 + u/sx + (ripple+u**3/width**2)*(1-unfold)
        my = 578 + (v+sag*(1-unfold)+ripple)/sy + 25*unfold
        image = cv2.remap(texture, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
        shade = byte(image*(.69+.31*unfold))
        d = np.sqrt((u/.29)**2 + ((v+sag)/np.where(v+sag > 0, .086, .164))**2)
        spread = ease(t, .9, 1.24)*width
        mask = clip((spread-d+wash()[0]*1.25)/(.13*width))
        frame.paste(Image.fromarray(shade), (0, 0), Image.fromarray(byte(mask*255)))

    sweep = u - (t-1.06)*1680 + .165*v + u*v/width*.85
    bars = clip((abs(np.sin(sweep*.034))-.092)*8)*clip((abs(np.cos(v*.043))-.08)*8)
    glow = np.exp(-((sweep/154)**2 + (v/(width*.126))**2))
    glare = glow*(59+93*bars)+66*np.exp(-(sweep/19)**2)
    glare += 111*np.exp(-(wave/6)**2)*ease(t, .89, .96)
    k = ease(t, .77, .98)*(1-ease(t, 1.23, 1.57))
    frame.paste((255, 249, 199), (0, 0, W, H), Image.fromarray(byte(glare*k)))
    return frame


# t、瓣心、瓣长、平面角、折转。光影随折转过脉络，掠过水面时压薄。
TRACK = np.array([
    (.22, 306, 897, 20, -21, .3), (.37, 328, 862, 36, 14, .56),
    (.62, 187, 704, 124, 165, .97), (.77, 195, 609, 97, 230, .26),
    (.92, 266, 628, 55, 312, .44), (1.19, 355, 545, 73, 405, .83),
    (1.52, 305, 676, 86, 495, .6), (1.79, 221, 693, 110, 530, .97),
    (2.06, 172, 765, 108, 543, .22), (2.28, 200, 713, 91, 566, .68),
    (2.66, 352, 654, 81, 510, .95), (2.96, 376, 711, 98, 442, .53),
    (3.29, 255, 663, 117, 358, .87), (3.57, 171, 749, 108, 372, .32),
    (3.83, 220, 712, 91, 400, .9), (4.11, 305, 688, 72, 345, .78),
    (4.4, 361, 746, 88, 356, .35), (4.56, 331, 692, 111, 306, .79),
    (4.93, 161, 563, 149, 208, .46), (5.31, 350, 467, 124, 135, .94),
    (5.51, 322, 512, 91, 200, .57), (5.69, 270, 464, 59, 272, .62),
    (5.95, 290, 351, 160, 375, .89), (6.31, 419, 486, 66, 480, .72),
    (6.52, 500, 704, 35, 538, .61), (6.65, 510, 691, 40, 564, .95),
    (7.04, 418, 981, 30, 733, .45), (7.15, 398, 974, 29, 748, .53),
    (7.38, 378, 998, 28, 711, .42)
])


def flight(t):
    i = np.searchsorted(TRACK[:, 0], t)
    if i == 0 or i == len(TRACK):
        return TRACK[0 if i == 0 else -1, 1:]
    a, b = TRACK[i-1:i+1]
    h = b[0]-a[0]
    u = (t-a[0])/h
    # 端点附近用单调三次插值，擦盘、沾水不穿过支点。
    def slope(j):
        if j == 0 or j == len(TRACK)-1:
            return 0
        l, r = np.diff(TRACK[j-1:j+2], axis=0)
        l, r = l[1:]/l[0], r[1:]/r[0]
        return np.where(l*r > 0, np.sign(l)*np.minimum(abs(l), abs(r)), 0)
    return (a[1:] + (b[1:]-a[1:])*u*u*(3-2*u)
            + h*u*(1-u)*((1-u)*slope(i-1)-u*slope(i)))


def petal(im, t):
    k = max(1-ease(t, .2, .36), ease(t, 6.72, 7.22))
    draw_petal(im, *flight(t), shadow=k)


def draw_petal(im, x, y, width, angle, roll, shadow=0., *, relief=0., warm=0.):
    """片中与桌上是同一片金叶；投影只在接近承托面时出现。"""
    r = round(width*.85)
    a = radians(angle)
    v, u = np.mgrid[-r:r, -r:r].astype("f")*2/width
    s = u*cos(a)+v*sin(a)
    h = np.sqrt(clip(1-s*s))*(.48+.241*s)*roll
    axis = .19*(1-s*s)*sin(a+1.3) + .13*s*s
    if relief:
        # 纸上的薄瓣向上弯起来，两侧截面渐近微距叶舟；同一条中脉不换位。
        h += relief*(clip(1-s*s)**.65*(.51+.15*s)*roll-h)
        axis += relief*(.145*s*s-.048-axis)
    q = (-u*sin(a)+v*cos(a)-axis)/(h+.002)
    edge = np.minimum((1-abs(q))*h, 1-abs(s)-.151*(1-relief)*np.exp(-(q/.32)**2)*clip(s))
    tint = clip(.29+s*.3-q*.22+.35*abs(q)+.2*np.cos(4*q+a))
    tint += .11*np.sin(q*29+4*s+a)+.37*clip(1-abs(q)*14)+.16*np.cos(q*8-s*3)
    tint += .36*clip(1-edge*16)
    color = byte(np.stack((246+tint*36, 107+tint*131, 2+154*clip(1.54*tint-.51)), -1))
    if relief:
        highlight = .14*s+.34*abs(q)**2+.40*clip(1-abs(q)*7)+.06*np.cos(7*q)
        leaf = np.stack((223+25*highlight+10*warm, 146+62*highlight+8*warm,
                         73+42*highlight+31*warm),-1)
        color = byte(color+(leaf-color)*relief)
    opacity = Image.fromarray(byte(255*clip(edge*width*.37+.17)))
    location = round(x)-r, round(y)-r
    if shadow > 0:
        k = min(1., shadow)
        shade = opacity.filter(ImageFilter.GaussianBlur(1+(1-k)*5)).point(lambda v: v*.76*k)
        im.paste((50, 34, 7), (location[0]-2, location[1]+3, location[0]+2*r-2,
                              location[1]+2*r+3), shade)
    glow = np.exp(-3.2*(u*u+v*v))*(64+49*roll)*(1.-relief)
    im.paste((255, 197, 35), (*location, location[0]+2*r, location[1]+2*r),
             Image.fromarray(byte(glow)))
    im.paste(Image.fromarray(color), location, opacity)


def wake(im, t):
    d = ImageDraw.Draw(im, "RGBA")
    for touch in (2.06, 3.57, 4.4):
        u = (t-touch)/.48
        if 0 <= u < 1:
            x, y = flight(touch)[:2]
            for i in range(4):
                w, h = (24+270*u)*(1-.16*i), (7+57*u)*(1-.16*i)
                b = y+15+453*u*u
                d.arc((x-w, b-h, x+w, b+h), 12+i*42, 332+i*42,
                      (251, 240, 175, int(192*(1-u))), 2)
    x, y = flight(t)[:2]
    k = ease(t, 1.73, 2.04)*(1-ease(t, 4.42, 4.73))
    gap = 20+min(100, min(abs(t-s) for s in (2.06, 3.57, 4.4))*255)
    # 水里留下一小簇断续的暖色虚像。
    for j in range(11):
        v = y + gap + j*3
        s = 14*sin(v*.4+t*6)+8*sin(j+t*9)
        r = (16+13*cos(.5*j-1))*(1-j*.067)
        d.line((x+s-r, v, x+s+r, v+1), (255, 188+5*j, 59, int((128-j*6)*k)), 2)
    rng = Random(466)
    for i in range(43):
        u = ((t*2+i/43) % 1)
        q, v = rng.uniform(-1, 1), rng.uniform(-1, 1)
        xp = x+q*(35+59*u)
        yp = y+41+u*212+12*v-46*(1-q*q)*(1-u)
        w = (1-u)*(3+12*v*v)
        d.line((xp-w, yp, xp+w, yp), (255, 201, 69, int(191*(1-u)*k)), 2)


def rim(im, studio, t):
    """一根金线弯成压在柳岸前的碗口。边缘的窄白镜面和两道青线同时放大。"""
    u = ease(t, 4.27, 5.73)
    y = -178+369*ease(t, 4.27, 5.18)+276*ease(t, 5.04, 5.73)
    x = X - 270 + 43*sin(4*t)*(1-u)
    edge = y + x*(.035-.18*sin(5*t)) - (.0001+.00185*u**3)*x*x
    z = Y-edge
    width = .8+19*u**6
    # 外壁的倒相柳影在碗口处被压薄。
    green = studio.horizon(t, tilt=-128.-143*u, pan=-48*u, zoom=1.11+u*.31)
    reflected = cv2.remap(np.asarray(green), X+6*np.sin(z*.016), Y+330+54*np.exp(-abs(z/53)),
                          cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)
    im.paste(Image.fromarray(reflected), (0, 0), Image.fromarray(byte(255*clip(1-z))))
    for offset, broad, col in ((4.8, 1.1, (4, 58, 117)), (3.1, .24, (21, 67, 130)),
                               (.8, 1.6, (255, 248, 214)), (0, 1., (166, 80, 14)),
                               (-.23, .73, (247, 172, 46)), (-.45, .22, (255, 254, 222))):
        mask = clip(width*broad-abs(z-offset*width)+.6)
        im.paste(col, (0, 0, W, H), Image.fromarray(byte(mask*255)))
    highlight = np.exp(-abs(z)/(23+u*24))*(.28+.72*np.exp(-((X-551+440*ease(t, 4.51, 5.64))/85)**2))
    im.paste((255, 238, 141), (0, 0, W, H), Image.fromarray(byte(240*highlight)))


def curtain(im, t):
    """破釉。外缘先占满，内缘再打开；交接时无需也不能透出结果的像素。"""
    dt = t-5.69
    x, y = X-270, Y-466
    r = np.sqrt(x*x+y*y)
    angle = np.arctan2(y, x)
    turn = angle+.0019*r-2.4*dt
    foam = np.sin(5*turn+dt*13)+.42*np.cos(9*turn+dt*5)+.22*np.sin(22*turn)
    spread = r*(1+.075*foam)
    outer = 1120*ease(t, 5.69, 5.87)
    inner = -80+1160*ease(t, CUT, 6.45)
    depth = np.minimum(outer-spread, spread-inner)
    paper, waves = wash()
    # 液膜不同厚度的釉色与金光，明暗取自同一流线，使开口前后连续。
    phase = spread*.044 + foam*1.12 - dt*32
    lines = np.sin(phase+.21*waves+.042*paper)
    lens = np.sin(phase*.29)+np.sin(3*turn+dt*7)+.16*waves
    light = 185 + 20*lines + 34*lens + .88*paper
    light += 48*clip((lines-.69)*6) + 158*np.exp(-r/129.)
    blue = cobalt()[byte(light)]
    blue[:, :, 1] = byte(blue[:, :, 1]+13.+7*lens)
    film = Image.fromarray(blue)
    caustic = 216*np.exp(-((depth-24)/4)**2) + 132*np.exp(-((lens-1.16)*7)**2)
    film.paste((255, 240, 173), (0, 0, W, H), Image.fromarray(byte(caustic)))
    # 仅滚边折射景物，交片切点完全处于厚釉之下。
    k = clip(1-abs(depth)/40.)
    offset = k*(17+5*lines)/(r+1)
    refracted = cv2.remap(np.asarray(im), X+offset*x, Y+offset*y, cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_REFLECT_101)
    out = Image.fromarray(refracted)
    out.paste(film, (0, 0), Image.fromarray(byte(255*clip(depth*.034))))
    return out


def render(t, studio):
    """取一帧绝对时刻，揭晓后的菜、题字和入格保留公共放映台的时间。"""
    t = float(t)
    if t <= .22:
        return studio.base(t)
    if t < 1.77:
        im = opening(t, studio)
    elif t < CUT:
        im = canal(t)
        if t < 4.72:
            wake(im, t)
        if t > 4.27:
            rim(im, studio, t)
    else:
        im = studio.final(t-CUT)
    petal(im, t)
    if 5.55 < t < 5.87:
        impact = ease(t, 5.55, 5.71)*(1-ease(t, 5.71, 5.87))
        u, v = X-270, Y-466
        flash = np.exp(-((u/91)**2+(v/58)**2))
        flash += np.exp(-((u/175)**2+(v/6)**2))
        im.paste((255, 245, 199), (0, 0, W, H), Image.fromarray(byte(192*impact*flash)))
    if 5.69 < t < 6.45:
        im = curtain(im, t)
    return im
