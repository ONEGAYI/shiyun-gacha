"""广式早茶：澄面月牙虾饺、金黄流沙包。尺寸单位为厘米。"""

from math import acos, cos, exp, pi, sin, tau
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


# 沿半月长轴放样。截面从平底绕过背面，到偏后侧的短捏口，再沿光滑的虾腹回到底部。
# 每行是前后位置、相对高度、捏褶强度。收褶只影响上沿，虾腹保持绷满。
_POCKET = (
    (0, 0, 0), (.94, 0, 0), (1.43, .014, 0), (1.81, .053, 0),
    (2.09, .118, 0), (2.26, .205, 0), (2.35, .309, 0), (2.36, .42, 0),
    (2.29, .531, 0), (2.14, .627, 0), (1.94, .705, 0), (1.72, .76, .02),
    (1.53, .805, .05), (1.39, .848, .13), (1.30, .903, .23),
    (1.24, .958, .36), (1.15, .991, .54), (1.04, 1., .67),
    (.94, .982, .81), (.87, .946, .94), (.76, .916, 1.),
    (.56, .896, 1.), (.30, .885, .87), (0, .873, .64),
    (-.36, .859, .39), (-.75, .838, .18), (-1.16, .802, .05),
    (-1.58, .746, 0), (-1.97, .672, 0), (-2.29, .579, 0),
    (-2.51, .472, 0), (-2.61, .36, 0), (-2.58, .248, 0),
    (-2.45, .157, 0), (-2.22, .085, 0), (-1.94, .035, 0),
    (-1.56, .007, 0), (-1.02, 0, 0),
)


def _smooth(t):
    t = max(0., min(1., t))
    return t*t*(3 - 2*t)


def _shrimp(k, count, seed):
    # 相邻两捏一侧叠在另一侧上，指宽、走向和收尾各有差别。
    rng = Random(seed)
    pleats = [(-1.76 + 3.52*i/(count-1) + rng.uniform(-.09, .09),
               rng.uniform(.14, .19), rng.uniform(.143, .226), rng.uniform(-.72, -.35))
              for i in range(count)]

    def section(t):
        arc = t - .089*sin(2*t)
        s, w = sin(arc), cos(arc)
        x = 3.52*s
        center = -.50 + 1.59*s*s + .12*sin(3*s+seed)
        foot = 1.08*max(0., (abs(s)-.56)/.44)**2
        if abs(t) == pi/2:
            return x, center, foot

        height = w*(4.23 + .12*cos(4*s+seed) + .066*sin(7*s-seed))
        depth = w*(1.035 + .041*sin(3*s+seed))
        ring = []
        for d, h, pinch in _POCKET:
            # 高处薄边顺手势向一侧搭，褶在虾肉鼓起前消失。
            lean = (-.46-.14*x)*(d-.82)*w**4*h**4
            ridge = 0.
            if pinch:
                for root, spread, lift, slant in pleats:
                    u = (x + lean - root - (d-.82)*(slant-.14*root))/spread
                    if abs(u) < 4:
                        fold = exp(-u*u*(1 if u > 0 else .54)) - .29*exp(-2*(u-1.5)**2)
                        ridge += lift*fold
            y = center + depth*(d - .22*h**4)
            z = foot + height*(h - .085*h**4*_smooth((abs(s)-.51)/.45))
            wave = (.085*cos(2.1*x-.83*z+seed)*sin(1.7*y+.31*z)
                    + .036*sin(4.2*x+y+seed)*cos(4.55*z-y)
                    + .012*sin(6*x+2.3*y)*cos(7*z-5*y))
            skin = w*wave*_smooth(h/.28)
            overlap = w*pinch*ridge
            ring.append((x + lean + w*w*(.12*h*sin(seed)-.29*s*h),
                         y + skin*d*.44 - overlap,
                         z + skin + overlap*(.72-.24*d)))
        return ring

    def glaze(x, y, z):
        # 澄皮泛暖玉色，里层虾肉不透过厚捏口。用柔和的节状色差代替纯红斑。
        m = x + .33*sin(1.39*z+.85*y+seed)
        h = z - 2.44 + .48*cos(1.76*m-seed)
        bloom = sin(2.7*m+1.61*z+seed)*cos(1.94*y-.64*z)
        fleck = sin(11*x+2*z)*cos(7*y-3*z+seed)
        tint = exp(-((m+.23*cos(seed))/2.96)**4 - (h/1.33)**2)
        pearl = k.mix("ebdfc9", "fffaf0", .48 + .12*z + .062*fleck)
        shrimp = k.mix("ffaa81", "ffeed7", .41 + .35*bloom + .12*fleck)
        return k.mix(pearl, shrimp, .85*tint)

    _loft(k, "澄皮虾饺", (section(pi*(i/104-.5)) for i in range(105)), glaze, .22)


def har_gow(k):
    k.plate()
    for x, y, turn, size, folds, seed in (
        (-3.76, 2.50, -.88, .99, 6, .3),
        (3.74, 2.36, -.10, .97, 5, 3.8),
        (-.04, -3.64, .48, 1.04, 6, 1.7),
    ):
        with k.place(offset=(x, y, 0), rot=(0, 0, turn), scale=size):
            _shrimp(k, folds, seed)


_PAPER_TOP = .036


def _paper(k, width, depth, turn):
    """蒸纸贴住盘底，只在四周起轻微的波纹和翘角。"""
    def point(a, b):
        x, y = width*a, depth*b
        if max(abs(a), abs(b)) < 1:
            return x, y, .095*_smooth((abs(a*b)-.74)/.13)
        curl = .061 + .23*(a*b)**4 + .039*sin(7*x + 6*y)
        return x, y, curl

    # 纸不随包子惯性移动，只卷外边和四角，给包底和淌出的馅留余量。
    axis = [-1., *(.93*i/5 for i in range(-5, 6)), 1.]
    n = len(axis)-1
    base = [point(a, b) for b in axis for a in axis]
    h = len(base)
    faces = []
    for j in range(n):
        for i in range(n):
            a = j*(n+1) + i
            quad = (a, a+1, a+n+2, a+n+1)
            # 纸两面要用同一条对角线剖分，否则翘角会穿过自己。
            faces.extend([(a, a+n+1, a+n+2, a+1), tuple(p+h for p in quad)])
            for side, outer in enumerate((j == 0, i == n-1, j == n-1, i == 0)):
                if outer:
                    c, d = quad[side], quad[(side+1) % 4]
                    faces.append((c, d, d+h, c+h))
    verts = base + [(x, y, z+_PAPER_TOP) for x,y,z in base]
    with k.place(rot=(0, 0, turn)):
        k.mesh("蒸笼纸", verts, faces, "f6ead1", rough=.79)


def _grain(x, y, z):
    return sin(11*x + 5*z) * cos(14*y - 4*x) * sin(23*z + y)


def _dough(k, x, y, z):
    blush = .55 + .07*z + .062*sin(3*x + y) * cos(z + y)
    tone = k.mix("ea943a", "ffd46d", blush + .084*_grain(x, y, z))
    return k.mix(tone, "ffebaa", .33*exp(-((z-5.75)/1.3)**2))


def _whole(k):
    def dome(u, v):
        a, b = u*tau, (v-.5)*pi
        r, h = cos(b), sin(b)
        # 近底面粉团略向外鼓，封口收在底下。
        w = 3.84 * r * (1 - .13*h + .014*sin(3*a + h) + .008*cos(7*a))
        # 底脚留下蒸起时的小皱印，向上很快松开。
        w -= .126*max(0, cos(17*a + sin(5*a) + 2*h))**2 * exp(-((h+.57)/.20)**2)*r
        x, y = w*cos(a), .98*w*sin(a)
        z = 2.55 + 3.32*h + .075*r*r*sin(4*a + 3*h)
        pore = .035 * max(0, _grain(x,y,z))**2 * min(1., 3*r)
        return (x-pore*r*cos(a), y-pore*r*sin(a), max(_PAPER_TOP, z-pore*h))

    k.grid("奶黄包", 72, 33, dome, lambda x,y,z: _dough(k,x,y,z), rough=.51)


_C, _S = cos(.29), sin(.29)


def _cut(x, h, depth):
    # 掰掉前面一小半，留下圆顶和下唇。撕口略朝上，不与摄影机正对。
    y = 3.72*(_S*h + _C*depth)
    z = 2.86 + 3.32*(_C*h - _S*depth)
    return 3.81*x, y, max(_PAPER_TOP, z)


def _opened(k):
    n = 144
    rng = Random(608)
    fibers = [rng.uniform(-1, 1) for _ in range(n)]
    shades = {}

    def rim(i):
        # 外层面皮和馅窝在不同地方扯开，撕口宽窄不一；附近的纤维一起被拉长。
        a = tau*i/n
        tuft = (fibers[i-1] + 2*fibers[i] + fibers[(i+1) % n])*.25
        depth = -.394 + .078*sin(3*a+.63) + .039*sin(6*a+1.1) + .039*tuft
        radius = .60 + .044*cos(2*a+.68) + .042*sin(3*a+.4) + .032*sin(5*a) + .040*tuft
        return a, acos(depth), radius, tuft

    rims = [rim(i) for i in range(n)]

    def shell(a, angle, t):
        b = angle*t
        r = sin(b)*(1 + .015*sin(3*a+b)*sin(b) + .011*cos(5*a)*t**3)
        return _cut(r*cos(a), r*sin(a), cos(b))

    def crumb(a, angle, inside, tuft, t):
        outside = sin(angle)*(1 + .015*sin(3*a+angle)*sin(angle) + .011*cos(5*a))
        r = outside + (inside-outside)*t
        # 断面主要是松软的亮色面絮。少量纤维顺撕扯方向伸出，不把每个气孔刻成深坑。
        pore = rng.uniform(-1, 1)
        d = cos(angle) + t*(.018 + .033*sin(4*a+1.1))
        d += sin(pi*t)*(-.025 - .026*tuft + .013*pore + .009*sin(17*a+4*t))
        p = _cut(r*cos(a), r*sin(a), d)
        shades[p] = k.mix("f7b349", "fff0ba", .82 + .29*pore - .19*t**4)
        return p

    def pocket(a, angle, inside, t):
        # 从撕口往里翻，先是一段有厚度的内壁，随后收进馅窝。
        r = inside*(1 - .9*t*t)
        d = cos(angle) + .018 + .033*sin(4*a+1.1)
        p = _cut(r*cos(a), r*sin(a), d + (.24-d)*t)
        shades[p] = k.mix("ffe7a0", "ee940e", _smooth(t*4))
        return p

    def sections():
        yield _cut(0, 0, 1)
        for i in range(1, 19):
            yield [shell(a, angle, i/18) for a, angle, _, _ in rims]
        for i in range(1, 17):
            yield [crumb(*edge, i/16) for edge in rims]
        for t in (.07, .19, .37, .59, .8, 1.):
            yield [pocket(a, angle, inside, t) for a, angle, inside, _ in rims]
        yield _cut(0, 0, .24)

    def color(*point):
        return shades.get(point) or _dough(k, *point)

    _loft(k, "撕开半只", sections(), color, .70)


def _custard(k):
    # 同一股馅：由纸面摊开的一汪，逆着重力沿下唇回到凹陷的馅窝。
    # 高度、横向偏移、半宽、前沿和后沿的 Y。中段略往一侧拐，不拼接独立液滴。
    flow = (
        (_PAPER_TOP, .26, .60, -3.19, -2.24), (_PAPER_TOP, .26, .97, -3.39, -2.10),
        (.058, .25, 1.05, -3.43, -2.06), (.104, .24, 1.07, -3.43, -2.02),
        (.151, .24, 1.01, -3.34, -1.99), (.192, .23, .90, -3.16, -1.96),
        (.235, .22, .76, -2.98, -1.92), (.295, .21, .63, -2.82, -1.87),
        (.38, .19, .55, -2.74, -1.81), (.51, .16, .53, -2.69, -1.74),
        (.68, .13, .58, -2.63, -1.65), (.86, .11, .69, -2.55, -1.55),
        (1.02, .09, .85, -2.43, -1.41), (1.15, .07, 1.05, -2.32, -1.27),
        (1.27, .04, 1.31, -2.21, -1.12), (1.42, .01, 1.52, -2.12, -.99),
        (1.62, -.02, 1.84, -2.02, -.86), (1.87, -.04, 2.08, -1.90, -.73),
        (2.07, -.05, 2.26, -1.81, -.59), (2.22, -.06, 2.38, -1.68, -.45),
        (2.36, -.07, 2.46, -1.48, -.31), (2.50, -.08, 2.54, -1.28, -.18),
        (2.70, -.09, 2.60, -1.14, -.05), (2.97, -.10, 2.65, -1.07, .08),
        (3.22, -.11, 2.68, -.99, .17), (3.46, -.12, 2.70, -.90, .22),
        (3.70, -.12, 2.64, -.82, .26), (3.92, -.12, 2.54, -.74, .29),
        (4.12, -.12, 2.38, -.68, .31), (4.30, -.11, 2.15, -.62, .31),
        (4.45, -.09, 1.85, -.56, .31), (4.57, -.07, 1.49, -.49, .29),
        (4.66, -.04, 1.04, -.40, .24), (4.73, -.02, .64, -.31, .16),
        (4.77, -.01, .33, -.20, .07),
    )

    def band(z, center, radius, front, back):
        ring = []
        for i in range(72):
            a = tau*i/72
            # 落地时两边铺开的宽度有别，窝内的液面在面皮边缘轻轻攀起。
            r = 1 + .054*cos(3*a+z)*_smooth((.65-z)/.58)
            x = center + r*radius*cos(a)
            y = (front + back)/2 + (back-front)/2*r*sin(a)
            meniscus = .21*max(0., -sin(a))**4 * _smooth((z-1.75)/1.69)
            y += meniscus * _smooth((4.78-z)/.69) + .24*_smooth((z-3.19)/1.51)
            y += (.052*sin(2.8*x-1.3*z) + .022*sin(6.1*x+4*z))*_smooth(z-.31)*_smooth(4.20-z)
            # 流出前斜着翻过一小道波峰。
            crest = .16*sin(1.7*x-.75) + .04*sin(4.5*x+1)
            ring.append((x, y, z + crest*_smooth(z-1.24)*_smooth(3.52-z)))
        return ring

    def sections():
        yield (.26, -2.72, _PAPER_TOP)
        for layer in flow:
            yield band(*layer)
        yield (0, .18, 4.79)

    def yolk(x, y, z):
        cream = .73 - .57*_smooth((z-1.8)/2.6)
        ripple = .078*sin(3.9*x-z)*cos(3.1*y+z) + .086*_grain(x, y, z)
        return k.mix("ed7507", "ffd021", cream+ripple)

    _loft(k, "咸蛋黄流心", sections(), yolk, .28)


def lava_bun(k):
    k.plate()
    with k.place(offset=(-3.55, 1.82, 0)):
        _paper(k, 3.20, 3.16, -.24)
        _whole(k)
    with k.place(offset=(3.46, -1.95, 0), rot=(0, 0, -.46)):
        with k.place(offset=(0, -.61, 0)):
            _paper(k, 3.08, 3.33, .04)
        _opened(k)
        _custard(k)
