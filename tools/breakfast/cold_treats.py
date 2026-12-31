"""冰可乐和三色冰淇淋。厘米制，玻璃杯底和甜品杯内底分别为 z=0。"""
from math import atan, atan2, copysign, cos, exp, hypot, pi, sin, tau
from random import Random

from kitchen import Kitchen


_LEVEL = 11.54
_TAPER = .113


def _wall(z):
    return 3.06 + _TAPER*z


def _glass(k):
    def tint(x, y, z):
        # TR01 是不透明表面。杯身取透过可乐的颜色，冰块下方折射出较亮的琥珀斑。
        a = atan2(x, -y) - .11
        edge = sin(a)**8
        streak = exp(-((a-.74)/.068)**2) + .42*exp(-((a+1.16)/.11)**2)
        clear = k.mix("7297a0", "f6ffff", .49+.23*sin(10*a)+.34*edge+.37*streak)
        if z < .64 or z > _LEVEL+.08:
            return clear
        flare = .59*edge + .69*exp(-((z-.87)/.34)**2)
        patches = .59+.33*cos(5*a+.62*z)+.19*sin(13*a-.94*z)
        flare += patches*exp(-((z-10.88+.24*sin(9*a))/1.26)**2)
        body = k.mix("30100d", "ba460c", .1+flare)
        body = k.mix(body, "ffbf65", .56*max(0., flare-.57))
        return k.mix(body, "ebfcff", .36*edge + streak*(.6+.15*cos(z*.86)))

    base = [(0, .12), (2.49, .12), (2.73, 0), (2.94, 0), (3.03, .05),
            (3.09, .21), (3.12, .49), (3.13, .63)]
    wall = [(_wall(z), z) for z in (.67, .94, 1.31, 2.3, 4.2, 6.3, 7.5, 8.6,
                                    9.23, 9.87, 10.55, 10.96, 11.35, 11.6, 11.66, 12.09)]
    lip = [(4.42, 12.18), (4.37, 12.23), (4.29, 12.23), (4.23, 12.17), (4.205, 12.06)]
    well = [(0, .77), (2.57, .77), (2.86, .89), (2.98, 1.25), (4.16, _LEVEL+.065)]
    k.lathe("可乐 · 玻璃杯", base + wall + lip + well[::-1], tint, seg=88, rough=.095)

    def cola_color(x, y, z):
        light = .28 + .15*cos(2.8*x+1.9*y) + .11*sin(4*y-x)
        return k.mix("320d07", "bc4b0d", light+.68*(hypot(x, y)/4.16)**6)

    surface = [(4.12, _LEVEL+.018)] + [(r, _LEVEL) for r in (4., 3.81, 3.4, 2.9, 2.3, 1.5, .75, 0)]
    drink = [(max(r-.01, 0), z+.01) for r, z in well[:-1]]
    k.lathe("可乐 · 焦糖液", drink + well[-1:] + surface, cola_color, seg=88, rough=.105)


def _ice(k):
    # 冰模脱出的四方块，切口沿和中央略化掉。不同深度的折射用湿边和琥珀色内芯表现。
    profile = [(0, -.94), (.8, -.98), (1., -.82), (1., .55), (.995, .8),
               (.955, .94), (.86, 1.), (.75, .98), (.61, .936), (.36, .92), (0, .93)]
    cubes = [(-1.66, 1.34, -.61, 1.08, -.30, .15, .32),
             (.88, 1.56, -.46, .98, .19, .06, -.21),
             (-1.52, -1.49, -.58, 1.04, -.14, -.32, -.06),
             (1.46, -1.30, -.52, 1.18, .22, -.19, .42)]
    for x, y, depth, size, roll, pitch, a in cubes:
        def block(u, v):
            w, h = profile[round(v*(len(profile)-1))]
            angle = tau*u
            bump = .023*sin(5*angle+y+3*h)+.012*cos(8*angle-4*h)
            w *= 1+bump
            s, t = (w*copysign(abs(i)**.39, i) for i in (cos(angle), sin(angle)))
            return s, t, h+w*(.047*sin(angle+x)+bump)

        def facet(s, t, h):
            d = max(abs(s), abs(t))
            glint = .18*cos(5*s+4*t+x)+.09*sin(11*s-8*t)
            center = k.mix("511c0d", "edaa4d", .42+glint+.23*cos(2*s-4*t+y))
            # 水下与杯壁同色调，冰顶浅凹处仍可见向下的褐色透影。
            edge = exp(-((d-.84)/.125)**2)
            lit = .23+.75*edge+.88*(h-.91)+.29*cos(6*s-4*t-y)
            return k.mix(center, "d6f8ff", lit+glint)

        with k.place((x, y, _LEVEL+depth), (roll, pitch, a), scale=size):
            k.grid("冰方", 28, len(profile)-1, block, facet, rough=.09)


def _straw(k):
    # 吸管留空口和内壁，斜纹沿圆周绕回。
    def paper(x, y, z):
        if hypot(x, y) < .251:
            return "58131a"
        return k.mix("ee1629", "fffef1", .42+2.1*sin(atan2(y, x)-4.6*z))

    profile = [(.28, -.8+.13*i) for i in range(35)]
    profile += [(.264, 3.63), (.244, 3.62), (.242, 3.58), (.242, 3.16), (.242, -.8), (.28, -.8)]
    with k.place((2.12, 2.27, _LEVEL), rot=(0, .48, .05)):
        k.lathe("纸吸管", profile, paper, seg=20, rough=.39)


def _fizz(k):
    rng = Random(355)

    def bubble(name, center, rotation, r):
        def glint(x, y, z):
            return k.mix("823814", "fff8d2", .1+2.15*z/r+.55*(y-x)/r)

        with k.place(center, rotation):
            k.lathe(name, [(r, -.009), (.73*r, .34*r), (0, .035*r)], glint, seg=8, rough=.14)

    # 冰块周围的泡沫不连续，只在水线附近留几簇。
    for start, count in ((.26, 21), (2.29, 15), (4.15, 25), (5.78, 7)):
        for i in range(count):
            a, d = start+.049*i, rng.uniform(3.65, 3.93)
            bubble("可乐 · 液面泡", (d*cos(a), d*sin(a), _LEVEL), (0, 0, a), rng.uniform(.04, .095))

    # 气泡的薄缘嵌进斜杯壁一点，泡心仍透出汽水色。向上的几簇最密。
    wall = []
    for a, h, count in ((-.76, 10.25, 23), (.36, 9.84, 29), (1.06, 7.6, 23),
                        (-.43, 5.12, 14), (.19, 3.45, 18), (-1.07, 7., 17)):
        for _ in range(count):
            angle, z = a + rng.gauss(0, .13), h + rng.gauss(0, 1.15)
            r = .041+.095*rng.random()**2
            if not 1.2 < z < _LEVEL-.2 or any(hypot((angle-b)*3.5, z-w) < r+s for b, w, s in wall):
                continue
            wall.append((angle, z, r))
            center = (_wall(z)*sin(angle), -_wall(z)*cos(angle), z)
            bubble("可乐 · 壁泡", center, (pi/2+atan(_TAPER), 0, angle), r)


def cola(k: Kitchen):
    k.plate(18.6)
    _glass(k)
    with k.place(rot=(0, 0, .40)):
        _ice(k)
    _straw(k)
    _fizz(k)


def _coupe(k):
    def glaze(x, y, z):
        if z > 1.94:
            return "e2ad58" if 2.08 < z < 2.21 and hypot(x, y) > 6.13 else "fff5d9"
        wash = .14*cos(18*atan2(y, x)) + .055*sin(3*x+2*z)
        return k.mix("105566", "9be7d5", .52+.18*z+wash)

    profile = [(0, -2.04), (2.24, -2.04), (2.52, -2.18), (2.86, -2.18),
               (2.95, -2.12), (2.97, -2.), (2.85, -1.89), (2.21, -1.72),
               (1.77, -1.48), (1.66, -1.31), (1.7, -1.09), (1.91, -.83),
               (2.45, -.59), (3.88, -.46), (4.74, -.28), (5.32, -.04),
               (5.62, .22), (5.86, .63), (6.01, 1.03), (6.14, 1.72),
               (6.17, 1.93), (6.18, 1.96), (6.195, 2.07), (6.2, 2.09),
               (6.21, 2.19), (6.21, 2.22), (6.155, 2.29), (6.05, 2.32),
               (5.965, 2.27), (5.92, 2.16), (5.83, 1.54), (5.58, .84),
               (5.30, .37), (5.06, .15), (4.79, 0), (0, 0)]
    k.lathe("青釉 · 甜品杯", profile, glaze, seg=72, rough=.23)


def _scoop(k, name, xy, size, twist, dark, light):
    # 勺背沿同一方向刮过球顶，夹杂小片的粗糙断面。每勺局部坐标不同。
    def rake(x, y, z):
        arc = x + .31*y + .16*sin(3.5*y+z) + .16*z*z
        lines = cos(25*arc+twist) + .36*sin(42*arc+2*y)
        chips = sin(32*x+3*y+twist)*cos(31*y-11*z) + .65*sin(45*z-14*x+6*y)
        return lines, chips

    def dome(u, v):
        a, b = tau*u, pi*(v-.5)
        x, y, z = cos(a)*cos(b), sin(a)*cos(b), sin(b)
        lines, chips = rake(x, y, z)
        r = 1 + .012*lines + .026*chips + .026*sin(6*x+3*y+twist)*cos(7*z)
        # 勺口挤出一圈断续的裙边，不给整只球车一道规则的环。
        lip = exp(-((z-.045+.13*sin(3*a+twist)+.04*cos(7*a))/.15)**2)
        fringe = lip*(.057+.036*sin(12*a+twist)+.032*cos(21*a))
        return x*(r+fringe), y*(r+fringe), max(0., .8+z*r)

    def flavor(x, y, h):
        lines, chips = rake(x, y, h-.8)
        marble = .14*cos(6*y-7*x+twist) + .11*sin(5*x+7*h+y)
        return k.mix(dark, light, .63+.16*lines+.21*chips+marble)

    with k.place((*xy, 0), rot=(0, 0, twist), scale=size):
        return k.grid("冰淇淋 · "+name, 72, 39, dome, flavor, rough=.63)


def _wafer(k):
    # 两面压出交叉的菱格，一角掰断。四周用原网格的边缝合，不另贴平片。
    cols, rows = 24, 40
    count = (cols+1)*(rows+1)
    face, faces = [], []
    for j in range(rows+1):
        for i in range(cols+1):
            u, v = i/cols, j/rows
            x = (u-.5)*(2.05+.5*v)
            notch = max(0, .53-2.4*u) + .047*sin(38*u) + .021*cos(61*u)
            ridge = i in (0, cols) or j in (0, rows) or (i+j)%7 == 0 or (i-j)%7 == 0
            face.append((x, -.119 if ridge else -.062, 4.25*v-notch*v**5))
            a = j*(cols+1)+i
            b, c, d = a+1, a+cols+2, a+cols+1
            if i < cols and j < rows:
                faces.extend([(a, b, c, d), (a+count, d+count, c+count, b+count)])
                for edge, s, t in ((j == 0, a, b), (i == cols-1, b, c),
                                   (j == rows-1, c, d), (i == 0, d, a)):
                    if edge:
                        faces.append((t, s, s+count, t+count))

    def toast(x, y, z):
        tone = (abs(y)-.062)*13 + .13*cos(4*x-2*z) + .08*sin(15*x+17*z)
        return k.mix("c07022", "ffe893", .12+tone)

    with k.place((2.99, .78, 2.7), (-.22, .39, .21)):
        k.mesh("格纹薄脆", face+[(x, -y, z) for x, y, z in face], faces, toast, rough=.67)


def ice_cream(k: Kitchen):
    _coupe(k)
    _scoop(k, "草莓", (-2.28, -.85), 2.68, .52, "cf2955", "ffcbba")
    _scoop(k, "香草", (2.29, -.99), 2.62, -.34, "ebb760", "fff9e3")
    cocoa = _scoop(k, "巧克力", (.25, 2.85), 2.71, 1.92, "44160d", "c4714e")

    def press(x, y, z):
        # 两个支点压扁底面，中间自然下坠。沿高度连续衰减，避免截平底部时挤穿细褶。
        dent = 1.05*(1-exp(-5.35*x*x))*exp(-.36*(y-.94)**2-.135*z*z)
        return x, y, z+1.95+dent

    cocoa.verts = [press(*p) for p in cocoa.verts]
    _wafer(k)
