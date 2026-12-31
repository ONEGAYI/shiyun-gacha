"""三道现炒猪肉。长椒斜切留空腔，甜椒顺壳切弧，鱼香料切细丝。单位为厘米。"""
from math import cos, hypot, pi, sin, sqrt, tau
from random import Random

from kitchen import Kitchen
from noodler import _Surface, _scallion


class _Pile:
    """先出锅的垫底，后出的跨在实际切片上。只沿刀工长轴弯，不压扁截面。"""

    def __init__(self, k, seed):
        self.rng = Random(seed)
        self.top = _Surface()
        k.plate()

    def _pose(self, points):
        # 一铲里有长有短；在放得下的落点中偏向低处，外缘留得薄些。
        best = float("inf")
        probe = points[::max(1, len(points)//11)]
        pose = 0, 0, 0
        for _ in range(18):
            angle = self.rng.uniform(-pi, pi)
            a, b = cos(angle), sin(angle)
            x, y = self.rng.uniform(-6, 6), self.rng.uniform(-6, 6)
            # 碟心平底半径 7.8，留够落定惯性和网格量化的余量。
            if any(hypot(x+u, y+v) >= 7.29 for u, v, _ in points):
                continue
            heights = []
            for u, v, _ in probe:
                r, s = x+u, y+v
                h = max(0, self.top(a*r-b*s, b*r+a*s))
                heights.append(h+.053*(r*r+s*s))
            cost = .52*max(heights) + .48*sum(heights)/len(heights) + self.rng.uniform(-.18, .18)
            if cost < best:
                best = cost
                pose = a*x-b*y, b*x+a*y, angle
        return pose

    def rest(self, part, flex=.65, pose=None):
        x, y, angle = pose or self._pose(part.verts)
        a, b = cos(angle), sin(angle)
        placed = [(x+a*u-b*v, y+b*u+a*v, z) for u, v, z in part.verts]
        # 每个接触点把附近的软肉带起一点。离支点越远，越能顺势垂下。
        lifts = [(u, max(0, self.top(r, s))-z)
                 for (r, s, z), (u, _, _) in zip(placed, part.verts)]
        part.verts = []
        for (r, s, z), (u, _) in zip(placed, lifts):
            lift = max(h - flex*(sqrt((u-v)**2+.36)-.6) for v, h in lifts)
            part.verts.append((r, s, max(0, z+lift-.035)))
        self.top.add(part)


# 绕切面一周，由正 Y 经顶面至负 Y。首尾在切面中心收口。
_EDGE = ((1, 0), (.78, .83), (.09, 1), (-.81, .78),
         (-1, -.18), (-.7, -.88), (-.04, -1), (.82, -.8))
_STRIP = (-1, -.936, -.76, -.55, -.33, -.13, .082, .29, .47, .67, .91, 1)


def _solid(k, name, profile, rows, cut, rough):
    colors = {}

    def point(u, v):
        j = round(v*(len(rows)+1))
        if 1 <= j <= len(rows):
            q, h = profile[round(u*len(profile))]
            t = rows[j-1]
        else:
            t, q, h = (-1 if not j else 1), 0, 0
        x, y, z, tint = cut(t, q, h)
        colors[x, y, z] = tint
        return x, y, z

    return k.grid(name, len(profile), len(rows)+1, point, lambda *p: colors[p], rough=rough)


def _pork(k, rng, glazed=False):
    length = rng.uniform(1.85, 2.75)
    width = rng.uniform(.285, .389) * (.88 if glazed else 1)
    phase = rng.uniform(0, tau)
    dark, light = ("a52b07", "ffb15a") if glazed else ("833511", "ffdcac")
    tint = rng.uniform(.42, .66)

    def cut(t, q, h):
        wave = sin(7*t + phase)
        # 切断的肌束过油后不均匀收紧；薄处吃色深，较厚的肉芯偏亮。
        fiber = .27*sin(3*t+6*q+phase) + .18*cos(13*t+4*h+phase)
        r = width*(1 + .17*wave + .37*fiber - .32*t**8)
        x = t*length + .066*q*wave
        y = .37*sin((2.8+.62*cos(phase))*t+phase) + .135*wave + r*q
        z = .12*cos(4*t-phase) + .072*wave + r*(.76*h+.29*q*wave)
        color = k.mix(dark, light, tint + fiber + .14*h - .19*t**6)
        return x, y, z, color

    return _solid(k, "肉丝", _EDGE, _STRIP, cut, .155 if glazed else .242)


def _pepper(k, rng):
    length, width = rng.uniform(2.67, 3.58), rng.uniform(.365, .49)
    arch = rng.uniform(.72, 1.43) * rng.choice((-1, 1))
    phase = rng.uniform(0, tau)

    def cut(t, q, h):
        # 保留甜椒壳本来的弧和浅浅的内沟。翻动时有的切面朝上，有的朝外。
        up = 1 if sin(phase) > .12 else -1
        roll = .92*cos(2.4*t+phase)
        w = width*q*(1 + .12*cos(5.3*t-phase) - .21*t**8)
        d = .22*h*(1+.091*sin(7*t)) + up*.096*q*q
        x = length*t + .13*q
        y = arch*(.46-t*t) + .163*sin(4*t+phase) + w*cos(roll)-d*sin(roll)
        z = .17*sin(4.3*t+phase) + w*sin(roll)+d*cos(roll)
        color = k.mix("216914", "bde84f", .42+.34*up*h+.14*sin(3*t+phase)+.23*t**8)
        return x, y, z, color

    return _solid(k, "青椒丝", _EDGE, _STRIP, cut, .17)


def _match(k, rng, name):
    half_length, width, curve, edge, light = {
        "姜丝": (1.35, .128, .09, "d88828", "fff6ba"),
        "红椒丝": (2.38, .11, .43, "ba1d03", "ff6431"),
        "笋丝": (2.17, .197, .09, "c36b24", "ffe8a6"),
        "胡萝卜丝": (2.35, .166, .21, "ef3806", "ff9b25"),
        "葱段": (1.13, .203, .11, "146729", "96d630"),
    }[name]
    length, phase = half_length*rng.uniform(.82, 1.18), rng.uniform(0, tau)

    def cut(t, q, h):
        x = t*length+.1*q
        y = curve*cos(3*t+phase) + width*q*(1-.12*t)
        z = width*(.83*h+.32*q*cos(3*t+phase))
        return x, y, z, k.mix(edge, light, .58+.18*h+.19*sin(4*t+phase))

    bevel = ((1, .55), (.5, 1), (-1, .96), (-1, -.56), (-.56, -1), (1, -.89))
    return _solid(k, name, bevel, (-1, -.76, -.46, -.19, .18, .43, .72, 1), cut, .215)


def _ear(k, rng):
    length, phase = rng.uniform(1.54, 2.29), rng.uniform(0, tau)

    def cut(t, q, h):
        # 木耳沿耳缘切下，软边高低起伏；褶子背光时透出琥珀色。
        ripple = sin(8*t+phase)
        twist = .97*sin(3.6*t+phase)
        w = q*(.41+.09*ripple-.17*t**6)
        d = .09*h + (.19+.074*ripple)*q*q
        x = t*length + .08*q*ripple
        y = .41*cos(4.4*t-phase) + w*cos(twist)-d*sin(twist)
        z = .17*ripple + w*sin(twist)+d*cos(twist)
        return x, y, z, k.mix("180c0c", "793312", .12+.34*q*q+.09*ripple)

    return _solid(k, "木耳丝", _EDGE, (-1, -.8, -.6, -.4, -.2, 0, .2, .4, .6, .8, 1), cut, .18)


def _belly(k, rng):
    length, width = rng.uniform(1.71, 2.31), rng.uniform(.9, 1.21)
    phase, thick = rng.uniform(0, tau), rng.uniform(.149, .218)
    # 正面保留两道肥瘦边界，侧边经煸炒收缩。肥层和瘦肉在同一张薄片上。
    profile = ((1, 0), (.91, .8), (.76, 1), (.56, 1.06), (.29, 1), (.13, .97),
               (-.09, 1), (-.31, .93), (-.49, 1), (-.78, .92), (-.94, .62), (-1, 0),
               (-.89, -.9), (-.33, -1), (.11, -1), (.48, -1), (.91, -.82))

    def cut(t, q, h):
        ruffle = sin(6*t+3*q+phase)
        sear = sin(17*t-5*q+phase)*cos(6*t+7*q)
        shrink = 1-.32*t**6+.12*ruffle
        x = length*t + .27*q*cos(2*t+phase) + .117*ruffle
        y = width*shrink*q + .27*sin(3*t+phase)
        z = (.48*t*t + .16*q*q + .136*ruffle + .34*q*cos(3.2*t+phase) + .062*sear
             + thick*h*(1-.28*t**6))
        browning = .38+.21*h+.19*ruffle-.23*t**6+.36*sear
        lean = k.mix("702009", "e37840", browning)
        fat = k.mix("bf591b", "ffdf93", .64+.27*ruffle+.17*h+.16*sear)
        stripe = 1.35-3.5*abs(q-.52-.134*sin(4*t+phase))
        seam = .57-4.4*abs(q+.35+.11*cos(3.2*t+phase))
        return x, y, z, k.mix(lean, fat, max(stripe, seam))

    rows = (-1, -.928, -.79, -.64, -.48, -.31, -.13, .05, .2, .38, .56, .73, .91, 1)
    return _solid(k, "煸五花", profile, rows, cut, .183)


def _chilli(k, pile, red=False, pose=None):
    rng = pile.rng
    length = rng.uniform(.68, 1.) if red else rng.uniform(1.19, 1.85)
    width = rng.uniform(.33, .4) if red else rng.uniform(.715, .91)
    phase, shear = rng.uniform(0, tau), rng.uniform(.83, 1.25)
    # 外皮走到刀口，沿内壁折回，斜面上露出椒瓤。
    shell = ((-1, .94), (-.94, 1), (-.76, 1), (-.57, 1), (-.39, 1), (-.18, 1),
             (.07, 1), (.29, 1), (.47, 1), (.72, 1), (.93, 1), (1, .944),
             (1, .69), (.92, .63), (.54, .63), (.12, .63), (-.32, .63),
             (-.76, .63), (-.934, .63), (-1, .69))
    sides = 10 if red else 14
    colors = {}
    seats = []

    def point(u, v):
        a = tau*u
        row = round(v*len(shell))
        t, r = shell[row]
        blister = sin(4*a+5*t+phase)*cos(2*a-6*t)
        s = width*r*(1+.116*cos(3*a+phase+t)+.074*blister-.088*t)
        x = length*t + s*(.28*cos(a)-shear*sin(a))
        y = s*cos(a) + .14*sin(2*t+phase)
        z = s*.68*sin(a) + .12*t*t
        if red:
            color = k.mix("ce0c03", "ffa534", .24+1.4*(1-r)+.24*blister)
        elif abs(t) == 1:
            color = k.mix("a8ce36", "f7ec8d", .17+1.6*(1-r)+.14*blister)
            if t > 0 and r == .69 and .65 < u < .81:
                seats.append(row*sides+round(u*sides))
        else:
            color = k.mix("226516", "b9e93c", .48+.55*(1-r)+.28*sin(2*a+phase+t))
            if r == 1:
                color = k.mix(color, "56220b", (blister-.34)*1.8)
        colors[x, y, z] = color
        return x, y, z

    pepper = k.grid("小米椒" if red else "斜切青辣椒", sides, len(shell), point,
                    lambda *p: colors[p], wrap_v=True, rough=.161)
    pile.rest(pepper, .41, pose)
    if pose:
        # 把少量没抖掉的籽放在朝上的切口内沿。
        for index in seats:
            x, y, _ = pepper.verts[index]
            seed = k.ell("辣椒籽", (0, 0, 0), (.141, .103, .062), "fff2b0", seg=7, rings=3)
            pile.rest(seed, 0, (x, y, index))


def _sauce(k):
    # 红油浮在薄芡最外沿。汁留在盘内，挂在肉丝上的亮芡随菜滑动。
    levels = ((1, 0), (.996, .049), (.97, .074), (.95, .072), (.87, .072),
              (.7, .072), (.48, .072), (.26, .072), (0, .072))

    def shape(u, v):
        a = tau*u
        r, z = levels[round(v*(len(levels)-1))]
        r *= 6.47 + .32*sin(4*a) + .2*cos(9*a) + .106*sin(13*a)
        return r*cos(a), r*sin(a), z

    def color(x, y, z):
        return k.mix("731709", "e85b0b", .13+.53*(hypot(x, y)/6.51)**10+.19*cos(3*x-y))

    k.grid("酱汁底 · 鱼香薄芡", 64, len(levels)-1, shape, color, rough=.175)


def pepper_pork(k: Kitchen):
    pile = _Pile(k, 3571)
    rng = pile.rng
    for i in range(24):
        pile.rest(_pork(k, rng), .75)
        pile.rest(_pepper(k, rng), .69)
        pile.rest(_pork(k, rng), .75)
        if i % 4:
            pile.rest(_pepper(k, rng), .69)
        else:
            pile.rest(_match(k, rng, "姜丝"), .37)
    for pose in ((-2.32, 1.47, .34), (2.29, -.87, -.72), (-1.18, -3.46, .57)):
        pile.rest(_match(k, rng, "红椒丝"), pose=pose)
    for pose in ((-1.4, -.59, .45), (2.6, 1.07, -.28)):
        pile.rest(_pork(k, rng), pose=pose)


def farmhouse_pork(k: Kitchen):
    pile = _Pile(k, 7623)
    rng = pile.rng
    for i in range(18):
        pile.rest(_belly(k, rng), .48)
        if i < 15:
            _chilli(k, pile, red=(i % 5 == 4))
    for pose in ((-3.41, -1.75, -.86), (.18, 1.22, -.49), (3.36, -2.18, -2.28)):
        _chilli(k, pile, pose=pose)
    for pose in ((1.89, -2.46, -.92), (-2.07, .7, .47)):
        _chilli(k, pile, red=True, pose=pose)
    for i, (x, y) in enumerate(((-3.82, -2.24), (2.16, -.37), (2.86, -.52), (-4.6, 1.26),
                                (.15, 2.98), (-.65, -3.1), (-1.8, -.61), (3.7, 2.2))):
        p = k.ell("蒜片", (0, 0, 0), (.52, .33, .132),
                  lambda u, v, w: k.mix("cb7722", "fff0ae", .79+w-1.6*u*u),
                  seg=9, rings=4,
                  rot=(0, rng.uniform(-.45, .45), 0), rough=.29, power=.68)
        p.verts = [(u, v*(.9-.56*u), w+.17*u*u) for u, v, w in p.verts]
        pile.rest(p, 0, (x, y, i*2.4))
    for i in range(6):
        p = k.ell("豆豉", (0, 0, 0), (.33, .212, .178), "421b0c", seg=7, rings=4, rough=.35)
        pile.rest(p, 0, (4.3*cos(4*i), 3.8*sin(4*i), i))


def yuxiang_pork(k: Kitchen):
    pile = _Pile(k, 624)
    _sauce(k)  # 只是薄薄的盘底汁，最下层肉丝浸到碟心。
    rng = pile.rng
    for i in range(20):
        pile.rest(_pork(k, rng, True))
        pile.rest(_ear(k, rng))
        pile.rest(_pork(k, rng, True))
        pile.rest(_match(k, rng, "胡萝卜丝"))
        pile.rest(_pork(k, rng, True))
        pile.rest(_match(k, rng, "笋丝"), .4)
        if i % 2:
            pile.rest(_match(k, rng, "葱段"))
        elif i % 4:
            _chilli(k, pile, red=True)
    for pose in ((1.3, 2.2, .67), (-2.6, .48, 1.52), (2.5, -2.9, -.28), (-.66, -3.71, -.69)):
        pile.rest(_match(k, rng, "葱段"), pose=pose)
    for pose in ((-2.7, -1.3, -.33), (2.1, .66, .48)):
        pile.rest(_match(k, rng, "胡萝卜丝"), pose=pose)
    for x, y in ((-3.2, -2.53), (-2.86, -2.29), (.3, .27), (3.4, 2.25), (2.8, -.31)):
        pile.rest(_scallion(k, rng, 0, 0, 0, .21, .27), 0, (x, y, 0))
