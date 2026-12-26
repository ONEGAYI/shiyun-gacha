"""武汉热干面与鲜肉小馄饨。坐标单位为厘米。"""

from collections import defaultdict
from math import atan2, ceil, cos, floor, hypot, sin, sqrt, tau
from random import Random


def _scallion(k, rng, x, y, z, size, tilt, red=False):
    """斜切的葱管，切口露出较浅的内壁；红椒圈共用切法。"""
    angle = rng.uniform(0, tau)
    lean = rng.uniform(-.45, .45)
    if red:
        rind, heart, name = "bd2911", "ff8140", "红椒"
    else:
        rind, heart, name = rng.choice([
            ("29712b", "bddd63"), ("559328", "e1f69a"), ("14632a", "8ec941"),
        ]) + ("葱花",)
    h = rng.uniform(.48, .95)
    profile = [(1, -h), (1, h), (.91, h + .08), (.57, h + .08), (.57, -h)]

    def section(u, v):
        r, height = profile[round(v * len(profile)) % len(profile)]
        a = tau * u
        return (r * cos(a), .8 * r * sin(a), height + lean * r * cos(a))

    with k.place(offset=(x, y, z), rot=(tilt, 0, angle), scale=(size,) * 3):
        k.grid(name, 8, len(profile), section,
               lambda a, b, c: k.mix(rind, heart, .57 + .39 * c / h - .42 * hypot(a, b)),
               wrap_v=True, rough=.39)


def _base(x, y):
    return .56 - .019 * (x*x + y*y) + .08 * sin(1.2*x + .7*y) * cos(y)


class _Nest:
    """按先后顺序落面。分格记录各处的面条，配菜也靠这张高度表定位。"""
    def __init__(self):
        self.cells = defaultdict(list)

    def support(self, x, y, radius):
        top = _base(x, y) + radius
        for a, b, c, dx, dy, dz, d2, r in self.cells[floor(x), floor(y)]:
            t = max(0, min(1, ((x-a)*dx + (y-b)*dy) / d2))
            rise = (r + radius)**2 - (x-a-t*dx)**2 - (y-b-t*dy)**2
            if rise > 0:
                top = max(top, c + t*dz + sqrt(rise))
        return top

    def drape(self, line, radius):
        # 相邻线段的中点也探高，避免恰在交叉点两根面互穿。
        heights = [self.support(x, y, radius) for x, y in line]
        for i, ((x, y), (a, b)) in enumerate(zip(line, line[1:])):
            center = self.support((x+a)/2, (y+b)/2, radius)
            heights[i] = max(heights[i], center-.035)
            heights[i+1] = max(heights[i+1], center-.035)

        # 面条有韧劲，跨过下方的面不能急折。
        for step in (1, -1):
            indices = range(1, len(line)) if step == 1 else range(len(line)-2, -1, -1)
            for i in indices:
                j = i-step
                x, y = line[i]
                a, b = line[j]
                heights[i] = max(heights[i], heights[j] - .52*hypot(x-a, y-b))
        for _ in range(3):
            heights[1:-1] = [max(b, .3*a+.4*b+.3*c)
                             for a, b, c in zip(heights, heights[1:], heights[2:])]

        path = [(x, y, heights[i] - .42 * max(0, 1-min(i, len(line)-i-1)/3)**2)
                for i, (x, y) in enumerate(line)]
        for (x, y, z), (a, b, c) in zip(path, path[1:]):
            segment = (x, y, z, a-x, b-y, c-z, (a-x)**2 + (b-y)**2, radius)
            for ix in range(floor(min(x,a)-.6), floor(max(x,a)+.6)+1):
                for iy in range(floor(min(y,b)-.6), floor(max(y,b)+.6)+1):
                    self.cells[ix, iy].append(segment)
        return path


def _coil(k, nest, rng, x, y, length, width, angle, count, start, arc, wave, *, under):
    """一筷面落碗，弯处散开，各根弧长、酱色和粗细略有差别。"""
    phase = rng.uniform(0, tau)
    for i in range(count):
        r = rng.uniform(.148, .173)
        offset = (i - (count-1)/2) * .35
        begin = start + rng.uniform(-.37, .37)
        sweep = arc * rng.uniform(.86, 1.04)
        spacing = .61 if under else .445
        steps = ceil(sweep * sqrt((length**2 + width**2)/2) / spacing)
        line = []
        for j in range(steps+1):
            t = begin + sweep*j/steps
            d = offset + .21*sin(t*3+phase+.28*i) + .11*sin(t*5+phase-.47*i)
            a = (length+d)*cos(t)
            b = (width+d)*sin(t) + wave*sin(2*t+phase)
            u = x + a*cos(angle) - b*sin(angle)
            v = y + b*cos(angle) + a*sin(angle)
            # 靠碗壁处轻收，不让面条穿过瓷边。
            factor = max(1., (hypot(u,v)/7.28)**.91)
            line.append((u/factor, v/factor))
        path = nest.drape(line, .9*r)
        tone = rng.uniform(-.21, .21)

        def paste(a, b, c):
            glaze = .31 + tone + .18*sin(a+2*b+phase) + .11*sin(4*a-b) + .075*c
            return k.mix("963511", "efaf54", glaze)

        k.tube("芝麻酱碱面", path, [r*(1+.042*sin(.91*j+i)) for j in range(len(path))],
               paste, sides=6 if under else 7, rough=.36)


def hot_noodles(k):
    rng = Random(8827)
    k.bowl(diameter=17, depth=6.2)
    nest = _Nest()

    def sauce(u, v):
        x, y = 7.78*(1-v)*cos(tau*u), 7.78*(1-v)*sin(tau*u)
        return x, y, _base(x, y)

    k.grid("芝麻酱底", 36, 8, sauce, "873c15", rough=.37)
    bundles = [
        (0, 0, 6.86, 6.57,  .12, 5, .8, 6.22, .25),
        (0, 0, 5.12, 4.53, -.45, 5, 4., 6.12, .71),
        (0, 0, 3.68, 2.93,  .72, 5, 2., 6.14, .58),
        (0, 0, 2.35, 1.48, -.21, 4, 1., 6.19, .36),
        (-2.8, 1.2, 4.8, 2.4, 1.15, 4, .8, 5.61, .63),
        (2.5, 1.6, 4.5, 2.8, -.92, 4, 2.4, 5.93, .92),
        (0., -2.8, 5.3, 2.6, .17, 5, .12, 5.74, .66),
        (0., 2.9, 5.41, 2.64, -.12, 4, 3.1, 5.26, .98),
        (-.8, -.7, 5.8, 2.38, .6, 5, 1.45, 5.93, .72),
        (.3, -.3, 4.45, 2.77, -.78, 4, 3.6, 5.92, .81),
        (1.6, -.7, 4.82, 2.63, 1.36, 3, 2.71, 5.47, .95),
        (-1.4, 1.4, 4.04, 2.15, -.16, 3, -.63, 5.02, .74),
        (.1, -.67, 6.97, 5.91, -.05, 3, 3.28, 3.01, .58),
    ]
    for i, bundle in enumerate(bundles):
        _coil(k, nest, rng, *bundle, under=i < 4)

    # 萝卜干偏在一侧，葱花沿对角散开，保留前缘的长面弧线。
    occupied = []

    def scatter(cx, cy, spread, n, size):
        for _ in range(n*12):
            x, y = rng.gauss(cx, spread), rng.gauss(cy, spread*.8)
            if hypot(x, y) > 6.7 or any(hypot(x-a, y-b) < size+s for a,b,s in occupied):
                continue
            occupied.append((x, y, size))
            yield x, y
            n -= 1
            if not n:
                return

    for cx, cy, spread, count in [(2.53, 1.55, .83, 21), (-1.85, -1.63, 1.4, 8)]:
        for x, y in scatter(cx, cy, spread, count, .32):
            h = rng.uniform(.18, .28)
            z = nest.support(x, y, h) - .02
            rind = rng.choice(["7c2814", "b33515", "bc511b"])
            k.ell("腌萝卜丁", (x,y,z), (rng.uniform(.29,.45), .25, h),
                  lambda a,b,c: k.mix(rind, "ffab48", .31 + (c-z)*1.53 + (a-x)*.41),
                  seg=9, rings=5, power=.48, rot=(rng.uniform(-.4,.4), .26, rng.random()*tau),
                  rough=.34)
    for cx, cy, spread, count, red in [
        (-1.22, 1.13, .91, 31, False), (2.22, -1.66, 1.65, 14, False),
        (-.37, .17, 1.54, 10, True),
    ]:
        for x, y in scatter(cx, cy, spread, count, .24):
            size = rng.uniform(.18, .29)
            _scallion(k, rng, x, y, nest.support(x, y, size*.7), size, rng.uniform(.1, 1.39), red)
    for x,y in scatter(.1, -.8, 3.3, 57, .12):
        k.ell("白芝麻", (x, y, nest.support(x, y, .036)), (.15,.077,.05),
              "ffe2a1", seg=6, rings=3, rough=.45, rot=(0, rng.uniform(-.38,.38), rng.random()*tau))


def _wonton(k, rng, x, y, tilt, angle, scale):
    # 从肉兜底部走到捏紧的颈部，再展开面皮、翻过薄边、回到内侧。
    # 把兜与翼缝在同一张网格上，转到背面也能看到内褶。
    phase = rng.random()*tau
    roll = rng.uniform(-.51, .51)
    skew = rng.uniform(-.45, .45)
    body = [
        (0, -.82), (.47, -.76), (.82, -.58), (1.01, -.31), (1.06, -.05),
        (1.04, .21), (.97, .39), (.88, .53), (.77, .63), (.66, .73),
    ]
    edge_steps = 8
    rows = len(body) + 2*edge_steps + 1

    def overlap(a, b, c):
        # 外层兜皮从汤里托起肉馅，斜向绕回颈部；沿捏合方向多叠一层。
        h = (sin(tilt)*b + cos(tilt)*c)*cos(roll) - sin(roll)*a
        seam = 3*atan2(b, a) + phase + 1.9*c
        return .43 - h + .17*sin(seam) + .33*max(0, cos(seam))**3 + .55*c*c

    def skin(u, v):
        a = u*tau
        i = round(v*rows)
        ca, sa = cos(a), sin(a)
        if i < len(body):
            r, z = body[i]
            pinch = max(0, z+.52)
            pleat = .045*sin(3*a+phase) + .026*cos(7*a-phase)
            r *= 1 + pleat + .15*pinch**2*sin(6*a + phase + 2*z) + .05*sin(4*a-z+phase)
            px = r*ca + .11*z
            py = .87*r*sa*(1-.32*pinch**2)
            z += r*(.085*sa + .045*cos(4*a+phase))
            lip = overlap(px, py, z)
            bulge = 1 + .16*max(0, 1-abs(lip-.09)*4) + .06*min(1,max(0,lip*6))
            return px*bulge, py*bulge, z*bulge
        if i == rows:
            return 0, 0, .77

        inner = i >= len(body)+edge_steps
        t = (rows-i if inner else i-len(body)+1) / edge_steps
        # 方皮的四角被挤在一起：长短不齐，顶端有的直立，有的垂下。
        corner = (.5+.5*sin(4*a+phase))**2
        fold = sin(6*a + phase + 1.6 - t) + .52*sin(3*a - 2*t + phase)
        radius = .61 + .61*t + .29*t*corner + .11*fold + skew*ca*t
        radius -= .065 if inner else 0
        flap = .52 + .16*t
        lobe = ca * radius + .1 + .23*t*sin(phase+2*t)
        curl = sa * radius * flap + t*(.18*fold + .29*ca*ca)
        z = .73 + t*(.83 + .32*corner + .27*sin(2*a+phase) + .25*ca) - .63*t*t*sa
        z -= t*t*(.57*ca*ca + .15*fold + .24*sin(a+phase))
        return lobe, curl, z

    def filling(a, b, c):
        # 肉色只在兜上透出；越靠近叠皮处越白。
        marbling = .10*sin(7*a+phase)*cos(6*b-3*c) + .07*cos(13*c+5*a)
        thin = min(1, max(0, .49 - 4*overlap(a, b, c)))
        pink = (.67 - 1.48*(c+.04)**2 + marbling)*thin
        wrapper = k.mix("e6b975", "fff8dc", .78 + .1*c + .16*sin(6*a-3*b))
        return k.mix(wrapper, "e89979", pink)

    with k.place(offset=(x, y, .31), rot=(tilt, roll, angle), scale=(scale,)*3):
        k.grid("鲜肉小馄饨", 48, rows, skin, filling, rough=.32)


def _ribbon(k, rng, x, y, angle, length, seaweed):
    """随汤面弯折的蛋皮丝与皱紫菜；横截面环绕，边缘也有厚度。"""
    phase = rng.random()*tau
    if seaweed:
        name, dark, light = "紫菜", "1d1823", "514049"
        width, waves = rng.uniform(.19, .34), 4.5
    else:
        name, dark, light = "蛋皮丝", "cb6913", "ffdf45"
        width, waves = rng.uniform(.135, .21), 1.52

    def strip(u, v):
        a = tau*u
        t = v*tau
        w = width * (1 - .55*abs(v-.5) + .17*sin(2*t + phase))
        spin = .78*sin(phase+t*waves) + .34*cos(t*1.3)
        side, up = w*cos(a), .037*sin(a)
        # 绕 +x 卷动的截面，格面法向沿截面向外。
        return ((v-.5)*length + .025*sin(4*t + a),
                .33*sin(t+phase) + side*cos(spin)-up*sin(spin),
                .13 + .092*sin(1.5*t+phase) - .47*(2*v-1)**6 + side*sin(spin)+up*cos(spin))

    with k.place(offset=(x,y,0), rot=(0,0,angle)):
        k.grid(name, 6, 19 if seaweed else 12, strip,
               lambda a,b,c: k.mix(dark, light, .32 + .22*cos(5*a+phase) + 1.8*c),
               rough=.28 if seaweed else .43)


def wontons(k):
    rng = Random(763)
    k.bowl(diameter=17, depth=6)
    # 肉兜中心、向后翻的倾角、绕碗的朝向和大小。相邻馄饨有意错开高低。
    parcels = [
        (-4.53, -2.88,  .87,  2.83, .99),
        (-1.26, -4.56, 1.35, -1.71, 1.01),
        ( 2.32, -4.05,  .98,  1.16, 1.09),
        ( 5.08, -1.36, 1.28,  2.37, .95),
        ( 4.79,  2.36,  .97, -2.17, 1.04),
        ( 1.65,  4.86, 1.36, -1.62, .96),
        (-2.31,  4.53, 1.04, -1.27, 1.08),
        (-5.18,  1.68, 1.35,  -.32, .93),
        (-1.87,  -.59,  .87,  2.74, 1.1),
        ( 1.19,   .48, 1.19,   .11, 1.09),
    ]

    def broth(x, y, z):
        r = hypot(x,y)
        near = min(hypot(x-a,y-b) for a,b,*_ in parcels)
        light = .48 + .19*cos(.82*x+.51*y) + .11*sin(1.38*y) + .16*cos(2*r)
        return k.mix("da9132", "ffe69d", light + .19*min(1.,near) - .45*max(0.,r-7.2))

    k.grid("浅金汤", 72, 24,
           lambda u,v: (7.86*(1-v)*cos(u*tau), 7.86*(1-v)*sin(u*tau), .045*max(0,1-24*v)),
           broth, rough=.23)
    for parcel in parcels:
        _wonton(k, rng, *parcel)

    for x, y, angle, n, seaweed in [
        (-3.32, 2.01, -.91, 5, True), (3.56, -2.12, 1.58, 4, True),
        (-2.93, -3.09, .73, 3, True), (2.77, 3.66, -.27, 3, True),
        (1.1, 3.11, -.56, 4, False), (-1.46, -2.61, -.35, 3, False),
        (.66, -4.91, 1.21, 3, False), (6.21, .58, 1.09, 2, False),
    ]:
        for _ in range(n):
            _ribbon(k, rng, x+rng.uniform(-.56,.56), y+rng.uniform(-.53,.53),
                    angle + rng.uniform(-.76,.76), rng.uniform(1.53,2.97), seaweed)

    for i in range(140):
        a, r = rng.uniform(0,tau), sqrt(rng.random())*7.41
        x,y = cos(a)*r, sin(a)*r
        if min(hypot(x-u,y-v) for u,v,*_ in parcels) < 1.18:
            continue
        if i % 3 == 0:
            _scallion(k, rng, x, y, .092, rng.uniform(.14,.23), rng.uniform(.1,1.33))
        else:
            size = rng.uniform(.045, .16)
            k.ell("香油花", (x,y,.005), (size,size,.025), "f7b140", seg=9, rings=3, rough=.2)
