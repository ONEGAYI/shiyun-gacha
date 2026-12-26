"""早餐热碗：松花皮蛋瘦肉粥、胡辣汤。坐标和长度单位为厘米。"""

from math import copysign, cos, exp, hypot, pi, sin, sqrt, tau
from random import Random


def _pow(x, e):
    return copysign(abs(x) ** e, x)


def _level(x, y, rice=False):
    wave = sin(2.3*x + sin(1.7*y)) * cos(2.9*y - x) + .6*sin(4*x + 6*y)
    if rice:
        return .048*wave + .036*sin(7*x - 2*y)*cos(8*y + x) + .03
    return .017*wave


def _soup(k, rice, shadows):
    k.bowl(diameter=17.6)

    def surface(u, v):
        r = 8.22 * (1 - v)
        x, y = r*cos(tau*u), r*sin(tau*u)
        return x, y, _level(x, y, rice) + .075 * (1-v)**42

    def stain(x, y, z):
        shade = max(exp(-((x-a)**2 + (y-b)**2) / width**2) for a, b, width in shadows)
        rim = (hypot(x, y)/8.22)**13
        curl = sin(x + .8*cos(y)) * cos(2*y + 1.6*sin(x + y)) + .4*cos(5*x - 3*y)
        if rice:
            return k.mix("cbab84", "fffae9", .83 + .12*curl + z - .63*shade - .3*rim)
        return k.mix("592514", "df893c", .55 + .18*curl + 2*z - .48*shade + .2*rim)

    k.grid("米糜" if rice else "胡椒汤", 112, 38, surface, stain, rough=.4 if rice else .31)


def _egg(k, tilt, phase):
    """两张切面共用长轴；沿倾斜的上切面另起一层微凸的溏心。"""
    def jelly(a, r, angle):
        x = 2.57*r*cos(a)
        d = 2.02*r*sin(a) * (1 - .11*r*cos(a))
        return x, d*cos(angle), d*sin(angle)

    def amber(x, y, z):
        edge = hypot(x/2.57, hypot(y, z)/(2.02 - .086*x))
        fleck = .06*sin(5*x + y + phase)*cos(4*y - 2*z)
        base = k.mix("111614", "39452d", .49-.28*x + fleck)
        return k.mix(base, "ad5e20", .05 + .66*edge**8 + fleck + .08*z)

    # 皮蛋外皮略有青黑色；切边薄处显出茶褐色。
    k.grid("皮蛋凝冻", 32, 8,
           lambda u, v: jelly(pi*u, 1, tilt + (v-1)*1.08),
           lambda x, y, z: k.mix("1a1817", "684521", .4 + .19*z + .12*sin(4*x+y)),
           wrap_u=False, rough=.29)
    k.grid("皮蛋切面", 32, 9, lambda u, v: jelly(pi*u, 1-v, tilt),
           amber, wrap_u=False, rough=.26)
    k.grid("皮蛋底面", 32, 3, lambda u, v: jelly(pi*u, v, tilt-1.08),
           amber, wrap_u=False, rough=.32)

    def yolk(u, v):
        a, r = pi*u, 1-v
        ripple = sin(9*a + phase) + .6*sin(19*a - phase)
        r *= 1 + .019*r*r*ripple
        lift = .012 + (1-r*r)*(.095 + .015*sin(12*r + phase)*ripple)
        return (1.51*r*cos(a) - .29, 1.39*r*sin(a), lift)

    def cure(x, y, z):
        r = hypot((x+.29)/1.51, y/1.39)
        r += .043*cos(x*6+y*4+phase) + .03*sin(x*13-y*7)
        grit = .08*sin(13*x + 22*y + phase)*sin(18*x - 9*y)
        rim = k.mix("575d42", "b2b299", (r-.72)*3.4 + grit)
        core = k.mix("343321", "ad7826", .79 - 1.3*r + .13*sin(10*y + 4*x) + grit)
        return k.mix(core, rim, (r-.51)*5.7 + grit)

    with k.place(rot=(tilt, 0, 0)):
        # 松花纹贴在靠近尖端的凝冻里，细枝斜向主脉的末端。
        for x,y,angle in [(1.81,.25,.51+phase*.09), (1.73,.73,1.94)]:
            with k.place(offset=(x,y,.002), rot=(0,0,angle)):
                k.tube("松花晶脉", [(0,0,0),(.244,0,0),(.49,.013,0)],
                       [.016,.011,.003], "bc9a67", sides=4, rough=.3)
                for i in range(3):
                    for direction in (-1,1):
                        start = i*.114 + .069 + direction*.016
                        k.tube("松花晶枝", [(start,0,0),(start+.118,direction*(.1-.018*i),0)],
                               [.011,.003], "b19161", sides=4, rough=.3)
        k.grid("皮蛋蛋黄", 32, 12, yolk, cure, wrap_u=False, rough=.44)
        # 半椭圆直边的断层沿刀口向下收回蛋白。
        rim = [yolk(i/32, 0) for i in range(33)]
        rim.extend(yolk(1, j/12) for j in range(1, 13))
        rim.extend(yolk(0, j/12) for j in range(11, 0, -1))
        n = len(rim)
        k.mesh("蛋黄断层", rim + [(x, y+.032, -.024) for x,y,z in rim],
               [(i+n, (i+1)%n+n, (i+1)%n, i) for i in range(n)], cure, rough=.47)


def _pork(k, rng, x, y, angle, count, size):
    with k.place(offset=(x,y,0), rot=(0,0,angle), scale=(1,1,.78)):
        for j in range(count):
            length = size*rng.uniform(.77, 1.13)
            offset = rng.uniform(-.64, .66)
            skew = rng.uniform(-.78, .72)
            bend = rng.uniform(.19, .53)
            width = rng.uniform(.118, .184)
            lift = rng.uniform(.24, .52)
            pts, radii = [], []
            for i in range(11):
                t = i/10
                pts.append((offset + length*(t-.5),
                            .32*(j-(count-1)/2) + skew*t + bend*sin(tau*t + 1.2*j),
                            lift*sin(pi*t) - .19 + .066*sin(3*pi*t + j)))
                radii.append(width*(.58 + .51*sin(pi*t) + .18*sin(17*t+j)))
            k.tube("瘦肉丝", pts, radii,
                   lambda x,y,z: k.mix("a15c45", "ffd8b7", .4 + z + .09*cos(6*x+y)),
                   sides=7, rough=.42)
            k.tube("肉丝肌理", [(a,b,c+.88*r) for (a,b,c), r in zip(pts, radii)],
                   .023, "ffe3cf", sides=4, rough=.45)


def _scallions(k, rng, clusters):
    for x, y, count in clusters:
        for _ in range(count):
            px, py = x+rng.uniform(-.71,.71), y+rng.uniform(-.6,.6)
            scale = rng.uniform(.69, 1.06)
            with k.place(offset=(px, py, _level(px, py, True)+.092*scale),
                         rot=(rng.uniform(-.96,.96), rng.uniform(-.6,.6), rng.random()*tau),
                         scale=(scale, scale, scale)):
                # 中空的斜切葱圈，外壁深绿、内壁浅绿。
                k.lathe("小葱圈", [(.17,-.15), (.228,-.15), (.23,.14), (.207,.16),
                                 (.16,.155), (.15,.13), (.17,-.15)],
                        lambda a,b,c: k.mix("268124", "cfec82",
                                            .5 + 1.4*c + 9*(.19-hypot(a,b))),
                        seg=10, rough=.4)


def congee(k):
    rng = Random(6307)
    eggs = [(-2.3,.55,.035,.28,1.04,.52,.024), (2.33,1.32,-.1,-.93,.91,.37,.16),
            (1.15,-3.68,-.066,.49,.84,.81,-.115)]
    pork = [(-3.1,-2.2,-.51,6,3.6), (.58,-.65,.38,5,3.28),
            (-.92,3.89,-.46,4,3.44), (4.55,-1.29,1.09,4,3.03)]
    _soup(k, True, [(x,y+.74,1.83) for x,y,*_ in eggs] + [(x,y,1.3) for x,y,*_ in pork])

    # 熬开的米粒沿小团散开，半边没入米浆。
    for _ in range(131):
        r, a = 7.08*sqrt(rng.random()), tau*rng.random()
        for _ in range(rng.randint(2, 4)):
            x, y = r*cos(a)+rng.uniform(-.39,.39), r*sin(a)+rng.uniform(-.34,.34)
            k.ell("开花米粒", (x,y,_level(x,y,True)-rng.uniform(.012,.087)),
                  (rng.uniform(.16,.34),rng.uniform(.087,.15),.132),
                  rng.choice(("fff9e9","f9efd8","f4e6d0")), rot=(0,rng.uniform(-.22,.22),rng.random()*pi),
                  seg=7, rings=4, rough=.41)

    for i, (x,y,z,a,s,tilt,lean) in enumerate(eggs):
        with k.place(offset=(x,y,z), rot=(0,lean,a), scale=(s,s,s)):
            _egg(k, tilt, i*2.1)
    for x,y,a in [(-4.76,-.65,.3), (4.93,2.19,-.67), (-1.8,-4.49,-.35),
                  (-1.02,-3.8,.28), (3.35,4.19,.66), (-3.42,3.77,-.26)]:
        k.ell("皮蛋碎角", (x,y,-.07), (.49,.35,.35),
              lambda a,b,c: k.mix("32201b","a0652c",.18+1.6*c), rot=(.43,-.3,a),
              seg=9, rings=6, power=.4, rough=.31)
    for bundle in pork:
        _pork(k, rng, *bundle)
    _scallions(k, rng, [(-.89,-1.49,6), (2.79,3.81,4), (-4.41,.04,3),
                        (.48,1.45,4), (4.28,-3.04,3), (-2.74,-4.24,2),
                        (-2.63,3.58,3), (2.81,-.88,4)])


def _gluten(k, rng):
    """手撕面筋，沿截面捏出大小不一的气孔和泡发的凸棱。"""
    phase = rng.random()*tau
    pores = []
    for _ in range(18):
        a, r = rng.random()*tau, .94*sqrt(rng.random())
        pores.append((r*cos(a), .67*r*sin(a), rng.uniform(.074,.176)))

    def hollow(x, y):
        return max(0., max(1-((x-a)**2 + (y-b)**2)/w**2 for a,b,w in pores))

    def crumb(u, v):
        a, b = tau*u, pi*(v-.5)
        r = max(0.,cos(b))**.71 if 0 < v < 1 else 0
        r *= 1 + .12*sin(5*a + phase + 2*b) + .084*sin(9*a - phase - 3*b)
        x = 1.08*r*cos(a)
        y = .67*r*sin(a) + .14*sin(4*x + phase)
        z = .59*_pow(sin(b),.74)
        z += .097*sin(6*x+phase)*cos(8*y-x) + .053*sin(17*y + 15*x)
        if b > 0:
            z -= .205*hollow(x, y)*sin(b)**.46
        return x,y,z

    def sponge(x, y, z):
        return k.mix("94501d", "ffe1a1", .28 + .92*z - .42*hollow(x,y) + .13*sin(x*9+y*6))

    k.grid("手撕面筋", 36, 20, crumb, sponge, rough=.48)


def _ribbon(k, phase, meat):
    # 顺着食材的长轴旋拧扁截面；两端浸进汤里。
    def slice_at(t, across, normal):
        curl = sin(tau*t+phase)
        b = (.37 if meat else 1.04)*sin(8*t+phase)
        x = (t-.5)*(2.96 if meat else 4.38)
        if meat:
            w = .62*(.84 + .16*sin(pi*t) + .093*sin(23*t+phase))
            y = .24*curl
            z = -.43 + .72*sin(pi*t) + .089*cos(16*t+phase)
            z += .028*sin(17*t + 14*across) + .065*across**2
            h = .135
        else:
            w = .245 + .053*cos(9*t+phase)
            y = .45*curl + .16*sin(12*t)
            z = -.38 + .66*sin(pi*t) + .156*cos(12*t+phase)
            h = .037
        return x, y+w*across*cos(b)-h*normal*sin(b), z+w*across*sin(b)+h*normal*cos(b)

    def sheet(u,v):
        if v == 0 or v == 1:
            return slice_at(v, 0, 0)
        a = tau*u
        return slice_at(v, _pow(cos(a), .46), _pow(sin(a), .46))

    if meat:
        k.grid("酱牛肉片", 16, 18, sheet,
               lambda x,y,z: k.mix("692b19", "d78858", .31 + .78*z + .14*cos(12*y-4*x)),
               rough=.42)
        # 断续的脂肪纹沿肉片走势嵌入表层。
        for j, s in enumerate((-.61, -.26, .32, .71)):
            pts = []
            for i in range(11):
                t = .14+.068*i
                across = s + .12*sin(5*t+j+phase) + .033*sin(22*t+j)
                normal = (1-abs(across)**(2/.46))**.23
                pts.append(slice_at(t, across, normal-.032))
            k.tube("肉片脂纹", pts, [.014+.014*sin(i*pi/10) for i in range(11)],
                   "e1a774" if j==3 else "c4865c", sides=4, rough=.43)
    else:
        k.grid("海带丝", 8, 26, sheet,
               lambda x,y,z: k.mix("19201a", "64702d", .34 + .97*z + .18*sin(7*x+3*y)),
               rough=.31)


def _ear(k, phase):
    # 杯状木耳：从耳背中心翻过波浪边缘，再沿耳面收回。
    profile = [(0,-.34), (.38,-.26), (.75,-.05), (1,.14), (1.02,.21),
               (.98,.25), (.84,.16), (.67,.04), (.42,-.09), (0,-.18)]

    def fold(u,v):
        t = tau*u
        r,h = profile[round(v*(len(profile)-1))]
        lobe = sin(3*t + phase)
        wave = sin(6*t + r + phase) + .56*sin(9*t - phase)
        w = r*(1 + .18*lobe + .085*wave)
        return (1.22*w*cos(t), .78*w*sin(t),
                h + r*(.284*sin(t) + .24*lobe + .144*wave))

    k.grid("卷边木耳", 42, len(profile)-1, fold,
           lambda x,y,z: k.mix("251314", "713822", .16 + .58*z + .12*sin(6*y)),
           rough=.335)


def _peanut(k, phase):
    def skin(u,v):
        a, t = tau*u, pi*v
        r = sin(t)*(1 + .095*cos(3*t + phase) - .15*sin(t)**14)
        ridge = 1-.125*max(0.,sin(a))**10
        return -.663*cos(t), .354*r*cos(a), .365*r*sin(a)*ridge

    k.grid("熟花生", 14, 11, skin,
           lambda x,y,z: k.mix("892a18", "f4894b", .41 + z - .18*exp(-85*y*y)),
           rough=.35)


def _coriander(k, phase):
    k.tube("香菜茎", [(-.69,0,-.16), (-.34,.05,.085), (0,0,.17), (.36,0,.16)],
           [.061,.057,.044,.025], "99ad36", sides=6, rough=.42)
    for j,a in enumerate((-1.13,-.57,.06,.61,1.23)):
        def leaf(u,v):
            t = tau*u
            w = .28*sin(pi*v)**.6*(.55 + .7*v)*(1+.23*sin(17*v+phase))
            x = (1.2 - .125*abs(j-2))*v + .076*cos(t)*sin(pi*v)
            y = w*cos(t)
            z = (.088+.06*sin(5*v+j)+.02*sin(t))*sin(pi*v) + .27*abs(y)
            return x,y,z

        with k.place(offset=(0,0,.16), rot=(.24*sin(j+phase),.04,a)):
            k.grid("香菜叶", 8, 12, leaf,
                   lambda x,y,z: k.mix("316b20", "b3cd3e", .31 + .24*x + .23*cos(17*y)),
                   rough=.41)


def _season(k, rng):
    for _ in range(97):
        r,a = 7.5*sqrt(rng.random()), rng.random()*tau
        x,y = r*cos(a), r*sin(a)
        s = rng.uniform(.022,.062)
        k.ell("碎胡椒", (x,y,_level(x,y)), (s, .76*s, .6*s),
              rng.choice(("452412","723612","513424")), seg=5, rings=3, rough=.41)

    for x,y in [(-5.4,-2.46), (-2.42,4.39), (4.92,3.96), (4.53,-3.2),
                (1.27,-5.5), (-.12,2.03), (-1.72,-1.96), (5.78,.23)]:
        for i in range(rng.randint(6,10)):
            a = rng.random()*tau
            r = 0 if i==0 else rng.uniform(.36,1.02)
            cx, cy = x+r*cos(a), y+r*sin(a)
            w = rng.uniform(.24,.42) if not i else rng.uniform(.049,.157)
            k.ell("红油花", (cx,cy,_level(cx,cy)-.007), (w, .84*w, .041),
                  lambda x,y,z: k.mix("ae2d0b", "fb8322", .83-15*z),
                  rot=(0,0,a), seg=10 if not i else 6, rings=4, rough=.22)


def hulatang(k):
    rng = Random(7129)
    gluten = [(-2.24,.71,.37,1.24), (2.48,2.53,-.79,.89), (1.94,-2.22,.86,1.03),
              (-4.01,-2.56,1.04,.83), (-1.04,4.3,-.21,.69), (4.88,.05,.53,.64)]
    meat = [(.75,.16,-.36), (-1.82,-3.21,.72), (-3.63,3.06,-.38), (3.81,-3.43,.4),
            (-.37,-.44,.85), (-3.36,1.99,1.31)]
    ears = [(-4.65,.15,1.18,.92), (-.2,2.61,-.54,1.2), (3.45,.52,-.94,.79),
            (-.32,-4.31,-2.62,.81), (2.8,-2.02,.41,.62)]
    kelp = [(-3.48,-1.15,.49), (-2.16,2.29,.27), (.52,-1.35,-.45), (.95,3.91,.69),
            (3.47,-.82,.84), (2.11,-4.15,.44), (-4.94,1.65,1.96), (-2.42,-4.14,-.39),
            (3.55,2.68,-1.01), (-1.18,-.46,.95)]
    _soup(k, False, [(x,y,1.22) for x,y,*_ in gluten + meat + ears])
    for x,y,a,s in gluten:
        with k.place(offset=(x,y,.066), rot=(.06,-.17,a), scale=s):
            _gluten(k,rng)
    for x,y,a,s in ears:
        with k.place(offset=(x,y,.02), rot=(.11,-.17,a), scale=s):
            _ear(k, rng.random()*tau)
    for is_meat, slices in [(False,kelp), (True,meat)]:
        for x,y,a in slices:
            with k.place(offset=(x,y,0), rot=(0,0,a)):
                _ribbon(k, rng.random()*tau, is_meat)
    for x,y,a in [(-4.22,-1.87,.57), (-.72,-1.16,-.37), (1.25,1.62,1.19),
                  (2.45,-4.91,-.91), (-3.77,4.44,.46), (-2.76,3.75,1.05),
                  (4.33,-1.56,1.22), (1.95,4.23,.28), (-3.05,-4.08,-.7)]:
        with k.place(offset=(x,y,rng.uniform(-.085,.075)), rot=(.18,.22,a), scale=rng.uniform(.79,1.04)):
            _peanut(k, rng.random()*tau)
    _season(k, rng)
    for x,y,a in [(-.16,.96,2.71), (-2.27,-1.91,-.36), (4.48,2.62,1.11)]:
        with k.place(offset=(x,y,0), rot=(0,0,a)):
            _coriander(k, rng.random()*tau)
