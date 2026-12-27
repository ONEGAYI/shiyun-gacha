"""午餐 · 一勺金澜。时间为绝对秒，独立取帧。"""
from functools import lru_cache
from math import cos, radians, sin, tau

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 540, 1200
REVEAL = 5.7


def _ease(lo, hi, t):
    k = max(0., min(1., (t - lo) / (hi - lo)))
    return k*k*(3 - 2*k)


def _rgb(r, g, b):
    return np.stack((r, g, b), axis=-1)


def _over(dst, src, alpha):
    dst += (np.asarray(src, np.float32) - dst) * alpha[..., None]


def _image(arr):
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def _patch(arr, x, y, r):
    """局部浮点坐标，半径归一化，不把小珠中心吸附到像素格。"""
    a, b = max(0, int(x-r-2)), min(W, int(x+r+3))
    c, d = max(0, int(y-r-2)), min(H, int(y+r+3))
    if b <= a or d <= c:
        return None
    return (arr[c:d, a:b], (np.arange(a, b, dtype='f') - x)/r,
            (np.arange(c, d, dtype='f')[:, None] - y)/r)


def _pearl(arr, x, y, r, stretch=1.):
    if r < .55:
        return
    patch = _patch(arr, x, y, r)
    if patch is None:
        return
    box, u, v = patch
    v = v/stretch
    rr = u*u + v*v
    # 鼓起的油珠是小凸透镜。边缘藏深色弯月，反侧的窗光折向珠底。
    z = np.sqrt(np.maximum(0, 1 - rr))
    lens = 1 - 1.64*z
    px = np.clip((x + r*u*lens).round().astype(int), 0, W-1)
    py = np.clip((y + r*v*lens*stretch).round().astype(int), 0, H-1)
    col = arr[py, px] * (.28 + .67*z)[..., None]
    arc = np.exp(-130*(rr-.67)**2) * np.maximum(0, v + .52*u)**2
    window = np.exp(-34*(u+.37)**2 - 85*(v+.54-.55*u)**2)
    glint = (np.exp(-190*((u+.11)**2 + (v+.54)**2)) +
             np.exp(-210*(rr-.91)**2)*np.clip(.6-v, 0, 1))
    if r > 35:
        pane = np.exp(-80*(v+.64-.39*(u+.36))**2 - 12*(u+.38)**2)
        window += .57*pane*np.clip(1.8*np.sin(20*u+7*v), 0, 1)
        glint += np.exp(-1390*(rr-.81)**2)*np.clip(v-.37*u, 0, 1)
    col += (.12+arc)[..., None] * np.float32([230, 155, 32])
    col += (window + .9*glint)[..., None] * np.float32([345, 290, 238])
    _over(box, col, np.clip(.5 + (1-rr)*.5*r, 0, 1))


def _splash(arr, under, t):
    """近侧汤面包住下沉的匙尖，再让飞起的细珠回落。"""
    strength = _ease(.65, .72, t)*(1-_ease(.79, .91, t))
    if not strength:
        return
    x, y = 263, 675
    patch, u, v = _patch(arr, x, y, 93)
    water, _, _ = _patch(under, x, y, 93)
    depth = v + .38*u + .087*np.sin(6*u + 17*t) - 1.19 + 1.38*strength
    q = u*u + (v+.38*u)**2*1.89
    opacity = np.clip((1-q)*3., 0, 1)
    # 面条和汤面挡在匙头前，只有弯月形的波峰反光。
    _over(patch, water, np.clip(18*depth, 0, 1)*opacity)
    _over(patch, (255, 168, 31), .59*np.exp(-28*depth**2)*opacity)
    _over(patch, (255, 247, 188), np.exp(-890*depth**2)*opacity)
    age = (t-.65)/.26
    for a, b, c in np.random.default_rng(452).random((24, 3)):
        xx = x+(a-.5)*(111+125*age)
        yy = y-(b*396+119)*age*(1-age)-.37*(xx-x)
        _pearl(arr, xx, yy, (2+6*c**2)*strength)


def _soup(im, pose, t, under):
    """从匙面反投影取样，匙与汤共用俯角、侧倾和近大远小。"""
    x, y, length, angle, pitch, roll = pose
    scale = length/(.74*sin(radians(pitch)) + .34)
    ca, sa = cos(radians(angle+90)), sin(radians(angle+90))
    cp, sp = cos(radians(pitch)), sin(radians(pitch))
    cr, sr = cos(radians(roll)), sin(radians(roll))
    # 横截面半径、纵截面半径、液面高度（相对匙心），来自 market.spoon。
    plane = np.array([[.152*cr, 0., -.046*sr],
                      [-.152*sr*cp, .201*sp, -.046*cr*cp],
                      [-.152*sr*sp/4.1, -.201*cp/4.1, 1-.046*cr*sp/4.1]])
    face = np.array([[ca*scale, -sa*scale, 0],
                     [sa*scale, ca*scale, 0], [0, 0, 1]]) @ plane
    arr = np.array(im, dtype='f')
    radius = scale*.27
    patch = _patch(arr, x, y, radius)
    if patch is not None:
        dst, px, py = patch
        m = np.linalg.inv(face).astype('f')
        a, b, c = (radius*(i*px+j*py) + k for i, j, k in m)
        u, v = a/c, b/c
        q = u*u+v*v
        fill = _ease(.68, .81, t)
        ripple = np.sin(22*q-26*t+3*u)
        ns = .48 - .36*v + .17*np.sin(5*u+3*v+7*t) + .05*ripple
        shine = (np.exp(-110*(v+.46+.12*np.sin(6*u+4*t)+.23*u)**2) +
                 np.exp(-580*(q-.88+.016*ripple)**2))
        soup = _rgb(241 + 43*ns, 99 + 118*ns, 8 + 40*ns)
        soup += shine[..., None] * np.float32([95, 100, 159])
        _over(dst, soup, np.clip((fill-q)*.065*scale, 0, 1))
        rng = np.random.default_rng(73)
        for f, h, size in rng.random((38, 3)):
            r = (.76+.13*h if size < .8 else .7*h)*fill
            phi = f*tau + 1.23*t + .2*sin(11*t+f*8)
            i, j, z = face @ [r*cos(phi), r*sin(phi), 1]
            if fill > .2:
                _pearl(arr, x+float(i/z), y+float(j/z), scale*(.003+.013*size**4)*fill)
    if under is not None:
        _splash(arr, under, t)
    i, j, z = face @ [-.36, .68, 1]
    return _image(arr), (x+float(i/z), y+float(j/z))


def _scoop(t, studio):
    if t <= .16:
        return studio.base(t), None
    lift = _ease(.16, .60, t)
    dip = _ease(.52, .74, t)
    up = _ease(.77, 1.22, t)
    pour = _ease(1.16, 1.52, t)
    dive = _ease(1.32, 1.69, t)
    zoom = 1 + .65*_ease(.16, .81, t) + .63*up
    pan = -212*_ease(.24, .71, t) + 141*up
    im = studio.base(t, pan=pan, tilt=48*dip+105*up+178*dive,
                     zoom=zoom, spoon=False, blur=up*7+21*dive)
    x = 417-54*lift-95*dip+41*up+27*pour+72*dive
    y = 910-365*lift+120*dip-187*up-72*pour-800*dive
    length = 180*zoom + 234*up + 475*dive
    angle = -55+26*lift-16*dip+17*up-23*pour
    pitch = 42+9*lift-16*dip+23*up-11*pour
    roll = -19*lift + 20*dip + 24*pour
    pose = x, y, length, angle, pitch, roll
    under = np.asarray(im) if .65 < t < .91 else None
    studio.spoon(im, *pose, lift=330*lift-302*dip+342*up+800*dive)
    if t <= .65:
        return im, None
    return _soup(im, pose, t, under)


@lru_cache(maxsize=1)
def _backlight():
    """失焦的窗外树影和逆光散景；也是汤绸起伏时折射的光源。"""
    rng = np.random.default_rng(611)
    y, x = np.indices((1440, 720), dtype='f')
    key = np.exp(-((x-478+.37*y)/224)**2 - ((y-392)/407)**2)
    bounce = np.exp(-((x-611)/421)**2 - ((y-1260)/345)**2)
    jade = np.exp(-((x-11)/246)**2 - ((y-918)/383)**2)
    env = _rgb(76+215*key+155*bounce-38*jade,
               16+211*key+61*bounce+56*jade,
               9+131*key+6*bounce+50*jade)
    for blur, count, size, step in ((26, 68, 166, 4), (6, 134, 52, 3), (2, 115, 18, 2)):
        layer = Image.new('RGB', (720//step, 1440//step))
        draw = ImageDraw.Draw(layer)
        for a, b, r, c in rng.random((count, 4)):
            xx, yy, rr = a*layer.width, b*layer.height, (r*r+.08)*size/step
            light = 133*c*c
            draw.ellipse((xx-rr, yy-rr, xx+rr, yy+rr),
                         (int(light), int(light*.8), int(light*.49)))
        blur_map = layer.filter(ImageFilter.GaussianBlur(blur/step))
        env += cv2.resize(np.asarray(blur_map), (720, 1440))
    return np.clip(env, 0, 267)


def _river(t, base=None, lip=None):
    """顺着汤线俯冲。先用鼓起的珠头满遮镜头，后段同一片汤面扭入涡心。"""
    y, x = np.mgrid[0:H:800j, 0:W:360j].astype('f')
    rush = _ease(1.41, 1.66, t)
    bend = _ease(1.61, 2.13, t)
    wind = _ease(4.21, 5.12, t)
    dx, dy = x-270, y-617
    if wind:
        # 近轴比远处流速高。把视线反向旋入涡心，持续带走原来的纵向流纹。
        dist = np.sqrt(dx*dx + dy*dy)
        theta = wind * (11.6 - 4.85*np.log1p(dist/88)) + 5.2*max(0, t-4.75)**2
        ca, sa = np.cos(theta), np.sin(theta)
        dx, dy = ca*dx-sa*dy, sa*dx+ca*dy
    passage = min(1., (t-1.29)/.36)
    start_x, start_y = lip or (270, -380)
    wave = (dy + 478*t + 186*sin(.84*t))*.0064
    # 初段细流从匙唇生长。镜头越过水滴最厚处后，浪尖折成 S，露出背光。
    width = (42+609*rush)*(1-bend) + (167 + 40*np.cos(1.48*wave+1.3*t))*bend
    if lip:
        fall = np.maximum(0, y-start_y)
        width *= (rush + (1-rush)*(.72 + .21*np.cos(.027*fall) +
                  .0032*fall)*_ease(1.28, 1.37, t))
        width = np.minimum(width, 37+.63*fall+.0029*fall**2)
    width *= 1 - wind*.35
    width *= .96 + .09*np.sin(3.7*wave+5*t) + .046*np.sin(6.6*wave-7*t)
    center = (start_x-270)*(1-rush) - (1-np.exp(-np.maximum(0, y-start_y)*.01))*64*(1-rush)
    center += bend*(146-112*wind)*np.sin(wave*.93 + 1.31*t)
    u = (dx-center) / width
    phase = wave + .69*np.sin(1.9*wave+4*t+.7*u)
    u += .033*np.cos(phase+6*u) + .037*np.sin(2*wave+2.3*u+5*t)
    edge = abs(u)
    if lip:
        # 瓷匙离开上沿后仍保留同一条液柱，避免缩放图层或切镜。
        front = start_y + 2290*passage**2
        edge = np.sqrt(edge*edge + (np.maximum(0, y-front)/width)**2 +
                       (np.maximum(0, start_y-y)/(width*.55))**2)
    h = .98 - edge
    profile = np.sqrt(np.maximum(0, 1-u*u))
    thread = 5.1*u + 1.14*np.sin(phase+2*u) + .56*np.sin(3.7*wave+2*t+3*u)
    fold = (.78*np.sin(thread) + .35*np.sin(2.7*thread+wave) +
            .14*np.sin(7.3*thread+3*phase) + .052*np.sin(17*thread+2*wave))
    # 折射随液柱曲率及局部薄膜变化，叠加深琥珀吸收、焦散细丝、反射窗沿。
    env = _backlight()
    ix = 352+186*np.sin(1.83*u+fold+.2*phase)
    iy = 720+661*np.sin(.35*wave-.7*fold+1.16*u)
    ray = cv2.remap(env, ix, iy, cv2.INTER_LINEAR)
    caustic = np.exp(-17*(fold-.45)**2)
    trans = .44 + .37*profile + .26*fold
    direct = .5 + .5*np.sin(phase*.73+1.81*u)
    light = (caustic*.46 + .53*direct + .22 + .11*fold)
    col = ray*trans[..., None]*np.float32([.74, .43, .22])
    col += _rgb(58+158*light, 13+137*light, 2+23*light)
    shine = (np.exp(-2400*(h-.022)**2) + .64*np.exp(-410*(h-.121+.037*fold)**2) +
             .72*np.exp(-330*(fold-.94)**2)*direct +
             .52*np.exp(-110*(fold+.74)**2)*(1-direct))
    # 在光带两侧挂出受表面张力牵引的碎油，宽窄和高光随折面走。
    sheen = np.sin(34*wave + 8*u + 3*np.sin(72*u+wave))
    spec = np.exp(-132*(h-.053-.059*sheen)**2)*np.maximum(0, sheen)**5
    shine += .87*spec
    col += shine[..., None]*np.float32([254, 242, 199])
    alpha = np.clip(h*width*.56+.5, 0, 1)
    if lip:
        # 从匙中液面连成一体，不在接触处画截断的亮边。
        alpha *= np.clip(.18 + (y-start_y)*.04 + rush, 0, 1)
    # 绸带剥开的薄边，比主流更轻、更透。
    if bend:
        strand = h + .24 + .19*np.cos(wave+2*t+u)
        filament = np.exp(-480*(strand+.03*fold)**2)
        alpha = np.maximum(alpha, bend*filament)
        col += filament[..., None]*np.float32([136, 120, 38])
    if base is None:
        bg = cv2.getRectSubPix(env, (W, H), (349+57*cos(t*1.8), 674+56*sin(t*1.3)))
        base = _image(bg)
    mask = Image.fromarray(np.uint8(alpha*255)).resize((W, H), Image.Resampling.BILINEAR)
    base.paste(_image(col).resize((W, H), Image.Resampling.BICUBIC), mask=mask)
    return base


def _ring(arr, x, y, radius, angle, pitch, chili):
    """斜切的空心葱、椒。分开切面、迎光外皮和背光内壁，不把整圈压成椭圆。"""
    size = radius*1.24
    patch = _patch(arr, x, y, size)
    if patch is None:
        return
    dst, px, py = patch
    u = 1.24*(px*cos(angle)+py*sin(angle))
    v = 1.24*(py*cos(angle)-px*sin(angle))
    thick = (.17 if chili else .245)*cos(pitch)
    foreshorten = sin(pitch)
    top = (v+thick)/foreshorten
    bot = (v-thick)/foreshorten
    a = np.arctan2(top, u)
    ripple = (.067 if chili else .033)*np.sin(3*a+1)+.037*np.sin(5*a-.3)
    ripple += .013*np.cos(11*a)+.005*np.cos(27*a)
    outer = .951+ripple
    inner = (.64 if chili else .70) + 1.35*ripple + .024*np.sin(7*a)
    if chili:
        inner -= .092*np.exp(-20*(1+np.cos(3*a+1)))
    rf = np.sqrt(u*u+top*top)
    rb = np.sqrt(u*u+bot*bot)
    # 投影轮廓是前、后两个截面及其间直纹面的并集。
    lo = np.sqrt(u*u + (np.maximum(0, abs(v)-thick)/foreshorten)**2)
    hi = np.maximum(rf, rb)
    cover = np.clip(.5 + np.minimum(outer-lo, hi-inner)*radius, 0, 1)
    cut = np.clip(.5 + np.minimum(outer-rf, rf-inner)*radius, 0, 1)
    back = rf < inner
    light = np.clip(.41-.37*u-.28*sin(angle)-.29*back, 0, 1)
    rib = np.sin(u*81+4*v) + .45*np.sin(174*u+v) + .54*np.cos(36*u-4*v)
    lit = np.clip(light + .028*rib, 0, 1)
    # 薄切面的纤维、边沿透光与表皮竖向窄高光。
    flesh = np.clip((rf-inner)/(outer-inner), 0, 1)
    pulp = (.6+.27*np.sin(flesh*5+.24*np.sin(31*a))+.11*np.cos(5*a) +
            .04*np.cos(87*a+flesh*4) + .025*np.sin(173*a))
    if chili:
        skin = _rgb(112+178*lit, 6+28*lit, 6+4*lit)
        face = _rgb(216+71*pulp, 17+57*pulp, 7+16*pulp)
    else:
        skin = _rgb(18+61*lit, 65+141*lit, 8+17*lit)
        face = _rgb(76+138*pulp, 156+109*pulp, 12+77*pulp)
    _over(skin, face, cut)
    wet = (np.exp(-1100*(u+.42+.062*rib)**2) +
           .34*np.exp(-195*(u+.24)**2))*(1-cut)*light
    flare = (np.exp(-2180*(rf-inner-.024)**2) +
             np.exp(-2010*(rf-outer+.039)**2))
    wet += flare * np.clip(.47+.63*np.sin(5*a+angle), 0, 1)
    wet += np.exp(-1200*(hi-inner)**2)*.6
    skin += wet[..., None]*np.float32([157, 187, 136])
    _over(dst, skin, cover)
    # 汤滴粘在切口上，椒籽随薄膜一同转动。
    if radius > 28:
        for i in range(9):
            theta = 2.4*i + .38
            ring = .77 + .065*sin(3*theta+1)
            du = ring*cos(theta)
            dv = ring*sin(theta)*foreshorten - thick
            xx = x+radius*(du*cos(angle)-dv*sin(angle))
            yy = y+radius*(du*sin(angle)+dv*cos(angle))
            _pearl(arr, xx, yy, radius*(.035+.021*sin(i*17)))
        if chili:
            for theta in (1.65, 1.91, 3.81):
                du = .53*cos(theta)
                dv = .53*sin(theta)*foreshorten - thick
                xx = x+radius*(du*cos(angle)-dv*sin(angle))
                yy = y+radius*(du*sin(angle)+dv*cos(angle))
                _leaf(arr, xx, yy, radius*.084, angle+theta+.65, True)


def _leaf(arr, x, y, radius, angle, sesame):
    patch = _patch(arr, x, y, radius)
    if patch is None:
        return
    dst, px, py = patch
    u = px*cos(angle)+py*sin(angle)
    v = py*cos(angle)-px*sin(angle)
    if sesame:
        r2 = u*u + ((v+.04*u*u)/(.41-.104*u))**2
        light = np.maximum(0, 1-r2-.91*v+.26*u)
        color = _rgb(206+77*light, 138+116*light, 77+104*light)
        _over(dst, color, np.clip(.5+.32*radius*(1-r2), 0, 1))
    else:
        v += .127*np.sin(u*3.3) + .08*u*u
        w = .47+.031*np.sin(21*u)+.014*np.sin(47*u+v)
        shape = 1-u*u-abs(v/w)**1.4
        vein = np.cos(23*(u-abs(v)*.97)+v*4)
        l = (.59+.21*np.sin(8*u+5*v)+.25*np.sin(9*v) +
             .27*np.exp(-32*(1-vein)) + .55*np.exp(-1800*v*v))
        color = _rgb(10+103*l, 50+138*l, 12+17*l)
        _over(dst, color, np.clip(.5+radius*.32*shape, 0, 1))


@lru_cache(maxsize=1)
def _garnishes():
    # 时间为最近画心的一拍，最后一列为半径。主角彼此错峰，留足透亮的汤隙。
    cast = [
        ('onion', 2.25, 198, 126), ('pepper', 2.94, 311, 144),
        ('pearl', 3.68, 248, 123), ('leaf', 3.47, 98, 109),
        ('onion', 3.85, 404, 87), ('pepper', 4.25, 116, 64),
        ('onion', 4.61, 309, 77),
    ]
    rng = np.random.default_rng(211)
    for kind, n, r in [('leaf', 5, 61), ('pepper', 5, 41), ('onion', 8, 39),
                       ('sesame', 59, 21), ('pearl', 198, 28)]:
        for a, b, c in rng.random((n, 3)):
            cast.append((kind, 1.63+3.38*a, 34+472*b, 2+(r-2)*c**2))
    return [(kind, beat, x, r, float(rng.uniform(0, tau))) for kind, beat, x, r in cast]


def _flight(im, t):
    """由汤线中升起，在俯冲的镜头前擦过；收涡时顺流旋进。"""
    arr = np.array(im, dtype='f')
    spin = _ease(4.21, 5.34, t)
    entry = _ease(1.42, 1.96, t)
    close = (1-.82*spin)*entry
    items = []
    for kind, beat, x0, radius, phase in _garnishes():
        dt = min(t, 4.29)-beat
        depth = 1.41**(1.86*dt)
        z = depth*close
        dx = x0-270 + 153*(sin(dt*2.55+phase)-sin(phase))
        dy = -dt*(869+201*sin(phase))
        a = -spin*(5.3+4.2*depth)
        x = 270 + z*(dx*cos(a)-dy*sin(a))
        y = 617 + z*(dy*cos(a)+dx*sin(a))
        r = z*radius*_ease(-1.28, -.52, dt)
        if r < .83 or x < -1.3*r or x > W+1.3*r or y < -1.3*r or y > H+1.3*r:
            continue
        items.append((r, kind, x, y, phase, a, dt))
    for r, kind, x, y, phase, a, dt in sorted(items):
        angle = phase+dt*(3.34+sin(phase))+a
        pitch = .89+.30*sin(5.3*dt+phase)
        if kind == 'pearl':
            _pearl(arr, x, y, r, .91+.082*sin(angle))
        elif kind in ('onion', 'pepper'):
            _ring(arr, x, y, r, angle, pitch, kind == 'pepper')
        else:
            _leaf(arr, x, y, r, angle, kind == 'sesame')
    return _image(arr)


@lru_cache(maxsize=1)
def _cloud():
    """汽团随气流移动，在同一个多尺度密度场里取样。"""
    rng = np.random.default_rng(806)
    field = np.zeros((960, 960), 'f')
    for level in range(6):
        side = 9 << level
        octave = rng.standard_normal((side, side), 'f')
        field += .57**level * cv2.resize(octave, field.shape, interpolation=cv2.INTER_CUBIC)
    return field


def _steam(im, s):
    # 两股互卷的湿热气流，汽头向外飞、汽尾从中央打开；底片只在全遮挡时切换。
    y, x = np.indices((600, 270), 'f')
    x = x*2-270
    y = (y*2-590+207*s)*.91
    d = np.sqrt(x*x + y*y)
    grow = _ease(-.47, -.04, s)
    clear = _ease(.01, .54, s)
    r = 801*grow
    # 最远角到汽心约 710px，再留 94px 湍动和 224px 羽化边。
    hole = 1050*clear
    spin = 1.6*s + 1.25*np.exp(-d/230)
    ca, sa = np.cos(spin), np.sin(spin)
    size = 1.28-.67*grow-.21*clear
    u = 480 + (ca*x - sa*y)*size
    v = 480 + (sa*x + ca*y)*size + 118*s

    def plume(xx, yy):
        return cv2.remap(_cloud(), xx, yy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)

    swirl = plume(u, v)
    gust = plume(632-v+swirl*19, u+86*s+swirl*27)
    turbulence = np.tanh(.54*gust+.36*swirl)
    distance = d + turbulence*(27+67*grow)
    rim = np.exp(-((distance-.75*r)/(38+82*grow))**2)
    tail = np.exp(-((distance-hole+118)/68)**2)
    full = _ease(-.17, -.05, s)
    outer = np.clip((r-distance)/84, 0, 1)
    density = np.clip(.18+1.09*grow+rim+.14*gust, 0, 1)
    alpha = full + (1-full)*outer*density*_ease(-.47, -.38, s)
    alpha *= np.clip((distance-hole+224)/124, 0, 1)
    mist = (1.2-.8*full+.36*clear)*(.5+turbulence*.45)
    hot = (rim*(1-full) + tail*clear)
    vapor = _rgb(255-5*mist, 252-46*mist+44*hot, 219-121*mist+72*hot)
    mask = cv2.resize(np.uint8(alpha*255), (W, H))
    im.paste(_image(cv2.resize(vapor, (W, H))), mask=Image.fromarray(mask))
    return im


def _serve(s, studio):
    im = studio.final(s)
    if s < .54:
        return _steam(im, s)
    if .58 < s < 1.21:
        # 接母景落盘涟漪的前弧，细碎的油光依次亮起。
        arr = np.array(im, dtype='f')
        q = _ease(.58, 1.21, s)
        for a, b, c in np.random.default_rng(887).random((41, 3)):
            phi = .37+2.4*a
            r = 139+165*q+35*c
            _pearl(arr, 270+r*cos(phi), 788+.52*r*sin(phi),
                   .12+sin(q*3.14)*(1+4*b**3), .69)
        im = _image(arr)
    if s > 1.03:
        enter = _ease(1.03, 1.55, s)
        j = max(0, s-1.55)
        bounce = sin(27*j)*np.exp(-9*j)
        studio.spoon(im, 615-244*enter+11*bounce, 877+114*enter-9*bounce,
                     180., -81+43*enter+5*bounce, 43., -13*(1-enter), 86*(1-enter))
    return im


def render(t, studio):
    if t >= REVEAL:
        return _serve(t-REVEAL, studio)
    if t < 1.67:
        im, lip = _scoop(t, studio)
        if t <= 1.29:
            return im
        frame = _river(t, im, lip)
    else:
        frame = _river(t)
    if t > 1.42:
        frame = _flight(frame, t)
    return _steam(frame, t-REVEAL) if t > 5.23 else frame
