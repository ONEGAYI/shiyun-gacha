"""街边铁鏊：摊鸡蛋的煎饼果子、夹腊汁肉的白吉馍。单位为厘米。"""

from math import cos, exp, pi, sin, sqrt, tau
from random import Random


def _slab(k, name, nx, ny, point, color, *, rough=.55, gaps=()):
    """上下两张参数面沿切边封口；镂空处也保留油炸断面的厚度。"""
    width = nx + 1
    stride = width * (ny + 1)
    verts = [point(i / nx, j / ny, side)
             for side in (1, -1) for j in range(ny + 1) for i in range(width)]
    faces, edges = [], set()
    for j in range(ny):
        for i in range(nx):
            if (i, j) in gaps:
                continue
            a = j * width + i
            b = a + 1
            quad = (a, b, b + width, a + width)
            # 两面共用 a 到对角点的剖分线；反转整组顶点会使起伏的薄片穿过自身。
            faces.extend((quad, tuple(v + stride for v in (a, a+width, b+width, b))))
            for edge in zip(quad, quad[1:] + quad[:1]):
                if edge[::-1] in edges:
                    edges.remove(edge[::-1])
                else:
                    edges.add(edge)
    faces.extend((b, a, a + stride, b + stride) for a, b in sorted(edges))
    k.mesh(name, verts, faces, color, rough=rough)


def _grain(x, y):
    return (.43 * sin(2.2*x + cos(2*y)) + .34 * sin(3.1*y - 1.9*x)
            + .23 * sin(5.4*y + 4.5*x) + .16 * sin(10*x - 6.8*y))


def _surface(point, nx, ny, u, v):
    """在实际三角面内插值，撒料不随烙面网格密度改变而悬空。"""
    i, j = min(int(u*nx), nx-1), min(int(v*ny), ny-1)
    a, b = u*nx-i, v*ny-j
    p = point(i/nx, j/ny)
    q = point((i+1)/nx, (j+1)/ny)
    c = point((i+(a>b))/nx, (j+(a<=b))/ny)
    return tuple((1-max(a, b))*x + min(a, b)*y + abs(a-b)*z
                 for x, y, z in zip(p, q, c))


def _toppings(k, rng, shell, nx, ny, phase):
    """葱花和芝麻半埋在蛋面上。外搭和露在外面的右肩分别取样。"""
    rand = rng.uniform

    def top(i, v):
        return _surface(lambda a, b: shell(a, b, 1), nx, ny, i/nx, v)

    def patch():
        if rng.random() < .22:
            return rand(16.6, 22.5), rand(.058, .94)
        return rand(58.5, nx-2.2), rand(.058, .94)

    for _ in range(23):
        i, v = patch()
        x, y, z = top(i, v)
        hue = rng.choice(("326326", "54921a", "78a62e", "54741e", "287027"))
        with k.place((x, y, z+.023), rot=(rand(-.24, .24), rand(-.3, .3), rand(0, tau))):
            if rng.random() < .48:
                with k.place(scale=(1.19, .73, .72)):
                    k.torus("葱花", (0, 0, 0), .136, .066, hue, seg=7, sides=4, rough=.39)
            else:
                k.ell("葱花", (0, 0, 0), (rand(.15, .26), .11, .056), hue,
                      seg=7, rings=3, power=.53, rough=.41)

    for _ in range(22):
        i, v = patch()
        for _ in range(rng.randint(1, 4)):
            x, y, z = top(i+rand(-1.15, 1.15), v+rand(-.041, .041))
            k.ell("黑芝麻", (x, y, z+.018), (.148, .074, .052),
                  rng.choice(("27171a", "1c1311", "35221d", "2d201c")), seg=6, rings=3,
                  rot=(0, 0, rand(0, pi)), rough=.46)

    # 鸡蛋和粗粮糊在鏊上留下的细碎焦斑，紧贴表皮而非悬空的碎屑。
    specks = Random(phase)
    for _ in range(38):
        i = specks.choice((specks.uniform(59, 83), specks.uniform(17, 22)))
        v = specks.uniform(.047, .95)
        x, y, z = top(i, v)
        r = specks.uniform(.041, .122)
        k.ell("焦泡", (x, y, z-.011), (1.41*r, r, .038),
              specks.choice(("f6d7a7", "bb6927", "b76020", "e69231", "fff6da")),
              seg=6, rings=3, rot=(0, 0, specks.uniform(0, pi)), rough=.55)


def _wrapper(k, rng, phase):
    nx, ny = 84, 23

    def shell(u, v, side):
        # 从压在里面的右襟起，绕过右肩、饼底、左肩，最后斜搭在蛋面上。
        i = round(nx*u)
        if i <= 20:
            x, h, dx, dz = -1.85 + 5.65*i/20, 1, 0, 1
        elif i <= 30:
            a = pi*(i-20)/10
            x, h, dx, dz = 3.8 + 1.05*sin(a), .5+.5*cos(a), sin(a), cos(a)
        elif i <= 48:
            x, h, dx, dz = 3.8*(1-(i-30)/9), 0, 0, -1
        elif i <= 58:
            a = pi*(i-48)/10
            x, h, dx, dz = -3.8-1.19*sin(a), .5-.5*cos(a), -sin(a), -cos(a)
        else:
            hem = 2.5-2.94*v + .34*cos(6*v+phase) + .095*sin(32*v)
            x, h, dx, dz = -3.8 + (3.8+hem)*(i-58)/26, 1, 0, 1

        front = (-3.82 + .61*h + .21*sin(1.65*x+phase) + .21*cos(.82*x+phase)
                 + .073*x*cos(phase) + .063*sin(4.7*x))
        back = 3.78 - .027*x*x + .13*sin(2*x-phase)
        y = front + (back-front)*v
        x *= 1 + .023*sin(1.7*y+phase) - .115*v**3
        bottom = .048 + .23*max(0, abs(x)-3.42)**2 + .25*max(0, abs(y)-3.06)**2
        top = (2.54 + .34*(1-v)**4 - .15*v**3 + .147*sin(1.53*x+.7*y+phase)
               + .063*_grain(x, y) + .126*sin(x-.8*y) - .016*x*x)
        if i <= 30:
            top -= .19 + .44*max(0, 1-i/7)**2
        elif i >= 80:
            top += (.065+.066*sin(8*v+phase))*((i-80)/4)**2
        return x+.048*dx*side, y, bottom*(1-h) + top*h + .048*dz*side

    def toast(x, y, z):
        # 凝结的蛋白和摊散的蛋黄随卷皮转过去；高温斑咬进蛋花边缘。
        grain = _grain(x, y)
        heat = _grain(x*1.83+phase, y*1.62) + .25*cos(2*x+.7*y) + .23*cos(6*y+7*x)
        yellow = sin(1.58*x+.47*y+phase) + .4*sin(2.35*y-x) + grain*.73
        dough = k.mix("bb7435", "f9d690", .63+.43*grain)
        egg = k.mix("fff9df", "ffc224", .42+.96*yellow)
        cooked = k.mix(dough, egg, .77+.65*grain + .18*cos(3*x+phase) - .32*max(0, 2-z))
        return k.mix(cooked, "973f0c", (heat-.39)*1.59)

    _slab(k, "饼皮摊蛋", nx, ny, shell, toast, rough=.5)
    _toppings(k, rng, shell, nx, ny, phase)

    def sauce(u, v, side):
        depth = .028 + .021*sin(27*u+phase) + v*.19
        return shell(u, depth, -1.6+.95*side)

    _slab(k, "甜面酱", 42, 2, sauce, "963917", rough=.28)

    def tucked(u, v, side):
        a = pi*v
        x = (u-.5)*7.54
        y = 2.18 + (.98+.048*side)*sin(a) + .13*cos(x+phase)
        z = .154 + (1.71-.036*x*x)*(.5-.5*cos(a)) - .048*side*cos(a) + .052*sin(x*1.71+phase)
        return x, y, z

    _slab(k, "杂粮内折", 18, 8, lambda u, v, s: tucked(u, v, -s), toast)

    # 一边压回两折的余皮，切开后从侧面能看到扁扁的卷芯。
    hand = -1 if cos(phase) > 0 else 1

    def fold(u, v, side):
        a = (2.24*u-.51)*pi
        r = 1.04-.79*u-.063*side*hand
        x = hand*(3.47+r*cos(a))
        y = -3.89+.12*cos(3*a+phase)+.08*hand+v*2.46
        z = .97+r*(.48*sin(a)+.41*cos(a))+.059*sin(3*y+phase)
        return x, y, z

    _slab(k, "卷边", 22, 4, fold, lambda x, y, z: k.mix("a9581a", "ffe493", .51+_grain(x, y)))


def _cracker(k, rng, left, right, start, end, phase):
    """独立折断的薄脆，层间有倾角，刀眼及断边均有炸出的厚度。"""
    rand = rng.uniform
    nx, ny = 15, 7
    slots = {(9, j) for j in (1, 2, 3)}
    front = rand(-4.64, -4.08)

    def point(u, v, side):
        x = (left + (right-left)*u + .11*sin(8*v+phase))*(1-.125*v**2)
        y = front + (2.61-front)*v + (1-v)*(.23*sin(15*u+phase)+.145*cos(28*u))
        z = (start + u*(end-start) + .119*sin(4.5*x+phase+7*v)
             + .107*sin(2*y+phase) + .056*side)
        return x, y, z

    def fry(x, y, z):
        color = k.mix("b0420c", "ffba31", .68+.69*_grain(x, y)+.22*sin(3*z))
        return k.mix(color, "8a260c", .58*sin(4*x+1.53*y+phase)*max(0, -y-3.12))

    def crust(u, v):
        return _surface(lambda a, b: point(a, b, 1), nx, ny, u, v)

    _slab(k, "馃箅脆片", nx, ny, point, fry, rough=.43, gaps=slots)
    for _ in range(8):
        u, v = rand(.04, .96), rand(.007, .128)
        x, y, z = crust(u, v)
        r = rand(.065, .217)
        k.ell("油炸酥泡", (x, y, z-.019), (r, r*.86, r*.68), fry,
              seg=6, rings=3, rough=.42)
    return crust


def _leaf(k, rng, left, right, start, end, front):
    phase = tau*rng.random()

    def leaf(u, v, side):
        a = u*tau
        x = left + (right-left)*u + .18*sin(5*v+phase)
        ruffle = .37*sin(a+phase) + .21*cos(3*a+phase) + .129*cos(5*a)
        y = front + 3.57*v + (1-v)*ruffle
        ridge = .149*sin(2*a+4*v+phase) + .091*cos(5*a-3*v-phase)
        z = start + u*(end-start) + .19*sin(a+phase+4*v) + ridge*(1-v)**2
        return x, y, z + .17*sin(5*v+phase) + .034*side

    def green(x, y, z):
        return k.mix("205216", "badd4a", .46+.29*sin(5*x+1.9*y+phase)+.45*_grain(2*x, y))

    _slab(k, "生菜卷边", 22, 6, leaf, green, rough=.36)


def jianbing(k):
    """一张薄皮抱住折碎的馃箅和卷叶，两段错开搭放，露出不同方向的切面。"""
    k.plate()
    rng = Random(3249)
    for lower in (True, False):
        # 上半向右后倾，在下半片的前、左后、右侧三处受力。
        pos = (-.56, -1.48, 0) if lower else (.85, 1.15, 2.619)
        rot = (0, 0, -.21) if lower else (-.056, .122, .30)
        with k.place(offset=pos, rot=rot):
            _wrapper(k, rng, .63 if lower else 3.84)
            crackers = []
            for x0, x1, z0, z1 in ((-4.31, .83, .75, 1.41), (-3.72, 1.94, .89, .48),
                                   (-2.12, 3.21, 1.84, .94), (-.23, 3.43, .59, 1.59)):
                if lower:
                    x0, x1, z0, z1 = -x1, -x0, z1, z0
                crackers.append(_cracker(k, rng, x0, x1, z0, z1, rng.random()*tau))
            for x0, x1, z0, z1, y in ((-4.19, -1.12, 1.45, 1.76, -3.95),
                                      (-4.16, -1.87, .88, 1.12, -4.16),
                                      (-.23, 3.47, 1.51, 1.56, -3.16),
                                      (.53, 2.97, .71, .87, -4.08)):
                if lower:
                    x0, x1, z0, z1 = -x1, -x0, z1, z0
                _leaf(k, rng, x0, x1, z0, z1, y)
            for i in range(9):
                crust = crackers[i % len(crackers)]
                x, y, z = crust(rng.uniform(.13, .89), rng.uniform(.036, .136))
                k.ell("酱萝卜丝", (x, y, z+.037), (rng.uniform(.3, .51), .143, .107),
                      rng.choice(("a23713", "8c2d0f", "c76717")), seg=7, rings=4,
                      power=.68, rough=.3, rot=(0, rng.uniform(-.63, .63), rng.uniform(-.48, .48)))


# 从正面沿圆周向左右各切约 110°，刀尖停在馍心偏后。
_STEPS = 112
_HALF_CUT = 34
_CUT = _HALF_CUT*tau/_STEPS
_RADIUS = 7.24


def _rim(a):
    return 1 + .012*sin(3*a) + .013*cos(5*a+.6) + .006*cos(11*a) + .003*sin(21*a)


def _mouth(a, t, h, *, crumbs=False):
    """从刀尖向馍口放射。t=1 是切沿，h 是两片之间的位置，肉和馍共用这道斜口。"""
    r = _RADIUS*_rim(a)
    if crumbs:
        r += .064*sin(47*a) + .037*cos(29*a)
    x, y = r*sin(a), -r*cos(a)
    lift = max(0., (cos(a)-cos(_CUT))/(1-cos(_CUT)))
    rim = 1.08 + (.087*_grain(x, y) + .092*sin(41*a) if crumbs else 0)
    hinge = -_RADIUS*cos(_CUT)
    z = 1.1 + t*(rim - 1.1 + 2.54*h*lift)
    return t*(x-.23*h*lift), hinge + t*(y-hinge+.59*h*lift), z


def _mo(k):
    """整只白吉馍，背面连皮。仅在切开的这一段圆弧内插入上下两张剖面。"""
    verts, faces, colors = [], [], {}

    def strips(profile, point, start=0, stop=_STEPS):
        for j, sample in enumerate(profile):
            for i in range(start, stop+1):
                a = tau*(i/_STEPS-.5)
                p, color = point(a, *sample)
                verts.append(p)
                colors[p] = color
                if i > start and j:
                    b = len(verts)-1
                    c = b-(stop-start+1)
                    faces.append((c-1, c, b, b-1))

    def cut(a, t, h):
        p = _mouth(a, t, h, crumbs=True)
        stain = .72*(1-t) + .22*_grain(*p[:2]) + .3*sin(13*a+4*h) + .18*cos(47*a)
        return p, k.mix("ffefcc", "be713c", stain)

    def bread(a, r, height, top):
        if r is None:
            return cut(a, 1, int(top))
        x, y = r*_rim(a)*sin(a), -r*_rim(a)*cos(a)
        grain = _grain(x, y)
        shell = k.mix("fff8e8", "e5b97c", .23+.47*grain)
        if not top:
            z = height
            if z > .2:
                z += .05*grain + .031*sin(19*a)
            return (x, y, z), k.mix(shell, "c56c26", .88 - 1.27*z + .23*grain)
        # 抬起的上片略向后退，刀口薄、背部厚。烙面留白，不把烤色均匀涂满。
        d = max(0., (cos(a)*r/_RADIUS-cos(_CUT))/(1-cos(_CUT)))
        if height is None:
            ring = r + .055*sin(5*a)*min(r, 1) + .11*grain
            inner = exp(-((ring-4.77)/.20)**2)
            outer = exp(-((ring-6.39)/.27)**2)
            swirl = cos(6.4*r + a + .32*sin(3*a))*min(1, .5*r)
            heat = (1.23*inner + .98*outer + .47*exp(-((r-.8)/1.98)**2)
                    + .24*swirl + .38*grain + (.25*sin(4*a+r)+.22*cos(19*a+5*r))*min(1, .31*r))
            toast = k.mix(shell, "cc6a1e", 1.36*(heat-.30))
            shell = k.mix(toast, "773110", 1.35*(heat-1.01))
            height = (1.36 - .005*r*r + .047*swirl + .13*outer + .05*inner
                      - .085*exp(-((ring-5.47)/.37)**2) + .097*grain
                      + .027*sin(39*a+10*r)*min(1, r/4))
        else:
            height += .078*grain+.059*sin(23*a+height)
        return (x-.23*d, y+.59*d, 1.1 + height + 2.54*d), shell

    bottom = [(0, 0), (5.8, 0), (6.55, .035), (6.94, .12), (7.21, .3),
              (7.37, .53), (7.4, .8), (7.33, .9), (None, 0)]
    upper = [(None, 0), (7.25, .19), (7.29, .35), (7.24, .62), (7.09, .87)]
    upper += [(6.96*(1-i/42), None) for i in range(43)]
    strips(bottom, lambda a, r, z: bread(a, r, z, False))
    strips([(1, 0), (.96, 0), (.83, 0), (0, 0), (.83, 1), (.96, 1), (1, 1)],
           cut, _STEPS//2-_HALF_CUT, _STEPS//2+_HALF_CUT)
    strips(upper, lambda a, r, z: bread(a, r, z, True))
    k.mesh("白吉馍", verts, faces, lambda *p: colors[p], rough=.74)
    rng = Random(834)
    for _ in range(48):
        a = rng.uniform(-1.32, 1.32)
        h = rng.choice((0, 1, 1))
        x, y, z = _surface(lambda u, v: _mouth(tau*(u-.5), 1, h, crumbs=True),
                           _STEPS, 1, a/tau+.5, 0)
        r = rng.uniform(.047, .138)
        k.ell("切口碎屑", (x, y, z+(h-.5)*.044), (1.45*r, .79*r, r),
              rng.choice(("fff0cc", "f6d8aa", "e5b982")), seg=6, rings=3,
              rot=(.23, rng.uniform(-.6, .6), a), rough=.72)


def _pork(k, rng, a, level, length, tilt, fat=False):
    """沿切口压入一撮肉。撕口顺纹分叉，软膘连着酱色的皮。"""
    rand = rng.uniform
    phase, skew, curl = rand(0, tau), rand(-.17, .17), rand(-.16, .16)
    width = rand(.33, .56) if fat else rand(.34, .62)
    depth = rand(.933, .999) - .10*max(0, abs(a)-1)**.5 + .018*fat
    base = rng.choice(("bf643d", "9b421f", "8f381b", "e09376", "b35021", "c97653"))
    ca, sa = cos(tilt), sin(tilt)

    def bend(x, y, z):
        z += curl*sin(phase+2.6*x)
        return _mouth(a + (ca*x-sa*z)/7.2, depth - y*.073 + .017*cos(3*x+phase),
                      level + (sa*x+ca*z)/2.54)

    # 从后侧绕到面向食客的断面时，增加起伏和采样，形成数股长短不一的肌理。
    spokes, front = (9, 5) if fat else (18, 14)
    ridges = [rand(.85, 1) if i%2 else rand(.99, 1.07) for i in range(spokes)]
    colors = {}

    def point(u, v):
        i, j = round(u*spokes), round(6*v)
        arc = i/front if i <= front else 1 + (i-front)/(spokes-front)
        angle = pi*(.5+arc) + .09*sin(phase)
        t = (-1, -.81, -.45, .03, .43, .78, 1)[j]
        size = (0, .68, .97, 1., .92, .64, 0)[j]
        grain = 1 if fat or i >= front else ridges[i]
        r = size*grain*(1+.12*sin(4*angle+phase+4*v)+.07*cos(8*v))
        y, z = r*cos(angle), r*sin(angle)
        fray = .09*sin(3*angle+phase)*t + .08*cos(5*angle+phase)
        x = length*(t + size*fray) + skew*z
        p = bend(x, y, z*width)
        if fat:
            color = k.mix("ffdeb8", "973615", .64-.11*y-.68*z+.38*sin(4*v+phase))
        else:
            color = k.mix(base, "551706", .14+.42*abs(t)**3+.13*y+1.48*(1-grain))
            color = k.mix(color, "ffccad", 3.2*(grain-.95)+.25*cos(4*v+phase))
        colors[p] = color
        return p

    k.grid("肥膘软皮" if fat else "卤肉块", spokes, 6, point, lambda *p: colors[p],
           rough=.26 if fat else .39)
    if fat:
        return
    for _ in range(rng.choice((0, 0, 1, 1, 2))):
        offset = rand(-.61, .61)
        start, end = -length*rand(.49, 1.26), length*rand(.59, 1.15)
        split = rand(-.29, .29)
        size = rand(.046, .114)

        def thread(u, v):
            x = start + (end-start)*v
            r = size*sqrt(4*v*(1-v))
            y = -.68 - .33*sin(pi*v) + r*1.53*cos(u*tau)
            z = offset*width + split*(v-.25)**2 + r*sin(u*tau)
            return bend(x, y, z)

        k.grid("腊汁肉丝", 6, 6, thread, k.mix(base, "ffcfab", rand(.08, .54)), rough=.37)


def roujiamo(k):
    """半开的白吉馍，肉从前侧刀口溢出，背面是连着的馍皮。"""
    k.plate()
    rng = Random(1631)
    rand = rng.uniform
    with k.place(rot=(0, 0, -.19)):
        _mo(k)

        def filling(u, v, side):
            a = (u-.5)*3.5
            t = .917 - .74*v + .025*sin(15*a+v) + .016*sin(23*a+side)
            return _mouth(a, t, .5+.52*side)

        _slab(k, "腊汁肉馅", 46, 4, filling, "682613", rough=.38)
        # 断面按剁肉的方向成撮，混入几片带皮的肥肉；越靠近刀口两端压得越薄。
        for i in range(25):
            a = (i-12)*.116 + rand(-.048, .048)
            level = .5 + .23*sin(2.4*i) + rand(-.11, .11)
            tilt = rand(-.91, .91)
            _pork(k, rng, a, level, rand(.93, 1.58), tilt)
            if i%3 == 1:
                _pork(k, rng, a+.08, 1-level, rand(.69, 1.28), tilt*.66, fat=True)
            elif abs(a) < 1.1:
                _pork(k, rng, a+.03, 1-level, rand(.71, 1.02), tilt + rand(-.58, .58))
