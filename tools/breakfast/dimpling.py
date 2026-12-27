"""广式早茶：澄面月牙虾饺、金黄流沙包。尺寸单位为厘米。"""

from math import cos, exp, hypot, pi, sin, tau
from random import Random


def _loft(k, name, sections, color, rough):
    """截面沿行进方向看顺时针绕行，首尾各收在一个点上。"""
    start, *rings, end = sections
    n = len(rings[0])
    verts = [start]
    faces = []
    for i, ring in enumerate(rings):
        offset = len(verts)
        verts.extend(ring)
        for j in range(n):
            a, b = offset + j, offset + (j + 1) % n
            faces.append((0, b, a) if i == 0 else (a - n, b - n, b, a))
    for j in range(n):
        faces.append((offset + j, offset + (j + 1) % n, len(verts)))
    verts.append(end)
    k.mesh(name, verts, faces, color, rough=rough)


# 依次为前后位置、相对高度和褶深。从平底走过光背，在脊上捏边，再从正面的褶扇回到底部。
_SKIN = (
    (0, 0, 0), (.51, 0, 0), (.95, 0, 0), (1.38, .01, 0),
    (1.64, .04, 0), (1.82, .09, 0), (1.95, .16, 0), (2.02, .24, 0),
    (2.04, .32, 0), (2.01, .41, .01), (1.92, .50, .02), (1.77, .58, .04),
    (1.57, .66, .05), (1.32, .73, .09), (1.04, .79, .13), (.79, .84, .21),
    (.61, .88, .35), (.53, .92, .53), (.52, .96, .77), (.48, .985, .88),
    (.39, 1, .96), (.28, .998, 1), (.18, .98, 1), (.11, .951, 1),
    (.04, .913, 1), (-.12, .870, 1), (-.37, .835, 1), (-.69, .80, .96),
    (-1.00, .759, .91), (-1.30, .706, .82), (-1.56, .64, .69),
    (-1.80, .56, .53), (-1.97, .48, .35), (-2.09, .39, .18),
    (-2.14, .30, .08), (-2.11, .22, .03), (-2.02, .15, 0),
    (-1.86, .09, 0), (-1.63, .042, 0), (-1.33, .011, 0),
    (-.96, 0, 0), (-.5, 0, 0),
)


def _shrimp(k, count, seed):
    def section(t):
        s, w = sin(t), cos(t)
        x = 3.79 * s
        y = -.57 + 2.03 * s * s + .09 * sin(6 * s + seed)
        bottom = 1.91 * max(0, s * s - .29) ** 2
        if abs(t) == pi / 2:
            return (x, y, bottom)
        # 扇根略偏向一侧。脊上相邻的薄皮错开、回折，向下渐渐绷紧。
        phase = pi * count * s + seed + .59 * sin(9 * s + seed) + .25 * sin(21 * s)
        height = w * (3.96 + .11 * sin(4 * s + seed) + .056 * cos(13 * s - seed))
        ring = []
        for d, h, pleat in _SKIN:
            a = phase + (1 - h) * (6.8 - 14 * s) + .23 * d
            fold = pleat * w * (1 + .2 * sin(17 * s + seed))
            ridge = cos(a) - .22 * sin(2 * a)
            ring.append((
                x + w * w * (.044 * fold * sin(a) - .33 * h * s),
                y + w * d * (1 + .035 * sin(8 * s + seed)) - .205 * fold * ridge,
                bottom + height * h + fold * (.10 * ridge + .06 * sin(a)),
            ))
        return ring

    def glaze(x, y, z):
        # 虾节透过薄皮：前后两面不同，夹杂乳白的肉筋，收口厚皮保留青白色。
        m = x + .26 * sin(1.7 * z + seed) + .18 * y
        lobe = z - 1.54 + .36 * cos(m * 1.9 - seed) - .19 * sin(3 * y)
        tint = exp(-((m + .22 * cos(seed)) / 2.94) ** 6 - (lobe / 1.14) ** 2)
        band = .5 + .5 * cos(3.84 * m + sin(3 * z + seed) + seed)
        fleck = sin(8 * y + 6 * x) * cos(9 * z - 2 * x + seed)
        pearl = k.mix("c6b698", "fff9ed", .52 + .17 * z + .04 * fleck)
        return k.mix(pearl, "ff764e", tint * (.44 + .38 * band + .11 * fleck))

    _loft(k, "澄皮虾饺", (section(pi * (i / 150 - .5)) for i in range(151)), glaze, .31)


def har_gow(k):
    k.plate()
    for x, y, turn, size, folds, seed in (
        (-3.87, 2.47, .43, 1, 12, .3),
        (3.90, 2.20, -.54, .97, 11, 3.8),
        (-.27, -3.06, .025, 1.05, 13, 1.7),
    ):
        with k.place(offset=(x, y, 0), rot=(0, 0, turn), scale=(size, size, size)):
            _shrimp(k, folds, seed)


def _paper(k, width, depth, turn):
    """蒸纸贴住盘底，只在四周起轻微的波纹和翘角。"""
    def point(u, v):
        a, b = 2*u-1, 2*v-1
        x, y = width*a, depth*b
        edge = max(0, (max(abs(a), abs(b)) - .73) / .27)
        curl = .061 + .23*(a*b)**4 + .039*sin(7*x + 6*y)
        return x, y, edge**2 * curl

    n = 18
    base = [point(i/n, j/n) for j in range(n+1) for i in range(n+1)]
    h = len(base)
    faces = []
    for j in range(n):
        for i in range(n):
            a = j*(n+1) + i
            quad = (a, a+1, a+n+2, a+n+1)
            faces.extend([quad[::-1], tuple(p+h for p in quad)])
            for side, outer in enumerate((j == 0, i == n-1, j == n-1, i == 0)):
                if outer:
                    c, d = quad[side], quad[(side+1) % 4]
                    faces.append((c, d, d+h, c+h))
    verts = base + [(x, y, z+.036) for x,y,z in base]
    with k.place(rot=(0, 0, turn)):
        k.mesh("蒸笼纸", verts, faces, "f6ead1", rough=.79)


def _grain(x, y, z):
    return sin(11*x + 5*z) * cos(14*y - 4*x) * sin(23*z + y)


def _dough(k, x, y, z):
    blush = .66 + .075*z + .065*sin(3*x + y) * cos(z + y)
    tone = k.mix("ce7727", "ffd571", blush + .10*_grain(x, y, z))
    return k.mix(tone, "ffe89f", .47*exp(-((z-5.95)/1.3)**2))


def _whole(k):
    def dome(u, v):
        a, b = u*tau, (v-.5)*pi
        r, h = cos(b), sin(b)
        # 近底面粉团略向外鼓，封口收在底下。
        w = 3.88 * r * (1 - .089*h + .014*sin(3*a + h) + .007*cos(7*a))
        x, y = w*cos(a), .98*w*sin(a)
        z = 2.93 + 3.51*h + .068*r*sin(4*a + 3*h)
        pore = .037 * max(0, _grain(x,y,z))**2
        return (x-pore*r*cos(a), y-pore*r*sin(a), max(.033, z-pore*h))

    k.grid("奶黄包", 96, 46, dome, lambda x,y,z: _dough(k,x,y,z), rough=.63)


_C, _S = cos(.71), sin(.71)


def _cut(x, h, depth):
    # 撕口向后仰，露出包边下垂的流沙；圆顶下方压平，保证半只也能稳坐在盘子上。
    y = 3.84*(_S*h + _C*depth)
    z = 3.20 + 3.40*(_C*h - _S*depth)
    return 3.84*x, y, max(.033, z)


def _tear(a):
    return .042*cos(2*a + .9) + .028*sin(5*a) + .017*sin(13*a) + .012*cos(26*a)


def _opened(k):
    n = 176
    angles = [tau*i/n for i in range(n)]
    rng = Random(608)
    bubbles = [(rng.uniform(0,tau), rng.uniform(.12,.80), rng.uniform(.031,.068))
               for _ in range(86)]

    def shell(a, b):
        r, d = sin(b), cos(b)
        edge = (1-d)**5
        r *= 1 + .014*sin(5*a + d) + edge*.38*_tear(a)
        d += edge*(.048*sin(7*a) + .024*cos(29*a))
        return _cut(r*cos(a), r*sin(a), d)

    def crumb(a, t):
        r = 1 - .43*t + (.38 + t)*_tear(a) + .014*sin(11*t + a)*sin(pi*t)
        d = .048*sin(7*a) + .024*cos(29*a) - .033*sin(pi*t)
        x, h = r*cos(a), r*sin(a)
        # 断面的拉丝、孔隙沿径向变化，外缘与光面共点。
        lint = sin(49*x + 7*h) * cos(66*h - 17*x) * sin(9*t + 31*a)
        d += sin(pi*t)*(.035*lint + .038*cos(36*a + 4*t) + .064*max(0, lint)**2)
        for angle, radius, width in bubbles:
            delta = abs(angle-a)
            if delta < width or tau-delta < width:
                dist = hypot(.8*min(delta,tau-delta), .43*(t-radius))
                d += .047*max(0, 1 - (dist/width)**2)**2
        return _cut(x, h, d)

    def sections():
        yield _cut(0, 0, 1)
        for i in range(1, 25):
            yield [shell(a, pi*i/48) for a in angles]
        for i in range(1, 33):
            yield [crumb(a, i/32) for a in angles]
        yield _cut(0, 0, .24)

    def color(x, y, z):
        depth = _C*y/3.84 - _S*(z-3.2)/3.40
        height = _S*y/3.84 + _C*(z-3.2)/3.40
        r = hypot(x/3.84, height)
        crumb_color = k.mix("cf8027", "fff0bc", .77 + .41*_grain(x,y,z) - 2*depth)
        return k.mix(crumb_color, _dough(k,x,y,z), max((r-.92)*14, 6*depth))

    _loft(k, "撕开半只", sections(), color, .69)


def _custard(k):
    def center(u, v):
        a, b = u*tau, v*pi
        # 撕口只牵动最外圈。用平滑的斜面托起偏心鼓包，避免极点出现放射状高光。
        s = sin(b)
        r = (.647 + .94*_tear(a)*s**5)*s
        x, h = r*cos(a), r*sin(a)
        d = .235*cos(b) - .017 + .045*h + .026*x*(1 - s*s) - .046*x*h
        return _cut(x, h, d)

    def yolk(x,y,z):
        rim = hypot(.87*x, z-3.58)
        gloss = 1.04 - .74*(rim/2.1)**3 + .13*sin(4*x + y + z)*cos(3*y - x)
        return k.mix("ef850a", "ffcc20", max(.38, gloss + .12*_grain(x,y,z) - .08*y))

    k.grid("咸蛋黄流心", 96, 28, center, yolk, rough=.26)
    # 从一滴的尖端向上扫至开口，逐渐摊宽，埋进馅心。
    flow = (
        (.46, -2.72, .19, .13, .11), (.46, -2.73, .26, .21, .19),
        (.45, -2.74, .38, .26, .24), (.44, -2.75, .49, .27, .23),
        (.43, -2.76, .61, .22, .19), (.42, -2.75, .74, .18, .17),
        (.41, -2.69, .88, .19, .20), (.40, -2.54, 1., .26, .32),
        (.36, -2.36, 1.11, .38, .41), (.29, -2.18, 1.26, .51, .45),
        (.25, -2.01, 1.43, .62, .48), (.20, -1.87, 1.59, .74, .49),
        (.18, -1.74, 1.76, .94, .49), (.12, -1.61, 1.97, 1.10, .50),
        (.04, -1.44, 2.20, 1.20, .52), (-.04, -1.25, 2.46, 1.18, .54),
        (-.10, -1.04, 2.73, 1.07, .51), (-.13, -.83, 2.97, .92, .41),
    )

    def stream():
        yield (.46, -2.72, .16)
        for x,y,z,rx,ry in flow:
            yield [(x+rx*cos(i*tau/32), y+ry*sin(i*tau/32), z) for i in range(32)]
        yield (-.14, -.51, 3.12)

    _loft(k, "垂落一滴", stream(), yolk, .26)


def lava_bun(k):
    k.plate()
    with k.place(offset=(-3.55, 1.82, 0)):
        _paper(k, 3.15, 3.12, -.24)
        _whole(k)
    with k.place(offset=(3.57, -2.12, 0), rot=(0, 0, -.47)):
        with k.place(offset=(0, .51, 0)):
            _paper(k, 3.13, 2.58, .09)
        _opened(k)
        _custard(k)
