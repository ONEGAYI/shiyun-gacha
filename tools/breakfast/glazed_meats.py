"""糖醋里脊、红烧排骨和可乐鸡翅。厘米制，沿每一块肉的长轴切截面。"""
from math import atan, atan2, copysign, cos, exp, hypot, pi, radians, sin, tau
from random import Random

from kitchen import Kitchen
from noodler import _Surface, _scallion


def _signed_power(x, power):
    return copysign(abs(x)**power, x)


def _loft(k, name, sides, rings, shape, rough):
    # 轮廓与火色共用同一个采样点，斩口和刀痕不会贴到肉外。
    shades = {}

    def sample(u, v):
        point, color = shape(tau*u, rings[round(v*(len(rings)-1))])
        shades[point] = color
        return point

    return k.grid(name, sides, len(rings)-1, sample, lambda *p: shades[p], rough=rough)


def _pile(k, layout, cut):
    """由外向内逐块落肉；用已有三角面支撑下一块。布局是 x、y、方位角（度）、长度。"""
    top = _Surface()
    for cx, cy, angle, length in layout:
        with k.place((cx, cy, 0), rot=(0, 0, radians(angle))):
            piece = cut(k, length)
        # 两端碰到的肉块往往高低不同，略倾向较低的一侧，让重心落低。
        need = [(x-cx, y-cy, max(0, top(x, y))-z) for x, y, z in piece.verts]

        def lift(ax, ay):
            h = max(gap-ax*x-ay*y for x, y, gap in need)
            return h+.24*(ax*ax+ay*ay), h, ax, ay

        sx = sy = 0
        for step in (.20, .10, .05, .025):
            _, height, sx, sy = min(lift(sx+i, sy+j) for i in (-step, 0, step)
                                     for j in (-step, 0, step))
        # 糖衣在承托处稍微压平，盘底则不可穿过。
        piece.verts = [(x, y, max(0, z+height+sx*(x-cx)+sy*(y-cy)-.055))
                       for x, y, z in piece.verts]
        top.add(piece)
    return top


def _scatter(k, top, count, radius, onion=False):
    """芝麻平贴在炸衣和翅面；大一点的葱圈落在肋骨之间。"""
    rng = k.rng
    spread = .32 if onion else .16
    landed = []
    for _ in range(count*40):
        a, r = rng.uniform(0, tau), radius*rng.random()**.64
        x, y = r*cos(a), r*sin(a)
        z = top(x, y)
        if z < .8 or any(hypot(x-u, y-v) < 2*spread for u, v in landed):
            continue
        dx = (top(x+spread, y)-top(x-spread, y))/(2*spread)
        dy = (top(x, y+spread)-top(x, y-spread))/(2*spread)
        if hypot(dx, dy) > 1.:
            continue
        with k.place((x, y, z), rot=(0, -atan(hypot(dx, dy)), atan2(dy, dx))):
            if onion:
                with k.place(scale=(1.12, .94, rng.uniform(.51, .90))):
                    part = _scallion(k, rng, 0, 0, 0, rng.uniform(.28, .39), rng.uniform(.12, .78))
                part.colors = [k.mix(c, "99dd23", .17) for c in part.colors]
            else:
                part = k.ell("白芝麻", (0, 0, 0), (rng.uniform(.164, .20), .091, .055),
                             rng.choice(("fff1bb", "ffe3a5", "fff7d9")), seg=7, rings=4,
                             rot=(0, 0, rng.uniform(0, pi)), rough=.44)
        lift = max(top(a, b)-c for a, b, c in part.verts) - (.04 if onion else .022)
        part.verts = [(a, b, c+lift) for a, b, c in part.verts]
        landed.append((x, y))
        if len(landed) == count:
            break


def _pork(k, length):
    rand = k.rng.uniform
    phase = rand(0, tau)
    curve = k.rng.choice((-1, 1))*rand(.29, .57)
    width = min(.137*length, rand(.61, .78))
    tone = rand(-.12, .12)
    # 细分炸衣只改变表面纹理，不重抽后一块的粗细和朝向。
    grain = Random(phase).uniform
    rings = [-1, -.976, -.916] + [i/10 for i in range(-8, 9)] + [.916, .976, 1]

    def batter(a, t):
        # 猪里脊切粗条复炸，炸衣有鼓起的小棱和挂得厚一点的深红糖汁。
        ripple = sin(8*t+phase)+.68*cos(6*a-15*t+phase)
        bump = .24*grain(0, 1)**3+grain(-.09, .04)+.04*sin(5*a+12*t)
        r = width*(1-t**8)**.37*(1+.078*ripple+bump+.132*t*cos(phase))
        x = .5*length*t + r*(.13*cos(a+phase)+.054*sin(4*a+7*t))
        y = curve*(1-t*t) + .076*sin(5*t+phase) + r*_signed_power(cos(a), .65)
        z = .103*cos(4*t-phase) + .93*r*_signed_power(sin(a), .68)
        heat = .46+tone+.16*ripple+.09*sin(2*a+5*t)+1.65*bump+grain(-.16, .16)
        sauce = k.mix("b41b07", "ff7114", heat)
        return (x, y, z), k.mix(sauce, "ffcb58", 1.93*(heat-.68))

    return _loft(k, "糖醋里脊条", 16, rings, batter, .18)


def sweet_sour_pork(k: Kitchen):
    k.plate(21.4)
    _pool(k, "糖醋汁", 5.85, "ae2407", "ff862a")
    # 横纵错开，不把肉条齐头排成一捆。
    strips = (
        (-1.25, -6.25, -9, 5.7), (3.58, -5.06, 36, 5.1), (-5.58, -3.34, -51, 4.5),
        (6.36, -.35, 80, 5.5), (4.85, 4.16, -34, 5.1), (-.19, 6.2, 171, 6.4),
        (-5.11, 4.04, 42, 4.9), (-6.35, .27, -79, 4.6), (-1.46, -4.07, 9, 5.6),
        (3.54, -1.34, 72, 5.2), (-3.98, -.89, 107, 4.7), (1.58, 3.64, 21, 5.1),
        (-2.37, 2.74, 143, 4.8), (.03, .37, -63, 5.5), (2.59, .17, -72, 5.4),
        (-2.24, -1.14, 114, 5.7), (-3.75, -3.68, 45, 5.5), (1.81, -4.23, 15, 6.),
        (4.8, .57, 118, 6.3), (-4.4, 1.74, -44, 5.2), (.41, 4.57, 49, 5.7),
        (-.36, 1.14, 19, 6.6), (.94, -2.06, -21, 6.3), (4.11, 2.05, 64, 5.6),
        (-2.82, 4., 33, 5.3), (.71, -3.8, 165, 5.3), (4.63, -2.77, -64, 5.2),
        (-3.7, -1.96, 27, 5.9), (2.39, -.24, -88, 6.3),
        (-.53, -.44, -49, 5.6), (-.74, -3.68, -51, 5.3), (2.71, 3.88, -1, 5.9),
    )
    top = _pile(k, strips, _pork)
    _scatter(k, top, 95, 7.2)


def _pool(k, label, radius, base, rim):
    # 大火收汁后的薄滩，边缘透出糖色。只有碟底的汁水不随肉块滑动。
    profile = ((1, 0), (.994, .064), (.974, .096), (.94, .087), (.82, .087),
               (.61, .087), (.35, .087), (0, .087))

    def surface(u, v):
        r, z = profile[round(v*(len(profile)-1))]
        a = tau*u
        r *= radius+.24*sin(6*a)+.15*cos(11*a)+.24*cos(3*a)
        return r*cos(a), .966*r*sin(a), z

    def tint(x, y, z):
        light = .22*(1+sin(2*x+4*y))+.46*(hypot(x, y)/radius)**6+7*(.087-z)
        return k.mix(base, rim, light)

    k.grid("酱汁底 · "+label, 64, len(profile)-1, surface, tint, rough=.15)


def _rib(k, length):
    phase = k.rng.uniform(0, tau)
    width, depth = k.rng.uniform(1.16, 1.44), k.rng.uniform(.98, 1.23)
    # 从骨髓心、骨圈、露出的骨干到回缩的肉肩。两头伸出的骨头长短不同。
    tips = ((0, 1, .94), (.17, 1, .97), (.263, 1, .99), (.314, 1, 1),
            (.416, 1, 1), (.438, 1, .89), (.44, 1, .05), (.49, .98, 0),
            (.59, 1, 0), (.81, .99, 0), (.95, .928, 0))
    grain_noise = Random(phase).uniform
    neck = k.rng.uniform(.055, .23)
    rings = [(r, -t, -d*neck) for r, t, d in tips]
    rings += [(1, i/10, 0) for i in range(-8, 9)]
    exposed = k.rng.uniform(.18, .67)
    rings += [(r, t, d*exposed) for r, t, d in reversed(tips)]

    def section(a, ring):
        r, t, extension = ring
        c, s = cos(a), sin(a)
        muscle = max(0, (r-.44)/.56)
        ribbing = sin(5*a+phase+2*t)+.55*sin(9*a-7*t+phase)+.32*cos(15*t-7*a)
        knot = .108*cos(3*t+a+phase)+.085*sin(6*t+phase)+grain_noise(-.065, .065)
        swell = r*(1+.055*ribbing+.046*t*sin(phase)+muscle*knot)
        # 骨头偏向一边，另一边留厚肉。露骨处的皮肉随斩口收窄，不做等宽方块。
        y = width*swell*_signed_power(c, .84-.14*muscle)+.38*(1-muscle)+.25*t*t
        z = depth*swell*_signed_power(s, .85-.17*muscle)-.34*(1-muscle)+.11*cos(4*t+phase)
        x = t*length/2 + extension + t**5*(.11*y-.17*z+.09*muscle*ribbing)
        grain = .49+.18*sin(9*y+phase+2*z)+.16*cos(8*x-3*z)+grain_noise(-.26, .26)
        if r < .30:
            color = k.mix("42190d", "b05f34", grain)
        elif r < .43:
            color = k.mix("d9873a", "ffdb91", grain+.14*sin(phase+a))
        elif r < .46:
            color = k.mix("b2581c", "ffbf62", grain)
        else:
            sauce = k.mix("52110a", "ce5617", grain+.09*ribbing+.10*s+.51*knot)
            fat = .72*exp(-((z-.4*y+.42*sin(phase+1.54*x))/.22)**2)
            color = k.mix(sauce, "ed923d", fat)
        return (x, y, z), color

    with k.place(rot=(k.rng.uniform(-1.04, .84), 0, 0)):
        return _loft(k, "带骨肋排", 21, rings, section, .16)


def braised_ribs(k: Kitchen):
    k.plate(21.4)
    _pool(k, "红烧汁", 7.1, "56180b", "cf7517")
    ribs = (
        (-2.6, -5.35, -13, 3.85), (1.8, -4.82, -61, 4.2), (-5.54, -1.46, -72, 3.9),
        (5.38, -1.9, 58, 4.3), (4.11, 3.47, -48, 4.4), (-.39, 5.36, 184, 3.9),
        (-4.97, 3.49, 43, 3.8), (-1.63, -1.65, -73, 4.1), (-.85, 1.79, -3, 4.4),
        (2.17, -.46, 50, 4.1), (-3.64, 1.03, -111, 3.8), (-1.42, -3.15, -44, 4.3),
        (3.77, -.31, 95, 4.2), (1.01, 3.66, -1, 3.95), (.42, -.45, -45, 4.3),
    )
    top = _pile(k, ribs, _rib)
    _scatter(k, top, 19, 5.37, onion=True)


def _wing(k, length):
    phase = k.rng.uniform(0, tau)
    width = k.rng.uniform(1.58, 1.78)
    # 翅肩宽而鼓，腕端收窄，留出两根骨头间的浅沟。两道斜刀分别加密。
    half = (.06, .11, .15, .19, .21, .235, .26, .29, .34, .4, .46, .52,
            .58, .64, .70, .76, .81, .86, .91, .958, .986, 1.)
    rings = [-t for t in half[::-1]]+[0]+list(half)
    slant = k.rng.uniform(.57, .97)
    fleck = Random(phase).uniform

    def skin(a, t):
        c, s = cos(a), sin(a)
        r = (1-t*t)**.45
        joint = exp(-((abs(t)-.91)/.119)**2)
        blade = exp(-((abs(t)-.235)/.036)**2)*max(0, s)**3
        wrinkle = sin(19*t+3*a+phase)+.56*cos(11*a-24*t+phase)
        pore = fleck(0, 1)**5
        # 肘部两处关节高低有别，薄皮在下缘向内卷出一道焦边。
        ridge = exp(-((c-.49)/.33)**2) - .8*exp(-((c+.14)/.26)**2)
        knobs = .59*exp(-((c+.53)/.35)**2)+.38*exp(-((c-.55)/.36)**2)
        x = t*length/2 + (1-t*t)**2*(slant*c+.11*sin(a+phase)+.10*sin(3*a+phase))
        x += r*t*joint*(knobs-.22)
        y = r*(width-.74*t+.24*joint+.042*wrinkle)*c+.72*(t*t-.44)
        fold = .16*ridge+.26*joint*knobs+.034*wrinkle+.088*pore
        z = .15*(1-t*t)+r*(s*(.94-.105*t+fold)+.088*c)-.182*blade
        amber = .58+.063*wrinkle+.083*s+.13*cos(4*t-3*c+phase)+fleck(-.19, .19)
        edge = .38*joint+.23*abs(t)**9+.55*blade+.45*max(-c, 0)**6
        glaze = k.mix("4f1306", "ed791f", amber-edge+.18*pore)
        return (x, y, z), k.mix(glaze, "ed9e47", 1.18*joint*knobs**2)

    return _loft(k, "可乐翅中", 32, rings, skin, .136)


def cola_wings(k: Kitchen):
    k.plate(20.8)
    _pool(k, "可乐汁", 5.82, "351308", "a73a0b")
    wings = (
        (-1.51, -4.63, -14, 7.66), (4.49, -1.42, -109, 7.75), (1.35, 4.51, 162, 7.49),
        (-4.76, 1.35, -110, 7.47), (-.13, .36, 118, 7.36),
        (-1.83, .05, 64, 7.57), (2.04, -1.32, -84, 7.92), (-.07, 1.4, -28, 7.68),
    )
    top = _pile(k, wings, _wing)
    _scatter(k, top, 52, 6.59)
