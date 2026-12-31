"""黄焖鸡、土豆烧鸡和水煮鱼。砂锅和鱼碗以汤面为零，浅碟以碟心为零，单位厘米。"""
from math import cos, exp, pi, radians, sin, sqrt, tau

from garden_wok import _rest
from glazed_meats import _loft, _pile
from kitchen import Kitchen
from noodler import _Surface
from simmered_dishes import _broth, _chilli, _scallion, _signed
from wok_favorites import _sauce


def _thigh(k, length, bone, yellow):
    """剁开的腿肉：肌肉沿骨头收缩，皮的下沿卷出一道深褶，部分斩口露出骨髓。"""
    rand = k.rng.uniform
    phase, roll = rand(0, tau), rand(-.64, .48)
    width, depth = rand(1.31, 1.55), rand(1.06, 1.33)
    base, skin = ("732306", "ffb347") if yellow else ("701507", "ef8638")
    rings = [(-1, 0), (-.96, .52), (-.85, .81), (-.71, .96)]
    rings += [(t/9, 1.) for t in range(-6, 7)]
    rings += [(.79, .94), (.93, .85), (.99, .68), (1., .48)]
    if bone:
        rings += [(1., .31), (1.11, .29), (1.115, .24), (1.1, .17), (1.05, .12)]
    rings.append((1., 0.))

    def slice_at(a, ring):
        t, r = ring
        c, s = cos(a), sin(a)
        meat = min(1., max(0., (r-.31)/.47))
        fold = sin(4*a-3*t+phase)+.57*cos(7*a+6*t)+.46*cos(13*t-2*a+phase)
        shoulder = 1-(.21 if bone else .06)*t+.12*sin(3*a+phase+t)+.087*cos(5*t+phase)
        rim = sin(a+roll)+.22+.25*sin(6*t+phase)
        tuck = exp(-(rim/.18)**2)
        pore = sin(17*t+8*a)*cos(7*t+4*a+phase)
        pleat = sin(16*t+2.7*cos(2*a+phase))+.57*cos(11*a-5*t)
        bulge = r*(1+meat*(shoulder-1+.073*fold-.12*tuck+.046*pleat))
        y = width*bulge*_signed(c, .83)+.23*sin(phase+3*t)
        z = depth*bulge*_signed(s, .77)+.16*cos(phase+4*t)
        # 斩断的骨头偏向肉块一侧，周围留一圈深色的肌肉纤维。
        y += .19*t*(1-meat)
        z -= .14*(1-meat)
        # 刀口各圈共用斜切面；肌肉上的细褶在碰到刀口前收住，不能翻进骨圈。
        wrinkle = .075*r*fold*meat*max(0., min(1., (.93-t)/.24))
        x = .5*length*t+.09*y-.12*z+wrinkle
        grain = .12*fold+.14*sin(17*y+2*x)+.17*pore
        flesh = k.mix("521308", "f0a359", .43+grain+.13*s+.09*cos(phase))
        glaze = k.mix(base, skin, .69+grain+.14*pleat+.15*cos(phase)-.58*tuck)
        color = k.mix(flesh, glaze, meat*(.73+2.6*rim))
        if t > 1:
            color = (k.mix("632207", "b15f26", .42+grain) if r < .18
                     else k.mix("b76d27", "ffdda1", .69+grain))
        elif r == 0 and bone and t == 1:
            color = "42180d"
        return (x, y, z), color

    return _loft(k, "带皮鸡块", 22, rings, slice_at, .175)


def _drape(top, part):
    """整圈椒皮一起向低处倾斜，内外壁不能各找各的支点。"""
    cx = sum(x for x, _, _ in part.verts)/len(part.verts)
    cy = sum(y for _, y, _ in part.verts)/len(part.verts)
    contacts = [(x-cx, y-cy, max(0., top(x, y)-.06)-z) for x, y, z in part.verts]

    def support(a, b):
        h = max(gap-a*x-b*y for x, y, gap in contacts)
        return h+.18*(a*a+b*b), h, a, b

    # 只加同一个斜面高度，保留切口处的相对厚度和原有弯曲。
    sx = sy = 0.
    for step in (.4, .2, .1, .05):
        _, height, sx, sy = min(support(sx+i, sy+j) for i in (-step, 0, step)
                                 for j in (-step, 0, step))
    part.verts = [(x, y, z+height+sx*(x-cx)+sy*(y-cy)) for x, y, z in part.verts]
    top.add(part)


def _pot(k):
    # 乌釉砂锅，锅肩外翻，锅耳与卷口连成一体。两只耳朵留在刚性组里。
    profile = [(0, -4.1), (5.4, -4.1), (5.9, -4.36), (6.5, -4.36), (6.76, -4.2),
               (7.5, -4.), (8.41, -3.63), (9., -2.96), (9.43, -1.72), (9.53, -.65),
               (9.5, -.23), (9.62, -.18), (9.71, .01), (9.7, .48), (9.62, .64),
               (9.45, .72), (9.24, .72), (9.07, .63), (8.99, .45), (8.95, 0),
               (8.82, -1.54), (8.55, -2.48), (7.98, -3.03), (7.01, -3.39), (0, -3.39)]

    def glaze(x, y, z):
        return k.mix("10101a", "50382c", .34+.19*cos(4*z)+.12*sin(x+y))

    k.lathe("釉碗 · 乌釉砂锅", profile, glaze, seg=72, rough=.24)
    for angle in (0, pi):
        with k.place(rot=(0, 0, angle+.1)):
            k.ell("釉碗 · 砂锅耳", (10.02, 0, -.18), (.94, 3.17, .46),
                  glaze, seg=22, rings=8, power=.85, rough=.24)


def _cap(k):
    """花菇剞两刀：中心切得深，十字的四梢渐窄，临近卷边收刀。"""
    phase = k.rng.random()*tau
    rings = ((0, -.84), (.26, -.8), (.38, -.62), (.72, -.53), (.91, -.56),
             (.995, -.36), (1., -.15), (.97, .08), (.88, .34), (.77, .56),
             (.64, .73), (.5, .84), (.31, .92), (.15, .97), (0, .99))

    def crown(a, ring):
        r, z = ring
        x, y = r*cos(a), r*sin(a)
        cut = max(0., 1-min(abs(x), abs(y))/.153)*min(1., max(0., (z-.19)*3))
        swell = 1+.046*sin(3*a+phase)+.018*sin(8*a+phase)
        height = z+.035*r*cos(6*a-2*r+phase)-.2*cut
        tan = .41+.17*cos(11*x-5*y)+.13*sin(13*y+phase)+.12*z
        dark = k.mix("1c0c0b", "813d20", tan)
        color = k.mix(dark, "ffe5ad", max(cut*2.1, .78 if z < -.52 else 0.))
        return (swell*x, .91*swell*y, height), color

    return _loft(k, "花菇", 44, rings, crown, .18)


def _pepper(k, red):
    # 去籽鲜椒斜切，断口宽而亮，外壁起伏，在最窄处近乎对折。
    phase = k.rng.random()*tau
    outer, flesh = ("a70c04", "ff8332") if red else ("116420", "c1ed52")
    profile = ((1., -.26), (1., .2), (.94, .29), (.68, .3), (.61, .23), (.63, -.26))

    def ring(u, v):
        a = tau*u
        r, h = profile[round(len(profile)*v)]
        d = r*(1+.086*sin(3*a+phase)+.058*sin(5*a))
        x, y = d*cos(a), d*sin(a)
        return 2.04*x+.28*h, 1.1*y*(.83+.22*x-.19*cos(6*x+phase)), h+.19*x+.14*sin(3*a)

    return k.grid("红椒斜圈" if red else "青椒斜圈", 26, len(profile), ring,
                  lambda x, y, z: k.mix(outer, flesh, .51+1.12*z-.15*x-.19*abs(y)),
                  wrap_v=True, rough=.22)


def huangmen_chicken(k: Kitchen):
    _pot(k)
    start = len(k.parts)
    top = _Surface()
    # 后侧略高，右前方留给最大的一朵花菇，露出菇帽和椒圈之间的焖汁。
    for i, (x, y, angle, length) in enumerate((
        (-5.88, -.83, -67, 3.56), (-4.22, -4., -46, 3.37), (-1.15, -5.64, -7, 3.56),
        (2.16, -5.48, 193, 3.18), (5.91, .61, -69, 3.62), (4.28, 3.92, 119, 3.52),
        (-2.24, 5.22, -11, 3.31), (-5., 2.7, -118, 3.65), (-2.53, -1.54, -54, 3.24),
        (.74, -2.55, -13, 3.54), (2.79, .41, -113, 3.51), (.48, 2.58, -21, 3.62),
    )):
        with k.place((x, y, .52+.049*y), (.14*sin(i), -.23*cos(i), radians(angle))):
            top.add(_thigh(k, length, i in (0, 3, 4, 7, 8, 10), True))
    for x, y, turn, size in ((5.15, -2.84, .68, 2.14), (1.43, 5.64, -.34, 1.66),
                              (-2.94, 1.85, .49, 1.85)):
        with k.place((x, y, .89), (.45, -.25*sin(turn), turn), (size, size, 1.04)):
            top.add(_cap(k))
    with k.place((-.36, -.14, 0), (.11, -.17, -1.2)):
        _rest(top, _thigh(k, 3.74, True, True), .08)
    for x, y, angle, size, red in ((-4.96, -2.78, 1.13, 1.03, False),
                                   (-3.6, -3.72, -.82, .87, True),
                                   (-1.03, 4.49, .18, 1.06, False),
                                   (5.25, 2.36, -1.07, 1.05, False),
                                   (1.95, 2.78, -.39, .77, True),
                                   (1.37, -3.58, 1.28, 1.08, False)):
        with k.place((x, y, 0), (.27, .13, angle), size):
            _drape(top, _pepper(k, red))
    _broth(k, "酱汁底 · 黄焖汁", 19.4, "371108", "984509", k.parts[start:], "e79b20")


def _wedge(k, length):
    """滚刀土豆：保留外侧椭圆弧，两道切面向一端斜收，煨软的棱边沾上红油。"""
    phase = k.rng.random()*tau
    rings = ((0., -1.), (.63, -.96), (.87, -.85), (.97, -.58), (1., -.26),
             (1., .15), (.97, .56), (.91, .8), (.79, .96), (.54, 1.), (.24, 1.), (0., 1.))

    def cut(a, ring):
        r, h = ring
        x = r*_signed(cos(a), .78)
        y = r*_signed(sin(a), .72)*(1-.38*x-.13*h)
        x += (.15*sin(phase)-.21*x)*h
        y += .14*h*cos(phase)
        z = h+(.36+.15*sin(phase))*x+.2*y+.045*sin(5*x+4*y+phase)
        amber = .61+.13*sin(phase)+.16*z-.12*y+.13*sin(5*x+7*y)+.07*cos(12*x-9*z)
        return (length*.53*x, length*.43*y, length*.32*z), k.mix("a33904", "ffc333", amber)

    return _loft(k, "滚刀土豆", 19, rings, cut, .21)


def potato_chicken(k: Kitchen):
    k.plate(22.)
    _sauce(k, "土豆烧鸡浓汁", 7.84, .24, "6c1004", "ef6911")

    def cut(k, spec):
        kind, length = spec
        if kind == "土豆":
            return _wedge(k, length)
        with k.place(scale=(1., .89, .9)):
            return _thigh(k, length, kind == "带骨", False)

    # 滚刀块斜插在鸡腿肉之间；第二层的刀口朝向镜头，不把土豆全部藏住。
    top = _pile(k, (
        (-1.78, -5.64, -14, ("土豆", 3.56)), (1.81, -5.59, -34, ("带骨", 3.65)),
        (4.81, -3.36, 53, ("土豆", 3.59)), (5.82, .18, 102, ("带骨", 3.88)),
        (4.43, 3.81, -41, ("鸡肉", 3.78)), (1.55, 5.63, -15, ("土豆", 3.47)),
        (-2.04, 5.46, -147, ("带骨", 3.49)), (-4.97, 3.16, -105, ("土豆", 3.6)),
        (-5.97, -.51, 85, ("鸡肉", 3.8)), (-4.63, -3.78, -68, ("鸡肉", 3.46)),
        (-1.65, -1.74, -21, ("带骨", 3.25)), (1.65, -1.62, 78, ("土豆", 3.17)),
        (1.62, 1.48, 7, ("鸡肉", 3.16)), (-1.68, 1.74, 93, ("土豆", 3.17)),
        (-3.6, -1.21, -115, ("土豆", 3.44)), (3.51, -1.48, -71, ("鸡肉", 3.6)),
        (-1.96, 2.62, -29, ("鸡肉", 3.7)), (1.86, 2.65, 147, ("土豆", 3.61)),
        (-.08, -.84, -57, ("带骨", 3.68)),
    ), cut)
    for x, y in ((-4.4, -1.8), (5.44, .94), (-1.21, -2.42), (3.6, -2.), (-1.57, 3.)):
        _drape(top, _chilli(k, k.rng, x, y))
    for x, y in ((-3.27, -3.81), (-1.91, -2.74), (-1.33, -3.), (2.67, -1.99),
                 (4.17, -3.62), (-.9, .8), (.33, 1.63), (1.2, 2.14), (2.23, .44),
                 (-3.15, .3), (-4.77, 1.38), (1.42, -4.25), (.47, -1.16), (-1.6, 4.24)):
        _rest(top, _scallion(k, k.rng, x, y, k.rng.uniform(.89, 1.28)))


def _fish(k, skin):
    """斜刀片下宽鱼片，薄边卷起，近皮的一边收得更紧。椒油只染边缘。"""
    phase = k.rng.random()*tau
    rings = ((0, -.24), (.26, -.235), (.51, -.23), (.74, -.21), (.92, -.19),
             (.98, -.11), (1., 0), (.98, .11), (.92, .19), (.79, .21),
             (.63, .23), (.47, .24), (.31, .24), (.15, .24), (0, .24))

    def flesh(a, ring):
        r, h = ring
        # 轮廓绕片的周边取样，薄边翻卷时仍保留圆润的截面。
        fringe = 1+r*(.118*sin(3*a+phase)+.082*cos(6*a+phase)+.059*sin(9*a))
        u, v = r*_signed(cos(a), .82), r*_signed(sin(a), .75)
        x = (2.42*u+.53*v)*fringe
        y = 1.54*v*fringe+.36*sin(3*u+phase)
        fold = .32*sin(3.73*u+phase)+.18*cos(4*v+u+phase)+.14*sin(6*u-3*v)
        curl = .22*r**3+.16*v*sin(3*u+phase)
        muscle = cos(19*u+6*abs(v)+phase)
        z = fold+curl+.055*muscle+h
        color = k.mix("e6ac75", "fffef5", .84+.23*muscle+.12*cos(7*x))
        color = k.mix(color, "f08c2c", .29*r**5-.19*z)
        if skin:
            grey = k.mix("393038", "a1a095", .46+.34*cos(19*x-4*y))
            color = k.mix(color, grey, 6*(skin*v-.64+.08*sin(8*u)))
        return (x, y, z), color

    return _loft(k, "鱼片", 26, rings, flesh, .205)


def _sprout(k):
    # 淡豆黄的子叶和弯曲细梗连成一体，梗尾浸在油下。
    phase = k.rng.random()*tau
    rings = ((-1.6, 0), (-1.4, .063), (-.9, .086), (-.35, .092), (.23, .1),
             (.66, .099), (1., .08), (1.14, .22), (1.4, .24), (1.6, .16), (1.66, 0))

    def stem(a, ring):
        x, r = ring
        color = k.mix("eba41b" if x > 1 else "edc18c", "fff6cc", .4+.29*sin(a))
        y = .26*sin(2*x+phase)+r*cos(a)
        z = .1*x+.14*cos(3*x+phase)+.91*r*sin(a)+.045
        return (x, y, z), color

    return _loft(k, "黄豆芽", 7, rings, stem, .25)


def _dried_pod(k):
    # 受热后弯起的干辣椒，蒂端粗，皱皮略瘪，椒尖收细。
    phase = k.rng.random()*tau
    rings = [-1., -.98]+[i/7 for i in range(-6, 8)]

    def pod(a, t):
        fold = sin(4*a-2*t+phase)+.59*cos(9*t+2*a)
        r = .44*(1-t*t)**.36*(1-.48*t+.2*fold)
        color = k.mix("5c0405", "f82b0c", .43+.29*fold+.18*sin(7*t+phase))
        return (2.15*t, .45*t*t+r*cos(a), .75*r*sin(a)+.23*sin(3*t)), color

    return _loft(k, "干椒尖", 12, rings, pod, .17)


def _red_oil(k, diameter):
    """泼油后深色辣油和橙红的薄油层错开，盖住汤里的鱼肉。"""
    radius = .463*diameter

    def film(u, v):
        d = radius*(1-v)
        x, y = d*cos(tau*u), d*sin(tau*u)
        wave = .019*sin(2*x+y)+.011*cos(3*y+1.43*x)
        return x, y, wave+.083*(1-v)**30

    def tint(x, y, z):
        swirl = .27*cos(1.63*y+x)+.23*sin(1.62*x+cos(y))+.16*sin(2.8*y-2.23*x)
        oil = k.mix("710400", "ed3002", .47+swirl+2.9*z)
        return k.mix(oil, "fc7608", 1.8*(swirl-.27))

    k.grid("汤底 · 水煮红油", 82, 24, film, tint, rough=.135)
    for _ in range(56):
        a, d = k.rng.random()*tau, k.rng.uniform(.54*radius, .955*radius)
        w = k.rng.uniform(.054, .22)
        k.ell("红油花", (d*cos(a), d*sin(a), .005), (w, .91*w, .047),
              "fb7809", seg=7, rings=3, rough=.11)


def chilli_fish(k: Kitchen):
    k.bowl(22.4, 5.4)
    top = _Surface()
    # 豆芽顺碗边留在红油里，避开浸入汤中的鱼片，前沿仍能看见子叶。
    for x, y, angle in ((-5.58, -6.35, .16), (-3.94, -6.98, -.46), (-3.42, -8.22, 2.56),
                        (-.96, -7.83, 2.57), (.56, -7.76, .13), (.66, -9.02, 3.05),
                        (3.3, -7.42, -.3), (7.61, -.53, 1.32), (8.54, -.94, 1.75),
                        (-8.42, 2.25, -1.74), (-6.36, 5.66, .72), (1.57, 8.15, 3.47)):
        with k.place((x, y, 0), (0, 0, angle)):
            top.add(_sprout(k))
    # 宽片松铺，不遮住碗边的红油。只有几片带灰皮，正面以鱼肉和豆芽为主。
    for i, (x, y, angle, size, skin) in enumerate((
        (-6.26, -2.78, 1.96, .92, 1), (-3.25, -4.72, -.49, 1., 0),
        (1.23, -5.08, .72, .94, 0), (5.34, -4.35, .45, .97, 1),
        (5.39, .19, 1.46, 1.04, 0), (5.13, 4.28, 2.93, .93, -1),
        (.76, 5.78, -.51, 1.07, 0), (-3.74, 4.41, 1.08, 1.06, 0),
        (-6.28, .84, .71, .98, -1), (-1.9, .8, -.76, 1.08, 0),
        (1.97, 1.64, .38, .93, 1), (1.9, -1.37, 1.17, 1.1, 0),
        (-2.38, -1.78, .47, .95, -1),
    )):
        with k.place((x, y, .19+.1*sin(3*i)), (0, 0, angle), size):
            piece = _fish(k, skin)
            # 接近油面的鱼片染上一层暖色。
            piece.colors = [k.mix(c, "db510b", min(.64, .29-1.81*z))
                            for (_, _, z), c in zip(piece.verts, piece.colors)]
            top.add(piece)
    with k.place((-.4, .18, 0), (0, -.15, .61)):
        _rest(top, _fish(k, 1), .08)
    _red_oil(k, 22.4)
    for x, y, angle in ((-4.35, .46, -1.22), (3.42, -2., .84), (.67, 3.96, -.37),
                        (-1.29, -1.38, -.58)):
        with k.place((x, y, 0), (.26, .17, angle)):
            _drape(top, _dried_pod(k))
    # 中间的干椒按等面积撒开，略错开方向，免得数段在同一落点叠成高柱。
    for i in range(36):
        a = i*2.4+k.rng.uniform(-.35, .35)
        r = k.rng.uniform(4.7, 8.6) if i < 14 else 4.7*sqrt((i-13.5)/22)
        _drape(top, _chilli(k, k.rng, r*cos(a), .91*r*sin(a)))
    for _ in range(42):
        a, r = k.rng.random()*tau, k.rng.uniform(.3, 7.75)
        _rest(top, k.ell("花椒", (r*cos(a), .89*r*sin(a), 0), (.15, .15, .136),
                         k.rng.choice(("6c2409", "583312", "3c1511")), seg=7, rings=4, rough=.38))
    for x, y in ((-2.01, .32), (-.91, .79), (-.37, .16), (.39, -.87), (2.02, .79),
                 (1.34, 1.14), (1.14, -1.6), (-3.69, -2.38)):
        _rest(top, _scallion(k, k.rng, x, y, k.rng.uniform(.9, 1.3)))
