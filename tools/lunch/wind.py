"""推窗走牌 · 午间穿堂风，按绝对秒取景。"""

from functools import lru_cache
from math import cos, exp, pi, sin

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H, F = 540, 1200, 760.
LAND = 5.7
HITS = (1.54, 1.80, 2.04, 2.26, 2.47, 2.67, 2.86, 3.04, 3.21,
        3.37, 3.52, 3.66, 3.79, 3.91, 4.02, 4.12, 4.21, 4.30)
LAST = len(HITS)-1
STEP = np.array((136., 0., -116.))
# 局部坐标 y 向下、z 远离镜头。两端切角的板坯，132 × 322 × 24。
CORNERS = np.array([[-53, -161], [53, -161], [66, -148], [66, 148],
                    [53, 161], [-53, 161], [-66, 148], [-66, -148]])
FACE = np.array([[-66, -161], [66, -161], [66, 161], [-66, 161]])


def _ease(t, a, b):
    u = min(1., max(0., (t - a) / (b - a)))
    return u*u*(3 - 2*u)


def _point(x, y, z):
    return np.array([(x - W/2)*z/F, (y - H/2)*z/F, z])


def _screen(p):
    return p[..., :2] * F / p[..., 2:] + (W/2, H/2)


def _levels(im):
    # 预乘透明边，斜视、远景选近邻一级再做透视采样。
    out = [im.convert("RGBa")]
    while min(out[-1].size) > 54:
        out.append(out[-1].reduce(2))
    return out


def _map(im, texture, quad, light=1.):
    """相机坐标平行四边形，顶点从左上顺时针。裁到可见区才采样。"""
    uv = _screen(quad)
    x, y = np.maximum(0, np.floor(uv.min(axis=0)).astype(int))
    r, b = np.minimum(im.size, np.ceil(uv.max(axis=0)).astype(int))
    if x >= r or y >= b:
        return
    cross = np.diff(uv[:3], axis=0)
    area = abs(np.linalg.det(cross))
    if area < 2:
        return
    tex = texture[0]
    for mip in texture[1:]:
        if mip.width * mip.height < .72*area:
            break
        tex = mip
    p, q, _, s = quad
    inv = np.linalg.inv(np.column_stack(((q-p)/tex.width, (s-p)/tex.height, p)))
    h = inv @ np.array(((1., 0., x-W/2), (0., 1., y-H/2), (0., 0., F)))
    crop = tex.transform((r-x, b-y), Image.Transform.PERSPECTIVE, (h/h[2, 2]).ravel()[:8],
                         Image.Resampling.BILINEAR).convert("RGBA")
    if abs(light-1) > .015:
        crop = crop.point([min(255, round(i*light)) for i in range(256)]*3 + list(range(256)))
    im.paste(crop, (x, y), crop)


def _wood(w, h, tint, seed):
    rng = np.random.default_rng(seed)
    x, y = np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32)[:, None]
    grain = x + 4*np.sin(y*.011 + x*.03) + 1.5*np.cos(y*.025 - x*.056)
    stripe = .036*np.cos(grain*1.4) + .045*np.sin(grain*.32) + .045*np.cos(grain*.076)
    stripe += rng.normal(0, .025, (h, w))
    color = np.array(tint, np.float32)
    return Image.fromarray(np.clip(color*(1 + stripe[:, :, None]), 0, 255).astype("uint8"))


@lru_cache(None)
def _shutter():
    # 朱榫、绦环板与步步锦：每道格心有阴槽，铜环压在中央边梃。
    w, h = 280, 1200
    mask = Image.new("L", (w, h))
    m = ImageDraw.Draw(mask)
    im = _wood(w, h, (103, 48, 28), 11)
    g = ImageDraw.Draw(im)
    def slat(points, size):
        m.line(points, 255, size, joint="curve")
        for n, col in ((0, "#281818"), (3, "#ce8851"), (5, "#62301d"), (9, "#8d4727")):
            if size > n:
                g.line(points, col, size-n, joint="curve")

    for x in (58, 206):
        slat([(x, 22), (x, 1178)], 11)
    for yc in (195, 465, 735, 1005):
        for x in (24, 196):
            slat([(x, yc-70), (x+44, yc-70), (x+44, yc+70), (x, yc+70)], 9)
        slat([(24, yc-135), (245, yc-135)], 15)
        for dx, k in ((62, 11), (46, 7)):
            slat([(132, yc-dx), (132+dx, yc), (132, yc+dx),
                  (132-dx, yc), (132, yc-dx)], k)
        for d in (-1, 1):
            slat([(132, yc+d*60), (132, yc+d*135)], 11)
            for e in (-1, 1):
                slat([(132+e*32, yc+d*33), (132+e*32, yc+d*100),
                      (132+e*76, yc+d*100)], 9)
        ring = (114, yc-18, 150, yc+18)
        m.ellipse(ring, outline=255, width=9)
        g.ellipse(ring, outline="#381b17", width=9)
        g.ellipse(ring, outline="#ecad59", width=3)
    for n, col in [(36, "#311812"), (33, "#efae6f"), (31, "#5a271a"), (27, None),
                   (8, "#311816"), (5, "#b9683e"), (2, "#291213")]:
        m.rectangle((0, 0, w-1, h-1), outline=255, width=n)
        if col is not None:
            g.rectangle((0, 0, w-1, h-1), outline=col, width=n if n <= 8 else 2)
            g.rectangle((n-2, n-2, w-n+1, h-n+1), outline=col, width=2)
    for y in (32, 523, 1126):
        g.rounded_rectangle((246, y, 279, y+45), 4, "#864425", "#ffd989", 2)
        for k in (10, 35):
            g.ellipse((258, y+k-4, 266, y+k+4), "#593220", "#efb766", 2)
    g.ellipse((251, 533, 273, 555), "#c98235", "#ffe19c", 3)
    ring = (241, 542, 276, 594)
    m.ellipse(ring, outline=255, width=7)
    g.ellipse(ring, outline="#572514", width=7)
    g.ellipse((242, 543, 275, 592), outline="#ffc468", width=4)
    g.arc((242, 543, 275, 592), 0, 130, "#fff8ba", width=3)
    im.putalpha(mask)
    return _levels(im)


def _windows(im, t):
    if t >= 1.53:
        return
    back = _ease(t, .22, .6)
    # 用屏幕上内缘的退速反解镜距，避免门环在第一帧跳到画面中心。
    depth = F*37 / (373 - 337*back)
    g = ImageDraw.Draw(im)
    for side in (-1, 1):
        u = t - .035*side
        swing = 1.48*_ease(u, .54, 1.10) - .08*_ease(u, 1.10, 1.23)
        width = 251 + 158*_ease(t, 1.16, 1.52)
        hinge = np.array([side*width, 0., depth])
        post = round(W/2 + side*width*F/depth)
        for offset, col in ((7, "#2f211c"), (2, "#ac633b"), (-1, "#583025"),
                            (-9, "#261715"), (-13, "#854026")):
            x = post-side*offset
            if 0 <= x <= W:
                g.rectangle((min(x, W/2*(side+1)), 0, max(x, W/2*(side+1)), H), col)
        dx = np.array([-side*214*cos(swing), 0., 214*sin(swing)])
        dy = np.array([0., 807., 0.])
        quad = hinge + np.array([-dy, dx-dy, dx+dy, dy])
        _map(im, _shutter(), quad + (side*17*sin(swing), 0., 23*cos(swing)), .47)
        _map(im, _shutter(), quad, .85+.3*sin(swing))


@lru_cache(None)
def _light():
    # 穿过格心的硬日光，空气中的侧光用两层软边。
    y, x = np.mgrid[0:H:4, 0:W:4].astype(np.float32)
    d = x + .49*y
    shafts = np.exp(-((d-482)/74)**2) + .55*np.exp(-((d-658)/43)**2)
    shafts += .22*np.exp(-((d-253)/31)**2) + .22*np.exp(-((d-550)/264)**2)
    shade = np.minimum(1, ((x-260)/330)**2 + ((y-580)/770)**2)
    return tuple(Image.fromarray(a.astype("uint8")).resize((W, H)) for a in
                 (shafts*99, shade*89))


def _curve(*control):
    a, b, c, d = np.array(control, float)
    t = np.linspace(0, 1, 31)[:, None]
    return list(map(tuple, (1-t)**3*a + 3*t*(1-t)**2*b + 3*t*t*(1-t)*c + t**3*d))


def _ornament(g, gold, motif):
    # 负形水纹承着一尾跃鲤，太阳留出绯色鳞片。只画吉纹，不写菜名。
    red = "#952715"
    for j in (0, 1, 2):
        y = 680 + 38*j
        g.line(_curve((56, y), (160, y-119), (206, y+104), (339, y-20)), gold, 5)
        g.line(_curve((56, y+14), (160, y-105), (206, y+118), (339, y-6)), gold, 2)
    if motif == "rice":
        for s in (-1, 1):
            g.line(_curve((198-s*50, 610), (198+s*44, 516), (198+s*140, 398),
                          (198+s*44, 307)), gold, 5)
            for i in range(6):
                y = 350+i*34
                x = 198 + s*(84 - (i-2)**2*4)
                for k in (1, -1):
                    a = (x, y+14)
                    b = (x + k*31, y-25)
                    g.polygon(_curve(a, (x+k*16, y+4), (b[0], y), b) +
                              _curve(b, (x, y-16), (x, y+4), a), gold)
        return
    if motif == "flower":
        for j in (-1, 1):
            x, y = 198, 468
            g.arc((x-110, y-110, x+110, y+110), 14+90*j, 170+90*j, gold, width=6)
            g.arc((x-96, y-96, x+96, y+96), 16+90*j, 156+90*j, gold, width=2)
            for k in range(4):
                a = 2*pi*k/4 + j*.22
                x0, y0 = x + 18*cos(a), y + 18*sin(a)
                x1, y1 = x + 76*cos(a-j*.22), y + 76*sin(a-j*.22)
                g.polygon([(x, y), (x0-22*sin(a), y0+22*cos(a)), (x1, y1)], gold)
        return
    g.ellipse((134, 227, 310, 403), gold)
    for k in range(6):
        g.line((127, 342+11*k, 324, 342+11*k), red, width=2+k)
    g.polygon(_curve((166, 532), (130, 553), (80, 516), (78, 470)) +
              _curve((78, 470), (110, 490), (137, 463), (176, 512)), gold)
    g.polygon(_curve((227, 518), (307, 484), (291, 459), (310, 430)) +
              _curve((310, 430), (259, 433), (223, 478), (227, 518)), gold)
    g.polygon(_curve((121, 350), (282, 375), (249, 514), (177, 583)) +
              _curve((177, 583), (131, 627), (248, 599), (272, 536)) +
              _curve((272, 536), (307, 565), (237, 654), (169, 629)) +
              _curve((169, 629), (84, 588), (245, 525), (132, 434)) +
              _curve((132, 434), (95, 404), (95, 365), (121, 350)), gold)
    g.polygon(_curve((151, 606), (101, 576), (77, 565), (70, 531)) +
              _curve((70, 531), (59, 581), (86, 620), (146, 623)), gold)
    g.line(_curve((110, 365), (66, 359), (75, 294), (96, 317)), gold, 4)
    g.line(_curve((118, 355), (95, 320), (147, 262), (116, 269)), gold, 4)
    g.line(_curve((131, 443), (160, 451), (200, 418), (188, 388)), red, 5)
    g.ellipse((130, 378, 147, 395), red)
    g.ellipse((135, 380, 141, 385), "#ffefaf")
    for i in range(3):
        for j in range(5-i):
            x = 165+i*21 + 7*sin(j*.8)
            y = 445-i*10+j*21
            g.arc((x, y, x+17, y+24), 9, 166, red, 3)


@lru_cache(None)
def _lacquer(motif):
    hero = motif in ("koi", "reverse")
    w, h = 396, 966
    wood = _wood(w, h, (184, 46, 22) if hero else (153, 43, 23), 842 + hero)
    foil = Image.new("L", (w, h))
    g = ImageDraw.Draw(wood)
    f = ImageDraw.Draw(foil)
    outline = CORNERS*3 + (198, 483)
    def edge(d):
        return list(map(tuple, outline - d*np.sign(CORNERS)))
    for d, c, size in ((4, "#5e170e", 10), (15, "#761d12", 9), (27, "#65160c", 7),
                       (39, "#db4720", 4)):
        g.line(edge(d)+edge(d)[:1], c, size, joint="curve")
    for d, size in ((9, 13 if hero else 6), (24, 3), (41, 3)):
        f.line(edge(d)+edge(d)[:1], 255, size, joint="curve")
    for flip in (-1, 1):
        for s in (-1, 1):
            corner = [(198+s*x, 483+flip*y) for x, y in
                      ((55, 443), (55, 405), (112, 405), (112, 358),
                       (79, 358), (79, 379), (153, 379))]
            f.line(corner, 255, 6)
        cy = 483 + flip*402
        for r,c in ((31, "#601909"), (25, "#f7bc51"), (18, "#632d14"), (13, "#27151a")):
            g.ellipse((198-r, cy-r, 198+r, cy+r), c)
        g.arc((176, cy-22, 220, cy+22), 184, 303, "#fff3bc", 6)
    if motif == "reverse":
        # 门脸只在扫镜的一瞬出现：不把背面的鱼再放大一遍，也不提前泄露菜名。
        for y in range(195, 775, 91):
            for offset, tint in ((0, "#922615"), (3, "#fa9229" if 369<y<570 else "#e44d21")):
                d = y+offset
                g.line(_curve((46,d), (172,d-125), (241,d+108), (350,d-21)), tint, 3)
    else:
        _ornament(g, "#f3bd56" if hero else "#d28434", motif)
    wood.paste((251, 181, 67) if hero else (216, 137, 53), mask=foil)
    a = np.asarray(wood).astype(np.float32)
    x = np.linspace(-1, 1, w, dtype=np.float32)
    y = np.linspace(-1, 1, h, dtype=np.float32)[:, None]
    shine = np.exp(-((y+.38*x+.61)/.16)**2) + .6*np.exp(-((y+.38*x-.35)/.28)**2)
    gold = np.clip((a[:, :, 1]-69)/55, 0, 1)
    a *= (1.04-.19*x*x-.18*y*y+.09*shine)[:, :, None]
    a += ((shine+.28*np.sin(y*18+x*5))*gold)[:, :, None]*(102, 99, 82)
    a += np.exp(-((x+.72)/.085)**2)[None, :, None]*(23, 15, 8)
    silhouette = Image.new("L", wood.size)
    ImageDraw.Draw(silhouette).polygon(edge(0), 255)
    out = Image.fromarray(np.clip(a, 0, 255).astype("uint8"))
    out.putalpha(silhouette)
    return _levels(out)


def _rotation(yaw, pitch, roll):
    a,b,c,d,e,f = cos(yaw), sin(yaw), cos(pitch), sin(pitch), cos(roll), sin(roll)
    return np.array(((e,-f,0), (f,e,0), (0,0,1))) @ np.array(
        ((a,0,b), (d*b,c,-d*a), (-c*b,d,c*a)))


def _board(im, p, rot, motif, light):
    u, v, n = rot.T
    # 从相机所在侧观察，翻过刃后仍是无字背纹。斜掠镜头时不能只看旋转角。
    if n @ p < 0:
        n, u = -n, -u
    plane = np.vstack((u, v))
    rim = CORNERS @ plane + p
    vertices = np.vstack((rim-12*n, rim+12*n))
    if np.min(vertices[:, 2]) <= 0:
        return
    xy = _screen(vertices)
    if np.any(xy.max(axis=0)<0) or np.any(xy.min(axis=0)>im.size):
        return
    a, b = xy[:8], xy[8:]
    g = ImageDraw.Draw(im)
    for k in range(8):
        j = k-1
        edge = rim[k]-rim[j]
        normal = np.cross(edge, n)
        if normal @ rim[j] > 0:
            continue
        brightness = light*(.68 - .32 * normal[1]/np.linalg.norm(normal))
        for lo, hi, col in ((0,1,(104,34,19)), (.12,.23,(201,122,48)),
                            (.75,.87,(171,91,40)), (.95,1,(56,22,16))):
            q = [a[i]*(1-t)+b[i]*t for i,t in ((j,lo),(k,lo),(k,hi),(j,hi))]
            g.polygon(list(map(tuple, q)), tuple(int(c*brightness) for c in col))
        g.line([tuple(a[j]), tuple(a[k])], "#f6bd67", 1)
    _map(im, _lacquer(motif), FACE @ plane + p - 12*n, light)
    # 贴近侧刃时从孔心穿过，避免换面一刻绳结跳动一块板厚。
    center = p - min(12., 65*(n @ p)/np.linalg.norm(p))*n
    return center + 134*v, center - 134*v


def _cord(g, start, end, radius):
    a,b = _screen(np.array((start, end)))
    for r,col in ((1., "#3d180d"), (.71, "#ac5e21"), (.32, "#ffd681")):
        g.line((tuple(a), tuple(b)), col, max(1,round(radius*r)))


def _loop(g, hook, knot, loose=0., sway=0.):
    # 双股朱绳在铜钩上绷紧，脱钩后弯成随风扬起的绳套。
    x,y = _screen(knot)
    z = F/knot[2]
    tx,ty = (1-loose)*_screen(hook) + loose*np.array([x+55*z*sin(sway), y-55*z*cos(sway)])
    s = z*(5+11*loose)
    top = (tx, ty-4*z)
    for d in (-1,1):
        pts = _curve((x,y), (x+d*s*.4, y-24*z), (tx+d*s, ty-4*z), top)
        for col, w in (("#4a190d",5), ("#ce4313",3), ("#edaa4f",1.4)):
            g.line(pts, col, max(1, round(w*z)), joint="curve")
    for dy in (4,8):
        g.line((x-z*4, y-dy*z, x+z*4, y-dy*z), "#ffbe53", max(1,round(z*2)))


def _silk(im, anchor, angle, tail, hero, t):
    # 当风头过去，束根已落下，纤丝仍沿较早的切线翻卷。
    x, y = _screen(anchor)
    scale = F/anchor[2]
    length = scale*(129 if hero else 72)
    if y-length > H or y+length < 0 or x+length < 0 or x-length > W:
        return
    g = ImageDraw.Draw(im)
    def point(r, a):
        return x+r*length*sin(a), y+r*length*cos(a)
    def bead(center, r, col, gleam):
        cx,cy = center
        g.ellipse((cx-r, cy-r, cx+r, cy+r), col)
        g.ellipse((cx-r*.8, cy-r*.8, cx+r*.1, cy+r*.1), gleam)

    r = length*.056
    px, py = point(.25, angle)
    g.line([(x, y), (px, py)], "#641811", max(2, round(r*.85)))
    g.line([(x, y), (px, py)], "#e54c1c", max(1, round(r*.37)))
    bead(point(.17, angle), r, "#a95613", "#ffdb6d")
    if hero:
        bead(point(.28, angle), r*1.17, "#16554f", "#96ede0")
    colors = ("#68221a", "#931506", "#bf2009", "#e72f08", "#fc5a1b", "#ff943a")
    for i in range(54 if hero else 12):
        u = sin(i*77.3)
        spread = .151*u
        coords = []
        for f in np.linspace(0., 1., 11):
            k = f*f*(3-2*f)
            a = angle + (tail-angle)*k + spread*f + .036*sin(i+6*f-t*9)*f
            coords.append(point(.32+(.65+.13*cos(i*2.7))*f, a))
        g.line(coords, colors[i%len(colors)], max(1,round(r*(.21 if hero else .58))), joint="curve")
    bead(point(.33, angle), r*1.06, "#b6260e", "#fe6433")
    bead(point(.38, angle), r*.78, "#ad541a", "#ffc763")


def _rail(t):
    # 镜头追的是已知间隔的碰撞点，而非逐格更新的牌号。
    idx = np.interp(t, HITS, np.arange(len(HITS)))
    dolly = _ease(t, 1.37, 4.47)
    x = 124 + 155*dolly + 228*(1-_ease(t, 1.09, 1.71))
    y = 300 - 28*dolly - 1050*(1-_ease(t, 1.06, 1.63))
    z = 977 - 340*dolly
    center = _point(x, y, z) - idx*STEP
    center[0] -= 880*_ease(t, 4.30, 4.95)
    center[1] -= 660*_ease(t, 4.36, 4.90)
    return center


def _beam(im, base):
    # 横梁的里外沿同悬绳共用一个灭点。
    g = ImageDraw.Draw(im)
    far = base - 3*STEP
    near = base + STEP*((base[2]-180)/116)
    def strip(y, z, dy, dz, color):
        p = _screen(np.array((far,near,near,far)) +
                    [(0,y,z),(0,y,z),(0,y+dy,z+dz),(0,y+dy,z+dz)])
        g.polygon(list(map(tuple, p)), color)
    strip(-600, -62, 580, 0, "#172624")
    strip(-177, -62, 164, 0, "#28413b")
    strip(-142, -62, 106, 0, "#1b322e")
    strip(-90, -62, 54, 0, "#243934")
    strip(-46, -62, 33, 0, "#4f2c1d")
    strip(-46, -62, 6, 0, "#cd8142")
    strip(-38, -62, 2, 0, "#281b18")
    strip(-16, -62, 5, 0, "#a55324")
    strip(-12, -62, 0, 106, "#211916")
    strip(-12, 44, 14, 0, "#ad6229")
    strip(-12, 44, 3, 0, "#ffca78")
    for i in range(-2,20):
        anchor = base + STEP*i
        if anchor[2] < 200:
            break
        for dx in (0, 13, 62):
            p = _screen(anchor + np.array([(dx,-215,-64), (dx,-47,-64)]))
            g.line(list(map(tuple, p)), "#a36a39" if dx==13 else "#101c1d",
                   max(1,round(5*F/anchor[2])))
        pts = _screen(anchor + [(14,-70,-64),(33,-91,-64),(47,-70,-64),(31,-52,-64)])
        g.line(list(map(tuple, pts))+[tuple(pts[0])], "#c1934f", 2)


def _motion(i, t):
    dt = t - HITS[i]
    # 受力到碰撞、掀起、回敲，再释放扭力。越近的牌受力越急。
    u = dt*(1 + .027*i)
    release = max(0, u-.17)
    lash = _ease(u, -.17, .0) * (1-_ease(u, 0., .16))
    flip = _ease(u, -.1, .13) * (1-_ease(u, .16, .44))
    bounce = exp(-3.7*release)*sin(16*release)
    roll = -.258*lash + .132*bounce + .037*sin(t*4+i)
    pitch = -.99*flip + .17*bounce
    yaw = .25 + .06*cos(i*2.7) + 1.28*flip - .46*bounce
    return yaw, pitch, roll


def _corridor(im, t):
    base = _rail(t)
    _beam(im, base)
    g = ImageDraw.Draw(im)
    for i in range(len(HITS)):
        hook = base + i*STEP
        if hook[2] < 265:
            break
        hero = i == LAST
        _cord(g, hook-(0, 20, 0), hook+(0, 13, 0), 10*F/hook[2])
        if hero and t >= HITS[-1]:
            continue
        yaw, pitch, roll = _motion(i, t)
        rot = _rotation(yaw, pitch, roll)
        center = hook + 212*rot[:,1]
        light = .85 + .18*cos(yaw) + .12*cos(t*4-i)
        motif = "koi" if hero else ("rice" if i%3==1 else "flower")
        cord = _board(im, center, rot, motif, light)
        if cord is None:
            continue
        bottom, top = cord
        _loop(g, hook, top)
        angle = .065*sin(i+t*7) - 1.7*_motion(i, t-.12)[2]
        tail = .08 + .09*sin(i+t*7) - 2.4*_motion(i, t-.21)[2]
        _silk(im, bottom, angle, tail, hero, t)


def _flight(t):
    t0 = HITS[-1]
    yaw, pitch, roll = _motion(LAST, t0)
    p = _rail(t0) + LAST*STEP + 212*_rotation(yaw, pitch, roll)[:, 1]
    x, y = _screen(p)
    # 脱钩先沿原摆弧，跟焦收在一束格心光中；只在俯冲末段压向镜头。
    cast = 1-(1-_ease(t, t0-.09, 4.73))/(1-_ease(t0, t0-.09, 4.73))
    catch = _ease(t, 4.52, 4.98)
    arrest = _ease(t, 4.41, 4.97)
    bend = _ease(t, 5.11, 5.47)
    dive = _ease(t, 5.21, 5.64)
    tilt = _ease(t, 5.23, 5.46) * (1-_ease(t, 5.46, 5.628))
    sweep = _ease(t, 5.56, 5.99)
    yaw += (pi+.31-yaw)*cast - .62*catch + (pi+.31)*_ease(t, 5.23, 5.625)
    pitch = pitch*(1-arrest)-.51*sin(pi*cast) - .68*tilt
    roll = roll*(1-arrest)-.92*sin(pi*cast)-.20*arrest + .48*bend-.22*dive
    x += -158*cast + 42*catch + 13*_ease(t, 4.9, 5.23) - 60*bend
    x += 1520*sweep - 289*_ease(t, 5.43, 5.61)
    y += -104*sin(pi*cast)+28*cast - 36*catch + 108*dive + 710*sweep**4
    z = p[2] - 124*cast - 50*catch - (p[2]-174-96)*dive
    return _point(x, y, z), _rotation(yaw, pitch, roll)


def _glint(im, xy, size):
    x,y = xy
    if size < 1:
        return
    d = ImageDraw.Draw(im, "RGBA")
    for k in range(13, 0, -1):
        r = size*k*.058
        d.ellipse((x-r,y-r,x+r,y+r),(255,193,61,10+round(78/k)))
    for i in range(4):
        a = i*pi/2+.19
        l = size*(.72 if i%2 else 1.34)
        u,v = l*cos(a), l*sin(a)
        d.polygon([(x+u, y+v), (x+v*.066,y-u*.066), (x-v*.066,y+u*.066)],
                  (255,255,221,236))


def _last(im, t):
    p, rot = _flight(t)
    light = 1.10 + .115*sin((t-4.95)*11)*_ease(t, 4.3, 4.6) - .17*_ease(t, 5.5, 5.65)
    # 快门沿横向打开；用预乘透明度一起拖出扫镜的金边。
    streak = _ease(t, 5.4, 5.65)
    layer = Image.new("RGBA", im.size) if streak else im
    motif = "reverse" if t>5.3 and p @ rot[:, 2] > 0 else "koi"
    cord = _board(layer, p, rot, motif, light)
    if cord is None:
        return
    bottom, top = cord
    if t < 5.61:
        g = ImageDraw.Draw(layer)
        hook = _rail(t) + STEP*LAST
        loose = _ease(t, 4.37, 4.62)
        sway = -.72 + 1.41*_ease(t, 4.58, 4.91) + .28*sin(13*t)
        _loop(g, hook, top, loose, sway)
        angle = (.024 - .72*sin(pi*_ease(t, 4.30, 4.72))
                 + .55*_ease(t, 4.5, 5.02) - .6*_ease(t, 5.08, 5.46))
        tail = (.12 - .66*sin(pi*_ease(t, 4.38, 4.84))
                + .79*_ease(t, 4.63, 5.12) - 1.57*_ease(t, 5.14, 5.51))
        _silk(layer, bottom, angle, tail, True, t)
        flare = exp(-((t-5.02)/.069)**2)
        uv = _screen(p + rot @ (-63, -99 + 170*(t-5.02), 12))
        _glint(layer, uv, 68*flare)
    if streak:
        blur = ImageFilter.BoxBlur((47*streak, 4.3*streak))
        layer = layer.convert("RGBa").filter(blur).convert("RGBA")
        im.paste(layer, mask=layer)


def _sunprint(im, t, edge):
    # 正午光在漆面上被木牌截断。每一条影子随该枚牌的俯仰缩短、转侧变窄。
    strength = _ease(t, 1.4, 2.1)*(1-_ease(t, 4.3, 4.88))
    if not strength:
        return
    h = H-round(edge)
    mask = Image.new("L", (W, h), 95)
    g = ImageDraw.Draw(mask)
    base = _rail(t)
    for i in range(len(HITS)):
        hook = base+i*STEP
        if hook[2] < 270:
            break
        x = _screen(hook)[0]+60
        yaw, pitch, roll = _motion(i, t)
        if i == LAST and t > HITS[-1]:
            x += (t-4.3)*1370
        w = F/hook[2]*(8+47*abs(cos(yaw)))
        d = h*(1.26 + sin(pitch))
        tip = x - .50*d - 235*sin(roll)
        g.polygon([(x-w, 0), (x+w, 0), (tip+w, d), (tip-w, d)], 11)
    for y in (43, 56, 260, 274):
        g.line([(0, y+66), (W, y-39)], 0, width=8)
    mask = mask.filter(ImageFilter.GaussianBlur(5))
    shadow = mask.point(lambda a: int((95-a)*.44*strength))
    im.paste((6, 43, 45), (0, H-h, W, H), shadow)
    sun = mask.point(lambda a: int(a*strength))
    im.paste((254, 212, 115), (0, H-h, W, H), sun)


def _bays(im, t, edge):
    """隔岸前的廊柱比梁下水牌走得慢。"""
    travel = 130*_ease(t, 1.3, 2.1) + 1160*_ease(t, 1.3, 4.85)
    for i in range(2):
        x = round(588 + 617*i - travel)
        if not -60 < x < W + 60:
            continue
        post = Image.new("RGB", (66, round(edge)), "#173434")
        g = ImageDraw.Draw(post)
        for u,v,c in ((1,6,"#66402a"), (6,16,"#322720"), (18,40,"#1e2724"),
                      (44,57,"#502e1c"), (58,65,"#955432"), (62,65,"#faac59")):
            g.rectangle((u,0,v,H),c)
        for y in (edge-86, edge-77, edge-53, edge-14):
            g.line((0,y,65,y), "#9c6c3d", 5)
            g.line((0,y+4,65,y+4), "#241f1d", 5)
        im.paste(post, (x-33, 0))


def _set(t, studio):
    rise = _ease(t, .13, .68)
    follow = _ease(t, 1.02, 2.65)
    tilt = 103*rise + 235*_ease(t, .8, 1.9) - 101*_ease(t, 3.6, 4.56)
    zoom = 1-.13*rise+.32*follow
    pan = -527*follow - 207*_ease(t, 2.1, 4.81)
    im = studio.base(t, pan=pan, tilt=tilt, zoom=zoom)
    edge = 700 + tilt*.82 - 151*zoom
    _bays(im, t, edge)
    _sunprint(im, t, edge)
    blur = 1.9*follow + 3*_ease(t, 4., 4.76)
    if blur:
        im = im.filter(ImageFilter.GaussianBlur(blur))
    shade = _light()[1].point(lambda i: i*rise)
    im.paste((12, 31, 35), mask=shade)
    _windows(im, t)
    return im


@lru_cache(None)
def _dust():
    return np.random.default_rng(129).uniform(size=(143, 4)).tolist()


def _sun(im, t):
    k = _ease(t, .57, 1.02) * (1.44 - .76*_ease(t, 1.03, 1.65) +
                               .77*_ease(t, 4.32, 4.83)) * (1-_ease(t, 5.56, 6.17))
    if k <= 0:
        return
    mask = _light()[0].point(lambda i: i*k)
    im.paste((255, 249, 177), mask=mask)
    g = ImageDraw.Draw(im, "RGBA")
    # 碎絮只在穿过光束的短程点亮。脱钩时风缓下来，尘光随之悬住。
    flow = min(t,4.33) + .17*max(0,t-4.33) + 1.1*max(0,t-5.26)
    for x0,y0,v,phase in _dust():
        x = ((x0*660 + (flow-.9)*(91+411*v)) % 660)-60
        y = y0*H + 78*cos(4*phase+flow*2.2) - 58*v
        light = exp(-((x+.49*y-500)/197)**2)
        alpha = int(min(237, 189*k*light*(.32+v)))
        if alpha < 9 or x < -10 or x > W+10:
            continue
        r = .48 + 2.34*v**3
        g.ellipse((x-r, y-r, x+r, y+r), (255,251,185,alpha))
        if v>.72:
            g.ellipse((x-r*2,y-r*2,x+r*2,y+r*2), (255,233,124,alpha//6))
    for start, duration, by, length in ((.76,.82,567,62),(.98,1.02,473,40),
                                         (2.02,.96,861,52),(3.33,.75,792,78),
                                         (4.33,1.09,347,39)):
        u = (t-start)/duration
        if not 0 < u < 1:
            continue
        x,y = -90+725*u, by-118*u+57*cos(6*u)
        a = .45*cos(6*u)-.03
        b = .13*sin(9*u)
        def leaf(s, d):
            return x+length*s*cos(a), y+length*(s*sin(a)+d*b)
        g.polygon([leaf(-.63,0), leaf(-.13,-.74), leaf(.55,0), leaf(.18,.48)],
                  (121,154,47,228))
        g.line([leaf(-.53,0),leaf(.16,-.3),leaf(.55,0)], (242,245,130,224), 2)


def render(t, studio):
    """540 × 1200 RGB；t 从 0 到 8.8 秒，5.70 秒在木牌背后换景。"""
    if t < .12:
        return studio.base(t)
    if t < LAND:
        im = _set(t, studio)
        if 1.06 < t < 4.91:
            _corridor(im, t)
    else:
        im = studio.final(t - LAND)
    if t < 6.17:
        _sun(im, t)
    if HITS[-1] <= t < 6.:
        _last(im, t)
    return im
