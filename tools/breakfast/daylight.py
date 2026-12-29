"""晨光双拼、鲜果燕麦酸奶杯。尺寸为厘米，器皿承托面为 z=0。"""

from math import atan2, cos, exp, hypot, pi, sin, tau
from random import Random


def _cob(k, rng, rows, length, radius, tip):
    # 局部 Z 是穗轴。相邻粒共用列界；两列一组略有错位，沿轴同向偏转。
    lanes = 14
    pitch = length/rows
    cuts = [i + rng.uniform(-.068, .068) for i in range(lanes)]
    cuts.append(cuts[0]+lanes)

    def taper(t):
        return radius * (1 - .045*(1-t)**5 - tip*t**3 - .032*t**12)

    # 掰开的芯是浅象牙色的纤维面，越接近粒根，茬口越深、越参差。
    section = [(0, 0), (.14, .005), (.23, .008), (.29, .036), (.35, .013),
               (.42, .052), (.49, .024), (.54, .064), (.603, .15)]
    profile = section + [(.603, length*t) for t in (.22, .52, .81)]
    profile.extend((r, length-z-.07) for r, z in reversed(section))

    def core(u, v):
        a = tau*u
        r, z = profile[round(v*(len(profile)-1))]
        r *= 1 + .027*cos(lanes*a) + .018*sin(5*a)
        z += max(0., r-.21)*(.27*sin(23*a+43*r)*cos(10*a-17*r) + .17*cos(8*a-24*r))
        d = r*taper(z/length)
        return d*cos(a), d*sin(a), max(0, z)

    def pith(x, y, z):
        r = hypot(x, y)/taper(z/length)
        fleck = .25*sin(27*x+y)*sin(23*y) + .14*cos(lanes*atan2(y, x))
        pale = k.mix("fffde3", "e4c477", .23+fleck)
        return k.mix(pale, "e7b669", (r-.34)*2.6+fleck)

    k.grid("玉米芯", lanes*4, len(profile)-1, core, pith, rough=.73)

    # 以扁长的圆角楔形挤满一列。粒冠中间有的微凸、有的浅陷，粒根收紧扎进穗芯。
    rings = ((.51, 0), (.68, .86), (.945, 1), (.983, .944), (1, .66), (1.015, 0))
    for i in range(lanes):
        phase = i*pi + .66*sin(2*i)
        shift = .13*cos(phase) + rng.uniform(-.1, .1)
        bounds = [rng.uniform(.01, .12)]
        for j in range(1, rows):
            offset = shift + .12*sin(.68*j+phase) + rng.uniform(-.088, .088)
            bounds.append((j+offset)*pitch)
        bounds.append(length+rng.uniform(-.19, .14))
        for j, (lo, hi) in enumerate(zip(bounds, bounds[1:])):
            high = rng.uniform(.986, 1.012)
            lean = .053*sin(.72*j+phase)
            dent = rng.uniform(.002, .022)
            base = k.mix("ffbc09", "ffdc28", rng.random())
            if rng.random() < .06:
                base = "ffe260"

            def grain(u, v):
                a = tau*u + pi/8
                i_ring = round(v*5)
                r, span = rings[i_ring]
                c, s = cos(a), sin(a)
                x = span*c*(1.53-.5*abs(c))
                y = span*s*(1.54-.51*abs(s))
                z = lo + (hi-lo)*(.5+.5*y+lean*x*(1-abs(y)))
                t = z/length
                lane = cuts[i] + (cuts[i+1]-cuts[i])*(.5+.5*x)
                theta = tau*lane/lanes + .134*t + .023*sin(4*t+tau*lane/lanes)
                rad = taper(t)*high*(r+.008*x-.005*y-(dent if i_ring == 5 else 0))
                return rad*cos(theta), rad*sin(theta), z

            def gold(x, y, z):
                depth = hypot(x, y)/taper(z/length)/high
                root = k.mix("fff3cf", base, (depth-.625)*3.1)
                return k.mix(root, "fff999", (depth-.963)*4.3)

            k.grid("玉米粒", 8, 5, grain, gold, rough=rng.uniform(.29, .39))


def _yam(k, rng, length, radius, standing):
    phase = rng.random()*tau
    split = -1.52 if standing else 1.24
    steps = 64

    def break_line(a):
        return (.18*sin(3*a+phase) + .12*cos(7*a) + .062*sin(13*a+phase)
                + .05*cos(21*a) + .027*sin(27*a))

    def shoulder(a):
        # 一侧有宽豁口，另一侧薄皮只裂开一道缝。沿同一条边翻皮、露瓤。
        d = a-split
        missing = (.11 + 1.48*exp(8*(cos(d)-1)) + 1.06*exp(56*(cos(d-1.01)-1))
                   + .62*exp(18*(cos(d+2.12)-1)) - .32*exp(61*(cos(d+.15)-1)))
        return 1 - missing*(1+.14*sin(15*a+phase)+.08*cos(24*a))/length

    def shape(a, t, lip=0):
        base = .5 if standing else .067
        girth = base + (1-base)*sin(t*pi/2)**.8
        r = radius * (girth + .065*sin(t*tau-1)*t)
        r *= (1 + .053*sin(3*a + 2*t) + .03*cos(5*a-t)
              + .013*sin(16*a+3*t+phase) + .008*sin(27*a+sin(t*7)))
        r += .019*sin(37*t+3*cos(5*a)) + lip
        return .25*sin(pi*t)+r*cos(a), r*sin(a), t*length + break_line(a)*t*t

    def peel(x, y, z):
        a = atan2(y, x)
        wrinkle = (.15*sin(19*a+z) + .09*cos(22*a-3*z) + .092*sin(45*a+11*z))
        v = .46+.22*cos(5*a+.87*z)+.07*sin(8*z)+wrinkle
        base = k.mix("712e2d", "bc6543", v)
        return k.mix(base, "f6ad5e", (v-.74)*2.8)

    def rim(a):
        return shape(a, shoulder(a), -.042)

    def rind(u, v):
        a = tau*u
        i = round(v*20)
        if not i:
            return 0, 0, 0
        if i == 20:
            return rim(a)
        lip = (.027+.041*sin(9*a)**2) if i == 19 else 0
        return shape(a, shoulder(a)*(i-1)/18, lip)

    k.grid("薯皮", steps, 20, rind, peel, rough=.62)

    def pulp(a, r):
        x, y, edge = shape(a, 1, -.038)
        x, y = x*r, y*r
        # 手掰断面的大块绵瓤有顺着断裂线的低谷，边缘才是较细的粉屑。
        fissure = x+.34*sin(2*y+phase)-.28*y+.091*cos(8*y)
        grain = sin(27*x + 7*cos(8*y+phase))*cos(15*y+sin(4*x))
        fluff = (.15*sin(2.6*x+phase)*cos(2*y+x) - .27*exp(-34*fissure**2)
                 + .066*sin(8*y+4*sin(3*x+phase))*cos(5*x+sin(y)) + .054*grain)
        z = length + (edge-length)*r**3 + (.32+fluff)*(1-r**6)
        return x, y, z

    def flesh(u, v):
        a = tau*u
        i = round(v*21)
        if i >= 5:
            return pulp(a, (21-i)/16)
        t = shoulder(a)
        return shape(a, t+(1-t)*i/5, -.042+.04*sin(i*pi/5))

    def orange(x, y, z):
        r, a = hypot(x, y)/radius, atan2(y, x)
        fibers = .14*cos(39*a+3*z) + .12*sin(19*a+z)
        fluff = .137*sin(14*x+3*y)*cos(12*y) + .116*cos(8*x-6*y) + .09*sin(z*21)
        base = k.mix("f36b04", "ffca58", .68+fluff+.25*(z-length)-.3*r)
        return k.mix(base, "ffd778", (r-.86)*1.32+fibers)

    k.grid("蜜薯瓤", steps, 21, flesh, orange, rough=.56)
    for _ in range(23):
        a, t = rng.randrange(steps)*tau/steps, rng.randrange(3, 18)/18
        size = rng.uniform(.017, .056)
        arc = [shape(a+q*size, t*shoulder(a)+.008*sin(q)) for q in (-2, -1, 0, 1, 2)]
        k.tube("皮眼", arc, [.004, size*.74, size, size*.7, .004],
               rng.choice(("622628", "7a3832", "e5954c")), sides=4, rough=.7)

    for _ in range(21):
        a, r = rng.randrange(steps)*tau/steps, rng.randrange(4, 16)/16
        x, y, z = pulp(a, r)
        size = rng.uniform(.07, .21)
        dx, dy = size*cos(phase+.48*x), size*sin(phase+.48*x)
        k.tube("拉丝薯筋", [(x, y, z-.066), (x, y, z+.018),
                        (x+dx, y+dy, z+.094), (x+dx*1.67, y+dy*1.67, z+.11)],
               [.032, .036, .018, .004], rng.choice(("ffbc45", "ffe286", "f7a833")), sides=4)


def corn_yam(k):
    """玉米红薯：横穗露出粒列，短穗与两半蜜薯展示断面。"""
    rng = Random(310)
    k.plate()
    with k.place(offset=(-5.8, -3.5, 2.4734), rot=(0, pi/2+.036, 1.075)):
        _cob(k, rng, 15, 9.38, 2.32, .14)
    with k.place(offset=(2.91, 3.65, 0), rot=(0, 0, .27)):
        _cob(k, rng, 10, 5.82, 2.36, .065)
    with k.place(offset=(-.54, -4.32, 0)):
        _yam(k, rng, 4.16, 2.23, True)
    with k.place(offset=(5.58, .97, .9458), rot=(1.29, 0, -.18)):
        _yam(k, rng, 6.23, 2.28, False)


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
    # 勺背抹过稠酸奶，前沿是弧形软峰，紧接着留下一道浅匙痕。
    r = hypot(x, y)/6.47
    sweep = y+.26*x-.107*x*x+.24
    lip = .44*exp(-3.2*sweep*sweep) - .103*exp(-1.6*(sweep+.91)**2)
    curl = .34*exp(-3.4*(x-2.18+.29*y*y)**2-.12*y*y)
    return (.13+.17*r**9 + (lip+curl+.098*sin(1.04*x-y)+.056*cos(1.84*y+x))*(1-r*r))


def _strawberry(k, rng, half=False):
    # 从果尖到内收的蒂窝，错开籽窝。剖开的半颗留出完整的红色外缘。
    columns = 18 if half else 36
    seeds = {}
    for j in range(3, 22, 3):
        step = 6 if j in (3, 21) else 3
        for i in range(j//3 % 2+1, columns, step):
            seeds[i, j] = rng.uniform(.047, .082)
        if half and 3 < j < 21:
            seeds[0, j] = seeds[columns, j] = .031

    def berry(a, v, indent=0):
        t = pi*(v-.5)
        h = sin(t)
        r = (1.33+.41*h-.08*h*h)*cos(t)
        r *= 1 + .041*sin(3*a+v*5) + .022*cos(7*a+v)
        # 完整果蒂下陷；切开的那面沿 Z 单调收口，避免凹窝把切面上缘翻回去。
        hollow = .16*max(0., h)**9 if half else .21*max(0., h)**18
        z = 1.83*h - hollow + .055*sin(a*2)*cos(t)
        return (r-indent)*cos(a), (r-indent)*sin(a), z

    def skin(u, v):
        dent = seeds.get((round(u*columns), round(v*24)), 0)
        return berry((pi if half else tau)*u, v, dent)

    def blush(x, y, z):
        tone = .62+.17*sin(11*x+4*y)*cos(8*z)+.19*sin(3*y-2*z)
        red = k.mix("ad081e", "ff372b", tone)
        return k.mix(red, "ffa057", (z-1.14)*.89)

    k.grid("草莓", columns, 24, skin, blush, wrap_u=not half, rough=.32)
    for (i, j), dent in seeds.items():
        a, v = i*tau/36, j/24
        r1 = hypot(*berry(a, v-.01)[:2])
        r2 = hypot(*berry(a, v+.01)[:2])
        tilt = atan2(r2-r1, berry(a, v+.01)[2]-berry(a, v-.01)[2])
        k.ell("草莓籽", berry(a, v, dent*.7), (.049, .047, .083),
              rng.choice(("ffc56d", "ffe4ab", "ffd683")), seg=5, rings=3,
              rot=(0, tilt, a), rough=.47)

    if half:
        def cross(u, v):
            l, r = skin(1, v)[0], skin(0, v)[0]
            return l+(r-l)*u, -.021*sin(u*pi)*sin(v*pi), berry(0, v)[2]

        def heart(x, y, z):
            # 果脉长在切面颜色里，贴着收尖的白心向红色表皮放射，不悬起细管投黑影。
            d = abs(x-.047*sin(3*z))
            angle = atan2(z-.53, d+.41)
            ray = .22*sin(36*angle+1.8*cos(4*angle)+2*x)
            pink = k.mix("ffb494", "ec1420", .17+.77*d-.085*z+ray)
            slit = exp(-93*d*d-1.8*(z-.32)**2)
            t = (z+1.83)/3.5
            core = .89*t**.71 * (1-t**4)**.35
            halo = exp(-23*(core-d)**2)
            pale = k.mix(pink, "fff0d9", halo*.71+max(0., z-1)*1.01+.34*ray)
            return k.mix(pale, "d7351b", .78*slit)

        k.grid("草莓果心", 32, 24, cross, heart, wrap_u=False, rough=.36)
        return

    for i in range(6):
        angle = i*tau/6 + rng.uniform(-.18, .18)
        length = rng.uniform(.89, 1.31)
        curl = rng.uniform(.08, .35)

        def leaf(u, v):
            x = length*u
            y = (2*v-1)*.242*sin(u*pi)**.79*(1+.19*sin(8*pi*u))
            z = 1.61 + .24*sin(pi*u) - .35*x*x*u + curl*u**4 + .33*abs(y)
            return x, y, z

        with k.place(rot=(0, 0, angle)):
            k.grid("果萼", 9, 4, leaf, lambda x,y,z: k.mix("346127", "93af36", .61*x+.67*abs(y)),
                   wrap_u=False, rough=.55)
    k.tube("果柄", [(0, 0, 1.59), (.03, .06, 1.81), (.11, .06, 1.94)],
           [.116, .076, .049], "61752c")


def _blueberry(k, phase):
    # 五裂宿萼收向花端的暗窝；偏灰的霜斑有擦落处，露出蓝黑果皮。
    profile = [(0, -.67), (.34, -.63), (.62, -.43), (.76, -.15), (.75, .17),
               (.66, .39), (.49, .555), (.329, .61), (.256, .569),
               (.232, .654), (.174, .516), (0, .466)]

    def berry(u, v):
        i = round(v*(len(profile)-1))
        r, z = profile[i]
        a = tau*u
        if i == 9:
            r += .06*cos(5*a)
            z += .055*cos(5*a)
        r *= 1+.018*sin(5*a)+.02*cos(3*a+phase)
        return r*cos(a), r*sin(a), z

    def frost(x, y, z):
        if z > .46 and hypot(x, y) < .23:
            return "17152a"
        powder = (.48 + .28*z + .23*sin(6*x+3*y+phase) + .16*cos(8*y+3*z)
                  + .208*sin(24*x+17*y+phase))
        return k.mix("101329", "929fbf", powder)

    k.grid("蓝莓", 20, len(profile)-1, berry, frost, rough=.58)


def _banana(k, rng):
    profile = [(0, -.18), (1.18, -.18), (1.34, -.14), (1.36, .136), (1.29, .168),
               (1.21, .177), (.96, .173), (.69, .174), (.49, .185), (.27, .18), (0, .165)]
    phase = rng.uniform(0, tau)

    def slice_point(u, v):
        i = round(v*10)
        r, z = profile[i]
        a = tau*u
        if i >= 7:
            r *= 1+.21*cos(3*a)
        else:
            r *= 1+.033*cos(5*a+phase)+.034*sin(a*3)
        return r*cos(a), r*sin(a)*.964, z+.018*r*sin(3*a+phase)

    def flesh(x, y, z):
        a, r = atan2(y, x), hypot(x, y)
        if r > 1.21 or z < .13:
            return k.mix("eaaf56", "ffebac", .61+z+.19*sin(16*a))
        vein = .13*sin(15*a)+.11*sin(19*a+3*r)
        return k.mix("da9b56", "fff5ce", .36+.69*r-.17*cos(3*a)+vein)

    k.grid("蕉片", 24, 10, slice_point, flesh, rough=.43)
    for i in range(3):
        a = i*tau/3+rng.uniform(-.12, .12)
        r = rng.uniform(.18, .32)
        k.ell("香蕉籽心", (r*cos(a), r*sin(a), .18), (.096, .047, .019),
              "b67e42", seg=6, rings=3, rot=(0, 0, a), rough=.5)


def _granola(k, rng, x, y, size):
    """烘烤碎块半沉在奶面上，压扁的燕麦片搭在碎块的棱上。"""
    for j in range(6):
        a = rng.uniform(0, tau)
        d = size*rng.uniform(.17, .57) if j else 0
        px, py = x+d*cos(a), y+d*sin(a)
        s = size*(rng.uniform(.125, .258) if j else .289)
        z = _cream(px, py) + (.49 if not j else .23)*s
        k.ell("脆粒", (px, py, z), (s*1.22, .81*s, s),
              rng.choice(("ad582a", "d88738", "aa622c", "efac56")),
              seg=7, rings=4, power=.71, rot=(a, .46, 2*a), rough=.71)
        if j > 0 and rng.random() < .39:
            continue

        def flake(u, v):
            b = tau*u
            i = round(v*4)
            span = (0, .92, 1, .74, 0)[i]
            x, y = .39*span*cos(b), .208*span*sin(b)*(1+.22*cos(b))
            z = (0, .017, .059, .081, .052)[i] + .44*x*x
            return x, y, z

        with k.place(offset=(px, py, z+.78*s), scale=rng.uniform(.8, 1.18),
                     rot=(rng.uniform(-.55, .49), rng.uniform(-.38, .46), a)):
            k.grid("燕麦片", 8, 4, flake,
                   lambda x,y,z: k.mix("c7813f", "ffe6ae", .47+abs(y)*3.8), rough=.68)


def yogurt(k):
    """鲜果燕麦酸奶杯。果切靠一侧，弧形蕉片顺着杯沿叠放，露出勺痕。"""
    rng = Random(618)
    _cup(k)

    def swirl(u, v):
        r = 6.47*(1-v)
        x, y = r*cos(tau*u), r*sin(tau*u)
        return x, y, _cream(x, y)

    k.grid("酸奶", 80, 32, swirl, lambda x,y,z: k.mix("f4e8db", "fffefa", .48+.88*z), rough=.32)
    with k.place(offset=(-3.07, 2.41, 1.02), rot=(-.12, -.42, -.29)):
        _strawberry(k, rng)
    with k.place(offset=(-2.12, -1.21, 1.02), rot=(-1.28, .21, .69)):
        _strawberry(k, rng, half=True)
    with k.place(offset=(-.39, 1.79, .84), rot=(-1.12, -.08, -.20), scale=.86):
        _strawberry(k, rng, half=True)

    for angle in (.96, .59, .22, -.15, -.52, -.89):
        with k.place(offset=(4.3*cos(angle), 4.3*sin(angle), .61), rot=(.41, 0, angle)):
            _banana(k, rng)

    for x, y, s, turn in [(-5.03, .43, .96, .23), (-4.86, -1.16, .98, -.29),
                          (-4.13, -2.47, .95, .66), (-1.25, 4.51, .86, -.69),
                          (.28, 4.63, 1.03, .48), (.14, -1.55, 1.06, -.46),
                          (1.07, -.21, .91, .31), (1.64, -1.59, .8, -.25)]:
        z = _cream(x, y)+.26*s
        with k.place(offset=(x, y, z), rot=(rng.uniform(.14, .88), turn, rng.uniform(-.83, .78)),
                     scale=s):
            _blueberry(k, rng.uniform(0, tau))

    for x, y, s in [(-3.57, -3.57, .95), (-2.63, -3.85, 1.2), (-2.01, -4.78, .92),
                    (-1.61, -3.4, 1.04), (-1.19, -4.41, 1.22), (-.29, -4.96, .91),
                    (-.26, -3.85, 1.29), (.36, -2.97, 1.11), (1.19, -4.67, 1.23),
                    (.89, -3.58, .91), (-3.06, -4.36, .83), (-3.97, -3.65, .72),
                    (-.72, -3.02, .93), (-.83, -3.68, 1.14), (.58, -4.13, 1.1),
                    (1.85, 1.4, .89), (-2.71, 4.54, .75), (-5.06, 1.92, .72)]:
        _granola(k, rng, x, y, s)

    for _ in range(74):
        a = rng.uniform(-2.42, -1.34)
        r = rng.uniform(3.54, 5.62)
        x, y = r*cos(a), r*sin(a)
        s = rng.uniform(.074, .17)
        k.ell("烤燕麦碎", (x, y, _cream(x, y)+.07*s), (s*1.51, s, s*.87),
              rng.choice(("d08e3c", "e8b863", "f6d28f", "a45625")),
              seg=6, rings=3, rot=(.3, -.4, rng.uniform(0, tau)), power=.71, rough=.67)
