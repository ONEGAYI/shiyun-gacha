"""青釉矮杯与一朵郁金香拉花。厘米制，杯足落在碟心的 z=0。"""
from math import atan2, copysign, cos, exp, hypot, pi, sin
from random import Random

from kitchen import Kitchen


# 杯内壁从底到挂液线。杯胎和咖啡共用这条母线及分段，挂液处不留缝。
_WELL = [(0, .72), (2.25, .72), (2.9, .84), (3.4, 1.06), (3.92, 1.52),
         (4.35, 2.07), (4.66, 2.72), (4.84, 3.43), (4.97, 4.14), (5.02, 4.76),
         (5.04, 5.06)]
_SEG = 96
_LEVEL = 5.


def _curve(points, t):
    s = 1.-t
    return tuple(a*s**3 + 3*b*t*s*s + 3*c*t*t*s + d*t**3 for a, b, c, d in zip(*points))


def _cup(k):
    def jade(x, y, z):
        wash = .07*sin(.84*x+.55*y) + .032*cos(2.2*y-1.1*z)
        return k.mix("165866", "a0d2c5", .11 + .145*z + wash)

    def glaze(x, y, z):
        if z >= 4.95 or (z > 3.4 and hypot(x, y) < 5.15):
            return k.mix("e3e9db", "fffbed", .69+.26*sin(x+.61*y))
        if z >= 4.8:
            return "cd9a56"
        return jade(x, y, z)

    wall = [(0, .16), (2.22, .16), (2.37, .023), (2.43, 0), (2.7, 0), (2.77, .05),
            (2.8, .23), (2.89, .34), (3.19, .45), (3.55, .62), (3.93, .9),
            (4.25, 1.23), (4.54, 1.61), (4.79, 2.), (5., 2.44), (5.16, 2.91),
            (5.27, 3.4), (5.33, 3.91), (5.36, 4.41), (5.38, 4.78), (5.385, 4.81),
            (5.39, 4.92), (5.4, 4.95), (5.42, 5.11), (5.415, 5.23), (5.365, 5.31),
            (5.27, 5.36), (5.16, 5.35), (5.095, 5.3), (5.06, 5.22)]
    k.lathe("青釉 · 咖啡杯", wall + _WELL[::-1], glaze, seg=_SEG, rough=.235)

    # 杯耳向外扬起，再收进圆腹；两端加厚，顺着杯壁法向接入。
    ear = [(5.17, 4.29), (5.88, 4.29), (6.12, 5.03), (6.87, 4.85),
           (7.62, 4.67), (7.72, 3.53), (7.22, 2.8),
           (6.72, 2.07), (5.01, 1.13), (4.38, 1.70)]
    path, widths = [], []
    for i in range(37):
        j = min(2, i//12)
        r, z = _curve(ear[j*3:j*3+4], i/12-j)
        path.append((r, 0., z))
        widths.append(.345 + .135*abs(i/18-1)**4 + .04*sin(pi*i/18))
    with k.place(rot=(0, 0, -.16)):
        k.tube("青釉 · 杯耳", path, widths, jade, sides=16, rough=.235)


def _pour(k):
    def espresso(x, y, z):
        r, a = hypot(x, y), atan2(y, x)
        swirl = .14*sin(3*a+r) + .064*cos(7*a-2*r) + .03*sin(13*a)
        roast = k.mix("581f0e", "af5b20", .55+.13*sin(x+1.12*y)+swirl)
        # 焦糖色油脂在杯边聚起，里面留下随奶流偏转、深浅不一的细弧。
        crema = .78*exp(-((r-4.59+swirl*.67)/.47)**2)
        arc = hypot(abs(x)-.43, y+.08) + .04*sin(5*a)
        streaks = (.5+.5*cos(15*arc))**2 * exp(-((r-3.64)/.79)**2)
        return k.mix(roast, "d69860", crema+.29*streaks)

    body = [_WELL[0]] + [(r-.01, z+.01) for r, z in _WELL[1:-1]]
    edge = [_WELL[-1], (5., 5.025), (4.93, 5.006)]
    rings = [4.85-.1*i for i in range(22)] + [2.36, 1.92, 1.43, .93, .45, 0]
    flat = [(r, _LEVEL) for r in rings]
    k.lathe("咖啡 · 醇液", body + edge + flat, espresso, seg=_SEG, rough=.195)

    # 靠近杯沿的两小簇油脂细泡，透明的泡心比反光的泡沿深。
    rng = Random(219)
    for start, count in ((2.08, 13), (-.87, 9)):
        for j in range(count):
            a, r = start+.038*j, 4.29 + .47*rng.random()
            size = .022 + .046*rng.random()**2
            with k.place((r*cos(a), r*sin(a), _LEVEL), scale=size):
                k.lathe("咖啡 · 细泡", [(1., 0), (.71, .18), (0, .05)],
                        lambda x,y,z: k.mix("8b451d", "f5c38a", z/.18), seg=8, rough=.26)


def _tulip(k):
    # 从花心到花萼，每笔按内、外两条弧线围出一对奶白花瓣，深色咖啡从笔间露出。
    petals = [
        (((0, 2.34), (.53, 3.78), (1.15, 3.14)), ((0, 1.03), (.42, 1.52), (1.16, 1.54)), (1.17, 2.33)),
        (((0, .71), (.84, 1.25), (1.28, 1.52)), ((0, -.06), (.8, .47), (2.53, .72)), (1.75, 2.36)),
        (((0, -.38), (1., .26), (2.2, .49)), ((0, -1.48), (.88, -.59), (3.51, -.21)), (2.37, 2.1)),
        (((0, -1.79), (1.7, -.96), (3.72, .02)), ((0, -2.29), (2.09, -1.74), (4.42, .15)), (2.45, 2.59)),
        (((0, -2.53), (2.3, -1.98), (5., .1)), ((0, -2.94), (2.35, -2.45), (5.56, -.19)), (2.65, 2.75)),
    ]

    def flow(x, y, h):
        # 拉花壶偏向一侧，花心两瓣略错开；回勾和收针一起顺着奶流弯。
        y += .09 + .14*sin(1.4*x)*exp(-(y-2.65)**2) + .027*sin(3*x+.41*y)
        return x+.065*sin(1.1*y)+.031*y, y, _LEVEL+h

    def foam(x, y, z):
        shade = k.mix("d7985f", "f2cd92", .52+.46*sin(1.22*x+1.9*y))
        return k.mix(shade, "fffdf4", (z-_LEVEL)/.0065)

    # 每笔中央留一条细颈，最后一针向前拉尖。奶泡略鼓，边界与液面等高。
    neck = .082
    for i, (inner, outer, tip) in enumerate(petals):
        def flower(u, v):
            col = round(u*50)-25
            t = max(0, abs(col)-1)/24
            a, b = _curve(outer+(tip,), t), _curve(inner+(tip,), t)
            row = round(4*v)
            w = (0., .135, .48, .87, 1.)[row]
            x, y = (p+(q-p)*w for p, q in zip(a, b))
            x = copysign(x + neck*(1-t)**2, col) if col else 0.
            h = (0., .005, .008, .005, 0.)[row] if col else .008
            return flow(x, y, h if t < 1 else 0.)

        k.grid("咖啡 · 拉花", 50, 4, flower, foam, wrap_u=False, rough=.32)
        last = i == len(petals)-1
        y0 = -3.62 if last else petals[i+1][0][0][1]
        y1 = outer[0][1]

        def pull(u, v):
            taper = v if last else 1.
            return flow(neck*(2*u-1)*taper, y0+(y1-y0)*v, .008*sin(pi*u)*taper)

        k.grid("咖啡 · 收针", 2, 1, pull, foam, wrap_u=False, rough=.32)


def coffee(k: Kitchen):
    k.plate(16.6)
    _cup(k)
    _pour(k)
    _tulip(k)
