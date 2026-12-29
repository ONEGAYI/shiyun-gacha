"""晨笼里的两样面点。所有尺寸为厘米，Z 轴向上。"""

from math import atan2, cos, exp, hypot, pi, sin, sqrt, tau
from random import Random


def _opening(a, phase):
    # 收口随手劲略偏，皮的内壁与饭馅共用同一条边界。
    return 1.90 + .13*sin(3*a + phase) + .09*cos(2*a + phase) + .04*sin(6*a)


def _wrapper(k, folds, phase):
    # 皮铺在饭团上，先贴底，指腹收褶后只抻开少数几个褶尖。
    profile = (
        # 半径、高、褶幅、口沿变形权重
        (0, 0, 0, 0), (2.34, 0, .025, 0), (2.76, .06, .042, 0),
        (3., .27, .08, 0), (3.09, .66, .11, .02),
        (3.06, 1.14, .17, .03), (2.94, 1.63, .24, .05),
        (2.74, 2.08, .4, .08), (2.49, 2.55, .57, .10),
        (2.22, 3., .64, .13), (2.11, 3.49, .73, .17),
        (2.04, 3.96, .72, .24), (2., 4.35, .69, .4),
        (1.99, 4.72, .64, .67), (2.01, 4.96, .62, .92),
        (2.05, 5.09, .62, 1), (2., 5.143, .62, 1),
        (1.95, 5.09, .62, 1), (1.91, 4.96, .62, .92),
        (1.89, 4.72, .64, .67), (1.89, 4.35, .69, .4),
        (1.91, 3.96, .72, .24), (1.95, 3.49, .73, .17), (0, 3.3, 0, 0),
    )

    tones = {}

    def surface(u, v):
        r, z, width, lift = profile[round(v*(len(profile)-1))]
        if not r:
            tones[0, 0, z] = "b58e5f"
            return 0, 0, z
        a = tau*u
        tuck = folds*a + 1.13*sin(3*a + phase) + .52*cos(4*a - phase)
        tuck += .76*sin(2*a + .64*z + phase) + .28*z
        # 收窄一道折边，留下相邻一整片面皮。薄边的波浪与竖褶不完全对齐。
        ridge = (.5 + .5*cos(tuck))**1.92
        ridge *= .89 + .31*sin(5*a - phase) + .17*cos(2*a + z)
        a -= (.12*sin(tuck) + .25*ridge)*min(1, 3*width)/folds
        neck = min(1, max(0, z-2.8))
        r += neck*(_opening(a, phase)-1.9) + width*ridge
        r += (1-neck)*(.08*cos(3*a + phase) + .07*cos(5*a + .58*z)
                       + .063*min(1, z)*sin(15*a + 3*z)*cos(6*z - 7*a))
        z += lift*(.17*sin(3*a + phase) + .17*cos(5*a - phase)
                   + .12*cos(2*a + phase) + .16*sin(tuck + phase) + .08*cos(2*tuck + 1))
        x, y = r*cos(a), r*sin(a)
        # 薄皮透出酱色。贴饭的下腹斑驳，向上渐露白面。
        stain = .33 + .31*sin(x*4 + y*5 - z*2)*cos(5*z + 4*a)
        stain += .17*cos(y*8 + 4*z) + .14*sin(14*a + 3*z)
        belly = k.mix("985736", "ffdda9", stain)
        dry = (z-1.4)*.17 + .42*ridge + .15*sin(tuck)
        tones[x, y, z] = k.mix(belly, "fff6e2", dry + .28*lift)
        return x, y, z

    k.grid("荷叶薄皮", folds*13, len(profile)-1, surface, lambda *p: tones[p], rough=.28)


def _rice(k, rng, index, phase):
    # 酱汁将米粒粘在一片起伏的馅面上，外圈沿着收口打弯。
    def dome(x, y):
        r = hypot(x, y)/_opening(atan2(y, x), phase)
        return (5.42 - .10*(x*x + y*y) + .112*sin(3*x + y + phase)
                + .088*cos(4*y - x) + .066*sin(3*x - 3*y) - .34*r**8)

    def filling(u, v):
        a = tau*u
        radius = _opening(a, phase) - .047 + .045*sin(17*a + phase)
        r = radius*min(1., 15*v, (1-v)*1.5)
        x, y = r*cos(a), r*sin(a)
        z = 3.18 + (dome(x, y) - 3.18)*max(0., min(1., (15*v - 1)/4))
        return x, y, z

    def sauce(x, y, z):
        tint = .59 + .26*cos(12*x - 5*y) + .34*sin(16*y + 4*x)
        return k.mix("723115", "cb783e", tint)

    k.grid("油润糯米馅", 48, 15, filling, sauce, rough=.33)
    garnishes = (
        ((-.55, .57), (.72, -.18), (-1.16, -.48), (.22, -1.23), (1.05, .87)),
        ((.6, .42), (-.46, -.54), (-1.15, .65), (1.25, -.63), (-.1, 1.33)),
        ((-.42, -.26), (.83, .55), (-1.29, .53), (.67, -1.01), (-.36, 1.33)),
    )[index]
    for j, (x, y) in enumerate(garnishes):
        z = dome(x, y)
        bamboo = j in (1, 3)

        def dice(px, py, pz):
            if bamboo:
                return k.mix("b45612", "ffca70", .46 + 1.9*(pz-z))
            return k.mix("aa632d", "3f1a0a", .23 + (pz-z)*2.6 + (px-x)*.38)

        k.ell("笋丁" if bamboo else "香菇丁", (x, y, z+.035),
              (rng.uniform(.24, .34), .20, .182), dice, seg=9, rings=5, power=.39,
              rough=.28, rot=(-.27*y, .27*x, rng.uniform(-pi, pi)))

    count = 125
    for i in range(count):
        # 边缘贴着收口侧转，长轴沿开口的切线，米粒不穿过薄皮。
        a = i*pi*(3 - sqrt(5)) + rng.uniform(-.09, .09)
        edge = _opening(a, phase)
        radius = (edge - .17)*sqrt((i + .5)/count)
        x, y = radius*cos(a), radius*sin(a)
        if any(hypot(x-px, y-py) < .32 for px, py in garnishes):
            continue
        z = dome(x, y) + rng.uniform(-.05, .025)
        angle = rng.uniform(-pi, pi)
        if radius > edge - .4:
            dr = (_opening(a+.1, phase) - _opening(a-.1, phase))/.2
            angle = a + atan2(edge, dr) + .065*angle
        tilt = .24*(x*cos(angle) + y*sin(angle))
        base = k.mix("a44a19", "e7954b", rng.random())

        def grain(px, py, pz):
            h = pz - z + .24*(x*(px-x) + y*(py-y))
            syrup = k.mix("79310d", base, .75 + 2.6*h)
            return k.mix(syrup, "fff2cc", 6.8*h + .73*(px-x) - .42)

        k.ell("酱油糯米", (x, y, z), (rng.uniform(.24, .32), .14, .103),
              grain, seg=8, rings=4, rot=(0, tilt, angle), rough=.32, power=.85)


def shaomai(k):
    """三枚薄皮烧卖，糯米馅中嵌入香菇和笋丁。"""
    k.plate()
    rng = Random(183)
    for i, (x, y, turn, size, height, folds) in enumerate((
        (-3.45, 2.55, .8, 1.01, .93, 10),
        (3.78, 1.62, -1.65, .98, 1.01, 9),
        (-.44, -4.09, .2, 1.035, .91, 11),
    )):
        with k.place(offset=(x, y, 0), rot=(0, 0, turn), scale=(size, size, height)):
            _wrapper(k, folds, turn)
            _rice(k, rng, i, turn)


def _roll(k, rng, hand, seed):
    # 面层从左端拢起，中间捏住向反方向拧，收尾折回底下。层间共用鼓实的卷芯。
    layers = 14
    # 一层面带从油缝到另一条油缝的截面：横向位置、离最鼓处的深度。
    section = ((0., 1.), (.075, .48), (.21, .15), (.46, 0.),
               (.72, .04), (.88, .2), (.96, .56))
    n = len(section)
    steps = 40
    tones = {}

    def fold(row, layer, edge):
        s = 2*row/steps - 1
        f, dip = section[edge]
        a = tau*(layer + f)/layers
        a += .12*sin(3*a + seed + 1.7*s) + .044*cos(7*a + 2*s)
        a += hand*(1.26*s + .19*sin(4*s + seed)) + .16*sin(5*s + seed + 2*a)
        r = sqrt(1 - s*s)*(1 + .29*s*s)
        pinch = exp(-((s - .14*cos(a) + .055*sin(seed))/.22)**2)
        # 侧褶鞍形起伏，个别面层折入夹缝。底面蒸平，不把凹槽刻到盘内。
        relief = min(1., max(0., 3.2 + 3.7*sin(a)), 5*(1 - abs(s)))
        pleat = (.104 + .072*cos(layer*4.3 + seed + 4*s))*dip*relief
        radius = r*(1 - pleat + .041*sin(3*a + 2*s + seed) + .031*cos(7*a - 4*s))
        # 沿弧线把两头弯到盘底，一端略向后掖。
        bend = 1.26*s
        arc = 3.53 + 2.75*radius*sin(a)
        arc -= 1.35*r*pinch*(.55 + .45*sin(a))
        x = .83*arc*sin(bend)
        y = 3.22*radius*cos(a)*(1 - .21*pinch) + .16*s
        z = max(0., arc*cos(bend) - 1.035 + .13*r*cos(5*s + seed))
        # 顶部扭向对边，末端偏离中线。
        spin = hand*(z - 2.2)*(.28 + .08*sin(seed))
        return x*cos(spin) - y*sin(spin), x*sin(spin) + y*cos(spin), z

    def surface(u, v):
        layer, edge = divmod(round(u*layers*n), n)
        row = round(v*steps)
        p = fold(row, layer, edge)
        x, y, z = p
        oil = section[edge][1]
        bread = .88 + .1*sin(x*4 + z*2) + .08*cos(y*3 - z)
        fleck = max(0., sin(x*7 + z*3) * cos(y*6 - x + seed))
        seam = k.mix("e7c878", "7f9236", fleck)
        tones[p] = k.mix(seam, "fffef9", bread - .56*oil*oil)
        return p

    k.grid("发面卷", layers*n, steps, surface, lambda *p: tones[p], rough=.57)

    for layer in range(layers):
        for row in sorted(rng.sample(range(6, steps-5), rng.randrange(4, 7))):
            x, y, z = fold(row, layer, rng.choice((1, 2, 3, 5, 6)))
            if z < 1.25:
                continue
            green = rng.choice(("4c8423", "6d9c24", "99b335", "376c28", "779c26"))
            slope = atan2(hypot(x, y), z - 2.25)
            k.ell("葱花", (x, y, z), (rng.uniform(.13, .22), rng.uniform(.17, .29), .065),
                  green, seg=8, rings=4, power=.4, rough=.42,
                  rot=(rng.uniform(-.28, .28), slope, atan2(y, x) + rng.uniform(-.32, .32)))


def huajuan(k):
    """葱油花卷。两端外翻、略错开，沿手扭的面层夹入碎葱。"""
    k.plate()
    rng = Random(290)
    for x, y, angle, size, height, hand, seed in (
        (-3.89, 2.23, .5, .95, .98, 1, .82),
        (3.82, 2.18, -.92, .96, 1.03, -1, 4.14),
        (-.24, -4.24, 2.0, .98, 1.08, 1, 2.3),
    ):
        with k.place(offset=(x, y, 0), rot=(0, 0, angle), scale=(size, size, height)):
            _roll(k, rng, hand, seed)
