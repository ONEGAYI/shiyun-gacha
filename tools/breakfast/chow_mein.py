"""浅盘炒面。面和配料按落锅先后搭在下一层的真实表面，长度为厘米。"""
from math import ceil, cos, hypot, sin, tau
from random import Random

from kitchen import Kitchen
from noodler import _Surface, _bend, _scallion


def _rest(top, part, sides=None, slope=.66):
    """短片整块落下，长条按截面落下。跨在两根面上时要搭桥，不贴成锐角。"""
    sides = sides or len(part.verts)
    rows = [part.verts[i:i+sides] for i in range(0, len(part.verts), sides)]
    height = [max(max(0., top(x, y)-.064)-z for x, y, z in row) for row in rows]
    # 限制相邻截面的落差，抚平折点而不挪走最高的支撑点。
    for step in (1, -1):
        for i in (range(1, len(rows)) if step == 1 else range(len(rows)-2, -1, -1)):
            x, y, _ = rows[i][0]
            a, b, _ = rows[i-step][0]
            height[i] = max(height[i], height[i-step] - slope*hypot(x-a, y-b))
    for _ in range(2):
        height[1:-1] = [max(b, .28*a + .44*b + .28*c)
                        for a, b, c in zip(height, height[1:], height[2:])]
    part.verts = [(x, y, z+h) for row, h in zip(rows, height) for x, y, z in row]
    top.add(part)


def _strand(k, top, rng, line, sauce, under=False):
    dark, light, radius = sauce
    phase = rng.uniform(0, tau)
    caramel = rng.uniform(.39, .67)

    def oil(x, y, z):
        t = caramel + .19*sin(1.32*x+.75*y+phase) + .13*cos(2.32*y-.9*x) + .27*z
        return k.mix(dark, light, t)

    # 外圈面梢也要给惯性留足位置，不随碟沿走完整的圆。
    path = []
    for x, y in line:
        x += .18*sin(1.58*y + .5*x + phase)
        y += .21*cos(1.17*x - .6*y - phase)
        d = max(1., hypot(x, y)/7.1)
        path.append((x/d, y/d, 0))
    radii = [radius*(1 + .048*sin(.83*i+phase)) for i in range(len(path))]
    sides = 5 if under else 6
    noodle = k.tube("炒面", path, radii, oil, sides=sides, rough=.19)
    _rest(top, noodle, sides)


def _first_toss(k, top, rng, sauce):
    k.plate()
    # 先落的面在盘底摊开，有几股贴着平底向外撇开，不用酱色实心块垫高。
    for i, r in enumerate((6.48, 4.7, 2.44, 5.85, 3.8, 6.5, 1.48, 5.3, 6.12, 3.21,
                           5.04, 2.37, 6.64, 3.87, 5.36, 4.68, 6.13, 3.52, 5.89)):
        phase = rng.uniform(0, tau)
        angle = rng.uniform(2.85, 4.7)
        n = ceil(r*angle/(.57 if r > 5.8 else .74))
        trail = []
        for j in range(n+1):
            a = phase + angle*j/n
            d = r + .58*cos(2*a-.9*i) + .39*sin(4*a+phase) + .22*sin(7*a+.5*phase)
            trail.append((d*cos(a) + .45*cos(phase), d*sin(a) - .45*sin(phase)))
        _strand(k, top, rng, trail, sauce, under=True)


def _folds(k, top, rng, sauce, bundles):
    # 一筷面条从同一条折返线分开。分束方向沿轨迹法向，转弯处保留软弧。
    for count, knots in bundles:
        for i in range(count):
            trail = []
            for j, (x, y) in enumerate(knots):
                a, b = knots[max(0, j-1)]
                c, d = knots[min(len(knots)-1, j+1)]
                offset = (i-(count-1)/2)*rng.uniform(.34, .63)/hypot(c-a, d-b)
                trail.append((x - offset*(d-b) + rng.uniform(-.21, .21),
                              y + offset*(c-a) + rng.uniform(-.21, .21)))
            _strand(k, top, rng, _bend(trail, .47), sauce)


def _curd(k, top, rng, x, y, size, leaf=False):
    """炒蛋有鼓起的蛋心和不规则薄边；手撕的卷心菜则沿浅色叶梗向两侧折起。"""
    phase = rng.uniform(0, tau)
    direction = rng.uniform(0, tau)
    stretch = rng.uniform(.62, .91)
    profile = ((0, -1), (.58, -.78), (.86, -.39), (1, 0), (.92, .44),
               (.78, .66), (.61, .83), (.39, 1.), (0, .82))

    def sheet(u, v):
        angle = tau*u
        r, h = profile[round(v*(len(profile)-1))]
        ripple = .6*sin(3*angle+phase) + .64*cos(5*angle-phase) + .43*sin(7*angle+phase)
        d = r*(1 + .18*ripple)
        a, b = d*cos(angle), d*sin(angle)
        if leaf:
            fold = .28*abs(b) + .19*sin(4*a+phase)*b + .12*a*a
            return a, b*(1+.26*a), fold + .08*r*ripple + .058*h
        # 凝固的蛋液在推铲处皱成几道宽褶，翻散后留下厚薄不同的碎边。
        crease = sin(9*a+4*b+phase) + .52*cos(12*b-4*a)
        fold = .1*crease + .064*r*ripple + .048*sin(16*a+b)*h
        return a, b, fold + .204*h

    def color(a, b, z):
        if leaf:
            green = .68 - .31*a + .13*sin(3*a+phase) + .19*cos(6*b)
            tint = k.mix("47861a", "d9f98a", green)
            return k.mix(tint, "fffad3", .93 - 2.8*abs(b-.13*a) - .42*a)
        light = .58 + .24*sin(8*a-3*b+phase) + .17*cos(11*b) + .62*z
        gold = k.mix("f68202", "fffa66", light)
        return k.mix(gold, "fffbd0", .83*cos(7*a+2*b-phase) + .36*b - .38)

    dx, dy = .67*size*cos(direction), .67*size*sin(direction)
    incline = (top(x-dx, y-dy)-top(x+dx, y+dy))/(1.34*size)
    with k.place((x, y, 0), (rng.uniform(-.28, .28), max(-.52, min(.52, incline)), direction),
                 (size, stretch*size, size)):
        edges = 14 if leaf else (20 if size > .73 else 12)
        part = k.grid("卷心菜" if leaf else "炒蛋", edges, len(profile)-1, sheet, color, rough=.31)
    _rest(top, part)


def _strip(k, top, rng, name, x, y, angle, length):
    # 半宽、半厚、弯曲量以及截面的两端颜色。葱段扁长，肉丝沿纹收缩，香菇露出菌褶。
    w, h, curve, dark, light = {
        "肉丝": (.294, .156, .197, "743515", "fcd7ae"),
        "葱段": (.23, .065, .18, "0d6b27", "a0df46"),
        "胡萝卜丝": (.105, .08, .19, "f64107", "ffb02d"),
        "香菇片": (.49, .17, .49, "361507", "ffde99"),
    }[name]
    seed = rng.uniform(0, tau)
    w *= rng.uniform(.8, 1.18)
    steps = 12 if name in ("肉丝", "香菇片") else 7
    colors, points, faces = [], [], []
    for i in range(steps+1):
        t = 2*i/steps-1
        center = curve*(.86*sin(3*t+seed) + .21*cos(6*t-seed))
        width = 1 + .15*sin(7*t+seed) - .29*t**6
        if name == "香菇片":
            center = curve*(1-2*t*t)
            width = 1 - .8*t**4
        elif name == "肉丝":
            width += .13*cos(13*t+seed) + .075*t
        twist = .45*cos(3*t-seed)
        for j in range(8):
            a = j*tau/8
            u, v = cos(a), sin(a)
            if name == "肉丝":
                # 略偏方的刀口，留有顺着长边的肌理，不滚成另一根细面。
                u, v = u*(1+.48*v*v), v*(1+.53*u*u)
                lightness = .51 + .29*sin(3*a+seed) + .13*cos(13*t-2*a) + .16*v
            elif name == "香菇片":
                lightness = .62 - .77*u + .13*sin(18*t)
            else:
                lightness = .49 + .32*sin(2*t+seed) + .18*v
            b, c = w*width*u, h*v*(width + .14*cos(5*t))
            side = center + b*cos(twist) - c*sin(twist)
            above = b*sin(twist) + c*cos(twist)
            along = .5*length*t + .08*u
            points.append((x + along*cos(angle)-side*sin(angle),
                           y + along*sin(angle)+side*cos(angle), above))
            colors.append(k.mix(dark, light, lightness))
            if i < steps:
                left, right = i*8+j, i*8+(j+1)%8
                faces.append((left, right, right+8, left+8))
    faces.extend((range(7, -1, -1), range(steps*8, steps*8+8)))
    shades = dict(zip(points, colors))
    part = k.mesh(name, points, faces, lambda *p: shades[p], rough=.25)
    _rest(top, part, 8, slope=.32 if name == "肉丝" else .56)


def egg_chow_mein(k: Kitchen):
    rng, top = Random(6523), _Surface()
    sauce = "cb7221", "fff6ad", .204
    _first_toss(k, top, rng, sauce)
    # 面条回折成短弯。先裹入碎蛋和几片脆梗，再抖松上面的一层。
    _folds(k, top, rng, sauce, [
        (2, [(-5, 3), (-1, 6), (3, 3), (0, 1), (-4, 3), (-5, 1), (-3, -2)]),
        (3, [(1, 0), (2, -5), (-1, -4), (-3, 0), (-6, 1), (-5, -3), (-1, -5)]),
        (2, [(3, 3), (7, 1), (5, -5), (2, -6), (1, -3), (4, -2)]),
        (2, [(-1, -2), (-5, -3), (-6, 3), (-1, 5), (2, 3), (0, 2)]),
        (2, [(-2, 4), (-3, 0), (2, -1), (5, 1), (2, 5), (-1, 1)]),
        (2, [(4, -1), (2, -4), (-3, -4), (-4, -1), (1, 1), (0, 4)]),
        (2, [(5, 3), (3, 6), (0, 4), (-4, 6), (-5, 4)]),
        (2, [(2, -5), (-1, -7), (-5, -4), (-6, 0), (-4, 2)]),
    ])
    for x, y, size in ((-4.3, -3.1, 1.42), (4.5, .8, 1.32), (1.9, 4.3, 1.25),
                       (-2.4, 1, 1.31), (1.3, -5., 1.46), (-4., 4., 1.26)):
        _curd(k, top, rng, x, y, size, leaf=True)
    for x, y, size in ((-5.8, -.9, .78), (-2.8, -4.9, .56), (.3, 3, 1.), (4, -3.6, .8),
                       (3.8, 2.9, .87), (1.7, -.7, .65), (-2.1, -1.8, .73)):
        _curd(k, top, rng, x, y, size)
    _folds(k, top, rng, sauce, [
        (2, [(-4.5, .1), (-7, 1), (-4, 4), (-.6, 1.7), (-2.7, -.1), (-4.5, 1.2)]),
        (2, [(3, -3), (6, -4), (6, 2), (3, 5), (-.3, 3), (2, 2)]),
        (2, [(-2, -3), (1, -4), (3, -2), (1, 2), (-2, 1.6), (-3, -1)]),
        (1, [(-1, 3), (-3, 4), (-1, 6), (2, 4), (5, 4)]),
        (1, [(-5, -3), (-2, -6), (2, -6), (2, -3), (-2, -3), (-2, -1)]),
        (2, [(-1, -1), (-3, -2), (-5, -.8), (-4, 1.3), (1, -.1), (3, 1)]),
        (2, [(5.3, 2.), (3.7, .6), (3.8, -3), (6, -2.2), (5.9, 0)]),
        (2, [(3., -3.3), (1, -1.9), (-2, -.4), (1, 2.5), (2.8, .1), (1.9, -.6)]),
        (2, [(-3, -5), (-4.6, -3.8), (-3.2, -1.6), (-5.3, -1.9), (-6.2, .4)]),
    ])
    for x, y, size in ((-4.7, 1.4, 1.04), (1.5, 2.4, 1.15), (-.7, -1.6, .91),
                       (4.9, -.8, 1.19)):
        _curd(k, top, rng, x, y, size, leaf=True)
    for x, y, size in ((-1.9, 3.5, 1.17), (.1, 4.7, .52), (3.45, 2.23, 1.22),
                       (-4.39, -.93, 1.17), (-3.25, -1.48, .46), (-1.32, .41, 1.32),
                       (1.48, .09, .8), (2.81, -2.3, 1.15), (-1.57, -3.67, 1.12),
                       (4.11, -3.4, .49), (.56, -4.39, .86), (5.24, 1.07, .56),
                       (-3.25, 1.7, .48), (-3.9, -4.18, .56), (.36, 1.5, .62),
                       (-.61, -3.18, .69), (-1.46, 1.46, .64), (3.54, -1.8, .67),
                       (1.94, -2.66, .51), (-5.44, -1.31, .53), (-3.38, -4.62, .48)):
        _curd(k, top, rng, x, y, size)
    _folds(k, top, rng, sauce, [
        (1, [(-4.3, -4.8), (-3, -4.5), (-1.7, -6.7), (.45, -6.4), (1, -4.9), (3, -4.)]),
        (1, [(5.3, 1.4), (3.6, -.2), (.9, -.7), (.3, .8), (2, 1.7), (3.9, .9)]),
    ])
    for x, y in [(-3.2, 2.5), (-2.8, 2.9), (1.55, -2.), (.9, -2.1), (-.5, .1),
                 (-1., 2.1), (3.5, .9), (-3.5, -2.88), (3.9, -4.22)]:
        ring = _scallion(k, rng, x, y, 0, rng.uniform(.18, .24), rng.uniform(.1, .6))
        _rest(top, ring)


def pork_chow_mein(k: Kitchen):
    rng, top = Random(6626), _Surface()
    sauce = "9a4110", "ffc068", .216
    _first_toss(k, top, rng, sauce)
    # 带老抽的面顺锅铲成束落下，较长的弯道留给短而略卷的里脊肉。
    _folds(k, top, rng, sauce, [
        (3, [(-5, -3), (-6, 2), (-2, 6), (4, 5), (4, 2), (1, 3)]),
        (2, [(0, 3), (-3, 1), (-4, -3), (2, -5), (6, -2), (3, 2)]),
        (3, [(-5, 4), (-2, 1), (-2, -3), (2, -6), (5, -3), (5, .5)]),
        (2, [(4, 1), (2, 5), (-5, 3), (-6, -2), (-3, -3)]),
        (2, [(-4, -4), (-2, -6), (3, -4), (2, 1), (-2, 2), (-5, 0)]),
        (3, [(2, 4), (6, 3), (7, -.7), (3, -4), (1, -.3), (-2, -.4)]),
        (2, [(-4, .3), (1, 3), (4, 1), (2, -2), (-4, -2), (-4, -5)]),
    ])
    for piece in ((-4.4, -2.7, .8, 3.1), (4.5, -.2, 1.4, 4.), (-.9, 3.9, .47, 3.6),
                  (2.27, -4.25, .44, 3.55), (-3.9, 2.6, 1., 3.22)):
        _strip(k, top, rng, "肉丝", *piece)
    for piece in ((-4.8, -.2, 1.3, 4.), (1., -5.5, .1, 3.8), (2.7, 3.6, -.5, 3.4),
                  (-2., 1., -.9, 4.), (.8, -.7, .2, 4.2)):
        _strip(k, top, rng, "葱段", *piece)
    _folds(k, top, rng, sauce, [
        (2, [(-5., -.6), (-7, -1), (-3, -6.5), (1, -6), (-1, -3), (-4, -3.5)]),
        (2, [(1, -2), (-3., -1), (-5, 2.5), (-2.5, 4.3), (2., 1), (4, 3)]),
        (2, [(3.2, 3.1), (6.3, 1.4), (6., -3), (2, -4), (1.2, -.3)]),
        (2, [(2., -5), (-2.5, -4.), (-3., .1), (1., 4), (4, 1), (2, -.6)]),
        (3, [(-5, 4), (-1, 5.6), (1, 3), (-2.1, 1.2), (-5, -.6), (-4, -3)]),
        (2, [(4., 2.), (2., -1.2), (3., -4.2), (-.9, -3.3), (-1., .1), (1., .5)]),
        (2, [(-3, -2), (-1.7, -.1), (.3, -.6), (3.1, 2.), (5., .4)]),
    ])
    for piece in ((-5.2, .2, .93, 4.), (3.7, 2.5, -.44, 4.1), (-2.1, 3., 1., 3.8),
                  (3., -2.8, .88, 4.1), (1.91, -4.9, -.27, 3.), (-2.85, -3.5, .4, 4.4),
                  (-.87, .55, -.57, 3.3), (-1., 1.7, -.17, 3.4)):
        _strip(k, top, rng, "胡萝卜丝", *piece)
    for piece in ((-3.8, 2., -.67, 2.94), (4.1, -2.2, .9, 2.97), (-1., -3.67, .32, 2.81),
                  (.9, 2.8, -2.84, 2.95)):
        _strip(k, top, rng, "香菇片", *piece)
    for piece in ((-4.57, -1.83, .95, 3.95), (-3.9, -2.34, .68, 3.32),
                  (1.09, -2.32, -.45, 4.2), (-1., -.44, 1.03, 3.66), (3., 1.25, .68, 3.68),
                  (4.81, -.25, 1.4, 3.7), (-1.89, 3., .16, 3.13), (2.08, 3.92, -.45, 3.36),
                  (-1.4, -5.31, .06, 3.72), (3.17, -4.09, .72, 3.98), (-5.1, 1.93, -.55, 3.65),
                  (-1.84, .44, .94, 4.05), (1.97, -1.52, -.37, 3.33), (3.85, 2.44, .59, 3.07)):
        _strip(k, top, rng, "肉丝", *piece)
    for piece in ((-3.64, .23, -.72, 3.7), (-1.45, -2.58, .48, 3.76),
                  (1.46, .38, -.39, 4.12), (4.76, 1.97, 2.16, 3.34),
                  (-.91, 4.9, .12, 3.48), (1., -5.27, .37, 3.71)):
        _strip(k, top, rng, "葱段", *piece)
    for piece in ((-4.7, -2.3, 1.2, 2.7), (.23, -2.5, .84, 3.), (3.72, 1.97, -.6, 3.45)):
        _strip(k, top, rng, "胡萝卜丝", *piece)
    _folds(k, top, rng, sauce, [
        (1, [(-3.2, -4.9), (-5.7, -2.), (-4.6, .9), (-3.4, 1.), (-1.85, -1.8)]),
        (1, [(1., -5.72), (2.7, -6.3), (4.85, -3.2), (3.68, -.6), (5.74, -1.36)]),
    ])
