"""宫保鸡丁、油焖大虾和番茄炒蛋，尺寸为厘米。"""
from math import cos, hypot, pi, sin, tau

from kitchen import Kitchen
from noodler import _Surface, _scallion


def _land(k, first, surface, give=.04, drift=0.):
    # 一只虾的壳、虾眼、尾扇整体移动。软底略压实，但不穿过碟心。
    pieces = k.parts[first:]
    points = [v for p in pieces for v in p.verts]
    floor = -min(z for x, y, z in points)

    def landing(dx, dy):
        return max(floor, max(surface(x+dx, y+dy)-z for x, y, z in points) - give)

    lift, dx, dy = landing(0., 0.), 0., 0.
    if drift:
        # 沿盘底找低位；这两只直径 20.5 的碟子还要留够滑动余量。
        for a, b in ((drift, 0.), (0., drift), (-drift, 0.), (0., -drift)):
            if lift == floor:
                break
            if all(hypot(x+a, y+b) < 7.59 for x, y, _ in points):
                level = landing(a, b)
                if level < lift:
                    lift, dx, dy = level, a, b
    for part in pieces:
        part.verts = [(x+dx, y+dy, z+lift) for x, y, z in part.verts]
        surface.add(part)


def _sauce(k, name, radius, depth, dark, light):
    # 汁水留在碟底。边上散开，薄处透出亮色。
    profile = ((1., 0.), (.994, .62), (.97, .94), (.91, 1.), (.75, 1.),
               (.53, 1.), (.29, 1.), (0., 1.))

    def point(u, v):
        a = tau*u
        r, h = profile[round(v*(len(profile)-1))]
        r *= radius*(1 + .038*sin(3*a) + .023*cos(5*a) + .012*sin(11*a))
        return r*cos(a), r*sin(a), depth*h

    def glaze(x, y, z):
        ripple = .11*cos(1.7*x+y) + .09*sin(3*y-x)
        return k.mix(dark, light, .23 + ripple + .33*(hypot(x, y)/radius)**4 + .45*(1-z/depth))

    k.grid("酱汁底 · "+name, 96, len(profile)-1, point, glaze, rough=.16)


def _greens(k, surface, spots):
    for x, y in spots:
        start = len(k.parts)
        with k.place(scale=(1, 1, .63)):
            _scallion(k, k.rng, x, y, 0, k.rng.uniform(.25, .35), k.rng.uniform(.1, .55))
        _land(k, start, surface, .016)


def _chicken(k):
    # 从刀切方丁收缩成略鼓的斜面，脊上挂薄芡、边缘煎深。
    phase = k.rng.random()*tau
    profile = ((0, -.69), (.78, -.65), (.99, -.43), (1., .05),
               (.94, .46), (.81, .62), (.57, .69), (.31, .68), (0, .75))

    def point(u, v):
        r, h = profile[round(v*(len(profile)-1))]
        a = tau*u
        d = .88*r*(1+.094*sin(3*a+phase)+.055*cos(5*a+h)) / (cos(a)**6+sin(a)**6)**(1/6)
        x, y = d*cos(a), .97*d*sin(a)
        z = h + .112*sin(4*x-2*y+phase) + .084*cos(7*y+phase) + .046*sin(8*x+3*y)
        return x+.23*h*sin(phase), y+.14*sin(3*h+phase), z

    def glaze(x, y, z):
        grain = .19*sin(7*x+3*y+phase) + .17*cos(10*y-5*z)
        toast = .52 + grain + .18*cos(phase) + .29*z - .18*(x*x+y*y)
        return k.mix("962005", "ffb35d", toast)

    k.grid("鸡丁", 16, len(profile)-1, point, glaze, rough=.21)


def _peanut(k):
    # 两片子叶间留一道浅沟，腰比两端略收。
    seed = k.rng.uniform(.08, .55)
    profile = ((-.62, 0.), (-.52, .25), (-.3, .38), (.02, .34),
               (.31, .395), (.55, .235), (.62, 0.))

    def point(u, v):
        x, r = profile[round(v*(len(profile)-1))]
        y, z = r*cos(tau*u), r*sin(tau*u)
        return x, y+.21*x*x, z*(.91-.14*max(0., sin(tau*u))**12)

    def toasted(x, y, z):
        crease = .27*max(0., 1-8*abs(y-.21*x*x))
        return k.mix("cc5c0e", "ffe499", seed + .43 + .52*z - crease - .47*x*x)

    k.grid("花生仁", 12, len(profile)-1, point, toasted, rough=.23)


def _aromatics(k, pepper):
    # 干辣椒切口内壁焦暗、外皮有棱皱；粗切大葱内白外青。
    phase = tau*k.rng.random()
    if pepper:
        name, dark, light, inner = "干辣椒段", "500405", "e2210d", "8f1d09"
    else:
        name, dark, light, inner = "葱段", "368012", "c9e348", "f5e596"
    profile = ((-.85, .92), (-.69, 1.), (-.17, 1.), (.48, 1.), (.81, .96),
               (.83, .71), (.35, .65), (-.62, .64), (-.85, .68))
    colors = {}

    def point(u, v):
        i = round(v*len(profile))
        x, r = profile[i]
        a = tau*u
        pleat = sin(3*a+.83*x+phase)
        r *= .48*(1 + (.21 if pepper else .06)*pleat)
        y, z = r*cos(a), (.71 if pepper else .85)*r*sin(a)
        p = x+.33*y+.05*pleat, y+.13*(x*x-.4), z+.097*sin(3*x+phase)
        tint = k.mix(dark, light, .54+.23*pleat+.25*sin(phase+x*3)+.28*z)
        colors[p] = k.mix(tint, inner, 1 if i >= 5 else .4*abs(x)**4)
        return p

    k.grid(name, 12, len(profile), point, lambda *p: colors[p], wrap_v=True, rough=.20)
    if pepper and phase < 4.8:
        k.ell("椒籽", point(.75, 5/len(profile)), (.12, .105, .055),
              "ffd483", seg=6, rings=3, rot=(0, .32, 0), rough=.44)


def kung_pao_chicken(k: Kitchen):
    k.plate(20.5)
    _sauce(k, "宫保芡", 5.92, .061, "6e1d05", "d24b0b")
    rng = k.rng
    surface = _Surface()
    for radius, count in ((5.96, 19), (4., 13), (2., 6), (0., 1), (4.6, 13), (2.6, 8), (1., 3)):
        offset = rng.random()*tau
        for i in range(count):
            a = offset + tau*i/count
            r = radius + rng.uniform(-.37, .36) + .16*sin(7*a)
            size = rng.uniform(.79, 1.18), rng.uniform(.8, 1.10), rng.uniform(.77, 1.12)
            rot = rng.uniform(-.41, .41), rng.uniform(-.43, .43), rng.random()*tau
            with k.place((r*cos(a), r*sin(a), 0), rot, size):
                _chicken(k)
            _land(k, -1, surface, .10, .47)

    # 花生、辣椒和葱段落进鸡丁之间，边沿再散几粒。
    for radius, count in ((6.54, 19), (5., 13), (3.56, 11), (2.1, 7), (.89, 3)):
        start = rng.random()*tau
        for i in range(count):
            a = start + (i+rng.uniform(-.21, .21))*tau/count
            r = radius + rng.uniform(-.28, .28)
            rot = rng.uniform(-.45, .45), rng.uniform(-.48, .38), rng.uniform(0, tau)
            kind = i % 5
            first = len(k.parts)
            with k.place((r*cos(a), r*sin(a), 0), rot, rng.uniform(.86, 1.09)):
                if kind in (1, 3):
                    _aromatics(k, kind == 1)
                else:
                    _peanut(k)
            _land(k, first, surface, .077, .39)

    for x, y, turn in ((-3.18, -6.19, .33), (-2.12, -6.68, -.18), (3.1, -6.32, .36),
                       (4.66, -5.11, -.67), (6.78, -1.27, 1.32), (-6.92, .51, 1.2)):
        with k.place((x, y, 0), rot=(.22, .19, turn)):
            _peanut(k)
        _land(k, -1, surface, drift=.48)


def _prawn(k):
    # 头胸甲近乎直，过颈转成弧形腹甲。用一张连续的壳把五道叠片连到尾柄。
    bend = k.rng.uniform(1.55, 1.83)
    neck = -1.03
    radius = 2.22
    sections = [(-3.32, 0., .21), (-3.11, .39, .24), (-2.86, .64, .39),
                (-2.44, .79, .51), (-2.1, .93, .56), (-1.81, 1., .62),
                (-1.34, 1., .58), (-1.12, .99, .75), (-1.06, .88, .27)]
    for i in range(5):
        for along, swell, tint in ((0., .92, .37), (.095, .98, .99), (.29, 1., .86),
                                   (.64, 1., .64), (.91, 1., .47), (.98, .94, .32)):
            u = (i + along)/5
            sections.append((neck+(bend-neck)*u, swell*(1-.60*u**2), tint))
    sections += [(bend, .38, .44), (bend+.12, .32, .29), (bend+.18, 0., .1)]
    colors = {}

    def shell(u, v):
        t, width, pigment = sections[round(v*(len(sections)-1))]
        back, side = cos(tau*u), sin(tau*u)
        # 叠甲边缘斜向腹部，虾背开刀留一道浅沟。
        if t > neck:
            t -= min(.096, .56*(t-neck))*side**2*width
            width *= 1-.13*max(0., back)**42
        angle = max(t, neck)
        tangent = min(0., t-neck)
        r = radius + width*back
        x = r*sin(angle) + tangent*cos(angle)
        y = r*cos(angle) - tangent*sin(angle) - 1.
        z = .86*width*side*(1 + .05*sin(5*t+4*back))
        # 贴近腹面的薄壳泛黄，虾背与虾头焖成橙红色。
        amber = .13*cos(3*t+side) - .16*back + .11*cos(8*t-5*side)
        tone = k.mix("b92306", "ff6510", 1.22*pigment + amber)
        tone = k.mix(tone, "ffcd6d", max(0., pigment-.6)*(.88-.64*back))
        p = x, y, z
        colors[p] = k.mix(tone, "8b1b03", .41*max(0., back)**36)
        return p

    k.grid("带头对虾", 20, len(sections)-1, shell, lambda *p: colors[p], rough=.16)

    # 侧卧，只有朝上的一只眼睛露出；修过长须，仍保留额剑和几条短足。
    with k.place((radius*sin(neck), radius*cos(neck)-1, 0), rot=(0, 0, -neck)):
        k.ell("虾眼", (-1.93, .12, .56), (.175, .155, .153), "2b1412", 10, 5, rough=.16)
        k.tube("额剑", [(-1.49, .51, .19), (-2.14, .45, .22), (-2.94, .52, .24)],
               [.24, .113, .018], "c72b07", sides=7, rough=.24)
        k.tube("短虾须", [(-1.96, -.13, .22), (-2.49, -.44, .21),
                         (-2.72, -.85, .03), (-2.53, -1.5, -.17)],
               [.064, .046, .03, .014], "cd3207", sides=5, rough=.24)
        for i in range(3):
            x = -1.94+.43*i
            k.tube("虾脚", [(x, -.36, .08), (x-.22, -.72-.11*i, 0.),
                          (x+.06, -1.13, -.04), (x+.71, -1.37, -.11)],
                   [.082, .074, .047, .015], "e7550c", sides=5, rough=.27)

    def fan(u, v):
        r = (.12 + .185*v)*sin(pi*v)**.61
        return 1.64*v, r*cos(tau*u)+.19*v*v, r*.31*sin(tau*u)-.14*v

    with k.place((radius*sin(bend), radius*cos(bend)-1., 0.), rot=(0, 0, -bend-.37)):
        for i in (-1, 0, 1):
            with k.place(rot=(.15*i, -.05*i, .31*i), scale=(1-.09*abs(i), 1, 1)):
                k.grid("尾扇", 8, 7, fan,
                       lambda x, y, z: k.mix("ff8e31", "9a1808", .26*x+2*abs(y-.07*x*x)),
                       rough=.22)


def braised_prawns(k: Kitchen):
    k.plate(22.4)
    _sauce(k, "虾油", 7.18, .115, "841002", "f46310")
    # 四周侧卧、中间略高。逐只承托，扇尾也参与探高，避免交叠时穿壳。
    surface = _Surface()
    for x, y, angle, size, tilt in (
        (-4.72, -1.64, -1.18, .98, -.03), (1.22, -4.97, .12, 1.04, .04),
        (4.93, 1.15, 1.74, 1., .06), (-1.3, 4.73, 3.41, 1.05, -.08),
        (.14, .17, 2.61, .88, -.14), (-3.45, 1.45, -2.22, 1.05, -.19),
        (3.11, 2.14, .93, .99, .18), (.23, -3.14, -.35, 1.07, -.08),
    ):
        start = len(k.parts)
        with k.place((x, y, 0.), rot=(tilt, -.43*tilt, angle), scale=size):
            _prawn(k)
        _land(k, start, surface, .09)
    _greens(k, surface, [(-4.67, -2.32), (1.47, -3.76), (-1.57, -1.), (-1.97, -.62),
                         (-2.2, 2.17), (.44, .96), (2.63, 1.75), (4.78, -2.32)])


def _tomato(k):
    # 自蒂到尖切大瓣。截面从浅色芯向外走过籽囊，绕弧皮折回另一刀面。
    profile = ((1., 0.), (.94, .17), (.67, .33), (.41, .43), (.22, .47),
               (.05, .56), (-.17, .68), (-.42, .84), (-.56, .87), (-.62, .85),
               (-.91, .58), (-1., .08), (-.96, -.4), (-.72, -.82),
               (-.56, -.93), (.02, -.64), (.75, -.26))
    phase = k.rng.uniform(0., tau)
    colors = {}

    def point(u, v):
        i = round(u*len(profile))
        y, z = profile[i]
        t = pi*(v-.5)
        x, width = sin(t), cos(t)**.77 if 0 < v < 1 else 0.
        streak = sin(8*x+phase)
        pulp = max(0., 1 - 4*(abs(x)-.47)**2)
        if 9 <= i < 14:
            color = k.mix("b31006", "ff3711", .52-.26*streak+.11*z)
        else:
            color = k.mix("ee2e0a", "ff9753", .26 + .58*y + .24*streak)
            if 3 <= i <= 6:
                # 两簇籽囊陷在湿润的切面里，中间一条较亮的筋隔开。
                color = k.mix(color, "ffae42" if i == 4 else "c32006", .83*pulp)
                z -= .15*pulp
            if i in (7, 8):
                color = k.mix("ff7b40", "ee2305", .61+.3*streak)
        p = (1.93*x, 1.22*y*width+.65*x*x+.14*sin(3*x+phase),
             z*width+.12*sin(4*x+phase)+.14*y*width*streak)
        colors[p] = color
        return p

    k.grid("番茄瓣", len(profile), 18, point, lambda *p: colors[p], rough=.19)
    for col, row in ((4, 6), (5, 5), (5, 7), (4, 12), (5, 11)):
        x, y, z = point(col/len(profile), row/18)
        k.ell("番茄籽", (x, y, z), (.109, .059, .046), "ffb836",
              seg=6, rings=3, rot=(0, 0, phase+x), rough=.31)


def _egg(k):
    # 一片蛋起皱、翻边，边上的小搭口折回主片，里外两层不是分离的蛋粒。
    # 回折段上下配对同一横坐标，受同一组波纹影响，卷紧时也保有夹缝。
    fold = ((1., -.28), (1.16, .11), (1.14, .41), (.88, .57),
            (.49, .68), (.38, .52), (.47, .42), (.82, .29),
            (.82, .13), (.47, .19), (.16, .47), (-.04, .55),
            (-.36, .32), (-.56, .37), (-.85, .62), (-1.13, .53),
            (-1.2, .22), (-.96, -.07), (-.61, -.45), (.07, -.58), (.65, -.51))
    phase = k.rng.uniform(0., tau)

    def point(i, v):
        y, z = fold[i]
        t = pi*(v-.5)
        x, d = sin(t), cos(t)**.48 if 0 < v < 1 else 0.
        ruffle = .16*sin(8*x + 2.7*y + phase) + .089*cos(16*x - phase + y)
        puff = 1 + .21*cos(7*x+phase) - .12*cos(4*x-phase)
        # 收口扇面很平。内褶比外皮提前收尖，为 L3 坐标取整留出间距。
        along = max(-.97, min(.97, x)) if d and 6 <= i <= 9 else x
        return (1.54*along, d*y*(puff+ruffle) + .23*sin(4*x+phase),
                d*(z*puff + ruffle + .11*cos(5*y + phase)) + .14*cos(7*x-phase))

    def curd(x, y, z):
        yolk = .39+.22*sin(5*y+phase)+.33*cos(9*x+4*y-phase)+.5*z
        egg = k.mix("ff8b00", "fff06a", yolk)
        return k.mix(egg, "fff6bc", max(0., .74*sin(8*x+phase+5*y)-.3))

    # 翻回来的两张面绕行方向相反。换一条剖分对角线，使上下褶面沿同一条棱弯折。
    cols, rows = len(fold), 16
    verts = (point(i, j/rows) for j in range(rows+1) for i in range(cols))
    faces = []
    for j in range(rows):
        for i in range(cols):
            a, b = j*cols+i, j*cols+(i+1)%cols
            face = (a, b, b+cols, a+cols)
            faces.append(face[1:]+face[:1] if i == 8 else face)
    k.mesh("嫩蛋", verts, faces, curd, rough=.25)


def tomato_eggs(k: Kitchen):
    k.plate(20.5)
    _sauce(k, "番茄汁", 6.98, .17, "cf2805", "ff8122")
    rng = k.rng
    surface = _Surface()
    for radius, count in ((5.48, 11), (2.69, 6), (0., 1), (3.9, 7), (1.31, 3)):
        start = rng.random()*tau
        for i in range(count):
            a = start + (i + rng.uniform(-.07, .07))*tau/count
            r = radius + rng.uniform(-.29, .29)
            turn = a - pi/2 + rng.uniform(-.62, .62) + rng.choice((0, pi))
            tilt = rng.uniform(-.31, .48), rng.uniform(-.26, .26), turn
            size = rng.uniform(.82, 1.03), rng.uniform(.83, 1.03), rng.uniform(.71, .92)
            before = len(k.parts)
            with k.place((r*cos(a), r*sin(a), 0.), tilt, size):
                if i%2 or count == 1:
                    _tomato(k)
                else:
                    _egg(k)
            _land(k, before, surface, .095, .69)
    # 铲碎的小片填在大块间，大小和颜色不形成反复的红黄间隔。
    for x, y, turn in ((-3.27, -4.63, .42), (-.25, -5.91, .12), (4., -4.75, -.43),
                       (-5.5, -.95, 1.4), (-2., 1.35, .74), (5.1, 1.31, 1.25)):
        with k.place((x, y, 0.), rot=(.2, -.31, turn), scale=(.54, .49, .65)):
            _egg(k)
        _land(k, -1, surface, .06, .42)
    _greens(k, surface, [(-3.13, .48), (-2.6, .87), (-.38, 1.64), (1.98, -1.88),
                         (2.6, -1.68), (4.38, .84), (-3.66, -3.76), (1.6, 3.17)])
