"""日式叉烧拉面和带骨炸鸡。长度为厘米，汤面或盘心为 z = 0。"""
from math import cos, exp, hypot, sin, tau

from glazed_meats import _loft, _pile
from kitchen import Kitchen
from noodler import _Surface, _scallion


def _stock(k, radius):
    def soup(u, v):
        r = radius*(1-v)
        return r*cos(tau*u), r*sin(tau*u), .072*(1-v)**48

    def tint(x, y, z):
        depth = .46+.14*sin(1.4*x-.5*y)+.12*sin(.8*y+.12*x)+.075*sin(4*x)*cos(2.6*y)
        return k.mix("ac5116", "ffe095", depth+.32*(hypot(x, y)/radius)**7+2*z)

    k.grid("汤底 · 拉面", 64, 11, soup, tint, rough=.12)
    # 碗沿的香油珠固定在液面，汤面可从面条间露出。
    rand = k.rng.uniform
    for _ in range(53):
        a, d, s = rand(0, tau), rand(.61, .961)*radius, rand(.083, .253)
        k.ell("香油花", (d*cos(a), d*sin(a), 0.), (s, .95*s, .037),
              k.mix("bb5107", "ffe46f", rand(.1, .95)), seg=8, rings=3, rough=.1)


def _bundle(k, start, bend, end, count, waves):
    """共享一条弯曲的面束，单根的卷曲、入水位置与起伏各不相同。"""
    rand = k.rng.uniform
    phase = rand(0, tau)
    for i in range(count):
        points = []
        offset = .355*(i-.5*(count-1))
        seed = phase+.53*i+rand(-.21, .21)
        lo, hi = rand(0., .105), rand(.89, 1.)
        turns = waves+rand(-.1, .12)
        depth = rand(.018, .135)
        for j in range(31):
            t = lo+(hi-lo)*j/30
            u = 1-t
            x, y = (u*u*a+2*t*u*b+t*t*c for a, b, c in zip(start, bend, end))
            dx, dy = (u*(b-a)+t*(c-b) for a, b, c in zip(start, bend, end))
            curve = tau*t*turns+seed
            w = offset+.25*sin(curve)+.093*sin(1.67*curve+phase)
            w /= hypot(dx, dy)
            z = depth+.12*sin(1.27*curve+i)+.092*cos(.59*curve)-.64*(1-j/15)**8
            points.append((x-w*dy, y+w*dx, z))
        k.tube("波浪细面", points, rand(.131, .153),
               lambda x, y, z: k.mix("d99431", "ffe688", .47+1.7*z+.09*sin(3*x+y)),
               sides=6, rough=.28)


def _chashu(k, radius, phase):
    # 从底边绕过焦褐色的皮，再往切面中心走。脂纹按卷制半径旋进，不贴平面花纹。
    rings = [(0, -.63), (.90, -.63), (.98, -.58), (1, -.46), (1, -.22),
             (.992, -.09), (.968, -.025)] + [(.93*i/26, 0) for i in range(26, -1, -1)]

    def slice_face(a, ring):
        r, h = ring
        ripple = sin(3*a+phase)+.44*cos(7*a)+.23*sin(12*a-phase)
        d = radius*r*(1+.041*ripple)
        x, y = d*cos(a), .925*d*sin(a)
        swirl = a-phase-9.53*r+.42*sin(a+2.65*r)+.25*ripple+.26*cos(6*a-6*r)
        grain = .51+.24*sin(8*x-2*y)+.15*cos(7*y+3*x)+.2*sin(3*a+12*r)
        if h < 0:
            return (x, y, h), k.mix("571804", "e37b27", grain+.8*h+.13)
        fat = min(1., max(0., 1.72*(cos(swirl)-.13+.21*sin(3*a+4*r))))
        meat = k.mix("8d2f17", "ffc492", grain-.14*sin(swirl))
        color = k.mix(meat, "ffdda6", .92*fat+.14*grain)
        char = max(0., 9*(r-.87)+.24*sin(8*a)+.31*cos(4*a+phase))
        color = k.mix(color, "994514", char)
        z = .038*sin(2*x-3*y)+.069*r*fat
        return (x, y, z), color

    _loft(k, "卷叉烧", 40, rings, slice_face, .27)


def _half_egg(k):
    # 半球下半部是浸过酱汁的卵白；刀口是平的，溏心稍隆起，边缘有一圈凝住的金黄。
    rings = ((0., -1.84), (.32, -1.76), (.61, -1.49), (.81, -1.08), (.944, -.64),
             (.99, -.31), (1., -.103), (.996, -.032), (.971, 0.), (.92, 0.),
             (.79, 0.), (.715, .006), (.68, .012), (.657, .041), (.618, .075),
             (.566, .103), (.445, .187), (.297, .226), (.13, .223), (0, .214))

    def egg(a, ring):
        r, h = ring
        # 蛋黄靠近钝头。向内过渡为近圆，外侧保持鸡蛋的长轴。
        white = max(0., (r-.68)/.32)
        d = r*(1+.027*sin(3*a+2*r)*(1-white))
        x = (1.96+.54*white)*d*cos(a)-.24*(1-white)
        y = 1.94*d*sin(a)*(1-.11*white*cos(a))
        if h < -.02:
            color = k.mix("a25f23", "ffd99a", .74+.22*h+.085*sin(3*a))
        elif r >= .68:
            color = k.mix("ffd69b", "fff6df", 1.-.51*white)
        elif r > .57:
            color = "ffbb19"
        else:
            color = k.mix("cf3904", "ffa00a", .05+1.39*r+.15*sin(3*a+5*r))
        return (x, y, h), color

    _loft(k, "溏心半蛋", 32, rings, egg, .18)


def _nori(k, width, height, phase):
    def blade(u, v):
        # 沿横向绕一圈，正反面在上下边缘合拢。中间只留薄薄一层。
        index = round(u*34)
        s = (index if index <= 16 else 33-index)/16-.5
        x = width*s
        y = .104*sin(5*x+phase)+.037*cos(11*x+6*v)+.82*v
        y += (.046 if index > 16 else -.046)*min(1, 8*v, 8*(1-v))
        z = -.48+v*(height+.112*sin(6*x)+.046*sin(14*x+phase))
        return x, y, z

    def green(x, y, z):
        shimmer = .42+.24*sin(11*x+6*z)+.2*cos(9*y-7*x)+.09*sin(17*z)
        return k.mix("0b1718", "4b5a30", shimmer)

    k.grid("烤海苔", 34, 9, blade, green, rough=.48)


def _green_onions(k):
    surface = _Surface()
    for p in k.parts[4:]:
        if p.name not in ("香油花", "烤海苔"):
            surface.add(p)
    rand = k.rng.uniform
    for _ in range(20):
        x, y = rand(-.92, 2.38), rand(1.38, 4.13)
        p = _scallion(k, k.rng, x, y, 0., rand(.244, .371), rand(.13, .91))
        lift = max(max(0., surface(a, b))-c for a, b, c in p.verts)
        p.verts = [(a, b, c+lift-.046) for a, b, c in p.verts]
        surface.add(p)


def ramen(k: Kitchen):
    k.bowl(21., 6.1)
    _stock(k, 10.5*.922)
    with k.place((-.41, 5.74, 0), rot=(0, -.22, .17)):
        _nori(k, 3.81, 4.87, 1.02)
    with k.place((3.52, 5.54, 0), rot=(0, .24, -.38)):
        _nori(k, 3.95, 4.39, 2.8)
    _bundle(k, (-6.45, -1.32), (-3.9, -9.7), (5.35, -3.45), 4, 4.35)
    _bundle(k, (-5.15, -3.55), (1.34, -10.22), (7.31, -2.24), 3, 4.96)
    _bundle(k, (-2.53, -3.85), (3.77, -6.61), (7.48, .03), 3, 3.93)
    _bundle(k, (-4., -1.96), (.20, -5.34), (3.25, -2.16), 3, 2.83)
    _bundle(k, (-.78, -4.45), (1.71, -2.5), (.06, 5.25), 4, 3.32)
    _bundle(k, (-.69, -3.23), (3.35, -.31), (1.21, 4.89), 3, 3.13)
    _bundle(k, (-2.9, 2.64), (1.6, 6.85), (6.3, 2.36), 4, 3.6)
    _bundle(k, (4.38, 3.44), (9.65, 1.26), (6.41, -3.76), 3, 3.17)
    _bundle(k, (-5.14, 4.49), (-9.81, 2.71), (-6.85, -2.84), 3, 2.72)
    with k.place((-3.89, 2.58, .81), rot=(.21, -.054, .14)):
        _chashu(k, 3.27, 1.16)
    with k.place((-4.46, -1.46, .58), rot=(.225, .012, -.095)):
        _chashu(k, 3.38, 1.91)
    with k.place((4.46, -2.45, 1.13), rot=(.31, -.036, .29)):
        _half_egg(k)
    with k.place((5.51, 1.86, 1.21), rot=(.33, .065, -.62)):
        _half_egg(k)
    _green_onions(k)


# 沿骨头的纵轴取横截面（长度比、半宽）。鸡腿从厚肉收成窄腰，末端露关节。
_LEG = (
    (0, 0), (.011, .87), (.032, 1.54), (.059, 1.91), (.09, 2.17),
    (.127, 2.4), (.16, 2.56), (.2, 2.64), (.24, 2.68), (.28, 2.72),
    (.32, 2.67), (.36, 2.55), (.4, 2.46), (.44, 2.32), (.48, 2.23),
    (.52, 2.04), (.56, 1.83), (.6, 1.63), (.64, 1.42), (.68, 1.21),
    (.72, 1.06), (.76, .99), (.8, .93), (.84, .96), (.88, 1.13),
    (.914, 1.2), (.939, 1.1), (.956, .76), (.963, .58), (.98, .59),
    (.994, .38), (1., 0),
)
_WING = (
    (0, 0), (.019, .85), (.053, 1.36), (.09, 1.62), (.135, 1.81),
    (.181, 1.94), (.224, 1.97), (.27, 2.), (.32, 1.95), (.37, 1.89),
    (.42, 1.8), (.47, 1.77), (.52, 1.67), (.57, 1.61), (.62, 1.5),
    (.67, 1.43), (.72, 1.37), (.77, 1.29), (.82, 1.27), (.87, 1.32),
    (.914, 1.28), (.95, 1.13), (.98, .82), (1., 0),
)


def _fried_piece(k, cut):
    """将翘起的酥壳边直接织入表皮，不撒一层悬空的碎粒。"""
    name, length = cut
    leg = name == "炸鸡腿"
    rings, sides = (_LEG, 34) if leg else (_WING, 26)
    rand = k.rng.uniform
    phase, heat = rand(0, tau), rand(-.05, .08)
    verts, faces, colors = [], [], {}

    def add(point, color):
        colors[point] = color
        verts.append(point)
        return len(verts)-1

    def direction(i, t):
        sweep = .65*sin(12*t+phase)+.36*cos(23*t+tau*i/sides)
        return tau*(i+sweep)/sides

    for t, radius in rings:
        for i in range(sides):
            a = direction(i, t)+rand(-.23, .23)*tau/sides
            c, s = cos(a), sin(a)
            bone = leg and t >= .963
            ridge = .045*cos(5*a-11*t)+.066*cos(3*a+phase+9*t)+.031*sin(7*a+17*t)
            rough = rand(-.041, .044)
            if bone:
                ridge, rough = .13*cos(2*a), .01*rough
            r = radius*(1+ridge+rough)
            # 横剖面错开：同一片酥壳可以斜伸跨过相邻起伏，不排成规则的烤网印。
            drift = .15*sin(3*a+phase+6*t)+.068*cos(5*a-7*t)+rand(-.046, .046)
            x = (t-.5)*length+min(1., 7*t, 8*(1-t))*drift
            y = c*r + (.24*sin(6*t+phase) if leg else .54*(2*t-1)**2)
            if leg:
                z = s*r*(.89+.09*t)+.27*sin(4*t+phase)
            else:
                # 翅中扁平，两骨之间有浅沟。
                z = s*r*(.61-.135*exp(-21*(c+.11)**2))+.14*sin(4*t+phase)
            light = .59+heat+.9*ridge+3.1*rough+rand(-.24, .24)+.17*sin(5*a-24*t)
            color = k.mix("bc7d47", "ffe1a9", light+.25) if bone else k.mix("96360a", "ffbd42", light)
            add((x, y, z), color)

    for j, (t, radius) in enumerate(rings[1:], 1):
        for i in range(sides):
            p = (j-1)*sides+i
            q = (j-1)*sides+(i+1)%sides
            corners = [p, q, q+sides, p+sides]
            angle = direction(i+.5, (rings[j-1][0]+t)*.5)
            # 吸湿的面粉会成团：一簇的卷边大致同向，簇与簇之间留出连片的金黄炸衣。
            flow = 4*angle+21*t+phase
            cluster = sin(flow)+.66*cos(7*angle-17*t)+.43*sin(3*angle-29*t+phase)
            if min(radius, rings[j-1][1]) < .75 or cluster+rand(-.65, .65) < .42:
                faces.append(corners)
                continue
            turn = round(2+1.7*cos(3*angle-14*t+phase)+rand(-.95, .95)) % 4
            a, b, c, d = corners[turn:]+corners[:turn]

            def flake(u, v, height, color):
                x, y, z = (sum(m*w for m, w in zip(axis, ((1-u)*(1-v), u*(1-v), u*v, (1-u)*v)))
                           for axis in zip(verts[a], verts[b], verts[c], verts[d]))
                # 下沿的炸衣受压贴肉，翻起的表层才有短卷边。
                height *= min(1., radius/1.38)*(.77+.24*sin(angle))
                return add((x, y+height*cos(angle), z+height*sin(angle)), color)

            # 一整张薄片轻轻鼓起，亮边下折回到焦褐的缝，不拉成单点尖锥。
            left, right = rand(.27, .72), rand(.26, .73)
            rise = rand(.097, .212)
            start, end = rand(.12, .24), rand(.76, .88)
            low = flake(start, .41*left, rise*.64, k.mix("dc7111", "ffc061", rand(.24, 1.)))
            high = flake(end, .41*right, rise*.77, k.mix("d0610b", "ffb543", rand(.36, .96)))
            u = flake(start, left, rise, k.mix("e87919", "ffe07b", rand(.34, 1.)))
            v = flake(end, right, rise*rand(.5, 1.14), k.mix("df7414", "ffdd74", rand(.46, 1.)))
            m = flake(start, left+.16, .024, k.mix("a44207", "da801c", rand(.1, .7)))
            n = flake(end, right+.16, .033, k.mix("aa4608", "e38922", rand(.13, .83)))
            faces.extend([(a, b, high, low), (low, high, v, u), (u, v, n, m), (n, c, d, m),
                          (b, c, high), (c, v, high), (c, n, v), (d, a, low), (d, low, u), (d, u, m)])

    return k.mesh(name, verts, faces, lambda *p: colors[p], rough=.62)


def fried_chicken(k: Kitchen):
    k.plate(23.5)
    # 肉端一左一右。上层的鸡腿斜靠在几块扁翅上，留出前面一只的完整轮廓。
    _pile(k, (
        (.22, -4.74, 4, ("炸鸡腿", 12.24)),
        (6.35, .52, 74, ("炸翅中", 7.43)),
        (-6.12, 1.86, -80, ("炸翅中", 7.52)),
        (0, .42, 1, ("炸翅中", 7.67)),
        (-.27, 5.13, 168, ("炸翅中", 8.06)),
        (-.13, 1.78, 168, ("炸鸡腿", 12.03)),
    ), _fried_piece)
