"""街边铁鏊：摊鸡蛋的煎饼果子、夹腊汁肉的白吉馍。单位为厘米。"""

from math import atan2, cos, exp, hypot, pi, sin, sqrt, tau
from random import Random


def _slab(k, name, nx, ny, point, color, *, rough=.55, loop=False, gaps=()):
    """上下两张参数面沿切边封口；镂空处也保留油炸断面的厚度。"""
    width = nx if loop else nx + 1
    stride = width * (ny + 1)
    verts = [point(i / nx, j / ny, side)
             for side in (1, -1) for j in range(ny + 1) for i in range(width)]
    faces, edges = [], set()
    for j in range(ny):
        for i in range(nx):
            if (i, j) in gaps:
                continue
            a, b = j * width + i, j * width + (i + 1) % width
            quad = (a, b, b + width, a + width)
            faces.extend((quad, tuple(v + stride for v in reversed(quad))))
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


def _egg(k, rng, crown):
    """沿饼面摊开的蛋白、散黄，和埋进蛋浆里的葱花芝麻。"""
    rand = rng.uniform
    for i in range(16):
        x, y, phase = rand(-1.79, 1.79), rand(-1.93, 2.74), rand(0, tau)
        rx, ry = rand(.35, .91), rand(.44, 1.04)

        def puddle(u, v):
            if v == 0:
                px, py, pz = crown(x, y)
                return px, py, pz - .105
            v = (4*v-1)/3
            a = tau * u
            d = (1 - v) * (1 + .22*sin(3*a + phase) + .17*cos(5*a - phase))
            xx = x + rx*d*cos(a)
            yy = y + ry*d*sin(a)
            px, py, pz = crown(xx, yy)
            return px, py, pz + .066*v**.35 - .023 + i*.0008

        if i % 3:
            def shade(x, y, z):
                return k.mix('f1bb63', 'fff4c6', .59 + .9*_grain(x, y))
            k.grid('蛋白花边', 17, 4, puddle, shade, rough=.44)
        else:
            k.grid('散黄', 15, 4, puddle, rng.choice(('f5ac29', 'ffcc43')), rough=.43)

    for _ in range(18):
        x, y, z = crown(rand(-2.36, 2.36), rand(-2.54, 3.45))
        r = rand(.114, .193)
        k.torus('葱花', (x, y, z+.036), r, rand(.039, .073),
                rng.choice(('478029', '82a738', 'a0bb45', '477526')), seg=8, sides=4,
                rough=.38, rot=(rand(-.35, .35), rand(-.3, .3), rand(0, tau)))

    for _ in range(25):
        x, y = rand(-2.22, 2.22), rand(-2.4, 3.55)
        for _ in range(rng.randint(2, 4)):
            xx, yy, zz = crown(x + rand(-.36, .36), y + rand(-.28, .28))
            k.ell('黑芝麻', (xx, yy, zz+.03), (.135, .062, .055),
                  rng.choice(('362219', '2f2016', '1e1516', '503023')), seg=6, rings=3,
                  rot=(0, 0, rand(0, pi)), rough=.4)


def _wrapper(k, rng, phase):
    def crown(x, y):
        edge = max(0, abs(x) - 2.15)
        return (3.57 - .14*(y/4)**2 - .029*x*x - .67*edge**2
                + .085*sin(1.93*x - y*.54 + phase) + .057*_grain(x, y))

    def bottom(x, y):
        return .09 + .17*max(0, abs(x)-2)**2 + .13*max(0, abs(y)-3.21)**2

    def shell(u, v, side):
        # 横剖面：上方舒展，绕过馃箅时收紧，折回到底面。
        t = 68*u
        if t <= 26:
            x, h, dx, dz = 2.35*(t/13-1), 1, 0, 1
        elif t <= 38:
            a = pi*(t-26)/12
            x, h, dx, dz = 2.35 + 1.09*sin(a), .5 + .5*cos(a), sin(a), cos(a)
        elif t <= 56:
            x, h, dx, dz = 2.35*(1-(t-38)/9), 0, 0, -1
        else:
            a = pi*(t-56)/12
            x, h, dx, dz = -2.35-1.09*sin(a), .5-.5*cos(a), -sin(a), -cos(a)
        front = -4.4 + 1.22*h + .17*sin(2*x + phase) + .15*x*cos(phase)
        back = 4.47 - .04*x*x + .15*cos(x*3+phase)
        y = front + (back-front)*v
        x *= 1 + .018*sin(2*y+phase) - .065*v**5 - .038*(1-v)**6
        z = bottom(x, y)*(1-h) + crown(x, y)*h
        return x+.089*dx*side, y, z+.089*dz*side

    def toast(x, y, z):
        grain = _grain(x, y)
        egg = k.mix('c28036', 'ffcf63', .58 + .7*grain + .17*sin(x+2*y))
        return k.mix(egg, '8e4218', max(0, -grain - .35)*1.35 + .11*(3.2-z))

    _slab(k, '饼皮摊蛋', 68, 17, shell, toast, loop=True)

    def top(x, y):
        return _surface(lambda u, v: shell(u, v, 1), 68, 17, (13+5.5*x)/68, (y+3.6)/8)

    _egg(k, rng, top)

    for end in (-1, 1):
        def hem(u, v, side):
            x, y, z = shell(u, (1+end)*.5 - end*(v*.18+.013), -1)
            return x*(.945 + .018*side), y, 1.7 + (z-1.7)*(.894 + .042*side)

        _slab(k, '杂粮内折', 34, 2, lambda u, v, s: hem(u, v, -end*s), 'd78b35', loop=True)
        line = [hem(i/34, 0, -1) for i in range(34)]
        k.tube('甜面酱', line, [.059+.033*cos(i*1.9+phase) for i in range(34)],
               '743014', sides=5, rough=.25, closed=True)


def _cracker(k, rng, layer, phase):
    rand = rng.uniform
    # 油炸面片上两道刀口，起泡后开裂；前沿不规则、上下交叠。
    slots = {(i, j) for i in (6, 14) for j in range(1 + (i+layer)%3, 9)}
    pitch = rand(-.095, .095)

    def point(u, v, side):
        x = (u-.5)*(5.49 - .62*(1-v)**8) + .084*sin(18*v + 5*u+phase)
        x += .13*sin(pi*v+phase)
        y = -4.84 + .28*layer + 8.99*v + .21*sin(11*u+phase) + .12*cos(32*u+phase)
        z = (1.03 + .68*layer + x*pitch + .17*sin(3.8*x+.8*y+phase)
             + .083*_grain(x, y) + .17*cos(y*2+phase) + .103*side)
        return x, y, z

    def fry(x, y, z):
        return k.mix('af4711', 'ffbf41', .59 + .56*_grain(x, y) + .15*cos(4*z))

    _slab(k, '馃箅脆片', 21, 14, point, fry, rough=.44, gaps=slots)
    for _ in range(21):
        u, v = rand(.03, .97), rng.choice((rand(.004, .14), rand(.91, .973)))
        if (int(21*u), int(14*v)) in slots:
            continue
        x, y, z = _surface(lambda a, b: point(a, b, 1), 21, 14, u, v)
        r = rand(.064, .23)
        k.ell('油炸酥泡', (x, y, z-.017), (r, r*.88, r*.68), fry, seg=6, rings=3, rough=.41)


def _lettuce(k, rng, end):
    for i in range(4):
        phase = 2*tau*rng.random()
        offset = rng.uniform(-.21, .1)

        def leaf(u, v, side):
            t = u*tau
            x = (i-1.5)*1.29 + (u-.5)*(1.7+.54*v) + .14*sin(t+phase)
            y = end*(2.02 + (2.12+.25*sin(phase))*v - .17*cos(2*t+phase)*v**2 + offset)
            wave = .32*sin(3*t+phase) + .125*cos(6*t + phase) + .12*sin(t)
            z = 2.73 + .10*v + wave*v**2 + .041*side
            return x, y, z

        def green(x, y, z):
            return k.mix('487517', 'c1da4b', .47 + .92*(z-2.9) + .29*cos(5*x))

        _slab(k, '生菜卷边', 17, 3, lambda u, v, s: leaf(u, v, s*end), green, rough=.43)


def jianbing(k):
    """前后错开的两段煎饼，卷口露出三层带刀眼的馃箅。"""
    k.plate()
    rng = Random(3249)
    for sign in (-1, 1):
        with k.place(offset=(3.75*sign, .80*sign, 0), rot=(0, 0, .077*sign+.036)):
            _wrapper(k, rng, .72+sign*1.59)
            for layer in range(3):
                _cracker(k, rng, layer, rng.random()*tau)
            for end in (-1, 1):
                _lettuce(k, rng, end)
                for j in range(6):
                    x = (j-2.5)*.87
                    k.ell('咸菜丝', (x, 3.91*end, .445), (.46, .29, .252),
                          rng.choice(('ad501a', 'b45121', 'ce7b2e')), power=.6, seg=7,
                          rings=4, rough=.31, rot=(0, rng.uniform(-.4, .4), rng.uniform(-.8, .8)))


def _lift(y):
    # 刀没有切到底，馍在远侧连着，近侧被肉馅撑开。
    return 1.20 + .19*(7.26-y)


def _rim(a):
    return 1 + .012*sin(3*a) + .013*cos(5*a+.6) + .006*cos(11*a) + .003*sin(21*a)


def _crust(r, a):
    """白吉馍的铁圈、虎背、菊花心：压出的凹圈外沿略高。"""
    x, y = r*cos(a), r*sin(a)
    ring = exp(-((r-5.6)/.25)**2)
    lip = exp(-((r-6.31)/.43)**2)
    turn = r*6.73 - a + .38*sin(5*a+r) + .12*sin(11*a)
    return (1.82 - .008*r*r - .128*ring + .218*lip
            + .047*sin(turn)*min(1, r) + .075*_grain(x, y)
            + .064*sin(9*a+1.1*r)*lip)


def _mo(k, rng):
    def patina(x, y, z):
        x, y = x-.13, y-.11
        a = atan2(y, x)
        radius = hypot(x, y)
        r = radius/_rim(a)
        grain = _grain(x, y)
        toast = k.mix('fff1cc', 'f0bc78', .29 + .43*grain)
        height = z - _lift(y)
        if height < .87:
            return k.mix('fff4d9', 'd6a662', .19+.36*grain + .27*exp(-((r-6.96)/.19)**2))
        # 两次压烙的焦环有断有续，不作规则色带。
        d = r + .075*sin(7*a) + .064*grain
        spiral = cos(6.73*r - a + .38*sin(5*a+r))
        marks = (1.12*exp(-((d-6.32)/.27)**2) + .73*exp(-((d-5.16)/.27)**2)
                 + .64*exp(-((d-.96)/2.97)**2) + .13*spiral)
        strength = marks + .49*grain + .22*cos(3*a+d*.77) + .12*sin(19*a + 3*r)
        baked = k.mix(toast, 'ce7023', strength*.92)
        return k.mix(baked, '783209', (strength - .97)*1.1)

    # 剖面在烙面处加密，以便把不连续的褐斑烘进顶点色。
    upper = [(0, .0), (4, .0), (5.95, -.02), (6.58, .01), (6.93, .04), (7.12, .0),
             (7.25, .02), (7.31, .14), (7.42, .32), (7.45, .57), (7.42, .79),
             (7.34, .94), (7.23, 1.13), (7.05, 1.31)]
    upper += [(6.94*(1-i/47), None) for i in range(48)]
    lower = [(0, 0), (4.8, 0), (6.1, .01), (6.58, .04), (6.97, .15), (7.21, .27),
             (7.35, .48), (7.44, .77), (7.41, .96), (7.31, 1.14), (7.25, 1.26),
             (7.19, 1.33), (6.99, 1.29), (6.7, 1.34), (6.34, 1.30), (5.74, 1.33), (0, 1.34)]

    def dough(u, v, profile=upper, top=True):
        a = u*tau
        r, h = profile[round(v*(len(profile)-1))]
        x, y = cos(a)*r*_rim(a), sin(a)*r*_rim(a)
        if h is None:
            h = _crust(r, a)
        elif top or h > .1:
            h += .067*_grain(x, y) + .045*sin(23*a+2*h)*min(1, r)
        if top:
            return x+.13, y+.11, h+_lift(y)
        return x, y, h

    def base(x, y, z):
        return k.mix('d48839', 'fff0ce', .26 + .69*z + .24*_grain(x, y))

    k.grid('白吉馍下片', 84, len(lower)-1,
           lambda u, v: dough(u, v, lower, False), base, rough=.74)
    k.grid('白吉馍上盖', 126, len(upper)-1, dough, patina, rough=.74)

    def on_mo(r, a):
        v = 1 - r/6.94*47/(len(upper)-1)
        x, y, z = _surface(dough, 126, len(upper)-1, (a/tau)%1, v)
        return x, y, z-.014

    # 断续的旋揉裂纹与针尖般的小气孔。
    rand = rng.uniform
    for _ in range(28):
        r, a, length = rand(.46, 6.65), rand(-pi, pi), rand(.24, .92)
        points = []
        for j in range(6):
            b = a + length*(j/5-.5)/r
            d = r + .15*(b-a) + rand(-.041, .041)
            points.append(on_mo(d, b))
        k.tube('揉面酥裂', points, [.008, .036, .051, .047, .031, .007],
               rng.choice(('ffe6b4', 'ffe3a4', 'f8cf91', 'ba7132')), sides=5, rough=.68)
    for _ in range(78):
        a, r = rand(0, tau), sqrt(rand(0, 1))*6.81
        radius = rand(.035, .136)
        k.ell('烙斑', on_mo(r, a),
              (radius*1.42, radius, .037), rng.choice(('903907', 'ab4810', 'b76a2b', 'ffdf97')),
              rot=(-.19, 0, a+pi/2), seg=6, rings=3, rough=.71)


def _pork(k, rng, fat):
    """刀剁的腊汁肉：外面撕开几股纤维，内侧仍连成一块。"""
    rand = rng.uniform
    core = rng.choice(('a55031', '88371f', 'b76138', '9c3e21', '974427', 'b2542d'))
    curve, bend, phase = rand(-.29, .29), rand(-.37, .37), rand(0, tau)
    skew, twist = rand(-.24, .26), rand(-.33, .33)
    # 切口朝局部 -Y，多给半圈采样点压出纵向沟槽。端面只稍稍缩进，
    # 让边缘几束肌理有不同长度，不把肉往两端拉成尖管。
    spokes = 8 if fat else 16
    front = 4 if fat else 12
    lobes = [rand(.72, 1.01) if i % 2 else rand(.94, 1.12) for i in range(spokes)]
    colors = {}

    def point(u, v):
        i = round(u*spokes)
        j = round(v*6)
        arc = i/front if i <= front else 1 + (i-front)/(spokes-front)
        a = pi*(.5 + arc) + twist*(v-.5) + .081*sin(i*2.8+phase+4*v)
        t = (-1, -.936, -.61, -.047, .53, .91, 1)[j]
        cap = (0, .66, .98, 1., .94, .68, 0)[j]
        grain = 1 if fat or i >= front else lobes[i]+.072*sin(11*v+phase+i*1.67)
        r = cap * grain * (1 + .105*cos(3*a+phase) + .076*sin(5*a+7*v+phase))
        x = t + cap*(skew*cos(a) + .13*sin(3*a+phase)*t)
        y = r*cos(a) + curve*sin(4*v+phase)
        z = r*sin(a) + bend*sin(5*v+phase)
        dark = .20 + .33*abs(t)**3 + .31*sin(a*2+phase+v) + .78*(1-grain)
        if fat:
            color = k.mix('efb774', '9c491d', .33 + .43*dark - .18*z)
        else:
            color = k.mix(core, '521906', dark)
            if i <= front and cap:
                color = k.mix(color, 'da9064', max(0, grain-.92)*(1.7-abs(t)))
        colors[x, y, z] = color
        return x, y, z

    k.grid('肥膘软皮' if fat else '卤肉块', spokes, 6, point,
           lambda x, y, z: colors[x, y, z], rough=.30 if fat else rand(.36, .47))

    if not fat and rng.random() < .74:
        # 薄薄掀起的肉丝紧贴原来的纹路，根部压进肉里。
        start = rng.choice((2, 4, 6, 8))
        extent = rand(.51, .82)
        shift = rand(0, 1-extent)

        def fiber(u, v, side):
            a = (start + (v-.5)*2.15)/spokes
            x, y, z = _surface(point, spokes, 6, a, shift+extent*u)
            angle = pi*(.5 + a*spokes/front) + twist*(shift+extent*u-.5)
            ridge = .012 + .104*sin(pi*u)*sin(pi*v) - .085*side
            return x, y+ridge*cos(angle), z+ridge*sin(angle)

        _slab(k, '腊汁肉丝', 4, 2, fiber, k.mix(core, 'cf8860', rand(.08, .51)), rough=.39)


def roujiamo(k):
    """切开而未切断的白吉馍里，满满塞进肥瘦相间的腊汁肉。"""
    k.plate()
    rng = Random(1631)
    rand = rng.uniform
    with k.place(rot=(0, 0, .23)):
        _mo(k, rng)

        def filling(u, v):
            r = 0 if v in (0, 1) else 6.86 * sin(pi*v)**.31 * (1+.013*sin(17*u*tau+v))
            x, y = r*cos(tau*u), r*sin(tau*u)
            return x, y, 1.13 + (_lift(y)-1.02)*v

        k.grid('腊汁肉馅', 56, 10, filling, '511c0c', rough=.38)
        for row, n in enumerate((36, 33, 35)):
            for i in range(n):
                # 顺着馍口压实。馍后部只留薄缝，肉的体积集中在开口侧。
                a = tau*(i+rand(-.29, .29))/n
                r = rand(6.48, 7.09) - .18*sin(a)
                x, y = r*cos(a), r*sin(a)
                h = max(.19, _lift(y)-1.25)
                z = 1.26 + h*(row+rand(.21, .79))/3
                rot = (rand(-.43, .43), rand(-.71, .71)*h/2.61, a+pi/2+rand(-.50, .50))
                fat = (row*3+i)%8 == 0
                size = ((rand(.39, .71), rand(.38, .60), rand(.13, .19)*h+.042) if fat
                        else (rand(.56, 1.21), rand(.51, .83), rand(.14, .30)*h+.042))
                with k.place(offset=(x, y, z), rot=rot, scale=size):
                    _pork(k, rng, fat)
