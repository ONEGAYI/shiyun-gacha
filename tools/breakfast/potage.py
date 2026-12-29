"""早餐热碗：松花皮蛋瘦肉粥、胡辣汤。坐标和长度单位为厘米。"""
from collections import defaultdict
from math import copysign, cos, exp, floor, hypot, pi, sin, sqrt, tau
from random import Random


def _pow(x, e):
    return copysign(abs(x)**e, x)


def _soup(k, ingredients, rice):
    """先入料再浇汤。沿将露未露的食材做弯月面，水线以下只透出一层底色。"""
    near = defaultdict(list)
    for p in ingredients:
        for (x, y, z), color in zip(p.verts, p.colors):
            if z > -.22:
                # 影响半径不足 .6 cm，预先放到相邻的采样格。
                for i in range(floor(x-.6), floor(x+.6)+1):
                    for j in range(floor(y-.6), floor(y+.6)+1):
                        near[i, j].append((x, y, min(.55, z), color))

    rng = Random(310)

    def surface(u, v):
        # 方格连续铺到圆边。碗心与外圈的米花、汤褶有相近的取样间距。
        a, b = 2*u-1, 2*v-1
        x, y = 8.22*a*sqrt(1-b*b/2), 8.22*b*sqrt(1-a*a/2)
        rim = (hypot(x, y)/8.22)**26
        tide = .5*sin(1.6*x+cos(y)) + .3*cos(2*y-.7*sin(x)) + .2*sin(4*x+3*y)
        lift = ghost = 0.
        tint = (0, 0, 0)
        for cx, cy, h, color in near[floor(x), floor(y)]:
            d2 = (x-cx)**2 + (y-cy)**2
            lift = max(lift, .62*(h+.11) - 1.55*d2)
            strength = min(1., .75+2.9*h) - 3.3*d2
            if strength > ghost:
                ghost, tint = strength, color
        if rice:
            # 粥底绵白，起伏处微透米黄色；熬开的米花之间不留黑缝。
            curd = .51*sin(5.3*x+3*sin(2*y))*cos(6.8*y+1.2*cos(5*x)) + rng.uniform(-.58,.58)
            z = .05 + .062*tide + .098*curd + .43*lift
            base = k.mix("d6c7b3", "fffef9", .77 + .13*tide + .21*curd - .22*rim)
            c = k.mix(base, tint, .13*ghost)
        else:
            # 浓芡贴着料的褶子爬升。宽的缓坡保留窗光，平静处不加规则波纹。
            z = .027*tide + lift + .038*ghost
            base = k.mix("5e2011", "bc5822", .49 + .27*tide + .23*rim + .57*lift)
            c = k.mix(base, tint, .56*ghost)
        z += .084*rim
        paint[x, y] = c
        return x, y, z

    n = 70 if rice else 72
    paint = {}
    part = k.grid("米糜" if rice else "胡椒汤", n, n, surface, lambda x, y, z: paint[x, y],
                  wrap_u=False, rough=.32 if rice else .14)

    def coord(x, y):
        # 上面方格到圆盘映射的逆变换，返回连续格号。
        p, q = 2+x*x-y*y, sqrt(8)*x
        return (.5 + .25*(sqrt(p+q)-sqrt(p-q)))*n

    def level(x, y):
        a, b = x/8.22, y/8.22
        u, v = coord(a, b), coord(b, a)
        i, j = floor(u), floor(v)
        h = i+j*(n+1)
        s, t = u-i, v-j
        verts = part.verts
        # Kitchen.grid 每格沿左下到右上的对角线剖分。
        mid = h+1 if s > t else h+n+1
        return ((1-max(s,t))*verts[h][2] + abs(s-t)*verts[mid][2] + min(s,t)*verts[h+n+2][2])

    # 食材越靠近水线，挂的粥浆/芡汁越厚；切口和翻起的边仍显原色。
    for p in ingredients:
        for i, (x, y, z) in enumerate(p.verts):
            d = z-level(x, y)
            if rice:
                p.colors[i] = k.mix(p.colors[i], "faf2df", .51-3.6*d)
            else:
                p.colors[i] = k.mix(p.colors[i], "953d12", .64-3.65*d)
    return level


def _egg(k, phase, center):
    """横切后再改刀：保留一段弧皮，刀口可以切偏蛋黄，也可以只切到蛋白。"""
    n = 11 if center is not None else 5
    skew = sin(phase)
    vertices, faces = [], []
    for j in range(n+1):
        for i in range(n+1):
            u, v = 2*i/n-1, j/n
            x = (.53+.42*v+.16*skew)*u + .26*skew*v
            y = -.77 + (1.73 - .49*u*u)*v + .27*skew*u
            z = .47 - .027*u*u + .024*sin(8*x-3*y+phase)
            if center is not None:
                z += .042*cos(9*x+phase)*sin(11*y) * (1-v)
            m = len(vertices)
            vertices.append((x, y, z))
            if i and j:
                faces.append((m-n-2, m-n-1, m, m-1))

    # 很窄的倒角捕捉高光，侧壁从刀口收向圆弧形的底皮。
    end = (n+1)**2-1
    ring = [*range(n), *range(n, end, n+1), *range(end, end-n, -1),
            *range(end-n, 0, -n-1)]
    above = ring
    for r, drop in ((1.045,.055), (1.03,.27), (.86,1.05)):
        row = []
        for m in ring:
            x, y, z = vertices[m]
            row.append(len(vertices))
            vertices.append((r*x, r*y, z-drop))
        for i in range(len(row)):
            faces.append((above[i-1], row[i-1], row[i], above[i]))
        above = row
    vertices.append((0, 0, -.62))
    for i in range(len(above)):
        faces.append((above[i-1], len(vertices)-1, above[i]))

    def cut(x, y, z):
        # 凝冻薄边透琥珀，厚处红褐近黑。偏心青灰断层过渡到墨绿的溏心。
        fleck = sin(13*x+7*y+phase)*cos(11*y-2*x)
        edge = max(abs(x-.11*skew), y+.38*x*x, -.98*y)
        honey = -.14+.15*fleck + 1.13*edge**5 + .11*y + .24*sin(3*x+phase)
        jelly = k.mix("1d1314", "cc761f", honey)
        if center is None:
            return jelly
        r = hypot((x-center)*1.08, (y+.46)*.7) + .022*fleck
        ink = k.mix("111613", "43512b", .39 + .34*fleck + .28*sin(7*x+phase))
        rim = k.mix("384c42", "8d9a7a", (r-.49)*2.9 + .39*fleck)
        yolk = k.mix(ink, rim, (r-.45)*11)
        return k.mix(yolk, jelly, (r-.71)*26 + max(0., .31-z)*2)

    k.mesh("皮蛋凝冻" if center is not None else "皮蛋碎角",
           vertices, faces, cut, rough=.14)


def _pork(k, rng, x, y, angle, count, length, lift):
    """顺纹拆开的熟肉，一端散丝，另一端埋在粥里。"""
    with k.place(offset=(x, y, 0), rot=(0, 0, angle)):
        for j in range(count):
            phase = rng.random()*tau
            width = rng.uniform(.152, .239)
            dx = rng.uniform(-.75, .72)
            dy = .23*(j-(count-1)/2)
            bend = rng.uniform(-.7, .7)
            size = length*rng.uniform(.72, 1.23)
            arch = lift*rng.uniform(.79, 1.21)

            def axis(t):
                return (dx+size*(t-.5), dy+bend*(t-.45)+.33*sin(6*t+phase)+.12*sin(12*t-phase),
                        -.23 + arch*sin(pi*t) + .075*cos(9*t+phase))

            def thread(u, v):
                a = tau*u
                x, y, z = axis(v)
                if v == 0 or v == 1:
                    return x, y, z
                r = width*sin(pi*v)**.34*(.95+.18*sin(20*v+phase))
                twist = .62*sin(5*v+phase)
                b, c = r*cos(a), .68*r*sin(a)
                return x, y+b*cos(twist)-c*sin(twist), z+b*sin(twist)+c*cos(twist)

            k.grid("瘦肉丝", 8, 11, thread,
                   lambda x, y, z: k.mix("c87954", "ffe1c7",
                                         .42+.76*z+.15*cos(23*y-4*x+phase)), rough=.39)
            for sign in (-1, 1):
                start = rng.uniform(.05, .41)
                extent = rng.uniform(.39, .63)
                path = []
                for i in range(7):
                    t = i/6
                    a, b, c = axis(start+extent*t)
                    path.append((a, b+sign*width*(.26+.23*sin(5*t)+1.9*t**3),
                                 c+width*(.51+.19*sin(5*t+phase))-.13*t**3))
                k.tube("肉丝肌理", path, [.016,.037,.047,.05,.039,.029,.009],
                       "ffe2c7" if sign == 1 else "ffd6b9", sides=4, rough=.4)


def _rice(k, rng, level):
    for _ in range(49):
        a, r = tau*rng.random(), 7.18*sqrt(rng.random())
        for _ in range(rng.randint(1, 3)):
            x, y = r*cos(a)+rng.uniform(-.29,.29), r*sin(a)+rng.uniform(-.26,.26)
            w = rng.uniform(.21,.33)
            h = rng.uniform(.035,.069)
            angle = rng.random()*pi

            def grain(u, v):
                b = tau*u
                # 泡开的米粒贴合周围的粥底，米浆从两侧漫上来，只见软脊。
                s, z = [(0,-.18), (1,-.091), (.82,-.023), (.49,.49*h), (0,h)][round(4*v)]
                dx, dy = w*s*cos(b), .162*s*sin(b)+.03*s*s*cos(2*b)
                px = x+dx*cos(angle)-dy*sin(angle)
                py = y+dx*sin(angle)+dy*cos(angle)
                return px, py, level(px,py)+z

            k.grid("开花米粒", 7, 4, grain, "fffaf1", rough=.29)


def _scallions(k, rng, level):
    for x, y, count in [(-.38,.48,10), (.9,-.4,6), (-3.64,1.34,3), (2.8,2.19,2),
                        (3.17,-2.9,2), (-2.6,-2.15,2)]:
        for _ in range(count):
            a, r = rng.random()*tau, rng.uniform(.1, 1.16)
            px, py = x+r*cos(a), y+r*sin(a)
            s = rng.uniform(.72, 1.23)
            with k.place(offset=(px,py,level(px,py)+.09*s),
                         rot=(rng.uniform(-1.12,1.24),rng.uniform(-.6,.6),rng.random()*tau),
                         scale=(1.14*s,.86*s,s)):
                k.lathe("小葱圈", [(.16,-.15),(.255,-.18),(.25,.13),(.226,.185),(.155,.17),(.16,-.15)],
                        lambda a,b,c: k.mix("218519","d1ff70",
                                            .46+1.3*c+5*(.2-hypot(a,b))),
                        seg=9, rough=.34)

    for i in range(5):
        a = rng.uniform(-1.13,.26)
        with k.place(offset=(.21+.12*i,.83-.22*i,0), rot=(0,0,a), scale=(.82,.99,.86)):
            k.tube("姜丝", [(-1.65,0,-.15),(-.76,.11,.56),(.06,.04,.78),(.74,-.04,.59),
                            (rng.uniform(1.2,1.7),.06,-.13)], [.016,.074,.085,.058,.018],
                   "ffe080", sides=5, rough=.34)


def congee(k):
    rng = Random(6307)
    k.bowl(diameter=17.6)
    start = len(k.parts)
    # 近处可见横断面，背后只露侧边；几块碎角随肉丝散开。
    eggs = [(-2.06,-.29,.08,-.32,1.29,.38,-.14,.26), (-1.36,.94,.015,.79,.9,-.18,.41,-.27),
            (1.77,1.34,-.08,1.89,1.01,.27,.28,-.38), (2.61,-.72,.0,-1.37,1.14,.33,-.29,.29),
            (.59,-2.41,-.14,2.64,.98,.22,.24,-.12), (-4.19,1.98,-.16,.13,.77,.33,-.2,-.49),
            (3.94,2.13,-.2,-.57,.74,-.16,.3,.48), (-2.15,-3.65,-.23,.94,.71,.34,-.1,.37)]
    for i, (x,y,z,a,s,tilt,lean,center) in enumerate(eggs):
        with k.place(offset=(x,y,z), rot=(tilt,lean,a), scale=(s,.79*s,.83*s)):
            _egg(k, i*1.71, center)
    for x,y,z,a,s in [(-3.54,-.65,-.1,.73,.57), (.63,3.4,-.17,-.38,.52),
                      (3.94,-2.39,-.21,1.23,.47), (-.74,-2.49,-.08,.21,.58),
                      (-5.15,-1.53,-.11,-.71,.52), (2.1,-3.99,-.18,.39,.53),
                      (1.24,.3,-.06,2.1,.71)]:
        with k.place(offset=(x,y,z), rot=(.33,-.29,a), scale=s):
            _egg(k, a, None)
    for group in [(-2.01,2.01,-.53,4,3.96,.51), (-.21,-1.37,-.48,4,3.57,.71),
                  (-3.61,-1.96,.47,3,3.1,.44), (3.78,.56,.94,3,3.68,.52),
                  (.08,3.54,.52,2,3.52,.24), (.73,-3.36,-.48,2,3.1,.51)]:
        _pork(k, rng, *group)
    level = _soup(k, k.parts[start:], True)
    _rice(k, rng, level)
    _scallions(k, Random(127), level)


def _gluten(k, rng):
    """手撕面筋：顺着拉长的气孔做凹窝，边缘扯成不规则的薄瓣。"""
    phase = rng.random()*tau
    pores = [(rng.uniform(-1.16,1.16), rng.uniform(-.62,.62), rng.uniform(.105,.22))
             for _ in range(14)]

    def hollow(x, y):
        return max(0., max(1-(.68*(x-a)**2+(y-b)**2)/w**2 for a,b,w in pores))

    def crumb(u, v):
        a, b = tau*u, pi*(v-.5)
        r = cos(b)**.66 if 0 < v < 1 else 0.
        r *= 1 + .12*sin(5*a+phase+2*b) + .075*sin(9*a-phase-3*b)
        x = 1.24*r*cos(a)
        y = .67*r*sin(a)*(1+.26*x) + .12*cos(4*x+phase)
        z = .55*_pow(sin(b),.72)
        z += .081*sin(5*x+phase)*cos(9*y-x) + .059*sin(15*y+7*x)
        z += .076*cos(x*3+phase)
        if b > 0:
            z -= .19*hollow(x, y)*sin(b)**.48
        return x,y,z

    def sponge(x, y, z):
        return k.mix("79340f", "ffdc8b", .34 + z - 1.13*hollow(x,y) + .26*sin(x*8-y*5))

    k.grid("手撕面筋", 27, 15, crumb, sponge, rough=.29)


def _ribbon(k, rng, name, length, width, lift):
    """刀切的豆皮、窄海带和牛肉薄片交替翻面，中央偶有一段出汤。"""
    beef = name == "酱牛肉片"
    phase = rng.random()*tau
    turns = rng.uniform(4.6,9.8)
    amp = rng.uniform(.31,.68)
    h = .083 if beef else .031

    def sheet(u, v):
        a = tau*u
        x = length*(v-.5)
        y = amp*sin(6*v+phase) + .18*sin(12*v)
        z = -.34 + lift*sin(pi*v) + .096*cos(13*v+phase)
        if v == 0 or v == 1:
            return x,y,z
        twist = (.48 if beef else 1.22)*sin(turns*v+phase)
        w = width*(.87+.18*sin(13*v+phase)+.08*cos(21*v)) * sin(pi*v)**.23
        b, c = w*_pow(cos(a),.45), h*_pow(sin(a),.45)
        if beef:
            z += .047*sin(16*v+10*b) + .081*b*b
        return x, y+b*cos(twist)-c*sin(twist), z+b*sin(twist)+c*cos(twist)

    def glazed(x, y, z):
        if beef:
            return k.mix("592214", "c9814b", .2+.79*z+.26*cos(18*y-7*x))
        if name == "海带丝":
            return k.mix("101817", "41451c", .16+.58*z+.19*sin(7*x+3*y))
        return k.mix("b45b1b", "ffdc91", .28+z+.16*sin(x*5+y*3))

    k.grid(name, 10 if beef else 7, 15 if beef else 20, sheet, glazed, rough=.32 if beef else .2)


def _ear(k, phase):
    # 木耳是厚薄不一的卷片，耳背压进汤里，折边翻出一条发亮的深色褶。
    def fold(u, v):
        t = tau*u
        x = 2.86*(v-.5)
        y = .38*sin(5*v+phase)+.15*cos(12*v+phase)
        z = -.42+.84*sin(pi*v)+.06*cos(17*v+phase)
        if v == 0 or v == 1:
            return x,y,z
        a = .64*sin(8*v+phase) + .12
        w = sin(pi*v)**.28*(.74+.1*cos(15*v+phase))
        b = w*_pow(cos(t),.58)
        c = .095*_pow(sin(t),.58) + .48*b*b
        z += .107*sin(20*v+phase)*abs(b)
        return x, y+b*cos(a)-c*sin(a), z+b*sin(a)+c*cos(a)

    k.grid("卷边木耳", 12, 26, fold,
           lambda x,y,z: k.mix("130f12","492019",.13+.36*z+.21*cos(5*x+3*y)),
            rough=.14)


def _peanut(k, phase):
    def skin(u, v):
        a, t = tau*u, pi*v
        r = sin(t)*(1 + .095*cos(3*t+phase) - .15*sin(t)**14)
        ridge = 1-.19*max(0.,sin(a))**8
        return -.641*cos(t), .346*r*cos(a), .364*r*sin(a)*ridge

    k.grid("熟花生", 11, 8, skin,
           lambda x,y,z: k.mix("a9441c","ffc26b",.53+.88*z-.29*exp(-85*y*y)),
           rough=.25)


def _coriander(k, phase):
    k.tube("香菜茎", [(-.82,0,-.18),(-.34,.05,.076),(0,0,.12),(.39,0,.14)],
           [.047,.052,.042,.025], "93a432", sides=5, rough=.32)
    for j, a in enumerate((-1.04,-.57,.06,.61,1.17)):
        def leaf(u, v):
            t = tau*u
            w = .27*sin(pi*v)**.6*(.55+.7*v)*(1+.25*sin(18*v+phase))
            x = (1.22-.12*abs(j-2))*v + .076*cos(t)*sin(pi*v)
            y = w*cos(t)
            z = (.085+.061*sin(5*v+j)+.025*sin(t))*sin(pi*v) + .28*abs(y)
            return x,y,z

        with k.place(offset=(0,0,.12), rot=(.24*sin(j+phase),.055,a)):
            k.grid("香菜叶", 6, 9, leaf,
                   lambda x,y,z: k.mix("285518","abca44",.37+.26*x+.23*cos(17*y)),
                   rough=.33)


def _season(k, rng, level):
    for _ in range(57):
        r, a = 7.72*sqrt(rng.random()), rng.random()*tau
        x, y = r*cos(a), r*sin(a)
        s = rng.uniform(.021,.054)
        # 碗落桌时胡椒末会随固体轻移，只在平缓处露出，陡坡上的随芡汁没入汤里。
        z = level(x, y)
        if z < .026:
            k.ell("碎胡椒", (x,y,z-.019), (s,.76*s,.04),
                  rng.choice(("572415","793212","482318")), seg=4, rings=2, rough=.31)

    for x,y in [(-5.4,-2.46),(-2.42,4.39),(4.92,3.96),(4.53,-3.2),
                (1.27,-5.5),(-.12,2.03),(-1.72,-1.96),(5.78,.23)]:
        for _ in range(rng.randint(4,8)):
            a, r = rng.random()*tau, rng.uniform(.15,1.18)
            cx, cy = x+r*cos(a), y+r*sin(a)
            w = rng.uniform(.035,.138)
            k.ell("红油花", (cx,cy,level(cx,cy)-.012), (w,.86*w,.038),
                  "ce4512", rot=(0,0,a), seg=6, rings=3, rough=.15)


def hulatang(k):
    rng = Random(7129)
    k.bowl(diameter=17.6)
    start = len(k.parts)
    for x,y,z,a,s in [(-2.37,.13,.3,.46,1.13), (2.74,2.21,.06,-.98,.92),
                      (1.9,-2.56,.23,.26,.98), (-4.68,-2.41,-.06,-.44,.85),
                      (-1.31,4.68,-.08,.75,.74), (5.02,-.11,-.18,-.34,.85)]:
        with k.place(offset=(x,y,z), rot=(.1,-.14,a), scale=s):
            _gluten(k, rng)
    for x,y,z,a,s in [(-4.31,1.6,.075,1.83,1.01), (-.33,2.5,-.08,-.41,1.02),
                      (2.88,-.08,.13,.55,1.12), (-1.41,-3.42,.06,.55,1.12)]:
        with k.place(offset=(x,y,z), rot=(.08,-.14,a), scale=(s,s,.73*s)):
            _ear(k, rng.random()*tau)
    for name,width,slices in [
            ("海带丝",.26,[(-4.1,-.82,1.02,4.2,.69),(-2.75,2.3,-.31,5.6,.6),(.4,-1.06,-.38,4.6,.64),
                         (1.19,4.03,.69,4.2,.53),(3.73,-1.14,1.33,3.71,.62),
                         (2.33,-4.72,.27,5.51,.72),(-2.85,-3.57,-.93,3.94,.73)]),
            ("豆皮丝",.29,[(-5.58,.07,1.27,5.65,.72),(-2.34,3.24,.27,4.38,.69),
                         (.12,-1.68,-.25,4.4,.81),(-3.37,-2.48,.8,5.73,.64),
                         (1.16,1.08,1.14,5.26,.73),(5.12,1.91,-.55,4.51,.8),
                         (3.73,-3.3,1.18,3.65,.55),(-.68,-4.76,.83,4.6,.51)]),
            ("酱牛肉片",.43,[(.33,.22,-.64,2.33,.76),(-2.61,-1.58,.35,2.96,.58),
                          (-3.66,3.45,-.24,2.17,.64),(3.96,-2.16,-.4,2.44,.7),
                          (.21,-3.43,1.06,2.22,.58)])]:
        for x,y,a,size,lift in slices:
            with k.place(offset=(x,y,0), rot=(0,0,a)):
                _ribbon(k,rng,name,size,width,lift)
    for x,y,z,a in [(-4.39,-1.62,.27,.57),(-1.43,-1.31,.13,-.37),(1.82,2.2,.23,1.19),
                    (2.72,-3.88,.085,-.91),(-3.47,4.18,.12,.46),(4.32,.58,.02,1.22)]:
        with k.place(offset=(x,y,z), rot=(.17,.31,a), scale=rng.uniform(.8,1.04)):
            _peanut(k, rng.random()*tau)

    level = _soup(k, k.parts[start:], False)
    _season(k, rng, level)
    for x,y,a,s in [(-.57,.64,2.2,.96), (.34,.44,.31,.74)]:
        with k.place(offset=(x,y,level(x,y)), rot=(0,0,a), scale=s):
            _coriander(k, rng.random()*tau)
