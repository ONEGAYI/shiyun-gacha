"""食运家常 · 炖菜、酸菜鱼和紫菜蛋花汤。厘米制，局部零面为汤面。"""

from collections import defaultdict
from math import copysign, cos, floor, hypot, pi, sin, sqrt, tau
from random import Random

from kitchen import Kitchen


def _signed(x, power):
    return copysign(abs(x)**power, x)


def _broth(k, name, diameter, dark, light, ingredients, oil, offset=0.):
    """汤色透出浅浸的配料。靠碗沿的一圈向上收，香油花与水面留在碗中。"""
    near = defaultdict(list)
    for part in ingredients:
        for (x, y, z), color in zip(part.verts, part.colors):
            if abs(z-offset) < .26:
                near[floor(x), floor(y)].append((x, y, color))

    radius = .463*diameter
    paint = {}

    def surface(u, v):
        a, b = 2*u-1, 2*v-1
        x, y = radius*a*sqrt(1-b*b/2), radius*b*sqrt(1-a*a/2)
        edge = (hypot(x, y)/radius)**28
        wave = .46*sin(1.46*x+.75*cos(y)) + .29*cos(1.87*y-x) + .25*sin(3*y+2*x)
        base = k.mix(dark, light, .55+.39*wave+.13*edge)
        # 埋在同一个位置的配料只透出最近一层颜色。
        d2, tint = .86, base
        for i in range(floor(x)-1, floor(x)+2):
            for j in range(floor(y)-1, floor(y)+2):
                for px, py, c in near.get((i, j), ()):
                    d = (x-px)**2 + (y-py)**2
                    if d < d2:
                        d2, tint = d, c
        paint[x, y] = k.mix(base, tint, (.86-d2)*.46)
        return x, y, .028*wave+.07*edge

    k.grid(name, 44, 44, surface, lambda x, y, z: paint[x, y], wrap_u=False, rough=.145)
    rng = Random(945)
    for _ in range(21):
        a, r = rng.random()*tau, radius*rng.uniform(.38, .87)
        for _ in range(rng.randint(2, 5)):
            x, y = r*cos(a)+rng.uniform(-.48, .48), r*sin(a)+rng.uniform(-.48, .48)
            if hypot(x, y) > radius-.32:
                continue
            w = rng.uniform(.053, .223)
            k.ell("香油花", (x, y, -.006), (w, w*.94, .054),
                  k.mix(oil, light, rng.random()*.34), seg=7, rings=3, rough=.115)


def _landing(parts):
    """把上层肉块、葱花和辣椒垂直落到下面的实物表面。仅在一厘米邻格内求交。"""
    cells = defaultdict(list)
    for part in parts:
        for face in part.faces:
            (x, y, z), (a, b, c), (d, e, f) = (part.verts[i] for i in face)
            dx, dy, ex, ey = a-x, b-y, d-x, e-y
            det = dx*ey-dy*ex
            if det <= 1.e-9:
                continue
            for i in range(floor(min(x, a, d)), floor(max(x, a, d))+1):
                for j in range(floor(min(y, b, e)), floor(max(y, b, e))+1):
                    cells[i, j].append((x, y, z, dx, dy, c-z, ex, ey, f-z, det))

    def settle(piece, sink=.055):
        shift = -min(z for x, y, z in piece.verts)
        for u, v, w in piece.verts:
            for x, y, z, a, b, c, d, e, f, det in cells[floor(u), floor(v)]:
                s, t = (u-x)*e-(v-y)*d, a*(v-y)-b*(u-x)
                if s >= 0 and t >= 0 and s+t <= det:
                    shift = max(shift, z+(s*c+t*f)/det-w)
        piece.verts[:] = [(x, y, z+shift-sink) for x, y, z in piece.verts]
    return settle


def _scallion(k, rng, x, y, size, z=0.):
    # 斜刀切葱管，内壁和断口比背面浅。
    tall = rng.uniform(.16, .32)
    with k.place((x, y, z), (rng.uniform(-1.3, 1.3), .34, rng.random()*tau),
                 scale=(size, .85*size, size)):
        part = k.lathe("葱段", [(.16, -tall), (.27, -tall), (.26, tall), (.22, tall+.025),
                               (.15, tall), (.16, -tall)],
                       lambda a, b, c: k.mix("126921", "b4e44a",
                                             .41+1.36*c+3*(.2-hypot(a, b))),
                       seg=9, rough=.29)
    return part


def _potato(k, phase):
    """厚薄不一的滚刀块：外弧留圆，斜刀面的棱只略微煨软。"""
    corners = ((-.94, -.65), (.56+.22*sin(phase), -.97), (1., -.24+.16*cos(phase)),
               (.37+.32*sin(2*phase), .91), (-.74, .68+.17*cos(phase)))
    outline = []
    for i, (x, y) in enumerate(corners):
        a, b = corners[i-1]
        d, e = corners[(i+1) % len(corners)]
        cut = .14+.09*cos(phase+2*i)
        outline.extend(((x+cut*(a-x), y+cut*(b-y)),
                        (x+.04*(a+d-2*x), y+.04*(b+e-2*y)),
                        (x+cut*(d-x), y+cut*(e-y))))

    profile = ((0, -1), (.69, -.95), (.93, -.79), (1., -.46), (1., .47),
               (.956, .83), (.86, .96), (.63, 1.), (0, 1.02))

    def wedge(u, v):
        r, t = profile[round(8*v)]
        x, y = outline[round(u*len(outline))]
        x, y = r*x, r*y
        y *= 1+.22*x*cos(phase)-.09*t
        x += t*(.17*sin(phase)-.13*x)
        z = t+(.23+.16*sin(phase))*x+.185*y*cos(phase)
        return x, y, z+.049*cos(7*x+5*y+phase)

    def amber(x, y, z):
        glaze = .57+.24*z-.19*y+.15*sin(4*x+phase)+.17*sin(6*y+phase)
        return k.mix("a74306", "ffd14b", glaze)

    return k.grid("滚刀土豆", len(outline), len(profile)-1, wedge, amber, rough=.22)


def _brisket(k, phase):
    """横切口略鼓，肉纤维沿长边收缩，有的块侧面还带浅色筋膜。"""
    colors = {}

    def block(u, v):
        a, b = tau*u, pi*(v-.5)
        r = cos(b)**.46 if 0 < v < 1 else 0.
        x = _signed(sin(b), .81)
        grain = .7*sin(14*a+phase+x)+.3*cos(7*a-2*x)
        r *= 1+.083*grain+.09*sin(3*a+x+phase)+.073*sin(x*6+phase)
        y = r*_signed(cos(a), .63)
        z = r*_signed(sin(a), .61)
        point = x+.099*cos(4*y+phase)*z, y+.14*sin(3*x+phase), z+.17*x*cos(phase)
        c = k.mix("521507", "c0612c",
                  .44+.39*r*grain+.16*z+.18*cos(x*5+3*z)-.19*sin(8*y+x*6))
        seam = abs(z-.42+.19*x+.23*cos(3*y+phase))
        gristle = max(0., cos(a-phase-.24*sin(3*x)))**34
        fat = (.35-seam)*3*(.77+.33*sin(phase+.7*x))
        colors[point] = k.mix(c, "f1b475", max(fat, .77*r*gristle))
        return point

    return k.grid("牛腩", 33, 16, block, lambda *p: colors[p], rough=.22)


def potato_beef(k: Kitchen):
    rng = Random(2367)
    k.bowl(19.6, 5.1)
    start = len(k.parts)

    def chunk(cut, x, y, yaw, scale, z):
        tilt = rng.uniform(-.23, .23)
        with k.place((x, y, z), (tilt, rng.uniform(-.28, .28), yaw), scale):
            return cut(k, rng.random()*tau)

    # 边上露一圈红汁，整块土豆和牛腩交错，前排压低让出后面的切口。
    for i, (x, y) in enumerate(((5.54, -1.51), (6.13, 1.37), (4.18, 4.21), (1.16, 5.82),
                                (-1.96, 5.36), (-4.51, 3.87), (-6.18, 1.11), (-5.43, -1.98),
                                (-4.18, -4.44), (-1.37, -5.42), (1.69, -5.71), (4.56, -4.31))):
        cut = _brisket if i in (0, 2, 3, 5, 7, 8, 10) else _potato
        scale = (rng.uniform(1.48, 1.89), rng.uniform(1.31, 1.71), rng.uniform(.96, 1.34))
        chunk(cut, x, y, rng.random()*tau, scale, .61+.055*y+.12*sin(i))
    for x, y, angle, cut in ((-.2, .27, .5, _brisket), (2.86, .65, 1.24, _potato),
                             (1.07, 3.21, -.64, _brisket), (-1.91, 2.69, .17, _potato),
                             (-3.12, -.28, .8, _brisket), (-1.4, -2.62, -.26, _potato),
                             (1.72, -2.39, .8, _brisket)):
        chunk(cut, x, y, angle, (1.66, 1.59, 1.26), .82+.14*cos(y))
    rest = _landing(k.parts[start:])
    for x, y, angle, cut in ((-2.47, .45, -.8, _brisket), (.21, 1.5, -.36, _potato),
                             (2.51, -.09, .85, _brisket), (-.13, -1.63, .24, _brisket)):
        rest(chunk(cut, x, y, angle, (1.52, 1.17, 1.09), 0))
    meat = k.parts[start:]
    _broth(k, "酱汁底 · 红烧牛汁", 19.6, "611808", "c8580c", meat, "f39111")
    rest = _landing(meat)
    for x, y in ((-.57, -.41), (.44, -.48), (-.24, -1.44), (2.53, .42), (-2.34, .11),
                 (-.25, 1.7), (1.17, 1.34), (.19, .41), (2.57, -2.88), (-3.72, -2.46),
                 (4.88, .8), (-1.8, 2.75), (.94, -2.02)):
        rest(_scallion(k, rng, x, y, rng.uniform(.85, 1.32)))


def _fillet(k, phase, skin):
    """顺着切口张开的鱼片。受热后两端翘起，边上的一线鱼皮缩得更紧。"""
    colors = {}

    def flesh(u, v):
        a, t = tau*u, 2*v-1
        arc = sin(pi*v)**.33
        if v == 0 or v == 1:
            arc = 0.
        side = _signed(cos(a), .78)
        b = arc*side*(1+.17*sin(phase+7*v)-.13*t+.046*cos(17*t))
        h = arc*.25*_signed(sin(a), .52)
        curl = .54+.5*sin(phase+t*3.)
        twist = .36*sin(4*t+phase)
        x = 2.49*t+.41*b+.16*b*sin(5*t)
        y = 1.56*b+.49*cos(phase+3*t)+.13*sin(6*t+phase)
        fibre = sin(17*t+4*b+1.6*sin(4*t+phase))
        z = (.14+.39*sin(3.3*t+phase)+.14*sin(6*t-phase)+h+.035*fibre
             + twist*b + (.14+.26*curl)*b*b + .17*t*t + .086*sin(9*t+5*b+phase))
        point = x, y, z
        vein = .26*fibre+.18*cos(19*t-3*b)
        white = k.mix("cfb17e", "fffef5", .74+vein+.23*h+.1*z)
        if skin:
            charcoal = k.mix("24252c", "989b97", .43+.36*sin(17*x-6*y)+.17*cos(7*t))
            band = (.31+.12*cos(5*t+phase)+abs(b)*.07+skin*side-1.)*5
            white = k.mix(white, charcoal, band*arc)
        colors[point] = white
        return point

    return k.grid("鱼片", 22, 20, flesh, lambda *p: colors[p], rough=.235)


def _leaf(k, name, phase, color, length, width, lift):
    """浸软的薄叶留锯齿状撕口，叶根入汤，叶脉带出折痕。"""
    def rumple(u, v):
        a = tau*u
        lobe = sin(pi*v)**.44 if 0 < v < 1 else 0.
        t = cos(a)*lobe
        x = length*(v-.5)+.22*t
        y = (width*t*(1+.24*cos(17*v+phase)+.21*sin(26*v-2*t))
             + .25*sin(7*v+phase))
        ridge = (.63+.4*cos(10*v+phase)+.33*sin(7*t+4*v)+.23*sin(24*v+phase+4*t))
        z = -.12+lobe*(lift*ridge+.032*_signed(sin(a), .44))
        return x, y, z

    k.grid(name, 10, 14, rumple,
           lambda x, y, z: k.mix(*color, .27+.96*z+.18*sin(x*7+phase)+.19*cos(11*y)),
           rough=.21)


def _mustard(k, rng, x, y, angle, size):
    phase = rng.random()*tau
    with k.place((x, y, 0), (0, 0, angle), size):
        _leaf(k, "酸菜叶", phase, ("29230c", "8e8c2c"), 3.02, .97, .56+.13*cos(phase))
        # 较厚的浅黄菜帮弯成舟形，横断面仍能见到深绿叶脚。
        def stem(u, v):
            a = tau*u
            w = sin(pi*v)**.24 if 0 < v < 1 else 0.
            b = w*_signed(cos(a), .64)
            return ((v-.5)*2.46+.32*b, .81+.42*b+.32*sin(4*v+phase),
                    -.17+.61*sin(pi*v)+.19*b*b+.14*w*_signed(sin(a), .42))
        k.grid("酸菜梗", 8, 10, stem,
               lambda a, b, c: k.mix("7d7b1b", "e3d165", .37+.34*a+.35*c), rough=.29)


def _chilli(k, rng, x, y):
    # 干辣椒剪段后略瘪，留空心和向内翻的朱红切口。
    phase = rng.random()*tau
    length = rng.uniform(.64, 1.46)

    def cut(u, v):
        a = tau*u
        r, t = ((.168, -.5), (.28, -.49), (.305, -.2), (.28, .48),
                (.20, .51), (.166, .0))[round(6*v)]
        r *= 1+.17*sin(3*a+phase)+.09*sin(5*a-t)
        return (length*t+.13*cos(a), r*cos(a), .77*r*sin(a)+.41*t*t)

    with k.place((x, y, 0), (0., .45*sin(phase), phase)):
        return k.grid("干辣椒", 9, 6, cut,
                      lambda a, b, c: k.mix("720906", "fa3b0c", .42+c+.34*sin(8*a+7*b+phase)),
                      wrap_v=True, rough=.25)


def pickled_fish(k: Kitchen):
    k.bowl(20.6, 5.6)
    start = len(k.parts)
    rng = Random(2768)
    for piece in ((-5.74, -2.66, 2.44, .84), (-2.96, -5.87, -.81, 1.12),
                  (2.12, -5.56, 1.24, .85), (6.56, -2.59, .68, 1.07),
                  (5.43, 3.32, 1.16, .98), (2.09, 5.95, -.91, .79),
                  (-1.56, 5.84, .44, 1.05), (-5.67, 3.62, -.54, 1.06),
                  (-6.69, .27, 1.22, 1.02), (-2.73, 2.18, -.73, 1.24),
                  (3.28, .27, 1.68, 1.12), (1.05, -2.08, .52, 1.04)):
        _mustard(k, rng, *piece)

    # 片成斜刀宽片，松铺在切碎的酸菜上；有的带皮，有的只露珍珠白鱼肉。
    for i, (x, y, angle, size, lift) in enumerate((
        (-4.93, -3.44, .94, .92, -.18), (-.26, -5.03, .38, 1.12, -.07),
        (4.23, -3.58, -.71, .91, -.19), (5.63, .52, 1.13, 1., -.14),
        (3.97, 4.57, 2.83, .97, -.08), (-.48, 4.92, -.54, 1.05, -.11),
        (-4.86, 2.35, 1.16, 1.05, -.23), (-4.41, -.66, .65, .96, -.09),
        (-1.89, -1.88, -.63, 1.07, .09), (2.32, -1.04, .36, 1.14, .13),
        (-1.86, 1.75, .23, 1.1, .04), (1.49, 1.9, -.32, .94, .02),
    )):
        with k.place((x, y, lift), (0, 0, angle), (size, size, 1.19)):
            _fillet(k, 1.71*i, 0 if i % 3 == 0 else -copysign(1., cos(angle)))
    rest = _landing(k.parts[start:])
    with k.place((0, 0, 0), (0, .09, -.52), (1.08, 1., .91)):
        rest(_fillet(k, .9, 1))
    fish = k.parts[start:]
    _broth(k, "汤底 · 酸菜金汤", 20.6, "b26c0c", "ffe67b", fish, "ee9e10")
    rest = _landing(fish)
    for x, y in ((-1.8, .03), (-.73, .55), (.86, .29), (-.17, -.44), (-1.24, -1.42),
                 (1.87, -.7), (2.75, .66), (-.23, 1.84), (-3.91, 1.08), (-2.94, -3.58),
                 (4.55, 2.54), (.89, -3.44), (-1.33, 3.72), (1.36, 1.4), (3.49, -1.52),
                 (.32, .05), (.55, -1.42), (-1.11, 1.29), (2.49, -.27)):
        rest(_chilli(k, rng, x, y))
    for _ in range(19):
        x, y = rng.gauss(0., 1.3), rng.gauss(0., 1.1)
        rest(k.ell("花椒", (x, y, 0), (.14, .14, .13),
                   rng.choice(("394417", "505c18", "6d3d18")), seg=7, rings=4, rough=.38))
    for x, y in ((-2.52, -.65), (-.7, .06), (1.54, -.04), (.49, .72),
                 (.88, -1.31), (-1.8, 1.09), (2.73, 2.99), (-3.43, -2.48), (.24, 2.82)):
        rest(_scallion(k, rng, x, y, rng.uniform(.79, 1.35)))


def _laver(k, rng):
    """泡开的紫菜：深色的皱脊之间透出橄榄色薄边，末端浸在汤里。"""
    length, width = rng.uniform(1.15, 2.4), rng.uniform(.29, .68)
    phase = rng.random()*tau
    lift = rng.uniform(.084, .131)

    def flake(u, v):
        a = tau*u
        r = sin(pi*v)**.53 if 0 < v < 1 else 0.
        t = r*cos(a)
        x = length*(v-.5)+.17*t*cos(7*v+phase)
        y = (width*t*(.88+.26*sin(15*v+phase)+.17*cos(24*v-3*t))
             + .18*sin(7*v+phase))
        fold = .046*cos(6*t+7*v+phase)+.029*sin(18*v-3*t+phase)
        z = -.045 + r*(lift+fold+.019*_signed(sin(a), .56))
        return x, y, z

    def soaked(x, y, z):
        dark = k.mix("172332", "486531", .39+.26*sin(8*x-6*y)+.19*cos(13*y+phase))
        return k.mix(dark, "9f9d4e", .49-4.5*z)

    k.grid("紫菜", 10, 14, flake, soaked, rough=.19)


def _egg(k, rng, length):
    """一缕蛋花顺水扯成细絮，边缘浅，稍厚的折痕透出蛋黄。"""
    phase = rng.random()*tau
    width = rng.uniform(.12, .3)
    lift = rng.uniform(.08, .105)

    def cloud(u, v):
        a = tau*u
        r = sin(pi*v)**.51 if 0 < v < 1 else 0.
        t = r*cos(a)
        x = length*(v-.5)+.12*t
        y = (width*t*(.9+.46*sin(14*v+phase)+.31*cos(21*v-3*t))
             + .35*sin(5*v+phase)+.11*cos(10*v-phase)+.063*sin(17*v))
        z = -.046+r*(lift+.056*sin(11*v+phase)+.037*cos(20*v+5*t))
        return x, y, z+.023*r*_signed(sin(a), .56)

    k.grid("蛋花", 8, 14, cloud,
           lambda x, y, z: k.mix("fcb517", "fffdd6", .41+1.76*z+.45*sin(4*x+7*y+phase)),
           rough=.29)


def _clear_soup(k):
    """清汤不挂芡。向碗沿水越浅，浅金汤色逐渐透出青釉的反光。"""
    radius = 7.78

    def waterline(x, y):
        r = hypot(x, y)/radius
        return .066*r**32+.011*sin(1.72*x+cos(y))+.008*sin(3.23*y-x)

    def surface(u, v):
        a, b = 2*u-1, 2*v-1
        x, y = radius*a*sqrt(1-b*b/2), radius*b*sqrt(1-a*a/2)
        return x, y, waterline(x, y)

    def tint(x, y, z):
        r = hypot(x, y)/radius
        wave = .11*sin(1.42*y+.7*x)+.07*sin(2.72*x-2*y)
        soup = k.mix("cdb373", "fffde2", .33+.74*r*r+wave)
        return k.mix(soup, "acc8bf", .56*r**13)

    k.grid("汤底 · 蛋花清汤", 48, 48, surface, tint, wrap_u=False, rough=.12)
    rng = Random(7539)
    # 细小油珠边缘拢起，中心仍能看见水色。
    for _ in range(16):
        angle, r = rng.random()*tau, rng.uniform(2.2, 6.56)
        for i in range(4):
            x = r*cos(angle)+rng.uniform(-.48, .48)
            y = r*sin(angle)+rng.uniform(-.48, .48)
            w = rng.uniform(.06, .21)*(.67 if i else 1.)
            with k.place((x, y, waterline(x, y))):
                k.lathe("香油花", ((0., -.047), (w, -.012), (.89*w, .026), (0., .032)),
                        lambda a, b, c: k.mix("f1b92d", "ffefb8", 1.-.84*hypot(a, b)/w),
                        seg=7, rough=.12)


def seaweed_egg_soup(k: Kitchen):
    rng = Random(757)
    # 小汤碗的原点放在水线下 1 cm。几簇碎叶散开，清汤从叶片之间穿过。
    with k.place((0, 0, 1.)):
        k.bowl(16.8, 5.)
        for x, y, angle, count in (
            (-5.32, -1.95, 1.72, 2), (-2.45, -3.41, -.37, 3), (-.51, -5.67, .26, 1),
            (3.27, -3.62, .72, 2), (5.64, -1.44, 1.27, 2), (3.14, .78, 1.17, 2),
            (4.73, 3.21, -.96, 1), (.27, 3.12, .21, 3), (-2.19, 4.62, -.34, 2),
            (-5.26, 2.09, .69, 2), (-3.69, .42, -.47, 1), (-1.75, -.88, 2.23, 2),
            (1.25, -2.13, -.62, 1), (1.24, 5.83, .43, 1),
        ):
            for i in range(count):
                with k.place((x+rng.uniform(-.47, .47), y+.54*(i-.5), 0),
                             (0, 0, angle+rng.uniform(-.97, .97))):
                    _laver(k, rng)
        # 蛋液分几股冲散，疏密各异；几处碎絮从长瓣旁边脱落。
        flecks = Random(717)
        for x, y, angle, count in (
            (-4.89, -3.78, -.77, 2), (-3.52, -1.94, .41, 3), (-2.02, -5.21, -.48, 2),
            (.34, -3.34, -.29, 4), (2.58, -5.12, .26, 2), (4.76, -2.69, .79, 2),
            (3.37, -1.08, -.72, 4), (5.45, 1.08, 1.36, 3), (3.29, 3.52, -.77, 3),
            (.21, 4.87, .48, 2), (-4.21, 3.98, .66, 2), (-2.51, 2.66, .21, 3),
            (-5.57, .36, 1.12, 2), (-1.94, .84, -.34, 4), (.82, -.36, .62, 3),
            (1.56, 1.87, -.33, 2),
        ):
            with k.place((x, y, 0), (0, 0, angle)):
                for i in range(count):
                    with k.place((rng.uniform(-.48, .48), .4*(i-(count-1)*.5), 0),
                                 (0, 0, rng.uniform(-1.03, 1.03))):
                        _egg(k, rng, rng.uniform(1.05, 2.84))
                if count >= 3:
                    with k.place((.66, flecks.uniform(-.68, .68), 0), (0, 0, flecks.random()*pi)):
                        _egg(k, flecks, flecks.uniform(.79, 1.28))
        _clear_soup(k)
        for _ in range(18):
            r, a = rng.uniform(.74, 6.71), rng.random()*tau
            _scallion(k, rng, r*cos(a), r*sin(a), rng.uniform(.45, .76), -.034)
