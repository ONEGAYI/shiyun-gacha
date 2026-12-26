"""晨光双拼、鲜果燕麦酸奶杯。尺寸为厘米，器皿承托面为 z=0。"""

from math import atan2, cos, hypot, pi, sin, sqrt, tau
from random import Random


def _cob(k, rng, rows, length, radius, tip):
    # 局部 Z 是穗轴。将每粒的肩部展宽、根部收窄，沿圆周弯曲贴芯。
    n = 16
    pitch = length / rows

    def taper(t):
        return radius * (1 - .038 * (1 - t)**4 - tip * t**3 - .035 * t**12)

    def pith(x, y, z):
        r = hypot(x, y) / taper(z / length)
        fleck = .25 * sin(31*x + y) * sin(23*y)
        if r < .47:
            return k.mix("fff3cd", "dea95e", .32 + fleck + .18*cos(25*r))
        return k.mix("ffda8b", "ad5912", .42 + fleck + .37*cos(16*atan2(y, x)))

    profile = [(0, .025), (.23, .02), (.47, .023), (.65, .014), (.85, .004)]
    for t in (0, 1):
        section = [(taper(t)*r, t*length + (1-2*t)*z)
                   for r, z in ((.43, .016), (.46, .028), (.53, .011), (.64, .035), (.7, .12))]
        if t:
            profile.extend((.7*taper(j/rows), pitch*j) for j in range(2, rows, 2))
            profile.extend(reversed(section))
            profile.extend([(.61, length-.024), (.44, length-.02), (.23, length-.023),
                            (0, length-.017)])
        else:
            profile.extend(section)
    k.lathe("玉米芯", profile, pith, seg=48, rough=.72)

    for i in range(n):
        lane = i/n + rng.uniform(-.001, .001)
        shift = rng.uniform(-.04, .04)
        for j in range(rows):
            mid = j + .5 + shift + rng.uniform(-.018, .018)
            angle = tau*lane + .15*mid/rows
            high = rng.uniform(.976, 1.015)
            base = k.mix("ffb514", "ffe154", rng.random())
            if rng.random() < .08:
                base = "ffdf82"
            # 环截面在表皮处转平、近胚端略凹，不做整列同径珠子。
            rings = ((.59, 0), (.68, .77), (.87, 1), (.974, .91), (1, .66), (.991, 0))

            def grain(u, v):
                a = tau*u + pi/8
                r, span = rings[round(v*5)]
                s, c = sin(a), cos(a)
                h = mid + .508 * span * s * (1.48 - .48*abs(s))
                z = pitch*h
                if j == 0 and s < 0 and span:
                    z = max(.004, z - .06*abs(s))
                if j == rows-1 and s > 0 and span:
                    z = min(length-.005, z + .06*s)
                theta = angle + pi/n * span * c * (1.48 - .48*abs(c)) + .015*(h-mid)
                rad = taper(z/length) * r * high
                return rad*cos(theta), rad*sin(theta), z

            def gold(x, y, z):
                depth = hypot(x, y) / taper(z/length)
                shade = k.mix("be610c", base, (depth-.62)*3.0)
                return k.mix(shade, "fff3a4", (depth-.945)*5)

            k.grid("玉米粒", 8, 5, grain, gold, rough=.31)


def _yam(k, rng, length, radius, standing):
    # 每块薯肉与薯皮共用撕裂边界，细小纵皱接到内侧的琥珀色薄层。
    phase = rng.random()*tau

    def edge(a):
        return .17*sin(3*a+phase) + .1*cos(7*a) + .065*sin(13*a+phase) + .045*cos(19*a)

    def skin(a, t):
        girth = (.52 if standing else .075) + (.48 if standing else .925)*sin(t*pi/2)**.83
        r = radius * (girth + .046*sin(t*tau - .9)*t)
        r *= (1 + .033*sin(3*a + 2*t) + .032*cos(5*a-t)
              + .015*sin(14*a+4*t+phase) + .01*sin(31*a+6*sin(t*4)))
        r += .018*sin(50*t+3*cos(5*a))
        z = t*length + edge(a)*t**4
        return .16*sin(pi*t) + r*cos(a), r*sin(a), z

    def peel(x, y, z):
        a = atan2(y, x)
        v = (.43 + .14*cos(6*a+.9*z) + .18*sin(19*a+3*z)
             + .16*cos(22*a-6*z) + .12*sin(45*a+11*z))
        base = k.mix("612536", "ba5342", v)
        return k.mix(base, "e68844", (v-.62)*2.7)

    def rind(u, v):
        a = tau*u
        i = round(v*26)
        if not i:
            return 0, 0, 0
        x, y, z = skin(a, (i-1)/24 if i < 26 else 1)
        if i == 26:
            return x*.929, y*.929, z+.012
        return x, y, z

    k.grid("薯皮", 72, 26, rind, peel, rough=.66)

    def pulp(a, r):
        x, y, z = skin(a, 1)
        s, t = x*r, y*r
        fluff = (.12*sin(11*s+phase+sin(4*t))*cos(8*t+s) + .09*sin(6*s+3*t)
                 + .12*cos(7*t+2*s+phase) + .12*sin(4*s+5*t+phase+cos(6*s)))
        height = length + (z-length+.012)*r**2 + fluff*(1-r**5) + .24*(1-r**4)
        return .929*x*r, .929*y*r, height

    def orange(x, y, z):
        r = hypot(x, y)/radius
        fluff = .2*sin(14*x+3*y)*cos(12*y) + .16*cos(8*x-6*y) + .17*sin(z*21)
        base = k.mix("d85c04", "ffc13b", .67 + fluff - .28*r)
        return k.mix(base, "ffde74", (r-.79)*6)

    k.grid("蜜薯瓤", 72, 16, lambda u,v: pulp(tau*u, 1-v), orange, rough=.46)
    for _ in range(42):
        a, t = rng.uniform(0, tau), rng.uniform(.12, .93)
        size = rng.uniform(.012, .046)
        a = round(a*72/tau)*tau/72
        t = round(t*24)/24
        arc = [skin(a+q*size, t+.008*sin(q)) for q in (-2, -1, 0, 1, 2)]
        k.tube("皮眼", arc, [.003, size*.74, size, size*.7, .003],
               rng.choice(("69212b", "80302c", "ee9956")), sides=4, rough=.72)

    for _ in range(32):
        a, r = rng.uniform(0, tau), rng.uniform(.18, .91)
        x, y, z = pulp(a, r)
        dx, dy = .11*cos(a), .11*sin(a)
        k.tube("拉丝薯筋", [(x, y, z-.095), (x, y, z+.025),
                        (x+dx, y+dy, z+.14), (x+dx*1.66, y+dy*1.66, z+.16)],
               [.042, .037, .02, .005], rng.choice(("ffbc45", "ffcd65", "ea810e")), sides=4)


def corn_yam(k):
    """玉米红薯：横穗露出粒列，短穗与两半蜜薯展示断面。"""
    rng = Random(310)
    k.plate()
    with k.place(offset=(-5.4, -3.45, 2.3), rot=(0, pi/2, 1.14)):
        _cob(k, rng, 12, 9.38, 2.32, .16)
    with k.place(offset=(3, 3.75, 0), rot=(0, 0, .27)):
        _cob(k, rng, 8, 5.88, 2.36, .07)
    with k.place(offset=(-.47, -4.48, 0)):
        _yam(k, rng, 4.14, 2.14, True)
    with k.place(offset=(5.82, .94, .957), rot=(1.31, 0, -.22)):
        _yam(k, rng, 6.1, 2.23, False)


def _cup(k):
    # 直腹小圈足，束口下压一圈细瓜棱，釉色随厚度转青。
    profile = [(0, -6.32), (3.83, -6.32), (3.96, -6.56), (4.27, -6.56),
               (4.38, -6.4), (4.42, -6.05), (4.95, -5.95), (5.54, -5.73),
               (5.91, -5.31), (6.12, -4.89), (6.39, -3.2), (6.63, -1.68),
               (6.72, -.87), (6.73, -.56), (6.81, .32), (6.84, .5),
               (6.78, .61), (6.68, .66), (6.55, .62), (6.48, .48),
               (6.43, -.3), (6.02, -3.71), (5.62, -4.82), (4.69, -5.42), (0, -5.42)]

    def cup(u, v):
        i = round(v*(len(profile)-1))
        r, z = profile[i]
        if 7 <= i <= 12:
            r += .087*sin((i-6)*pi/7) * cos(24*tau*u)
        return r*cos(tau*u), r*sin(tau*u), z

    def glaze(x, y, z):
        return k.mix("80bcb6", "f8fff3", .84 + .1*z + .086*cos(24*atan2(y, x)))

    k.grid("青釉 · 杯", 120, len(profile)-1, cup, glaze, rough=.24)
    for r, z, width, color in ((6.697, .635, .045, "c69655"),
                               (6.79, .088, .055, "345768"),
                               (6.777, -.15, .027, "447780"),
                               (4.376, -6.31, .039, "416b73")):
        k.torus("杯弦纹", (0, 0, z), r, width, color, seg=72, sides=5, rough=.28)


def _cream(x, y):
    r = hypot(x, y)
    return (.185 + .12*(r/6.48)**10 + .08*sin(r*3.1-atan2(y, x))*min(r, 1)
            + .064*cos(1.6*x+y) + .034*sin(2.75*y))


def _strawberry(k, rng, half=False):
    # 从尖端至果蒂的肩线；每隔三圈在顶点压出一排籽窝，籽随法线倾斜。
    columns = 18 if half else 36
    seeds = {}
    for row in range(3, 22, 3):
        step = 6 if row in (3, 21) else 3
        for i in range((row//3)%2 + 1, columns, step):
            seeds[i, row] = rng.uniform(.039, .079)

    def berry(a, v, indent=0):
        t = pi*(v-.5)
        r = (1.43 + .51*sin(t))*cos(t)
        r *= 1 + .037*sin(3*a+v*5) + .015*cos(7*a+v)
        return ((r-indent)*cos(a), (r-indent)*sin(a), 1.96*sin(t)+.035*sin(a*2)*cos(t))

    def skin(u, v):
        indent = seeds.get((round(u*columns), round(v*24)), 0)
        return berry((pi if half else tau)*u, v, indent)

    def blush(x, y, z):
        blush = k.mix("bc102a", "fb4142", .52+.28*sin(13*x+3*y)*cos(7*z))
        return k.mix(blush, "ffb277", (z-1.34)*1.1)

    k.grid("草莓", columns, 24, skin, blush, wrap_u=not half, rough=.29)
    for (i, j), dent in seeds.items():
        a, v = i*tau/36, j/24
        r1 = hypot(*berry(a, v-.01)[:2])
        r2 = hypot(*berry(a, v+.01)[:2])
        tilt = atan2(r2-r1, berry(a, v+.01)[2]-berry(a, v-.01)[2])
        k.ell("草莓籽", berry(a, v, dent*.79), (.045, .049, .091),
              rng.choice(("ffc474", "f8df93", "ffd985")), seg=5, rings=3,
              rot=(0, tilt, a), rough=.44)

    if half:
        def cross(u, v):
            l, r = berry(pi, v)[0], berry(0, v)[0]
            return l+(r-l)*u, -.014*sin(u*pi)*sin(v*pi), berry(0, v)[2]

        def heart(x, y, z):
            r = abs(x) / (.13+.63*(z+2)/4)
            stripe = .21*cos(22*atan2(z-.56, abs(x)+.6))
            pink = k.mix("ffd2ad", "f32b38", .13+.28*r+stripe)
            return k.mix(pink, "fff2ce", 1.13-r+stripe)

        k.grid("草莓果心", 32, 24, cross, heart, wrap_u=False, rough=.36)
        for i in range(2, 23, 2):
            v = i/24
            for sign in (-1, 1):
                width = abs(berry(0 if sign > 0 else pi, v)[0])
                z = berry(0, v)[2]
                line = [(sign*width*t, -.011, z*(.76+.24*t)+.12*(1-t))
                        for t in (.28, .44, .69, .83, .95)]
                k.tube("草莓果脉", line, [.011, .022, .018, .013, .004], "ff9e88", sides=4)
        return

    for i in range(7):
        angle = i*tau/7 + rng.uniform(-.2, .2)
        length = rng.uniform(.88, 1.38)
        curl = rng.uniform(.25, .58)

        def leaf(u, v):
            span = .29*sin(u*pi)**.73
            x = length*u
            y = (2*v-1)*span
            z = 1.94 - .31*x*x + .13*sin(pi*u) + curl*u**4 + .18*abs(y)
            return x, y, z

        with k.place(rot=(0, 0, angle)):
            k.grid("果萼", 6, 4, leaf, lambda x,y,z: k.mix("4c8730", "9bb83b", .63*x),
                   wrap_u=False, rough=.52)
    k.tube("果柄", [(0, 0, 1.85), (.06, .04, 2.16), (.16, .05, 2.29)],
           [.13, .085, .06], "648134")


def _blueberry(k):
    # 花端形成凹窝与五裂宿萼，霜粉向果侧渐淡。
    profile = [(0, -.68), (.34, -.63), (.62, -.44), (.756, -.16), (.76, .14),
               (.662, .39), (.495, .558), (.31, .593), (.211, .565),
               (.214, .71), (.164, .58), (.12, .51), (0, .498)]

    def berry(u, v):
        i = round(v*12)
        r, z = profile[i]
        a = tau*u
        if i == 9:
            r += .061*cos(5*a)
            z += .088*cos(5*a)
        r *= 1 + .013*sin(5*a)
        return r*cos(a), r*sin(a), z

    def frost(x, y, z):
        if z > .46 and hypot(x, y) < .29:
            return "201838"
        return k.mix("1c1639", "737db1", .54 + .54*z + .12*sin(23*x+5*y))

    k.grid("蓝莓", 20, 12, berry, frost, rough=.44)


def _banana(k, rng):
    profile = [(0, -.31), (1.29, -.31), (1.47, -.255), (1.49, .23), (1.43, .302),
               (1.36, .32), (1.09, .32), (.82, .319), (.52, .331), (.29, .334), (0, .312)]
    phase = rng.uniform(0, tau)

    def slice_point(u, v):
        i = round(v*10)
        r, z = profile[i]
        a = tau*u
        if i >= 7:
            r *= 1 + .21*cos(3*a)
        else:
            r *= 1 + .041*cos(5*a+phase) + .018*sin(a*7)
        return r*cos(a), r*sin(a)*.955, z+.029*r*sin(3*a+phase)

    def flesh(x, y, z):
        a = atan2(y, x)
        r = hypot(x, y)
        if r > 1.29 or z < .22:
            return k.mix("e9b653", "ffe588", .35+z+.19*sin(16*a))
        vein = .11*sin(15*a) + .11*sin(19*a+3*r)
        return k.mix("d59346", "fff3ba", .36 + .91*r - .18*cos(3*a) + vein)

    k.grid("蕉片", 30, 10, slice_point, flesh, rough=.42)
    for i in range(3):
        a = i*tau/3
        for j in (-1, 1):
            t = a+j*.23
            r = rng.uniform(.28, .43)
            k.ell("香蕉籽心", (r*cos(t), r*sin(t), .33), (.108, .049, .024),
                  "bc743b", seg=6, rings=3, rot=(0, 0, t), rough=.52)


def _granola(k, rng, x, y, size):
    """每撮燕麦由烘烤碎块托住薄片；沿长轴压出浅槽。"""
    z = _cream(x, y)
    with k.place(offset=(x, y, z), scale=(size, size, size)):
        for j in range(7):
            a = rng.uniform(0, tau)
            r = .45*sqrt(rng.random()) if j else 0
            h = .22-r*.39
            s = rng.uniform(.165, .31) if j else .34
            k.ell("脆粒", (r*cos(a), r*sin(a), h), (s, .78*s, s),
                  rng.choice(("bc6529", "d6812f", "a55723", "e69d43")),
                  seg=7, rings=4, power=.69, rot=(a, .67, 2*a), rough=.71)
        for i in range(4):
            a = i*tau/4 + rng.uniform(-.32, .32)
            r = rng.uniform(.18, .32)
            with k.place(offset=(r*cos(a), r*sin(a), .36-r*.21),
                         rot=(rng.uniform(-.44, .44), .43, a+.47)):
                def flake(u, v):
                    b = tau*u
                    shape = (0, .92, 1, .72, 0)[round(v*4)]
                    x, y = .34*shape*cos(b), .188*shape*sin(b)
                    z = (.0, .015, .078, .085, .045)[round(v*4)] + .48*x*x
                    return x, y, z

                k.grid("燕麦片", 8, 4, flake,
                       lambda x,y,z: k.mix("cf8e47", "ffe2a1", .3+abs(y)*4), rough=.68)


def yogurt(k):
    """鲜果燕麦酸奶杯。留出可见的白色旋涡，用脆粒串起两侧鲜果。"""
    rng = Random(618)
    _cup(k)

    def swirl(u, v):
        r = 6.47*(1-v)
        x, y = r*cos(tau*u), r*sin(tau*u)
        return x, y, _cream(x, y)

    k.grid("酸奶", 72, 31, swirl, lambda x,y,z: k.mix("eee1d1", "fffefa", .49+z), rough=.28)

    with k.place(offset=(-3.47, 2.24, 1.53), rot=(.22, -.41, -.36)):
        _strawberry(k, rng)
    with k.place(offset=(-.47, 2.87, 1.38), rot=(.53, .58, .51), scale=(.91, .91, .91)):
        _strawberry(k, rng)
    with k.place(offset=(-2.21, -1.06, 1.14), rot=(-1.39, .11, .69)):
        _strawberry(k, rng, half=True)

    for x, y, angle in [(2.23, 3.87, .29), (3.68, 2.12, .59),
                        (4.23, .01, .15), (3.67, -2.05, -.31)]:
        with k.place(offset=(x, y, .72), rot=(.44, 0, angle)):
            _banana(k, rng)

    for x, y, s, turn in [(-4.83, -.18, .98, .23), (-4.03, -2.04, .9, -.29),
                          (-2.27, 4.65, .88, .66), (.66, .75, 1.15, -.69),
                          (.14, -.87, 1.02, .35), (1.56, -.64, .91, .18),
                          (2.35, -3.68, 1.07, -.61)]:
        with k.place(offset=(x, y, .17+.49*s), rot=(rng.uniform(.1, .89), turn, .26),
                     scale=(s, s, s)):
            _blueberry(k)

    for x, y, s in [(-3.82, -3.31, .89), (-2.71, -3.77, 1.13), (-2.24, -4.73, .91),
                    (-1.49, -3.44, .82), (-.96, -4.45, 1.14), (.26, -4.98, .86),
                    (.42, -3.73, 1.18), (1.46, -4.62, .77), (1.31, -2.42, .91),
                    (-.19, -2.51, .77), (2.16, 1.04, .82), (-.53, 4.95, 1.13),
                    (.51, 4.49, .93), (-4.53, 3.13, .73), (-5.25, 1.02, .85)]:
        _granola(k, rng, x, y, s)

    # 落在成撮燕麦周围的细碎烤粒，嵌入旋涡而非贴在同一平面。
    for _ in range(86):
        a = rng.uniform(-2.55, -1.2)
        r = rng.uniform(3.26, 5.58)
        x, y = r*cos(a), r*sin(a)
        s = rng.uniform(.074, .165)
        k.ell("烤燕麦碎", (x, y, _cream(x, y)+.1*s), (s*1.45, s, s*.87),
              rng.choice(("d08e3c", "e8b863", "f6d28f", "a45625")),
              seg=6, rings=3, rot=(.3, -.4, rng.uniform(0, tau)), power=.71, rough=.67)
