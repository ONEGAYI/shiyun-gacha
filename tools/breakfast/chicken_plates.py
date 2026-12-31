"""重庆辣子鸡与粤式白切鸡。厘米制，镜头在碟前方偏右。"""
from math import cos, pi, radians, sin, tau
from random import Random

from glazed_meats import _loft, _pile, _scatter, _signed_power
from kitchen import Kitchen
from noodler import _Surface
from wok_favorites import _land


def _crisp(k):
    # 刀切的形在底下，复炸时鸡皮沿斜筋缩紧，鼓出几条焦脆的棱。
    phase = k.rng.random()*tau
    noise = Random(phase).uniform
    rings = ((0, -.73), (.79, -.66), (.98, -.36), (.95, -.09), (1, .21),
             (.87, .39), (.88, .57), (.66, .68), (.39, .71), (.18, .73), (0, .68))

    def crust(a, ring):
        r, h = ring
        roll = cos(3*a + 1.6*h + phase)
        crinkle = sin(6*a + phase - 3*h)
        flake = noise(-.094, .19)
        width = r*(1 + .118*roll + .083*crinkle + flake)
        x = width*_signed_power(cos(a), .71) + .26*h*sin(phase)
        y = .83*width*_signed_power(sin(a), .69) + .16*h
        z = h + r*(.116*roll + .079*crinkle + .92*flake)
        toast = .35 + .23*roll + .16*crinkle + 1.93*flake + .14*h + .085*sin(phase)
        brown = k.mix("7f2005", "ff9f3c", toast)
        return (x, y, z), k.mix(brown, "ffda6d", max(0., 1.9*toast-1.57))

    _loft(k, "酥鸡块", 16, rings, crust, .24)


def _pepper(k):
    # 剪刀斜着剪，厚唇绕回暗红内壁。椒身有弧度，收缩的纵褶在两端不对称。
    phase = k.rng.random()*tau
    length = k.rng.uniform(1.25, 2.62)
    bend = k.rng.uniform(-.38, .38)
    width = k.rng.uniform(.42, .62)
    outer = ((-1, .97), (-.69, 1), (-.18, .97), (.36, 1), (1, .94))
    # 内外壁共用同一组弯曲截面；内壁少取一圈就可能抄近路穿过褶皱。
    profile = outer + tuple((t, .76*r) for t, r in reversed(outer))
    shades = {}

    def wall(u, v):
        i = round(v*len(profile))
        t, r = profile[i]
        a = tau*u
        crease = sin(3*a + 1.1*t + phase)
        # 剪到椒尖的那一段逐渐收细；其余切口被煸得扁而不圆。
        taper = 1 - .78*((t+1)/2)**1.5 if phase < 1.5 else 1+.12*t*sin(phase)
        d = width*r*taper*(1+.21*crease + .096*cos(5*a+phase-4*t))
        y = d*cos(a) + bend*(t*t-.45)
        z = (.72+.13*sin(phase))*d*sin(a) + .09*sin(3*t+phase)
        p = t*length/2 + .35*y + .13*z, y, z
        if i < len(outer):
            tone = .55 + .32*crease + .22*sin(phase+6*t) + .18*cos(phase) + .18*z
            shades[p] = k.mix("67060a", "f63109", tone)
        else:
            shades[p] = k.mix("510907", "b82e0a", .18+.26*crease+.43*t*t)
        return p

    k.grid("干辣椒段", 12, len(profile), wall, lambda *p: shades[p], wrap_v=True, rough=.205)


def chilli_chicken(k: Kitchen):
    k.plate(21.8)
    top, rng = _Surface(), k.rng
    # 下层铺开、上层向中间收，干辣椒和鸡块穿插下锅，不浇整滩芡汁。
    for radius, count, pepper in (
        (6.99, 11, True), (6.1, 18, False), (3.92, 11, False), (1.74, 5, False),
        (6.8, 6, True), (5.36, 13, True), (3.03, 8, True), (1.12, 3, True),
        (4.24, 13, False), (1.84, 6, False), (0, 1, False),
        (5.83, 13, True), (3.65, 10, True), (1.84, 7, True),
    ):
        start = rng.random()*tau
        # 隔一个落一块，第二轮补进空位，不让相邻两块逐级垫高。
        for i in (*range(0, count, 2), *range(1, count, 2)):
            a = start + (i+rng.uniform(-.12, .12))*tau/count
            r = radius + rng.uniform(-.26, .17)
            turn = a+pi/2+rng.uniform(-.43, .43) if radius > 6.5 else rng.random()*tau
            rot = rng.uniform(-.48, .48), rng.uniform(-.44, .44), turn
            scale = rng.uniform(.84, 1.05)
            with k.place((r*cos(a), r*sin(a), 0), rot, (scale, scale, .90*scale)):
                if pepper:
                    _pepper(k)
                else:
                    _crisp(k)
            _land(k, -1, top, .083, .77)

    for x, y, a in ((-5.5, -2.59, -.48), (-2.74, 3.52, .39), (2.3, -3.1, .24),
                    (4.7, .17, 1.3), (-.95, -.23, 1.73)):
        with k.place((x, y, 0), (.24, .2, a)):
            k.tube("葱青", [(-1, 0, .08), (0, -.14, -.07), (.79, 0, 0)], [.19, .22, .2],
                   lambda x, y, z: k.mix("237414", "cef13e", .54+.38*x+.45*z), sides=8, rough=.29)
        _land(k, -1, top, .041, .32)
    for _ in range(26):
        a, r = rng.uniform(0, tau), rng.uniform(1.42, 7.43)
        k.ell("椒籽", (r*cos(a), r*sin(a), 0), (.137, .115, .045),
              "ffc14a", 6, 3, rot=(rng.uniform(-.63, .63), .18, a), rough=.35)
        _land(k, -1, top, .022)
    _scatter(k, top, 86, 7.35)


def _cut(k, size):
    length, width, height, bone = size
    phase = k.rng.random()*tau
    noise = Random(phase).uniform
    # 从髓心穿过骨环、肌肉、皮下脂肪，到另一侧刀口，头尾封成一个实体。
    ends = ((0, 1), (.12, 1), (.175, 1), (.24, 1), (.28, 1), (.44, 1),
            (.66, 1), (.84, 1), (.89, .994), (.94, .98), (1, .92))
    rings = [(r, -t) for r, t in ends] + [(1, t/6) for t in range(-5, 6)] + list(reversed(ends))

    def section(a, ring):
        r, t = ring
        c, s = cos(a), sin(a)
        side = _signed_power(c, .82)
        arch = _signed_power(s, .86 if s > 0 else .46)
        roll = sin(3*a+phase+1.4*t) + .51*cos(5*a-2*t)
        pore = noise(0, 1)**4
        # 切面略向前倾；靠近腿骨处肌肉偏深，鸡皮从顶上包到侧面。
        y = r*side*width*.5*(1 + .053*roll + .046*t) + (1-r)*bone
        z = r*arch*height*.5*(1 + .078*roll + .047*pore) - (1-r)*.24
        z += .13*t*sin(phase) + .064*sin(3.1*y+phase)
        x = t*length/2 - .11*z + .045*y*cos(phase) + .028*sin(4*y+phase)
        grain = .52 + .15*sin(5*y-9*z+phase) + .15*cos(12*y+2*z) + noise(-.16, .16)
        if bone and r <= .12:
            color = k.mix("612b23", "b46347", grain)
        elif bone and r <= .24:
            color = k.mix("d4a06f", "ffeac3", grain)
        elif r >= .94 and s >= -.16:
            color = k.mix("e89f18", "fff490", .47+.21*roll+.17*s-.28*pore+.14*sin(phase))
        elif r >= .89 and s > -.29:
            color = k.mix("efc976", "fff5b5", grain)
        else:
            color = k.mix("bf7b58" if bone else "dda479", "fff6d9", grain+.17*s+.08)
        return (x, y, z), color

    return _loft(k, "连皮斩件", 24, rings, section, .173)


def _drumstick(k):
    # 鼓起的腿根逐渐收到胫骨，末端露出小关节，皮下的筋顺着骨头往下走。
    profile = ((-3.93, 0), (-3.85, .64), (-3.5, 1.23), (-3., 1.59),
               (-2.46, 1.83), (-1.81, 1.86), (-1.25, 1.79), (-.64, 1.61),
               (.02, 1.41), (.68, 1.13), (1.26, .86), (1.68, .75), (2.12, .64),
               (2.53, .55), (2.96, .58), (3.26, .67), (3.48, .65),
               (3.63, .52), (3.68, .43), (3.7, .28), (3.65, 0))
    grain = Random(61).uniform

    def shape(a, ring):
        x, r = ring
        c, s = cos(a), sin(a)
        ridge = sin(4*a+.72*x) + .59*cos(7*a+1.2*x)
        wrinkle = .046*ridge + .058*grain(0, 1)**4
        y = .037*x*x + r*c*(1 + wrinkle)
        z = .15*cos(x) + .86*r*s*(1 + wrinkle - .071*c)
        skin = k.mix("e39a27", "ffec85", .49+.22*ridge+.17*s+grain(-.24, .24))
        if x >= 3.68:
            skin = k.mix("dba583", "ffeac2", r*2)
        return (x, y, z), skin

    _loft(k, "白切鸡腿", 32, profile, shape, .17)


def _dip(k):
    # 姜葱蓉浸在油中，和油面、蘸碟作为整体落定。
    k.lathe("青釉 · 蘸碟", [(0, .11), (1.16, .11), (1.29, 0), (1.57, 0),
                         (1.72, .11), (2.08, .45), (2.46, .91), (2.72, 1.35),
                         (2.78, 1.52), (2.74, 1.59), (2.63, 1.61), (2.54, 1.53),
                         (2.36, 1.16), (2.06, .73), (1.65, .4), (.95, .35), (0, .35)],
            lambda x, y, z: k.mix("c9ddd9", "fffdf3", .32+.47*z), seg=48, rough=.23)
    k.lathe("青弦纹 · 蘸碟", [(2.751, 1.43), (2.768, 1.476)], "357080", seg=48, rough=.25)
    k.lathe("酱汁底 · 姜葱油", [(2.36, 1.16), (2.23, 1.125), (1.97, 1.125), (1.72, 1.125),
                          (1.32, 1.125), (.97, 1.125), (.62, 1.125), (0, 1.125)],
            lambda x, y, z: k.mix("718c1b", "ddcf3b", .47+.36*cos(7*x-3*y)+.21*sin(14*y)),
            seg=48, rough=.14)
    rng = k.rng
    for i in range(112):
        a, r = i*2.4+rng.uniform(-.07, .07), .157*i**.5
        green = rng.random() < .5
        color = k.mix("236917", "b0dd3e", rng.random()) if green else k.mix("e6c54a", "fff198", rng.random())
        k.ell("酱汁底 · 葱末" if green else "酱汁底 · 姜末",
              (r*cos(a), r*sin(a), rng.uniform(1.13, 1.17)),
              (rng.uniform(.14, .24), rng.uniform(.092, .16), rng.uniform(.063, .113)), color,
              7, 3, rot=(.35, rng.uniform(-.26, .26), 3*a), power=.42, rough=.26)


def _garnish(k, top):
    # 一小枝芫荽和两丝红椒，放在鸡腿旁，不遮前排斩口。
    def leaf(a, t):
        radius = sin(pi*t)**.67 * (.32+.25*t-.12*sin(7*pi*t)) if 0 < t < 1 else 0.
        y = radius*cos(a)
        z = .18*t + .065*sin(2*pi*t) + .42*y*y + .075*radius*sin(a)
        color = k.mix("16621a", "9ed326", .24+.26*t+.38*abs(y)+.14*cos(7*pi*t))
        return (1.55*t, y, z), color

    for x, y, turn, size in ((1., 1.56, .56, 1.09), (.87, 1.56, 2.41, .83),
                             (.98, 1.68, 1.46, 1.04), (1.2, .65, -.15, .93),
                             (1.06, .38, -2.08, .75)):
        with k.place((x, y, 0), rot=(0, 0, turn), scale=size):
            _loft(k, "芫荽叶", 8, [i/15 for i in range(16)], leaf, .35)
        _land(k, -1, top, .027)
    for x, y, angle in ((.81, 1.06, -.79), (1.21, 1.21, -.97)):
        with k.place((x, y, 0), rot=(.23, .09, angle), scale=(1, 1, .69)):
            k.tube("红椒丝", [(-1.33, -.18, .21), (-.74, .09, .24), (0, .14, .03),
                           (.74, .04, 0), (1.48, -.26, -.07)],
                   [.036, .108, .105, .091, .038], "e83209", sides=6, rough=.21)
        _land(k, -1, top, .026)


def poached_chicken(k: Kitchen):
    k.plate(25.4)
    with k.place((5.62, -4.55, 0)):
        _dip(k)

    # 左右腿肉带骨，胸脯肉在中间铺成弧面。依次给出中心、朝向，刀距、宽、厚和偏骨量。
    cuts = (
        (-4.59, 4.35, -106, (1.76, 3.72, 1.8, -.41)),
        (-5.18, 2.54, -101, (1.83, 4.04, 1.95, -.53)),
        (-5.73, .61, -93, (1.79, 4.56, 2.17, -.54)),
        (-5.84, -1.25, -89, (1.75, 4.82, 2.1, -.54)),
        (-5.54, -3.15, -84, (1.8, 4.33, 2.12, -.46)),
        (-4.87, -4.98, -78, (1.76, 3.44, 1.81, -.39)),
        (4.06, 5.03, -72, (1.88, 3.89, 1.84, .27)),
        (4.92, 3.13, -76, (1.87, 4.69, 2.06, .31)),
        (5.33, 1.04, -86, (1.94, 5.24, 2.23, .37)),
        (-.24, 6.15, -89, (1.8, 3.61, 2.11, 0)),
        (-.19, 4.15, -88, (1.87, 4.61, 2.46, 0)),
        (-.33, 2.07, -94, (1.94, 5.14, 2.79, 0)),
        (-.52, -.08, -94, (1.92, 5.12, 2.91, 0)),
        (-.68, -2.18, -93, (1.97, 5.15, 2.73, 0)),
        (-.75, -4.36, -92, (1.91, 4.57, 2.37, 0)),
        (-.71, -6.49, -89, (1.83, 3.93, 2.12, 0)),
        (1.26, 4.22, -82, (1.82, 4.11, 1.95, .25)),
        (1.67, 2.11, -86, (1.91, 4.45, 2.16, .38)),
        (1.61, -.1, -91, (1.93, 4.4, 2.02, .38)),
        (.15, -2.3, -96, (1.91, 3.65, 1.96, .31)),
    )
    top = _pile(k, cuts, _cut)
    with k.place((-3.64, -.05, 0), rot=(.17, .29, radians(-112))):
        _drumstick(k)
    _land(k, -1, top, .08)
    _garnish(k, top)
