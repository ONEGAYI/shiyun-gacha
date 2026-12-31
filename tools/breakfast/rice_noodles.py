"""干炒牛河与肉丝炒米粉。厘米制，+Z 向上，镜头在碟前。"""
from math import cos, hypot, pi, sin, tau
from random import Random

from kitchen import Kitchen
from noodler import _bend, _Surface


# 截面坐标为半宽、半厚的倍数。扁河粉的两肩能在翻面处接住油光。
_BAND = ((1, 0), (.90, .9), (0, 1), (-.90, .9), (-1, 0), (-.90, -.9), (0, -1), (.90, -.9))
_SILK = ((1, .06), (.97, .65), (.82, .94), (.43, 1.05), (0, .96), (-.43, 1.05),
         (-.82, .94), (-.97, .65), (-1, .06), (-.89, -.85), (0, -1), (.89, -.85))
_SLICE = ((1, 0), (.91, .57), (.68, .84), (.38, 1), (0, .96), (-.38, 1),
          (-.68, .84), (-.91, .57), (-1, 0), (-.72, -.72), (0, -1), (.72, -.72))
_STEM = ((1, 0), (.78, 1), (-.78, 1), (-1, 0), (-.78, -1), (.78, -1))
_ROUND = tuple((-sin(i*tau/5), cos(i*tau/5)) for i in range(5))


def _drape(top, sections, slope):
    """整段先按截面最低点搭上已有食材。遇到落差，向两边顺着弧长逐渐放低。"""
    def support(ring):
        return max(max(0, top(x, y)-.025)-z for x, y, z in ring)

    rows, lifts = [], []
    for t, x, y, ring in sections:
        h = support(ring)
        if rows:
            s, a, b, last = rows[-1]
            middle = [((u+p)/2, (v+q)/2, (w+r)/2) for (u, v, w), (p, q, r) in zip(ring, last)]
            mid = support(middle)
            # 只有下层的粉恰好横跨两次采样、形成新的高点时才加一圈。
            if mid > max(lifts[-1], h):
                rows.append(((t+s)/2, (x+a)/2, (y+b)/2, middle))
                lifts.append(mid)
            elif h > lifts[-1]:
                lifts[-1] = max(lifts[-1], 2*mid-h)
            else:
                h = max(h, 2*mid-lifts[-1])
        rows.append((t, x, y, ring))
        lifts.append(h)
    for step in (1, -1):
        order = range(1, len(rows)) if step == 1 else range(len(rows)-2, -1, -1)
        for i in order:
            j = i-step
            _, x, y, _ = rows[i]
            _, a, b, _ = rows[j]
            lifts[i] = max(lifts[i], lifts[j]-slope*hypot(a-x, b-y))
    for _ in range(2):
        lifts[1:-1] = [max(b, .27*a+.46*b+.27*c) for a, b, c in zip(lifts, lifts[1:], lifts[2:])]
    for (t, _, _, ring), lift in zip(rows, lifts):
        yield t, [(x, y, z+lift) for x, y, z in ring]


def _strip(k, top, name, path, profile, shape, tint, rough, slope=.95):
    """沿曲线扫掠实心的带或薄片。shape 给出半宽、半厚、横倾、边缘卷曲。"""
    sections = []
    for i, (x, y) in enumerate(path):
        t = i/(len(path)-1)
        w, h, angle, curl = shape(t)
        a, b = path[max(0, i-1)]
        c, d = path[min(i+1, len(path)-1)]
        length = hypot(c-a, d-b)
        ring = []
        for u, v in profile:
            z = v*h + curl*u*u
            dy = w*u*cos(angle) - z*sin(angle)
            ring.append((x-dy*(d-b)/length, y+dy*(c-a)/length, w*u*sin(angle)+z*cos(angle)))
        sections.append((t, x, y, ring))

    n = len(profile)
    points, faces, shades = [], [], {}
    for i, (t, ring) in enumerate(_drape(top, sections, slope)):
        for j, (point, (u, v)) in enumerate(zip(ring, profile)):
            points.append(point)
            shades[point] = tint(t, u, v)
            if i:
                p, q = (i-1)*n+j, (i-1)*n+(j+1)%n
                faces.append((p, q, q+n, p+n))
    faces.extend([range(n-1, -1, -1), range(len(points)-n, len(points))])
    top.add(k.mesh(name, points, faces, lambda *p: shades[p], rough))


def _line(x, y, angle, length, bend, steps):
    """短条从中间弯起，起终点是两处刀口。"""
    points = []
    for i in range(steps+1):
        t = i/steps-.5
        side = bend*(.5-4*t*t)
        points.append((x + t*length*cos(angle) - side*sin(angle),
                       y + t*length*sin(angle) + side*cos(angle)))
    return points


def _ho_fun(k, top, rng, x, y, angle, bottom=False):
    # 一段粉两头都是完整的宽刀口，中段稍向一侧软折，不从一条长粉上接续取点。
    length = rng.uniform(3.42, 4.84)
    steps = 8 if bottom else 15
    path = _line(x, y, angle, length, rng.uniform(-.54, .54), steps)
    seed, tint = rng.random()*tau, rng.uniform(-.15, .15)
    width = rng.uniform(.76, .94)
    for i, (a, b) in enumerate(path):
        sway = .085*cos(8*i/steps+seed)
        path[i] = a-sway*sin(angle), b+sway*cos(angle)

    def fold(t):
        a = 5.2*t+seed
        roll = (.18 if bottom else .54)*sin(a) + .13*cos(2.3*a)
        tip = (2*t-1)**16
        w = width*(1+.055*sin(1.4*a)-.079*tip)
        return w, .092+.009*cos(a)-.019*tip, roll, .128*sin(1.5*a)*sin(pi*t)+.043*cos(a)

    def soy(t, u, v):
        # 薄边和横断面透出些米色，酱色落在宽面上，跟深褐牛肉片分开。
        light = .42 + tint + .16*sin(7*t+seed) + .09*cos(17*t-2*u) + .14*u*u
        return k.mix("8d3710", "ffca79", light+.06*v+.19*(2*t-1)**14)

    _strip(k, top, "河粉", path, _BAND if bottom else _SILK, fold, soy, .17)


def _beef(k, top, rng, x, y, angle):
    path = _line(x, y, angle, rng.uniform(3.1, 3.98), rng.uniform(-.57, .57), 16)
    seed = rng.random()*tau
    size = rng.uniform(.82, 1.14)

    def shape(t):
        a = t*tau+seed
        rim = .38+.61*sin(pi*t)**.47+.1*cos(3*a)+.073*sin(6*a)
        return size*rim, .206+.058*cos(6*a), .52*sin(1.3*a), .24*sin(pi*t)+.11*sin(2*a)

    def grain(t, u, v):
        line = 41*t+2*u+seed
        fat = .33+.26*sin(line)+.22*cos(9*u+1.6*line)+.12*v-.13*u*u
        return k.mix("481c10", "d28654", fat)

    _strip(k, top, "牛肉片", path, _SLICE, shape, grain, .19, slope=.69)


def _greens(k, top, rng, x, y, angle):
    # 韭段有深绿叶尖和淡绿叶背；豆芽一头有芽瓣，另一头抽成细根。
    phase = rng.random()*tau
    path = _line(x, y, angle, rng.uniform(3.2, 4.7), rng.uniform(-.52, .52), 10)
    _strip(k, top, "韭菜段", path, _STEM,
           lambda t: (.265+.05*sin(6*t+phase), .067, .56*sin(5*t+phase), .047),
           lambda t, u, v: k.mix("11451a", "81cf3b", .44+.27*sin(4*t+phase)+.16*v),
           .21)
    for _ in range(1 if y > 1 else 2):
        path = _line(x+rng.uniform(-.7, .7), y+rng.uniform(-.7, .7), angle+rng.uniform(-1.2, 1.2),
                     rng.uniform(3.3, 4.6), rng.uniform(-.68, .68), 10)
        radii = [.075, .166, .11, .112, .117, .118, .114, .106, .089, .067, .022]
        _strip(k, top, "豆芽", path, _ROUND, lambda t: (radii[round(10*t)],)*2 + (0, 0),
               lambda t, u, v: k.mix("e8ad3d", "fff0c2", 4*t-.05), .23, slope=1.)


def beef_chow_fun(k: Kitchen):
    k.plate(21.6)
    top, rng = _Surface(), Random(132)
    # 锅铲倒出时在碟心错开一层层短粉，不沿盘边排长圈。
    for i in range(38):
        a = 2.4*i
        r = 5.32*((i%19+.6)/19)**.5
        _ho_fun(k, top, rng, r*cos(a), r*sin(a), rng.uniform(0, pi), bottom=True)
    for x, y, a in [(-4.65, -3.24, -.43), (1.53, -4.78, .21), (4.65, 1.19, 1.5), (-2.8, 3.84, .7)]:
        _beef(k, top, rng, x, y, a)
    for x, y, a in [(-3.5, -.37, .5), (2.9, -3.9, .94), (.9, 3.9, -.4)]:
        _greens(k, top, rng, x, y, a)
    for x, y, a in [
        (-5.22, 1.92, -.94), (-5.3, -1.41, .35), (-3.36, -4.07, .62), (-.7, -5.05, .35),
        (2.85, -4.26, -1.1), (5.26, -1.77, .64), (5.23, 1.14, 1.43), (3.48, 3.81, .28),
        (.73, 4.9, -.76), (-2.28, 4.24, 1.12), (-3.58, 2.12, .07), (2.35, 1.35, -.33),
        (-1.65, .25, -.31), (2.4, -1.63, -.09), (.37, -1.45, 1.28), (3.4, .29, .75),
        (-2.33, -2.43, .28), (-.54, 2.62, -.74), (-3.3, -1.18, 1.54), (.89, .73, -.62),
    ]:
        _ho_fun(k, top, rng, x, y, a)
    for x, y, a in [(-4.8, .4, 1.3), (-1.96, -3.72, .35), (4.7, -2.8, .56),
                    (.45, 4.06, -.38), (3.7, 1.27, 1.05), (-1.9, 2.71, -.5)]:
        _beef(k, top, rng, x, y, a)
    # 露在外面的粉段朝向各异，盘前的刀口分开落在两片肉之间。
    for x, y, a in [
        (-5.21, -.67, 1.11), (-3.6, -3.22, -.22), (-1.42, -4.5, 1.27), (1.3, -4.33, -.86),
        (3.97, -3.03, .93), (4.1, -.17, .09), (3.55, 1.64, -.47), (-2.47, 1.8, .72),
        (1.67, -.93, .93), (-2.58, -1.06, 1.97), (.16, 1.33, -.23), (-.29, -2.16, .22),
    ]:
        _ho_fun(k, top, rng, x, y, a)
    for x, y, a in [(-4.45, -4.09, -.83), (1.74, -5.31, .26), (.11, -.6, .4)]:
        _beef(k, top, rng, x, y, a)
    for x, y, a in [(-2.8, -1.64, .7), (-1.2, 2.73, -.17), (1.9, 1.47, -1.1),
                    (3.5, -.6, .42), (-4, 2, -1.3), (1.17, -3.52, -.58),
                    (-2.81, -4.47, -.74), (3.86, -2.5, .62)]:
        _greens(k, top, rng, x, y, a)
    for x, y, a in [(-4.88, -.96, -1.42), (.0, -4.04, -1.19), (4.78, -1.83, 1.24)]:
        _ho_fun(k, top, rng, x, y, a)


def _nest(k, top):
    # 被压在中心的密粉用连在一起的起伏细棱托住外圈。露在外面的松粉逐条搭。
    shades = {}

    def ridges(u, v):
        j = round(65*v)
        if j == 0:
            shades[0, 0, 0] = "eebb76"
            return 0, 0, 0
        t = (j-1)/64
        a = tau*u
        wave = .26*sin(3*a+2*t) + .31*sin(5*a-2*t) + .23*cos(8*a+4*t)
        r = (6.02+wave+.08*(j%2))*(1-t*t)
        # 碟底第一圈压平，离开平底后再拉开相邻两棱之间的凹痕。
        z = 1.97*t*(2-t) + 1.41*t*(1-t)*sin(6*a+9*t) - min(.04, 1.5*t)*(1-j%2)
        point = r*cos(a), r*sin(a), z
        shades[point] = k.mix("bc7c37", "ffefbf", .36+.56*(j%2)+.1*cos(5*a+19*t))
        return point

    top.add(k.grid("底层米粉", 44, 65, ridges, lambda *p: shades[p], rough=.33))


def _vermicelli(k, top, rng, knots):
    # 一筷夹起三根，中段会拧在一起，回弯和末梢逐渐分散。
    for offset in (-.29, 0, .29):
        seed = rng.uniform(0, tau)
        route = []
        for i, (x, y) in enumerate(knots):
            a, b = knots[max(0, i-1)]
            c, d = knots[min(i+1, len(knots)-1)]
            shift = offset/hypot(c-a, d-b)
            route.append((x-shift*(d-b)+rng.uniform(-.32, .32), y+shift*(c-a)+rng.uniform(-.32, .32)))
        path = []
        for x, y in _bend(route, .58):
            x += .16*sin(2*y+x+seed)
            y += .18*cos(1.65*x-.73*y+seed)
            scale = 7.35/max(7.35, hypot(x, y))
            path.append((x*scale, y*scale))
        r = rng.uniform(.097, .115)
        _strip(k, top, "米粉", path, _ROUND, lambda t: (r, r, 0, 0),
               lambda t, u, v: k.mix("e59a4e", "fff7cd", .76+.23*sin(18*t+seed)), .32, slope=1.06)


def _cabbage(k, top, rng, x, y, angle):
    # 浅色中梗偏向一侧，叶缘顺着菜梗皱起。
    phase = rng.uniform(0, tau)
    leaf = _line(x, y, angle, rng.uniform(2.5, 3.6), rng.uniform(-.46, .46), 8)
    _strip(k, top, "卷心菜", leaf, _SLICE,
           lambda t: (.81+.24*sin(12*t+phase), .094, .44*sin(7*t+phase), .3*cos(10*t+phase)),
           lambda t, u, v: k.mix("66ac22", "fcffbc", .79-.54*abs(u-.18)+.23*cos(6*t+phase)),
           .26)


def _toppings(k, top, rng, x, y, angle):
    _cabbage(k, top, rng, x, y, angle)
    mushroom = _line(x-.48, y+.21, angle-.94, rng.uniform(1.96, 2.65), .57, 7)
    _strip(k, top, "香菇丝", mushroom, _BAND,
           lambda t: (.18+.15*sin(pi*t), .127, -.61+.37*sin(4*t), .076),
           lambda t, u, v: k.mix("471f10", "ce9650", .23-.38*u+.09*cos(19*t)), .28)

    for _ in range(2):
        carrot = _line(x+rng.uniform(-1, 1), y+rng.uniform(-.91, .91), angle+rng.uniform(-1.3, 1.3),
                       rng.uniform(3.26, 4.6), rng.uniform(-.61, .61), 7)
        _strip(k, top, "胡萝卜丝", carrot, _STEM,
               lambda t: (.105+.035*sin(4*t), .095, .42*cos(8*t+angle), .012),
               lambda t, u, v: k.mix("df3107", "ff9029", .39+.22*v-.16*sin(8*t)), .28)
    for _ in range(2):
        phase = rng.uniform(0, tau)
        pork = _line(x+rng.uniform(-1, 1), y+rng.uniform(-1, 1), angle+rng.uniform(-1.1, 1.1),
                     rng.uniform(2.92, 3.72), rng.uniform(-.4, .4), 11)
        _strip(k, top, "猪肉丝", pork, _BAND,
               lambda t: (.19+.108*sin(pi*t)+.05*cos(22*t+phase), .18+.043*sin(21*t), .47*cos(5*t), .03),
               lambda t, u, v: k.mix("823c1c", "ffd7a7", .47+.23*sin(25*t-u+phase)+.12*v), .26, slope=.88)


def pork_rice_noodles(k: Kitchen):
    k.plate(20.4)
    top, rng = _Surface(), Random(5712)
    _nest(k, top)
    for knots in [
        [(-3, 2), (-6, 5), (-7, -1), (-6, -5), (-3, -5), (-4, -2)],
        [(1, -2), (5, -6), (7, -3), (7, 1), (5, 4), (5, 1)],
        [(-4, -2), (-6, -5), (-2, -7), (2, -7), (3, -5), (0, -4)],
        [(-4, 3), (-6, 4), (0, 8), (5, 5), (3, 3), (1, 6)],
        [(-6, 0), (-5, 4), (-2, 6), (3, 4), (-2, 2)],
        [(6, 2), (7, -1), (4, -6), (2, -6), (2, -3), (5, -2)],
        [(-3, -6), (-7, -3), (-7, 3), (-4, 4), (-4, 1)],
        [(4, -5), (0, -7), (-2, -6), (-2, -4), (2, -3), (2, -1)],
        [(2, 4), (6, 5), (7, 0), (5, -3), (4, 0), (6, 2)],
        [(-4, .8), (-6, -2), (-4, -5), (1, -6), (3, -3)],
        [(4.5, -3), (1, -5.5), (-1, -4.4), (.2, -3), (3.3, -3.6)],
        [(-3, -2), (-5, 0), (-2, 4), (2, 2), (5, 0), (3, -2)],
        [(-1, 4), (-4, 1), (-2, -3), (2, -4), (2, 1), (-2, 0)],
        [(-4.2, -4), (-2, -5), (0, -1), (5.3, 1), (3.1, 3.6)],
        [(-6, 2), (-4, 1), (-5.7, -3), (-3, -4), (-2, -1.6)],
    ]:
        _vermicelli(k, top, rng, knots)
    for x, y, angle in [(-3.86, .29, 1.2), (3.6, -2.52, -.82), (.2, 3.53, 2.3)]:
        _toppings(k, top, rng, x, y, angle)
    for knots in [
        [(-4, 0), (-7, -3), (-3, -6), (1, -6), (1, -4), (-1, -4)],
        [(-6, -1), (-4, 3), (0, 5), (4, 3), (2, 1), (-1, 2)],
        [(-1, -4), (4, -6), (6, -2), (4, 3), (2, 3), (2, 0)],
        [(-2, 1), (-3, -3), (0, -4), (3, -2), (1, 1), (-1, 0)],
        [(-3, 3), (-6, -1), (-3, -3), (.5, 0), (-3, 1)],
    ]:
        _vermicelli(k, top, rng, knots)
    for x, y, angle in [(-3.76, -2.74, -.63), (3.48, .23, 1.86), (1, -4.44, .15),
                        (-2.5, 1.89, .5), (-.39, -.49, -.56)]:
        _toppings(k, top, rng, x, y, angle)
    _cabbage(k, top, rng, -1.94, -3.42, -1.23)
    for knots in [
        [(-5, -.3), (-3.8, -2), (-4.7, -4), (-.6, -5.1), (-1, -3), (-2.6, -4)],
        [(4.2, .8), (6, -3), (3, -4.5), (1.5, -2), (4, -1)],
    ]:
        _vermicelli(k, top, rng, knots)
    _cabbage(k, top, rng, 1.14, 2.69, .62)
