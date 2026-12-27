"""晨笼里的两样面点。所有尺寸为厘米，Z 轴向上。"""

from math import atan2, cos, hypot, pi, sin, sqrt, tau
from random import Random


def _wrapper(k, folds, phase):
    # 从饼底到荷叶尖，再沿薄皮内侧回到饭馅。越接近收口，褶谷越深。
    profile = (
        # 半径、高、褶幅、边缘起伏
        (0, 0, 0, 0), (2.08, 0, .03, 0), (2.51, .05, .05, 0),
        (2.84, .28, .08, .02), (3.08, .72, .1, .04),
        (3.23, 1.29, .09, .05), (3.24, 1.87, .11, .06),
        (3.13, 2.39, .16, .05), (2.92, 2.86, .19, .08),
        (2.61, 3.26, .22, .09), (2.29, 3.62, .26, .11),
        (2.19, 3.97, .23, .12), (2.19, 4.17, .24, .14),
        (2.3, 4.43, .25, .2), (2.47, 4.71, .31, .32),
        (2.69, 4.87, .36, .43), (2.77, 4.95, .37, .49),
        (2.78, 5.02, .37, .51), (2.73, 5.06, .37, .51),
        (2.65, 5.02, .36, .48), (2.51, 4.92, .33, .39),
        (2.26, 4.7, .28, .27), (2.04, 4.36, .24, .19),
        (1.94, 4.07, .22, .12), (2.04, 3.72, .19, .09),
        (2.32, 3.31, .16, .08), (0, 3.2, 0, 0),
    )

    def fold(a, z):
        return (folds * a + .67 * sin(3*a + phase) + .45 * cos(5*a)
                + .37*z + .68 * sin(2*a - z))

    def surface(u, v):
        r, z, width, lift = profile[round(v * (len(profile)-1))]
        a = tau * u
        t = fold(a, z)
        # 一侧的皮向相邻褶内掖，边缘同时翻高，避免一圈等幅锯齿。
        r += width * (cos(t) - .23*cos(2*t + 1) + .37*sin(4*a + phase))
        r += width * (.22*sin(2*t + z) + .11*cos(4*t - z))
        r *= 1 + .024*sin(3*a - .5*z + phase) + .013*cos(6*a + z)
        z += lift * (.67*sin(t + .8) + .44*cos(3*a - phase) + .22*sin(5*a + phase))
        return r*cos(a), r*sin(a), z

    def skin(x, y, z):
        a = atan2(y, x)
        shadow = cos(fold(a, z))
        # 湿皮透出酱色，干一点的薄边偏乳白。
        stain = .54 + .14*sin(x*6 + y*4 - z*3) + .1*cos(y*9 + z*5) + .27*shadow
        belly = k.mix("c98d57", "ffe7ae", stain)
        return k.mix(belly, "fff2ca", (z-3.6)*.64 + .13*shadow)

    k.grid("荷叶薄皮", folds*10, len(profile)-1, surface, skin, rough=.44)


def _rice(k, rng, index):
    # 颗粒下面有连续的饭团。颗粒沿顶面切平面排开，不做水平的圆形盖子。
    def dome(x, y):
        return 5.44 - .177*(x*x + y*y) + .064*sin(3*x + y) + .044*cos(4*y - x)

    def filling(u, v):
        r = (1.85 + .047*sin(tau*u*7) + .04*cos(tau*u*3)) * min(1, (1-v)*1.3)
        r *= .8 + .2*min(v*5, 1)
        x, y = r*cos(tau*u), r*sin(tau*u)
        return x, y, dome(x, y) - .08 - 1.65*max(0, 1-v*5)

    k.grid("油润糯米馅", 32, 10, filling, "86401c", rough=.4)
    garnishes = (
        ((-.55, .57), (.72, -.18), (-1.16, -.48), (.22, -1.34), (1.05, .93)),
        ((.6, .42), (-.46, -.54), (-1.35, .65), (1.35, -.63), (-.1, 1.33)),
        ((-.42, -.26), (.83, .55), (-1.29, .53), (.67, -1.01), (-.36, 1.33)),
    )[index]
    for j, (x, y) in enumerate(garnishes):
        z = dome(x, y)
        if j == 0 or (j == 4 and index == 1):
            def pea(px, py, pz):
                return k.mix("467b24", "b4d54e", .44 + (pz-z)*1.32)
            k.ell("豌豆", (x, y, z+.06), (.345, .33, .32), pea, seg=13, rings=7, rough=.35)
        else:
            def dice(px, py, pz):
                if j == 3:
                    return k.mix("c75514", "ffae43", .3 + 1.8*(pz-z))
                return k.mix("ac652e", "472010", .28 + (pz-z)*2.25 + (px-x)*.38)
            k.ell("胡萝卜丁" if j == 3 else "香菇丁", (x, y, z+.04),
                  (.32, .24, .21), dice, seg=10, rings=6, power=.44, rough=.36,
                  rot=(-.32*y, .32*x, rng.uniform(-pi, pi)))

    for j in range(110):
        # 顶上用带少量扰动的黄金角散布，外缘另压一圈侧向的米粒。
        if j < 85:
            radius = 1.89 * sqrt((j+.5)/85)
            a = j * pi*(3-sqrt(5)) + rng.uniform(-.06, .06)
        else:
            a = (j + rng.uniform(-.21, .21))*tau/25
            radius = rng.uniform(1.86, 1.95)
        x, y = radius*cos(a), radius*sin(a)
        if any(hypot(x-px, y-py) < .36 for px, py in garnishes):
            continue
        z = dome(x, y) + rng.uniform(-.048, .045)
        angle = rng.uniform(-pi, pi) if radius < 1.68 else a + pi/2 + rng.uniform(-.53, .53)
        tilt = .37*(x*cos(angle) + y*sin(angle))
        if j >= 85:
            z -= rng.uniform(.22, .32)
        base = k.mix("a04a18", "ea9b43", rng.random())

        def grain(px, py, pz):
            h = pz - z + .37*(x*(px-x) + y*(py-y))
            return k.mix("743413", base, .73 + 2.3*h)

        k.ell("酱油糯米", (x, y, z), (rng.uniform(.222, .303), .157, .142),
              grain, seg=8, rings=5, rot=(0, tilt, angle), rough=.32, power=.82)


def shaomai(k):
    """三枚薄皮烧卖，油饭顶上嵌入香菇、豌豆和胡萝卜。"""
    k.plate()
    rng = Random(183)
    for i, (x, y, turn, size, height, folds) in enumerate((
        (-3.28, 2.54, .8, 1.01, .98, 10),
        (3.76, 1.46, -1.65, .96, 1.03, 11),
        (-.52, -3.93, .2, 1.035, 1, 10),
    )):
        with k.place(offset=(x, y, 0), rot=(0, 0, turn), scale=(size, size, height)):
            _wrapper(k, folds, turn)
            _rice(k, rng, i)


def _tie(k, twist):
    # 蒸涨后面结压在收腰处，外侧两条软棱斜向交错。
    def loop(u, v):
        a, b = v*tau, -u*tau
        width = .65 - .33*cos(a)
        x = cos(b)*width - .9*sin(a) + .16*cos(2*a + twist)
        puff = sin(b)*(.32 + .12*cos(2*a)) + .09*cos(5*b + a)
        y = (2.63 + puff)*sin(a)
        z = (1.83 + .27*puff)*(1+cos(a)) + .09*sin(2*a) + .12
        return x, y, z

    def dough(x, y, z):
        t = .74 + .18*sin(x*6+2*y) + .08*cos(y+3*z)
        return k.mix("ce9d5e", "fff7dd", t)

    k.grid("面结", 22, 38, loop, dough, wrap_v=True, rough=.56)


def _roll(k, rng, twist, end):
    # 整张发面带绕约三圈；中间一筷压下去，左右两个切面朝上绽开。
    turns = 3.12
    pitch = .87

    def spiral(t, s, d):
        # t：卷绕圈数；s：面带横向；d：厚度方向，以层间距为单位。
        a = end + tau*(t-turns) + twist*s + .06*sin(5*t + 2*s)
        r = .28 + pitch*(t + d*min(1, .48 + 2*t))
        r *= 1 + .027*sin(3*a + 1.1*s) + .014*cos(5*a - 2*s)
        y, z = r*sin(a), r*cos(a)
        spread = abs(s)
        pinch = 1 - (1-spread)**2
        x = s*(2.39 - .5*z - .06*z*z - .035*y*y) - .165*y
        y = y*(.83 + .1*pinch) + s*(.54+.25*z)
        z = (z + 2.98)*(.54 + .27*pinch) + .91*spread**5
        z += .17*sin(2*y + x) + .13*cos(x*3 + .4*y)
        return x, y, max(0, z)

    # 外层去、里层回，两端保留发酵后圆润的切口，层与层之间压出油缝。
    outer = ((0, .54), (.17, .64), (.31, .74), (.42, .6), (.47, .38), (.56, .54),
             (.7, .71), (.8, .59),
             (.86, .445), (.92, .36), (.976, .2), (1, 0))
    section = ([(-s, d) for s, d in outer[:0:-1]] + list(outer)
               + [(s, -d) for s, d in outer[-2::-1]]
               + [(-s, -d) for s, d in outer[1:-1]])
    verts, faces, tones = [], [], {}
    n = len(section)
    steps = 112
    for j in range(steps+1):
        t = turns*j/steps
        tip = min(1, .44 + j*.24, .42 + .27*(steps-j))
        for i, (s, d) in enumerate(section):
            p = spiral(t, s, d*tip)
            verts.append(p)
            lip = min(1, max(0, (abs(s)-.82)*6))
            light = .79 + .11*cos(4*t - 1.5*s) + .08*sin(9*t+4*s)
            if t < turns-1 or d < 0:
                light = light*lip + .05*(1-lip)
            tones[p] = k.mix("c3904d", "fff7df", light + .28*lip)
            if j:
                a = j*n + i
                b = j*n + (i+1)%n
                faces.append((a-n, b-n, b, a))
    # 卷芯和面尾的端面；两端朝向相反。
    for row in (0, steps*n):
        for i in range(n//2):
            face = (row+i, row+i+1, row+(n-i-1)%n, row+(n-i)%n)
            faces.append(face if row else face[::-1])
    k.mesh("发面卷", verts, faces, lambda x, y, z: tones[x,y,z], rough=.61)

    _tie(k, twist)
    for side in (-1, 1):
        # 把葱末压进切口和腰褶，位置跟随面带的扭转与鼓胀。
        rows = sorted(rng.sample(range(10, 77), 16))
        waist = rng.sample(range(88, 104), 3)
        for row in rows + waist:
            t = row*turns/steps
            s, d = (.47, .38) if row in waist else rng.choice(((.92, .36), (.976, .2)))
            x, y, z = spiral(t, s*side, d)
            a = end + tau*(t-turns) + twist*side
            color = rng.choice(("427532", "619430", "82a638", "346536", "739530"))
            k.ell("葱花", (x, y, z), (.125, rng.uniform(.137, .236), .132),
                  color, seg=8, rings=4, power=.52, rough=.42,
                  rot=(-a + rng.uniform(-.58, .58), -.54*side, rng.uniform(-.46, .46)))


def huajuan(k):
    """葱油花卷。两个侧卷露出切面，腰部向内收紧。"""
    k.plate()
    rng = Random(290)
    for x, y, angle, size, height, twist, end in (
        (-3.62, 2.02, .91, .94, 1.04, .55, 3.55),
        (3.62, 1.92, -.75, .95, .95, .43, 3.73),
        (-.1, -4.1, -.55, 1, 1, -.44, 3.42),
    ):
        with k.place(offset=(x, y, 0), rot=(0, 0, angle), scale=(size, size, height)):
            _roll(k, rng, twist, end)
