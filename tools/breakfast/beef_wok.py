"""黑椒牛柳、小炒黄牛肉、葱爆牛肉。厘米制，Z 朝上。"""
from math import cos, sin, tau

from kitchen import Kitchen
from pork_wok import _EDGE, _Pile, _solid
from wok_favorites import _sauce


# 顺长轴走刀，横截面从正 Y 绕过顶部。沿用炒肉的落盘工具和锅底薄汁。
_ROWS = (-1, -.94, -.78, -.59, -.41, -.23, -.04, .16, .38, .57, .76, .94, 1)
_SHORT = (-1, -.9, -.64, -.33, 0, .28, .62, .92, 1)


def _sheet(k, name, rows, across, cut, rough):
    # 卷边的薄片不能用一把三角扇封口。上下表皮在同一条刀线上逐段相连，
    # 每个四边形都沿相同的对角线剖开，弯得最狠的地方也保留肉厚。
    points, faces, colours = [], [], {}
    cols = len(across)
    count = len(rows)*cols
    for side in (-1, 1):
        for t in rows:
            for q in across:
                x, y, z, tint = cut(t, q, side*(1-.43*q**6-.16*t**8))
                points.append((x, y, z))
                colours[x, y, z] = tint
    for i in range(len(rows)-1):
        for j in range(cols-1):
            a = i*cols+j
            b = a+cols
            faces.append((a, a+1, b+1, b))
            faces.append((a+count, b+count, b+1+count, a+1+count))
    rim = [*range(0, count-cols, cols), *range(count-cols, count-1),
           *range(count-1, cols-1, -cols), *range(cols-1, 0, -1)]
    for a, b in zip(rim, rim[1:]+rim[:1]):
        faces.append((a, b, b+count, a+count))
    return k.mesh(name, points, faces, lambda *p: colours[p], rough)


def _fillet(k, rng):
    length, width = rng.uniform(2.16, 2.81), rng.uniform(.44, .61)
    depth, phase = rng.uniform(.37, .47), rng.uniform(0, tau)
    arch = rng.choice((-1, 1))*rng.uniform(.26, .71)
    tone = rng.uniform(.37, .56)
    # 牛柳切成长方厚条；过油后肌束收紧，棱边不平，细端更容易挂上深色芡。
    profile = ((1, 0), (.95, .58), (.83, .88), (.54, .98), (.28, .96), (.07, 1.04),
               (-.27, .97), (-.55, .94), (-.82, .87), (-1, .49), (-.99, -.45), (-.71, -.92),
               (.06, -1), (.77, -.9), (.97, -.53))
    rows = (-1, -.96, -.85, -.74, -.67, -.56, -.43, -.34, -.21, -.12, .02,
            .1, .19, .34, .45, .53, .68, .75, .88, .96, 1)

    def cut(t, q, h):
        grain = sin(21*t+4*q+phase)*cos(2*h-5*t)
        seam = sin(9*t-7*q+phase)
        pinch = 1+.13*sin(8*t+phase)+.125*grain-.28*t**10-.09*t
        tilt = .36*sin(3.7*t+phase)
        x = length*t + .16*q + .06*h*sin(5*t+phase)
        y = arch*(.4-t*t) + .11*cos(5*t+phase) + width*(q-tilt*h)*pinch
        z = .13*cos(4*t+phase) + depth*(h+tilt*q)*pinch + .05*grain + .027*seam
        colour = tone + .33*grain + .15*h + .18*seam - .16*t**6
        return x, y, z, k.mix("491805", "d68851", colour)

    return _solid(k, "黑椒牛柳条", profile, rows, cut, .145)


def _petal(k, rng, name):
    # 椒条随椒壁偏转，内面露出浅瓤。洋葱瓣弯得更深，两头收窄。
    onion = name == "洋葱瓣"
    length = rng.uniform(1.35, 2.10) if onion else rng.uniform(2., 2.77)
    width = rng.uniform(.44, .61)
    arch = rng.choice((-1, 1))*rng.uniform(.69, 1.07)
    phase = rng.uniform(0, tau)
    skin, pith = {"青甜椒": ("0c7714", "b6ed42"), "红甜椒": ("c20a03", "ff9c31"),
                  "洋葱瓣": ("a14d13", "ffe6a6")}[name]

    def cut(t, q, h):
        roll = .6*sin(2.4*t+phase)
        w = width*q*(1-(.67 if onion else .19)*t**4+.081*cos(6*t+phase))
        d = (.123 if onion else .223)*h + .128*q*q
        y = arch*(.39-t*t)+w*cos(roll)
        x = length*t + .19*y
        z = .18*sin(3*t+phase)+w*sin(roll)+d*cos(roll)
        tint = .56+.19*h-.36*t*t if onion else .39+.34*q*q-.21*h+.27*t**8
        return x, y, z, k.mix(skin, pith, tint+.095*cos(5*t+phase))

    return _sheet(k, name, _SHORT, (-1, -.76, -.21, .31, .77, 1), cut, .153)


def _peppercorns(k, pile):
    # 碎椒落在露出的挂芡面，不悬在牛柳之间，也不在盘底铺一层黑点。
    rng = pile.rng
    for strip in [p for p in k.parts if p.name == "黑椒牛柳条"]:
        faces = list(strip.faces)
        rng.shuffle(faces)
        left = rng.randint(3, 7)
        for face in faces:
            x, y, z = (sum(c)/3 for c in zip(*(strip.verts[i] for i in face)))
            if abs(pile.top(x, y)-z) > .003:
                continue
            if any(abs(pile.top(x+dx, y+dy)-z) > .11
                   for dx, dy in ((.1, 0), (-.1, 0), (0, .1), (0, -.1))):
                continue
            size = rng.uniform(.045, .087)
            grain = k.ell("黑椒碎", (0, 0, 0), (size, .73*size, .053),
                          rng.choice(("261209", "3f2616", "1d1109")), seg=5, rings=3,
                          rough=.33, power=.61)
            pile.rest(grain, 0, (x, y, rng.uniform(0, tau)))
            left -= 1
            if not left:
                break


def black_pepper_beef(k: Kitchen):
    pile = _Pile(k, 4726)
    rng = pile.rng
    _sauce(k, "黑椒薄芡", 5.16, .052, "471707", "ae4f0f")
    for i in range(9):
        pile.rest(_fillet(k, rng))
        pile.rest(_petal(k, rng, "红甜椒" if i % 3 == 2 else "青甜椒"))
        pile.rest(_fillet(k, rng))
        if i % 3:
            pile.rest(_petal(k, rng, "洋葱瓣"))
    pile.rest(_fillet(k, rng), pose=(.89, -4.86, .25))
    for name, pose in (("洋葱瓣", (3.99, -3.27, .73)), ("青甜椒", (-3.05, -3.96, -.62)),
                       ("红甜椒", (-3.3, .86, 1.17)), ("青甜椒", (2.6, 1.64, -.61)),
                       ("红甜椒", (2.95, -2.27, .85)), ("青甜椒", (-1.83, -2.36, -.65))):
        pile.rest(_petal(k, rng, name), pose=pose)
    for pose in ((-2.13, 1.84, .46), (1.93, -.58, .98), (-1.34, -2.43, .12),
                 (-5.39, -.14, 1.38)):
        pile.rest(_fillet(k, rng), .62, pose)
    _peppercorns(k, pile)


def _slice(k, rng, wide=False):
    # 小炒用窄片，肉边紧缩；葱爆用大薄片，翻锅时中段起伏、两头翻起。
    phase = rng.uniform(0, tau)
    if wide:
        name, dark, light = "葱爆牛肉片", "5f1c08", "ec9d58"
        length, width = rng.uniform(2.02, 2.61), rng.uniform(1.06, 1.36)
        thick, curl, rows = rng.uniform(.159, .221), .44, _ROWS
    else:
        name, dark, light = "黄牛肉片", "812907", "ffb775"
        length, width = rng.uniform(1.41, 1.89), rng.uniform(.67, .91)
        thick, curl, rows = rng.uniform(.13, .185), .31, _SHORT
    tone = rng.uniform(.36, .61)
    profile = (-1, -.89, -.64, -.36, -.02, .31, .59, .87, 1)

    def cut(t, q, h):
        ripple = sin(6*t+3*q+phase)
        fibre = sin(12*t+5*q+phase)*cos(8*q-4*t)
        taper = 1-.44*t**6+.15*sin(7*t+phase)+.086*q*cos(11*t+phase)
        y = width*q*taper+.23*cos(3*t+phase)
        # 尾部收窄时同一刀上的点仍须共线，否则细角可能翻过相邻的肉纹。
        x = length*t+.28*y*cos(phase)
        z = (curl*(t*t+.77*q*sin(3.2*t+phase))+.2*q*q+.145*ripple+.075*fibre
             + thick*h*(1-.24*t**6))
        glaze = tone+.145*h+.21*ripple+.38*fibre-.22*t**6-.1*q*q
        return x, y, z, k.mix(dark, light, glaze)

    return _sheet(k, name, rows, profile, cut, .21 if wide else .236)


def _chilli(k, rng, pickled=False):
    # 小米辣切短筒，刀口略斜，露出浅色内壁。
    phase = rng.uniform(0, tau)
    radius, length = rng.uniform(.31, .435), rng.uniform(.23, .54)
    if pickled:
        name, skin, heart = "黄泡椒", "ad6907", "ffdb45"
    else:
        name, skin, heart = "小米辣圈", "f20503", "ff7c2c"
    profile = ((-1, .94), (-.79, 1), (.12, 1), (.87, 1), (1, .96),
               (1, .61), (.71, .55), (-.62, .55), (-1, .6))
    colours = {}

    def point(u, v):
        a = tau*u
        t, r = profile[round(v*len(profile))]
        s = radius*r*(1+.075*cos(3*a+phase)+.04*sin(t+a))
        y, z = s*cos(a), s*.91*sin(a)
        xyz = t*length+.35*y-.27*z, y+.043*t*t, z
        tint = .096+.084*cos(a+phase)+1.31*(1-r)+.15*abs(t)**8
        colours[xyz] = k.mix(skin, heart, tint)
        return xyz

    with k.place(rot=(0, rng.uniform(-1.17, 1.17), 0)):
        return k.grid(name, 9, len(profile), point, lambda *p: colours[p], wrap_v=True, rough=.16)


def _stem(k, rng):
    half, phase = rng.uniform(1.14, 1.95), rng.uniform(0, tau)

    def cut(t, q, h):
        x = half*t+.034*q
        y = .093*q+.092*sin(3*t+phase)
        z = .081*h+.067*cos(2*t+phase)
        return x, y, z, k.mix("2c8416", "c8eb51", .43+.24*h+.17*t)

    return _solid(k, "香菜梗", _EDGE, (-1, -.63, -.31, .04, .37, .69, 1), cut, .24)


def _leaf(k, rng):
    # 香菜叶顺中脉拱起，叶缘分瓣；叶基窄，最前的裂片短而圆。
    half, phase = rng.uniform(.79, 1.03), rng.uniform(0, tau)
    lobes = ((-1., .055), (-.48, .48), (-.29, .62), (-.2, .38), (.1, .69), (.28, .71),
             (.34, .42), (.57, .58), (.7, .49), (.72, .25), (.95, .21), (1., .08))
    widths = dict(lobes)

    def cut(t, q, h):
        y = widths[t]*q
        x = half*t+.08*y
        z = .046*h+.118*(1-q*q)+.088*sin(4*t+phase)*q
        tint = .26+.29*h+.13*sin(6*t+phase)+.26*(1-abs(q))**5
        return x, y, z, k.mix("0c5615", "73cc35", tint)

    return _sheet(k, "香菜叶", tuple(widths), (-1, -.44, 0, .41, 1), cut, .31)


def hunan_beef(k: Kitchen):
    pile = _Pile(k, 627)
    rng = pile.rng
    _sauce(k, "黄牛肉辣油", 5.39, .041, "922604", "ff8008")
    for a in (-2.53, -1.18, -.23, .82, 2.32):
        for side in (-1, 1):
            pose = 5.83*cos(a)-side*.44*sin(a), 5.83*sin(a)+side*.44*cos(a), a+.71*side
            pile.rest(_leaf(k, rng), .77, pose)
    for i in range(17):
        pile.rest(_slice(k, rng), .68)
        pile.rest(_chilli(k, rng, pickled=i % 4 == 2), .16)
        pile.rest(_slice(k, rng), .68)
        pile.rest(_stem(k, rng), .42)
    for pose in ((-2.48, -2.03, -.48), (.26, 1.55, .74), (2.79, -.65, -1.18),
                 (.56, -3.58, .04)):
        pile.rest(_slice(k, rng), .67, pose)
    for pose in ((-3.54, -2.68, -1.97), (4.08, .23, -.74)):
        pile.rest(_leaf(k, rng), .77, pose)
    for x, y in ((-3.36, 2.07), (-1.87, 1.32), (2.92, -.46), (-1.7, -4.22),
                 (-.86, -1.7), (1.14, -2.16), (3.73, -3.16), (1.73, 2.24)):
        pile.rest(_chilli(k, rng), .13, (x, y, rng.random()*tau))
    for i, (x, y) in enumerate(((-4.6, .61), (-2.07, -2.54), (-.5, 2.66), (.3, -.64),
                                (2.72, -1.77), (3.52, 1.73), (1.47, -4.12))):
        pile.rest(_chilli(k, rng), .12, (x, y, rng.random()*tau))
        pile.rest(_chilli(k, rng, pickled=i % 3 == 1), .12, (x+.84, y+.26, rng.random()*tau))
        pile.rest(_stem(k, rng), .4, (x-.48, y+.9, rng.uniform(-1.5, 1.5)))
        for _ in range(2):
            garlic = k.ell("蒜粒", (0, 0, 0), (.216, .146, .128), "ffc669",
                           seg=6, rings=3, power=.61, rough=.24)
            pile.rest(garlic, 0, (x+rng.uniform(-.8, .85), y-rng.uniform(.42, .94), i))


def _white(k, pile, pose=None):
    # 斜切前保留葱白的椭圆截面；刀面向外展开两层葱衣，再沿葱身转到另一头。
    rng = pile.rng
    length, radius = rng.uniform(1.27, 1.87), rng.uniform(.51, .7)
    phase, shear = rng.uniform(0, tau), rng.uniform(.64, .93)
    if sin(phase) < 0:
        shear = -shear
    profile = ((-1, 0), (-1, .52), (-1, .68), (-1, .84), (-1, .96),
               (-.91, 1), (-.63, 1), (-.29, 1), (.02, 1), (.33, 1), (.66, 1), (.93, 1),
               (1, .96), (1, .84), (1, .68), (1, .52), (1, 0))
    colours = {}

    def point(u, v):
        t, r = profile[round(v*(len(profile)-1))]
        q, h = r*cos(tau*u), r*sin(tau*u)
        x = length*t + shear*q - .36*h
        y = radius*q*(1+.09*t) + .147*sin(2*t+phase)
        z = radius*.56*h + .14*t*t + .105*q*cos(3*t+phase)
        if abs(t) == 1:
            core = .58 if r == .68 else .9-.34*r**6
            tint = k.mix("b07f32", "fffbd7", core)
        else:
            stripe = .12*cos(5*tau*u+phase)
            tint = k.mix("518414", "ffefad", .59-.32*t+.14*h+stripe)
            char = sin(7*t+phase)*cos(4*tau*u+phase)
            tint = k.mix(tint, "99400b", .96*(char-.32))
        colours[x, y, z] = tint
        return x, y, z

    white = k.grid("斜切葱白", 12, len(profile)-1, point, lambda *p: colours[p], rough=.19)
    # 葱白比葱叶硬，露芯的斜切口不能跟着下层肉片的起伏急折。
    pile.rest(white, .33, pose)


def _greens(k, rng):
    # 葱青出锅时塌成弯片，仍能看见一侧折起的内壁和纵向筋纹。
    half, width = rng.uniform(1.41, 2.14), rng.uniform(.52, .76)
    phase = rng.uniform(0, tau)
    profile = (-1, -.88, -.62, -.31, -.06, .24, .56, .86, 1)

    def cut(t, q, h):
        x = half*t+.48*q
        y = width*q*(1+.08*sin(4*t+phase))+.23*cos(3*t+phase)
        z = .095*h+.27*q*q+.32*q*sin(2*t+phase)+.16*cos(4*t+phase)
        seam = .15*sin(13*q+phase)
        tint = .27+.17*h+.17*t+.19*q*q+seam
        return x, y, z, k.mix("084618", "9bda31", tint)

    return _sheet(k, "葱青", _SHORT, profile, cut, .185)


def scallion_beef(k: Kitchen):
    pile = _Pile(k, 2844)
    rng = pile.rng
    _sauce(k, "葱爆酱汁", 5.83, .075, "62250a", "c27523")
    for _ in range(8):
        pile.rest(_slice(k, rng, True), .75)
        _white(k, pile)
        pile.rest(_slice(k, rng, True), .75)
        pile.rest(_greens(k, rng), .59)
    for pose in ((-.55, -4.86, -.18), (-1.62, 3.96, .49), (2.7, -.4, -1.29), (-1.38, -2.65, -.58)):
        pile.rest(_slice(k, rng, True), .75, pose)
    for pose in ((1.28, 1.72, 2.79), (-3.71, -.95, .93), (1.86, -3.65, -.65)):
        _white(k, pile, pose)
    for pose in ((-1.3, .28, -.78), (4.22, -.4, .94)):
        pile.rest(_greens(k, rng), .64, pose)
    _white(k, pile, (-3.15, -3.84, -.72))
    pile.rest(_slice(k, rng, True), .76, (4.06, -3.29, 1.06))
