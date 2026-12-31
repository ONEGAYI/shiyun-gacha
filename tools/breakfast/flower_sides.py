"""清炒西兰花、香菇油菜和干锅花菜。沿梗开叉，花蕾和配料随整朵落盘。"""
from math import cos, hypot, pi, sin, sqrt, tau
from random import Random

from kitchen import Kitchen
from noodler import _Surface
from wok_favorites import _aromatics, _land, _sauce


def _crown(k, dry):
    # 沿枝端向外长。西兰花密而鼓；散花菜过油，蕾梢缩成一圈薄而焦的裙边。
    phase = k.rng.uniform(0, tau)
    profile = ((-.94, 0.), (-.54, .61), (-.18, .92), (.14, 1.),
               (.49, 1.02), (.73, .85), (.9, .61), (.98, .31), (1., 0.))
    width, depth, length = (.702, .64, .795) if dry else (.98, .94, 1.185)
    colors = {}

    def point(u, v):
        a = tau*u
        h, r = profile[round(v*(len(profile)-1))]
        lobe = cos(3*a+phase+.7*h)+.53*sin(5*a+1.4*h)
        grain = sin(6*a+13*h+phase)*cos(9*u-2*h)
        scale = r*(1+.112*lobe+.168*grain)
        x = length*(h+r*(.085*lobe+.16*grain))
        p = x, width*scale*cos(a), depth*scale*sin(a)
        if dry:
            oil = .72+.17*sin(phase)+.21*lobe+.46*grain-.15*h
            toast = k.mix("963407", "ffb33e", oil)
            tint = k.mix(toast, "fff4b7", .15+.19*grain-.52*h)
        else:
            green = k.mix("03441e", "6bd434", .39+.13*sin(phase)+.21*lobe+.69*grain)
            tint = k.mix(green, "b6ec65", .85*max(0., -h-.17))
        colors[p] = tint
        return p

    k.grid("花蕾", 13 if dry else 16, len(profile)-1, point,
           lambda *p: colors[p], rough=.24 if dry else .38)


def _floret(k, dry):
    # 局部 X 从刀口指向花冠。梗背有纵沟，靠切口短而平，至分枝处逐渐张开。
    rng = k.rng
    phase = rng.uniform(0, tau)
    base, fork, radius = (-2.42, -.8, .57) if dry else (-2.21, -.56, .59)
    bark, core = ("ced66a", "fffac7") if dry else ("4bb723", "e2f586")
    profile = ((0., 0.), (0., .84), (.04, .95), (.39, .88),
               (.72, .97), (.94, 1.21), (1., .83), (1.03, 0.))

    def root(u, v):
        a = tau*u
        t, r = profile[round(v*(len(profile)-1))]
        d = radius*r*(1+.093*cos(3*a+phase)+.046*sin(5*a+2*t))
        y = d*cos(a)
        return (base+(fork-base)*t+.24*y*sin(phase), y+.14*sin(pi*t),
                d*.82*sin(a)+.08*t*cos(phase))

    def rib(x, y, z):
        vein = .25*cos(11*y-3*z+phase) + .12*sin(14*z+2*x)
        color = k.mix(bark, core, .46+vein+.53*max(0., base+.6-x))
        if dry:
            edge = .12*sin(9*x+14*y)+.74*max(0., base+.23-x)
            return k.mix(color, "d87116", .12+edge)
        return color

    k.grid("花梗", 10, len(profile)-1, root, rib, rough=.21)
    # 散花菜纵切成扇，一排细枝。西兰花横剖后仍有前后两簇，花冠更蓬松。
    buds = [(-1.28, 0.), (-.45, .28), (.42, -.21), (1.23, .03)] if dry else [
        (-1.11, .39), (.04, .47), (1.12, .32), (-.66, -.55), (.64, -.45)]
    for side, thick in buds:
        y = side+rng.uniform(-.11, .1)
        z = thick+rng.uniform(-.13, .12)
        x = (1.74 if dry else 1.15)-.22*y*y+rng.uniform(-.17, .18)
        width = (.25 if dry else .26)*rng.uniform(.92, 1.12)

        def twig(u, v):
            t, r = ((-.07, 0.), (0., 1.21), (.46, .85), (.87, 1.22), (1., 0.))[round(v*4)]
            d = width*r*(1+.11*sin(tau*u*3+phase))
            return (fork-.37+(x-fork+.37)*t,
                    y*(.14+.86*t)+d*cos(tau*u)+.1*sin(pi*t+phase),
                    z*(.18+.82*t)+d*sin(tau*u))

        k.grid("分枝", 7, 4, twig, rib, rough=.24)
        with k.place((x, y, z), (phase, -.27*z, .18*y), rng.uniform(.92, 1.1)):
            _crown(k, dry)


def _settle(parts, top, limit, outer):
    # 一朵搭在上一朵的梗上时，重的一端会歪下去。试几个小坡度，
    # 取能降低重心的一向；用同一斜面托起整朵，不逐枝压弯。
    points = [p for part in parts for p in part.verts]
    cx, cy = (sum(p[i] for p in points)/len(points) for i in (0, 1))
    slopes = [(0., 0.)] + [(.32*cos(i*pi/4), .32*sin(i*pi/4)) for i in range(8)]
    steps = [(0., 0.)] if outer else [(0., 0.), (.76, 0.), (-.76, 0.), (0., .76), (0., -.76)]
    positions = []
    for dx, dy in steps:
        if any(hypot(x+dx, y+dy) >= limit for x, y, z in points):
            continue
        heights = [(x-cx, y-cy, max(0., top(x+dx, y+dy)-.104)-z) for x, y, z in points]
        for a, b in slopes:
            lift = max(h-a*x-b*y for x, y, h in heights)
            positions.append((lift, a, b, dx, dy))
    lift, a, b, dx, dy = min(positions)
    for part in parts:
        part.verts = [(x+dx, y+dy, z+lift+a*(x-cx)+b*(y-cy)) for x, y, z in part.verts]
        top.add(part)


def _scatter(k, top, rng, dry, count, radius, offset):
    # 先隔一个空位再铺下一朵，回头补空。沿圆周顺序放会沿着前一朵层层爬高。
    for i in (*range(0, count, 2), *range(1, count, 2)):
        a = tau*i/count+offset
        outer = radius > 5.
        reverse = i % 3 == 1
        turn = a+rng.uniform(-.52, .61)+(0 if outer else 1.37)+(pi if reverse else 0.)
        roll = rng.uniform(-.49, .51) if dry else rng.uniform(-.92, .95)
        pitch = rng.uniform(-.53, .19) if reverse or not outer else rng.uniform(-.29, .13)
        size = rng.uniform(.88, 1.04)
        first = len(k.parts)
        with k.place(scale=(1., 1., .74 if dry else .68)):
            with k.place(rot=(roll, pitch, turn), scale=size):
                _floret(k, dry)
        pieces = k.parts[first:]
        d = radius+rng.uniform(-.17, .17)
        limit = 8.4 if dry else 8.
        # 量每个点沿半径推出时到内沿的余量，最先碰边的点决定整朵的落点。
        c, s = cos(a), sin(a)
        for p in pieces:
            for x, y, _ in p.verts:
                d = min(d, sqrt((limit-.03)**2-(x*s-y*c)**2) - (x*c+y*s))
        for p in pieces:
            p.verts = [(x+d*c, y+d*s, z) for x, y, z in p.verts]
        _settle(pieces, top, limit, outer)


def _garlic(k, top, rng):
    # 刀背拍散的蒜有棱角，几粒一簇沾在花枝之间。
    for i in range(23):
        a, d = 2.4*i, rng.uniform(.24, 4.93)
        for _ in range(rng.randint(1, 4)):
            size = rng.uniform(.124, .216)
            x, y = d*cos(a)+rng.uniform(-.52, .52), d*sin(a)+rng.uniform(-.41, .41)
            k.ell("蒜末", (x, y, 0.), (1.29*size, size, .67*size),
                  k.mix("e6bc60", "fffed2", rng.uniform(.45, 1.)),
                  seg=6, rings=4, rot=(.28, rng.uniform(-.65, .68), rng.random()*tau),
                  power=.51, rough=.25)
            _land(k, -1, top, .021)


def stir_fried_broccoli(k: Kitchen):
    k.plate(21.6)
    rng, top = Random(450), _Surface()
    _scatter(k, top, rng, False, 11, 5.98, -.36)
    _scatter(k, top, rng, False, 6, 3.24, .13)
    _scatter(k, top, rng, False, 2, 4.37, -.81)
    _scatter(k, top, rng, False, 1, .18, .83)
    _garlic(k, top, rng)


def _choy(k, side):
    # 一根从厚菜帮延续到深绿叶尖的中脉。两侧叶柄抱在菜心外，叶缘起伏、卷向盘心。
    phase = k.rng.uniform(0, tau)
    profile = ((0., 0., 0.), (.02, .78, .73), (.18, .93, .93), (.63, 1., 1.),
               (1.17, 1., .95), (1.77, .9, .78), (2.26, .75, .61), (2.78, .61, .47),
               (3.19, .69, .33), (3.48, .84, .28), (3.79, .94, .24), (4.16, 1., .21),
               (4.62, 1., .18), (5.04, .86, .18), (5.38, .78, .16), (5.77, .64, .14),
               (6., .42, .12), (6.21, 0., 0.))
    colors = {}

    def point(u, v):
        a = tau*u
        x, w, h = profile[round(v*(len(profile)-1))]
        leaf = min(1., max(0., x-2.28-.24*cos(phase)))
        edge = w*cos(a)
        # 配盘时每棵占一小扇形，越往里越收拢；侧叶中间低、两翼翻起。
        reach = min(1.6, .245*(7.74-x))
        across = .56*side+(.43 if side else .51)*edge
        y = reach*across*(1+.082*leaf*cos(8*x+phase))
        middle = (.56 if side else 1.02) - .31*leaf
        z = middle+(.52 if side else .59)*h*sin(a)
        z += .13*edge*edge*(1+leaf) + .099*leaf*edge*sin(9*x+phase)
        z += .15*h*cos(2.2*x+phase)*edge - .31*leaf*(not side)
        p = x+.12*abs(side)+.065*y*sin(phase), y, z
        stripe = .25*cos(15*y+phase) + .085*cos(4*x+phase)
        stalk = k.mix("54bd1a", "f1ff9a", .81-.216*x+stripe)
        cut = k.mix(stalk, "fffad9", max(0., .82-4*x))
        vein = max(0., 1.-5.*abs(edge))*(6.21-x)
        blade = k.mix("075b28", "65c833", .27+stripe+.29*vein)
        colors[p] = k.mix(cut, blade, leaf)
        return p

    k.grid("外叶" if side else "菜心", 14, len(profile)-1, point,
           lambda *p: colors[p], rough=.217)


def _shiitake(k, section):
    # 整菇留翻卷的裙沿与浅色菌褶；厚片露出弧形的肉芯，只有上缘带深色菇皮。
    phase = k.rng.uniform(0, tau)
    colors = {}

    def glaze(x, y):
        grain = .11*cos(9*x+3*y+phase)+.086*sin(12*y-5*x)
        return k.mix("380f08", "bb5928", .42+.18*sin(phase+2*x)+grain)

    def cap(u, v):
        a = tau*u
        i = round(v*11)
        r, z = ((0., -.51), (.23, -.53), (.28, -.25), (.5, -.26),
                (.87, -.41), (.94, -.38), (1., -.18), (.97, .09),
                (.8, .36), (.53, .57), (.23, .68), (0., .72))[i]
        ruffle = .06*cos(3*a+phase)+.046*sin(5*a-5*z)
        r *= 1+ruffle
        x, y = 1.61*r*cos(a), 1.42*r*sin(a)
        p = x, y, z+1.34*r*ruffle+.084*sin(3*x+phase)
        colors[p] = k.mix("a05a1b", "ffce76", .58+.39*cos(12*a)) if i < 5 else glaze(x, y)
        return p

    def slice_face(u, v):
        t = 2*v-1.
        a = tau*u
        r = (1-t*t)**.31
        x = 1.67*t
        y, z = .48*r*cos(a), .44*r*sin(a)
        p = x, y+.22*t*t, z+.26-.64*t*t+.094*sin(3*x+phase)
        body = k.mix("ba6a1b", "ffdc92", .74+.14*sin(3*x+phase)+.18*y)
        colors[p] = k.mix(body, glaze(x, y), -.13+2.96*z+.95*t*t)
        return p

    if section:
        k.grid("香菇厚片", 12, 12, slice_face, lambda *p: colors[p], rough=.169)
    else:
        k.grid("香菇帽", 26, 11, cap, lambda *p: colors[p], rough=.155)


def shiitake_bok_choy(k: Kitchen):
    k.plate(21.6)
    _sauce(k, "蚝油芡", 5.95, .113, "57240e", "ad5c23")
    rng, top = Random(460), _Surface()
    for i in range(12):
        a = tau*i/12+.034+.025*sin(i*4.1)
        d = rng.uniform(7.42, 7.78)
        first = len(k.parts)
        scale = (1., .97, rng.uniform(.95, 1.23))
        with k.place((d*cos(a), d*sin(a), 0.), (0., 0., a+pi), scale):
            for side in (0, -1, 1):
                _choy(k, side)
            with k.place((0., 0., .73), (0., -pi/2, 0.), (.77, 1., 1.)):
                k.lathe("根切面", [(0., -.41), (.74, -.37), (.69, -.14), (.57, .04),
                                 (.43, .106), (.37, .117), (0., .126)],
                        lambda x, y, z: k.mix("b2e75a", "fffcdb", .44+3.4*z), seg=16, rough=.25)
        _land(k, first, top, .092)

    # 先铺一圈切片，再让整菇错落地扣在中央，前缘露出挂芡的刀面。
    for i in range(7):
        a = tau*i/7-1.14
        with k.place((3.26*cos(a), 3.26*sin(a), 0.), (rng.uniform(-1.02, -.32), .21, a+1.32)):
            _shiitake(k, True)
        _land(k, -1, top, .066)
    for x, y, roll, tilt in ((-1.51, -1.06, -.49, .27), (1.43, -1.14, .52, -.36),
                             (2., 1.42, .15, .49), (-1.31, 1.61, -.43, -.25), (.1, .11, .23, .14)):
        with k.place((x, y, 0.), (roll, tilt, rng.uniform(-.51, .45)), rng.uniform(1., 1.17)):
            _shiitake(k, False)
        _land(k, -1, top, .081, .32)


def _pot(k):
    # 双耳浅锅外壁青黑，卷边亮釉。把手根部沉进锅壁，与器身一同落座。
    profile = [(0., -.66), (4.3, -.66), (4.52, -.92), (4.94, -.92), (5.04, -.54),
               (7.47, -.42), (8.28, -.31), (8.88, -.08), (9.36, .41), (9.78, 1.59),
               (9.94, 1.76), (10., 1.91), (9.93, 2.), (9.79, 1.98), (9.71, 1.91),
               (9.38, .89), (9.17, .38), (8.9, 0.), (6., 0.), (3., 0.), (0., 0.)]

    def enamel(x, y, z):
        tint = k.mix("1a2d32", "617070", .25+.16*sin(3*z)+.09*cos(.32*x+y))
        return k.mix(tint, "dee2d2", 3.25*(z-1.61))

    k.lathe("青釉 · 双耳干锅", profile, enamel, seg=72, rough=.186)
    for sign in (-1, 1):
        loop = [(9.11, -2.38, 1.19), (10.48, -2.14, 1.61), (11.24, -1.79, 1.86),
                (11.62, -1.17, 2.04), (11.62, 1.17, 2.04), (11.24, 1.79, 1.86),
                (10.48, 2.14, 1.61), (9.11, 2.38, 1.19)]
        k.tube("青釉 · 锅耳", [(sign*x, y, z) for x, y, z in loop],
               [.32, .24, .24, .26, .26, .24, .24, .32], "a2aca4", sides=10, rough=.18)


def _garlic_leaf(k):
    phase = k.rng.uniform(0, tau)

    def point(u, v):
        t = 2*v-1
        a = tau*u
        w = 1. if 0 < v < 1 else 0.
        y = .58*w*cos(a)
        return (1.46*t+.43*y, y+.16*sin(3*t+phase),
                .12*w*sin(a)+.31*y*cos(2*t+phase)+.48*y*y+.16*t*t)

    k.grid("青蒜叶", 10, 9, point, lambda x, y, z:
           k.mix("068d23", "afee4d", .29+.14*x+.2*sin(17*y+phase)), rough=.212)


def _belly(k, rng):
    # 顺着煸卷的长边排截面。肥瘦用同一张皮上的连续色带，弯得最厉害处仍留肉厚。
    length, width = rng.uniform(1.67, 2.1), rng.uniform(.82, 1.06)
    phase, thick = rng.uniform(0., tau), rng.uniform(.144, .206)
    colors = {}

    def point(u, v):
        a, t = tau*u, 2*v-1.
        across = cos(a)*(1-t**8)**.38
        roll = .36*t*t+.13*sin(5*t+phase)+.34*across*cos(3*t+phase)
        height = thick*sin(a)*(1-t**8)**.42
        p = (length*t, width*across*(1+.09*sin(6*t+phase))+.21*sin(3*t+phase), roll+height)
        sear = .21*sin(7*t+4*across+phase)+.19*cos(11*across-9*t)-.32*t**4
        lean = k.mix("762408", "dc793c", .51+sear+.35*height)
        fat = k.mix("d37321", "ffdd89", .72+sear)
        stripe = abs(across-.39-.113*sin(5*t+phase))
        colors[p] = k.mix(lean, fat, 1.38-3.17*stripe)
        return p

    k.grid("煸五花", 14, 12, point, lambda *p: colors[p], rough=.182)


def dry_pot_cauliflower(k: Kitchen):
    _pot(k)
    rng, top = Random(470), _Surface()
    _scatter(k, top, rng, True, 12, 6.24, -.22)
    _scatter(k, top, rng, True, 6, 3.13, .43)
    for first_layer in (True, False):
        for i in range(11):
            a = 2.4*i + (1.53 if first_layer else -.53)
            d = rng.uniform(3.27, 6.12) if first_layer else 1.9+.39*i
            rot = rng.uniform(-.47, .47), rng.uniform(-.36, .37), a+rng.uniform(.67, 2.42)
            first = len(k.parts)
            with k.place((d*cos(a), d*sin(a), 0.), rot, rng.uniform(.74, .92)):
                if i % 3 == 0:
                    _belly(k, rng)
                elif i % 3 == 1:
                    _aromatics(k, True)
                else:
                    _garlic_leaf(k)
            _land(k, first, top, .067, .62)
        if first_layer:
            _scatter(k, top, rng, True, 7, 4.86, .77)
            _scatter(k, top, rng, True, 3, 1.84, .04)
