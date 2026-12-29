"""切开看馅心：糯米包油条、厚蛋三明治。尺寸以厘米计。"""

from itertools import product
from math import atan2, cos, floor, hypot, pi, sin, tau
from random import Random


def _skin(k, name, rings, color, rough):
    """自底向上缝合逆时针轮廓，两端收面。"""
    n = len(rings[0])
    verts = [p for ring in rings for p in ring]
    faces = []
    for row in range(1, len(rings)):
        for i in range(n):
            a, b = row*n+i, row*n+(i+1) % n
            faces.append((a-n, b-n, b, a))
    for start, reverse in ((0, True), (len(verts)-n, False)):
        mid = len(verts)
        verts.append(tuple(sum(axis)/n for axis in zip(*verts[start:start+n])))
        for i in range(n):
            tri = mid, start+i, start+(i+1) % n
            faces.append(tri[::-1] if reverse else tri)
    k.mesh(name, verts, faces, color, rough=rough)


_ROLL_HEIGHT = 2.68  # 横卧时轴心距碟面的高度。


def _grains(rng, rings):
    """在一张连续饭面上压出糯米。相邻粒只取较高的圆肩，不叠加成尖刺。"""
    # 每一印是手握后黏在一起的一小簇。最大影响半径 .56 * sqrt(1.8)
    # 不足 .76 cm，只需访问相邻格。按实际空间距离跨过肩部和撕口。
    def cell(p):
        return tuple(floor(x/.76) for x in p)

    cells = {}
    order = [p for row in rings for p in row]
    for p in order:
        cells.setdefault(cell(p), []).append(p)
    rng.shuffle(order)
    relief = {}
    for p in order:
        if p in relief:
            continue
        x, y, z = p
        a = .95*sin(.86*x+.75*y+1.1*z) + rng.uniform(-.52, .52)
        t = atan2(y, x)
        u, v, w = -sin(t)*cos(a), cos(t)*cos(a), sin(a)
        length, width = rng.uniform(.39, .56), rng.uniform(.17, .232)
        amplitude, tint = rng.uniform(.66, 1.), rng.uniform(-.19, .17)
        i, j, b = cell(p)
        for neighbor in product((i-1,i,i+1), (j-1,j,j+1), (b-1,b,b+1)):
            for q in cells.get(neighbor, ()):
                dx, dy, dz = q[0]-x, q[1]-y, q[2]-z
                along = dx*u + dy*v + dz*w
                across2 = dx*dx + dy*dy + dz*dz - along*along
                d = (along/length)**2 + across2/(width*width)
                if d < 1.8:
                    h = amplitude*max(0., 1-d)**.47
                    if q not in relief or h > relief[q][0]:
                        relief[q] = h, tint
    return relief


def _rice_skin(k, rng, standing, edge, mouth, cut):
    # 圆头由布巾收口，直立半只保留小平底；腰部略鼓，接近撕口时又捏紧。
    count = 100
    angles = [tau*i/count for i in range(count)]
    rings, normals = [], []
    r0 = .46 if standing else .03
    for i in range(9):
        a = i*pi/16
        r = r0 + (.986-r0)*sin(a)
        v = .39*(1-cos(a))
        rings.append([edge(t, v, r) for t in angles])
        normals.append((sin(a), -cos(a)))
    for i in range(1, 22):
        u = i/21
        r = .986 + .042*sin(pi*u) - .038*u**3
        rings.append([edge(t, .39+.564*u, r) for t in angles])
        normals.append((1, 0))
    shoulder = len(rings)
    for i in range(8):
        u = i/7
        row = []
        for t in angles:
            x, y, _ = edge(t, 1, .94)
            mx, my = mouth(t)
            x, y = x+(mx-x)*u, y+(my-y)*u
            lip = .11*sin(10*t+1.3) + .071*cos(19*t)
            row.append((x, y, cut(x,y)+lip*u-.076*(1-u)**9-.04*u**7))
        rings.append(row)
        normals.append((.52*(1-u)**8, 1))

    relief = _grains(rng, rings)
    colors = {}
    for j, row in enumerate(rings):
        radial, up = normals[j]
        for i, (t, p) in enumerate(zip(angles, row)):
            x, y, z = p
            h, tint = relief[p]
            # 握过的外皮压实，撕开处保留更松的米粒。底面随摆放方向压平。
            raise_by = (.103 if j < shoulder else .16)*h
            x += radial*cos(t)*raise_by
            y += radial*sin(t)*raise_by
            z += up*raise_by
            if standing:
                z = max(0., z)
            else:
                y = max(-_ROLL_HEIGHT, y)
            row[i] = x, y, z
            colors[row[i]] = k.mix("cfc2ac", "fffff9", .33+.86*h+tint+.074*sin(4*x+2*y))
    rings.append([(x*.94, y*.94, cut(x,y)-.32) for x,y in map(mouth, angles)])
    _skin(k, "粢饭团糯米层", rings, lambda *p: colors.get(p, "e2c699"), .26)

    for _ in range(20):
        i = rng.randrange(count)
        t = angles[i]
        p = rings[rng.randrange(9, shoulder)][i]
        if not standing and p[1] < -_ROLL_HEIGHT+.2:
            continue
        k.ell("炒芝麻", p, (.155,.073,.06), rng.choice(("37241c","231915","4c2d1b")),
              seg=6, rings=3, rot=(pi/2, rng.uniform(-1.55,1.55), t+pi/2), rough=.38)


def _cruller(k, rng, side, cut):
    # 捏扁的油条偏在一侧。薄脆壳内侧是浅色面筋，断口沿大气室塌下，
    # 两层面筋之间仍留有偏斜的孔隙。
    phase = rng.random()*tau
    colors = {}

    def point(t, r, h):
        r *= 1 + .09*sin(3*t+phase) + .07*cos(5*t) + .045*sin(11*t+phase)
        u, v = r*cos(t), r*sin(t)
        bend = .17*sin(3.1*v+.4) + .066*sin(7*v+phase)
        x = side*(.75+bend+.28*v) + .875*u
        y = 1.62*v - side*.24*u
        ragged = .044*sin(17*x+6*y) + .03*cos(14*y-3*x)
        if h is not None:
            tint = k.mix("9d3507", "f99529", h+.25+.29*cos(7*t)+ragged*3)
        else:
            a = u + .13*sin(8*v+phase) + .16*v
            b = v + .055*cos(7*u+phase)
            d = min(hypot((a+.13)/.47, (b-.08+.22*a)/.24),
                    hypot((a-.02)/.36, (b-.53-.26*a)/.09),
                    hypot((a+.24)/.41, (b+.43-.14*a)/.084),
                    hypot((a-.49)/.126, (b+.27)/.18))
            h = .43 - .32*max(0., 1-d*d)**.45 + .043*cos(9*u+2*v) + .034*sin(22*v+u)
            crumb = k.mix("ef922b", "fff6c8", .76+ragged*6+.37*cos(17*v+3*u))
            tint = k.mix("844113", crumb, (d-.42)*1.64)
        p = x, y, cut(x,y)+h+ragged
        colors[p] = tint
        return p

    profile = [(.6,-.21), (.94,-.19), (1,.36), (.89,.51)]
    profile.extend((.86*i/13, None) for i in range(13, 0, -1))
    _skin(k, "油条脆壳与气室", [[point(tau*i/44, r, h) for i in range(44)]
                            for r,h in profile], lambda *p: colors.get(p, "ac5715"), .49)


def _filling(k, rng, side, mouth, cut, slope):
    # 同一个撕口同时限定米层和肉松，接缝藏在米层下方。
    def fluff(x, y):
        r = hypot(x/2.2, y/1.83)
        pocket = max(0., min(.35, .47*side*x+.095))
        billow = .078*sin(7*x+3*y) + .081*cos(9*y-x) + .073*sin(19*x-6*y)
        return cut(x,y)+.036+min(.23, .9*(1-r))+billow-pocket

    def tuft(t, r, h):
        x, y = mouth(t)
        x, y = x*r, y*r
        return x, y, fluff(x,y)+h

    def floss(x, y, z):
        tone = .47 + .34*cos(17*x+13*y) + .42*sin(33*y-3*x)
        return k.mix("7c2c08", "ffb454", tone)

    profile = [(1.02,-.45), (1.04,-.09)] + [(i/11,0) for i in range(11,0,-1)]
    rings = [[tuft(tau*i/46, r, h) for i in range(46)] for r,h in profile]
    _skin(k, "肉松絮", rings, floss, .72)

    # 肉松顺着小撮的方向翘起，根部压在绒层里，细尖散开。
    anchors = [(x,y,z) for row in rings[3:-3] for x,y,z in row
               if x*side < .03 and y > -.68]
    for x,y,z in anchors:
        a = 1.95*sin(3*x+1.8*y) + rng.uniform(-.78, .78)
        length = rng.uniform(.34, .64)
        bend = rng.uniform(-.13, .13)

        def strand(u, v):
            i = round(v*3)
            d = length*(0,.14,.64,1)[i]
            size = (0,1,.64,0)[i]
            w = .072*size*cos(tau*u)+bend*(0,.34,1,.48)[i]
            px = x+d*cos(a)-w*sin(a)
            py = y+d*sin(a)+w*cos(a)
            h = (-.091,.115,.172,.104)[i] + size*.044*sin(tau*u)
            return px, py, z+h+slope*(py-y)

        k.grid("肉松细丝", 4, 3, strand,
               rng.choice(("ffbf6d","ed8a30","f8a950","d16120")), rough=.74)

    # 榨菜在下方夹成不等宽的皱条，一端埋在油条底下。
    for _ in range(14):
        t, r = rng.uniform(-1.9, -.46), rng.uniform(.57, .94)
        x0, y0 = -side*2.07*r*cos(t), 1.72*r*sin(t)
        a = rng.uniform(-.73, .91)
        length, width = rng.uniform(.48, 1.), rng.uniform(.14,.26)
        phase = rng.random()*tau

        def strip(u, v):
            d = length*(v-.5)
            size = sin(pi*v)**.45 if 0 < v < 1 else 0.
            q = width*cos(tau*u)*size+.091*sin(5*v+phase)
            x, y = x0+d*cos(a), y0+d*sin(a)
            h = fluff(x, y) + slope*q*cos(a) + size*(.22+.142*sin(tau*u))-.057
            return x-q*sin(a), y+q*cos(a), h

        k.grid("榨菜条", 6, 4, strip,
               rng.choice(("cbb448","ae9424","e1ae34","918126","cba044")), rough=.29)
    _cruller(k, rng, side, cut)


def _rice_half(k, rng, standing):
    phase = rng.random()*tau
    length, slope = (5.95,.55) if standing else (6.89,-.44)
    side = -1 if standing else 1

    def cut(x, y):
        return (length+slope*y+.106*x*side + .09*sin(3*x+1.3*y+phase)
                + .055*cos(5*y-1.2*x) + .027*sin(10*x+7*y))

    def edge(t, v, scale):
        c, s = cos(t), sin(t)
        pressure = (.035*sin(3*t+phase+1.5*v) + .018*sin(6*t-4*v)
                    + .025*cos(2*t+3*v) + .009*cos(11*t+5*v))
        r = scale*(1+pressure)
        x = 3.55*c*r*(1+.13*s*s) + .19*s*r + .24*(v-.5)
        y = 2.84*s*r*(1+.16*c*c) + .084*sin(7*v)
        return x, y, v*(length + v*(cut(x,y)-length))

    def mouth(t):
        r = 1 + .067*sin(3*t+phase)+.046*cos(5*t)+.025*sin(11*t+phase)
        return 2.18*r*cos(t)+.07, 1.81*r*sin(t)

    _rice_skin(k, Random(rng.random()), standing, edge, mouth, cut)
    _filling(k, Random(rng.random()), side, mouth, cut, slope)


def rice_roll(k):
    k.plate()
    rng = Random(3015)
    with k.place(offset=(-3.88, 1.16, 0), rot=(0, 0, -.37)):
        _rice_half(k, rng, True)
    with k.place(offset=(4.39, 3.55, _ROLL_HEIGHT), rot=(pi/2, 0, -.213)):
        _rice_half(k, rng, False)


# 正方吐司沿对角切成两半。局部 x 沿刀口，y 指向面包里，z 穿过各层。
_REACH = 6.02  # 半条对角线，厘米。


def _slice(k, name, reach, steps, profile, sample, rough):
    """沿刀口扫过一列闭合截面。两端收成圆角，吐司、蛋糜和叶子各自连成片。"""
    n = len(profile)
    points, faces, colors = [], [], {}
    for j in range(steps+1):
        x = reach*(2*j/steps-1)
        end = min(1., (reach-abs(x))/.56)**.56
        if not end:
            y,z,color = sample(x,.5,.5,0)
            points.extend([(x,y,z)]*n)
            colors[x,y,z] = color
        else:
            for depth, h in profile:
                y,z,color = sample(x,depth,h,end)
                points.append((x,y,z))
                colors[x,y,z] = color
        if j:
            for i in range(n):
                a, b = j*n+i, j*n+(i+1)%n
                # 薄叶正反面使用同一条对角线，折得再陡也不互穿。
                if profile[(i+1)%n][0] < profile[i][0]:
                    faces.append((b-n,b,a,a-n))
                else:
                    faces.append((a-n,b-n,b,a))
    k.mesh(name, points, faces, lambda *p: colors[p], rough=rough)


def _toast(k, rng, span, sign):
    phase = rng.random()*tau

    def point(x, depth, v, end):
        edge = _REACH-abs(x)
        # 刀口疏松，气孔从面包组织里凹进去，背后的烤边顺着碟面落平。
        grain = rng.random()
        pore = max(0., (grain-.78)/.22)**2
        cut = .037*sin(3*x+phase)+.034*cos(6*x+v)+.09*pore
        y = cut+(edge-cut)*depth
        crown = .105*cos(.44*x+.17*y) + .068*sin(1.7*x+.6*y+phase)
        thick = 1.21+crown+.056*(grain-.5)
        z = sign*(span(x,y)-.036+thick*.5) + (v-.5)*end*thick
        white = k.mix("fae5b9", "fffef2", .3+.49*grain+.18*sin(11*x+3*y))
        crumb = k.mix(white, "b88245", .77*pore)
        heat = .26+.18*cos(1.14*x+.52*y+phase)+.21*sin(4*x+2*y)+.21*(grain-.5)
        surface = k.mix("ffd37b","b95412",heat) if (v-.5)*sign > 0 else "ffdf97"
        ivory = k.mix(crumb, surface, max((y-.06)*4, .97*abs(2*v-1)**3))
        crust = k.mix("9f4814","f5a540",.18+.51*grain+.17*cos(9*v+phase))
        return y, z, k.mix(crust, ivory, (edge-y-.125)*3.8)

    profile = [(0,i/10) for i in range(9,0,-1)]
    profile.extend([(.026,.026),(.1,0),(.28,0),(.51,0),(.74,0),(.93,0),(.985,.058),
                    (1,.23),(1,.56),(1,.85),(.97,.97),(.89,1),(.71,1),(.48,1),
                    (.31,1),(.117,1),(.037,.988)])
    _slice(k, "吐司与焦糖烤边", _REACH-.22, 53, profile, point, .7)


def _greens(k, rng, span):
    # 叶脉靠里压平，露在切口外的薄边在吐司和番茄之间上下翻卷。
    for i, shade in enumerate(("548426", "83ab21")):
        phase = rng.random()*tau

        def point(x, depth, h, end):
            a = 2.47*x+phase+.14*sin(5*x)
            reach = .66-.23*i+.18*cos(1.58*a)+.149*sin(3.72*x-phase)
            y = depth*(_REACH-abs(x)-.36) - (1-depth)*reach
            fold = .201*sin(a)+.142*sin(2.26*a)+.108*cos(3.35*a)
            wave = fold*(1-depth)**8+.075*sin(1.55*a+depth*6)
            # 内部叶梗彼此搭接，下层压住面包，上层托住番茄；外缘才薄而松。
            root = min(1.,depth*5.8)
            shelf = (.043+.103*i)*root
            z = -span(x,y)+.064+.188*i+end*(.86*wave+h*(1+1.26*root)+shelf)
            vein = .18*sin(9*x-2*y+phase)+.16*cos(5*y-3*x)
            tint = k.mix(shade, "e2f17a", .28+vein+.64*wave+.14*i+.16*(1-depth)**6)
            return y,z,tint

        profile = [(0,0),(.04,-.041),(.145,-.058),(.48,-.067),(.96,-.054),
                   (1,0),(.96,.054),(.48,.067),(.145,.058),(.04,.041)]
        _slice(k, "卷边生菜", 5.36, 62, profile, point, .4)


def _tomato(k, rng, span):
    # 红皮包住饱水的肉瓤，籽嵌进微微下凹的籽室。
    for sign in (-1,1):
        cx = 2.42*sign
        phase = rng.random()*tau

        def point(x, depth, v, end):
            r = (1-(x/2.38)**2)**.5
            pocket = .5+.5*cos(4.55*x+phase)
            rim = -.25+.059*sin(2.2*x+phase)+.043*pocket
            y = rim+depth*2.25*r
            height = .756+.042*sin(2*x+phase)-.08*depth
            z = height-span(x+cx,0)+.52*end*(v-.5)
            tone = .45+.21*sin(3*x+phase)+.32*pocket
            tint = k.mix("c6220a","ff7051",tone*(1-depth))
            if v < .14 or v > .86:
                tint = k.mix("b01f0a","ff5425",tone)
            return y,z,tint

        profile = [(0,.84),(0,.54),(0,.27),(.027,.07),(.32,0),(.85,0),
                   (1,.24),(1,.8),(.69,1),(.19,1),(.035,.94)]
        with k.place(offset=(cx,0,0)):
            _slice(k, "番茄片", 2.38, 24, profile, point, .29)
            for x in (-1.46,-.94,.34,1.19):
                x += rng.uniform(-.24,.24)
                y, z, _ = point(x,0,rng.uniform(.37,.64),1)
                k.ell("番茄籽", (x,y,z), (.102,.042,.054), "ffb747",
                      seg=5, rings=3, rot=(0,rng.uniform(-.8,.8),0), rough=.32)


def _egg_salad(k, rng, span, cx):
    # 白蛋拌进熟蛋黄。每个碎块只在表层露一截湿润断面，手切的切口不挂整排方丁。
    pieces = [(rng.uniform(-4.97,4.97), rng.uniform(.06,.93), rng.uniform(.16,.45),
               rng.uniform(.075,.19), rng.random()) for _ in range(135)]
    phase = rng.random()*tau
    flecks = []

    def point(x, depth, u, end):
        bump, white = 0., 0.
        for a,b,w,h,tint in pieces:
            if abs(x-a) < w:
                d = ((x-a)/w)**2 + ((u-b)/h)**2
                if d < 1 and bump < 1-d:
                    bump, white = 1-d, tint
        grain = rng.random()
        ripple = .048*sin(5*x+6*u+phase) + .057*cos(11*x-7*u)
        cut = -.024+ripple-.151*bump-.067*grain+.192*(2*u-1)**4
        y = cut+depth*(_REACH-abs(x)-.34-cut)
        z = .407+end*(2*u-1)*(span(x,y)-.382)
        # 整蛋剖面落在蛋沙拉里，碎末只挤到蛋白身侧。
        if hypot((x-cx)/1.95,(z-.43)/1.48) < 1.08:
            y = max(y, -.124)
        elif not depth and .13 < u < .87 and abs(x)<4.96 and bump > .43:
            flecks.append((x,y,z))
        gold = k.mix("e89a19","ffdf74",.33+.54*grain+.32*sin(9*x+16*u))
        ivory = k.mix("ffe79d","ffffeb",white)
        return y, z, k.mix(gold, ivory, min(1.,bump*2.5)*(.68+.54*white))

    profile = [(0,i/17) for i in range(16,0,-1)]
    profile.extend([(.013,.016),(.17,0),(.61,0),(.95,.065),(1,.32),(1,.62),
                    (.97,.88),(.88,1),(.32,1),(.014,.985)])
    _slice(k, "碎蛋沙拉", 5.29, 62, profile, point, .44)
    for x,y,z in rng.sample(flecks, min(9,len(flecks))):
        k.ell("碎蛋白", (x,y+.048,z), (rng.uniform(.19,.325),.091,rng.uniform(.106,.175)),
              rng.choice(("fff2ce","fff4d7","ffd766")), seg=5, rings=3, power=.83,
              rot=(0,rng.uniform(-1.4,1.4),0), rough=.36)


def _egg(k, rng, cx):
    phase = rng.random()*tau
    with k.place(offset=(cx,-.174,.43), rot=(pi/2, rng.uniform(-.23,.23),0)):
        def slice_ring(r,h,yolk):
            ring = []
            for i in range(36):
                a = tau*i/36
                if yolk:
                    x = -.112+1.044*r*cos(a)*(1+.044*sin(4*a+phase))
                    y = .038+.902*r*sin(a)*(1+.036*cos(5*a))
                else:
                    x,y = 1.89*r*cos(a), 1.351*r*sin(a)*(1-.14*cos(a)+.024*sin(4*a+phase))
                ring.append((x,y,h+.019*sin(4*a+phase)*r))
            return ring

        def white(x,y,z):
            return k.mix("f9d67b","fffef2", (hypot(x+.15,y-.04)-.94)*3.6)

        def yolk(x,y,z):
            d = hypot(x+.15,y-.04)
            pool = .14*cos(6*y+phase)+.12*sin(9*x+4*y)
            return k.mix("da5303","ffce23", .18+.83*d**2+pool)

        _skin(k, "溏心蛋蛋白", [slice_ring(r,h,False) for r,h in
              ((.58,-1.7),(.94,-.78),(1,-.24),(.975,-.02),(.82,.025),(.49,.01))],
              white, .38)
        _skin(k, "溏心蛋蛋黄", [slice_ring(r,h,True) for r,h in
              ((.94,-.058),(1,.023),(.94,.056),(.74,.061),(.56,.069),(.25,.092))],
              yolk, .23)


def sandwich(k):
    k.plate()
    rng = Random(4269)
    # 两半分别靠一条烤边站立，斜切面朝向镜头。
    for x, y, yaw, cx in ((-3.43,.58,-.47,1.08), (3.42,-.74,-.215,-.98)):
        phase = rng.random()*tau

        def span(x,y):
            dome = 1-(x/_REACH)**2-.68*(y/_REACH)**2
            return 1.01+.82*dome+.071*sin(2*x+.63*y+phase)

        with k.place(offset=(x,y,_REACH*2**-.5), rot=(-pi/2,-pi/4,pi/2+yaw)):
            for side in (-1, 1):
                _toast(k, rng, span, side)
            _greens(k, rng, span)
            _tomato(k, rng, span)
            _egg_salad(k, rng, span, cx)
            _egg(k, rng, cx)
