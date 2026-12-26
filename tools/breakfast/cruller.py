"""街口早点：热豆浆配双股油条、现切葱油饼。尺寸单位为厘米。"""

from math import atan2, cos, exp, hypot, pi, sin, tau
from random import Random


def _join(faces, a, b):
    """沿逆时针轮廓由下往上缝合，也可收到一个端点。"""
    for i in range(len(a)):
        if b[i] == b[i - 1]:
            faces.append((a[i - 1], a[i], b[i]))
        elif a[i] == a[i - 1]:
            faces.append((a[i], b[i], b[i - 1]))
        else:
            faces.append((a[i - 1], a[i], b[i], b[i - 1]))


def _paint(k, name, verts, faces, colors, rough):
    palette = dict(zip(verts, colors))
    k.mesh(name, verts, faces, lambda x, y, z: palette[x, y, z], rough=rough)


def _tray(k):
    # 长圆角瓷碟：给两根油条的四个端头都留出平底。
    glaze, blue, gold = 'f2f5eb', '315e72', 'b98949'
    profile = [
        (.48, -.56, glaze), (.62, -.57, glaze), (.64, -.8, glaze),
        (.68, -.8, glaze), (.70, -.55, glaze), (.84, -.34, glaze),
        (.94, .01, glaze), (.99, .39, glaze), (1., .53, gold),
        (.998, .58, gold), (.99, .59, glaze), (.977, .56, glaze),
        (.973, .515, blue), (.966, .48, blue), (.962, .455, glaze),
        (.946, .345, glaze), (.942, .323, blue), (.938, .296, glaze),
        (.903, .03, glaze), (.875, 0, glaze), (.65, 0, glaze),
    ]
    verts, faces, colors = [(0, 0, -.56)], [], [glaze]
    last = [0] * 80
    for s, z, color in profile:
        row = []
        for i in range(80):
            x, y = cos(tau*i/80), sin(tau*i/80)
            r = s / (x**6 + y**6)**(1/6)
            row.append(len(verts))
            verts.append((4.8*r*x, 10*r*y, z))
            colors.append(color)
        _join(faces, last, row)
        last = row
    _join(faces, last, [len(verts)] * 80)
    _paint(k, '长碟', verts + [(0, 0, 0)], faces, colors + [glaze], .26)


def _milk(k, rng):
    k.bowl(diameter=13.6, depth=5.15)
    k.lathe('豆浆', [(0, -.95), (5.55, -.95), (6.34, -.32), (6.45, .09),
                   (6.21, .07), (6.14, .014), (5.93, 0), (5.54, 0), (0, 0)],
            lambda x, y, z: k.mix('fff5db', 'e8cd96', (hypot(x, y)-5.45)*.73),
            seg=88, rough=.23)
    # 倒浆后，沫子在碗边聚成疏密不一的弯月；少量沿冲入的方向漂回。
    foam = []
    for angle, spread, distance, count in [
            (2.25, .80, 5.88, 59), (-.45, .45, 5.93, 28), (1.69, .32, 4.98, 12),
            (-2.35, .19, 5.85, 13), (.46, .14, 2.47, 6)]:
        for _ in range(count):
            a = rng.uniform(angle-spread, angle+spread)
            r = distance - rng.random()**2 * .45
            x, y = r*cos(a), r*sin(a)
            size = rng.uniform(.058, .206)
            if any(hypot(x-u, y-v) < .89*(size+s) for u, v, s in foam):
                continue
            foam.append((x, y, size))
            k.ell('浮沫', (x, y, -.01), (size, size, size*.67),
                  lambda x, y, z: k.mix('dec692', 'fffdf2', .34+z*9),
                  seg=8, rings=4, rough=.17)


def _strand(k, rng, side, torn):
    """将油条沿中缝分作两股，各自拥有完整的内壁和封口。"""
    n, steps = 30, 71
    phase = rng.random() * tau
    y0 = (-7.31 if torn else -8.25) + rng.uniform(-.18, .18)
    y1 = 8.1 + rng.uniform(-.14, .14)

    def spine(t):
        # 压痕两侧贴合，尾端回弹、向外张开。
        splay = .29*exp(-((t-.974)/.078)**2)
        x = side*(.724+splay+.026*sin(24*t)) + .097*sin(8*t+.42)
        z = .98 + .083*sin(23*t+phase) + side*.108*cos(8*t)
        return x, z

    def skin(t, a, size=1., shift=0.):
        x, z = spine(t)
        y = y0 + (y1-y0)*t
        # 纵向面筋随油炸扭曲，外壳起泡，背面压出接触面。
        w = a+.26*sin(5*t+phase)+.084*cos(y*2.4)
        r = (1+.047*sin(5*w+y*.64)+.035*cos(8*w-y*.39)
             + .052*sin(y*2.16+phase)+.038*cos(4.6*y+3*a)
             + .024*sin(8.7*y-7*a)+.015*cos(14*a+2.57*y))
        r *= size*(1-.09*abs(2*t-1)**6)
        x += cos(a)*.897*r
        z += sin(a)*1.04*r
        y += shift + (.115*sin(a*2+phase)+.043*cos(5*a))*size
        if torn:
            y += (z-.93)*.41*exp(-(t/.095)**2)
        return x, y, max(0., z)

    def crust(t, a, p):
        x, y, z = p
        # 两股内缘较浅；受热鼓起的面皮有蜜糖色和烘褐色交替。
        lobe = .5+.5*cos(5*a+.64*y+1.2*sin(5*t+phase))
        brown = (.47 + .24*sin(2.24*y+phase)+.15*sin(5.9*y+3*a)
                 + .15*cos(10.6*y-6*a)+.16*lobe-.12*z)
        color = k.mix('ffc351', 'a7420c', brown)
        return k.mix(color, 'ffdf93', (-side*cos(a)-.53)*1.95)

    verts, colors, faces = [], [], []

    def ring(t, size, shift, tint=None):
        row = []
        for i in range(n):
            a = -tau*i/n
            p = skin(t, a, size, shift)
            row.append(len(verts))
            verts.append(p)
            colors.append(tint or crust(t, a, p))
        return row

    def pole(t, shift, tint):
        verts.append(skin(t, 0, 0, shift))
        colors.append(tint)
        return [len(verts)-1]*n

    if torn:
        # 外皮薄边向内翻，露出不规则蜂窝状空腔。
        last = pole(0, .61, '8f4114')
        for radius, depth, color in [(.32, .48, 'c16b25'), (.46, .19, 'e3ac57'),
                                     (.59, -.03, 'fff0b2'), (.78, -.06, 'ffdb86'),
                                     (.89, -.025, 'ed9d30')]:
            row = ring(0, radius, depth, color)
            _join(faces, last, row)
            last = row
    else:
        last = pole(0, -.47, 'b65313')
        for radius, depth in [(.46, -.43), (.8, -.32), (.94, -.15)]:
            row = ring(0, radius, depth)
            _join(faces, last, row)
            last = row
    for j in range(steps+1):
        row = ring(j/steps, 1, 0)
        _join(faces, last, row)
        last = row
    for radius, depth in [(.91, .24), (.68, .39), (.33, .49)]:
        row = ring(1, radius, depth)
        _join(faces, last, row)
        last = row
    _join(faces, last, pole(1, .53, 'ba5713'))
    _paint(k, '油条左股' if side < 0 else '油条右股', verts, faces, colors, .43)

    if torn:
        for i in range(11):
            a = (i+rng.random()*.7)*tau/11
            p = skin(0, a, rng.uniform(.63, .77), -.048)
            r = rng.uniform(.05, .109)
            k.ell('撕口面孔', p, (r, .033, r*.77), rng.choice(['cb8134', 'dc9747']),
                  rot=(.38, -a, 0), seg=7, rings=4, rough=.67)

    # 鼓泡附着于取样后的真实三角面，避免在较深的皱褶上方悬空。
    for _ in range(59):
        j = rng.randrange(2, steps-1)
        i = rng.randrange(1, 13)
        a = tau*i/n if side > 0 else pi-tau*i/n
        p = skin(j/steps, a)
        s = rng.uniform(.049, .155)
        if p[2] < .33 or cos(a)*side < -.66:
            continue
        k.ell('酥泡', p, (s*.48, s*rng.uniform(1., 1.56), s),
              k.mix('d36c13', 'ffc155', rng.random()), rot=(0, -a, 0),
              seg=7, rings=4, rough=.39)


def soy_cruller(k):
    """两只器皿共用 z=-.8 桌面，斜置长碟以便看清前端撕口。"""
    rng = Random(1241)
    with k.place(offset=(-1.48, 2., 0), rot=(0, 0, -.51)):
        with k.place(offset=(-5.04, .55, 4.35)):
            _milk(k, rng)
        with k.place(offset=(6.97, -.39, 0)):
            _tray(k)
            for x, yaw, torn in [(-1.85, .018, False), (1.84, -.026, True)]:
                with k.place(offset=(x, 0, 0), rot=(0, 0, yaw)):
                    for side in [-1, 1]:
                        _strand(k, rng, side, torn)


def _blister(k, rng, point, cx, cy, a, rx, ry):
    """贴锅鼓起的小焦花；薄边仍泛金，只有鼓包中央烙深。"""
    verts, colors, faces = [point(cx, cy, -.044)], ['d48533'], []
    last = [0]*9
    h = rng.uniform(.047, .118)
    phase = rng.uniform(0, tau)
    burnt = rng.choice(['974213', 'ae5419', '863512', 'bd6219'])
    for r, z, color in [(1, -.011, 'f0ab45'), (.76, h*.64, 'df7922'), (.44, h, burnt)]:
        row = []
        for i in range(9):
            b = tau*i/9
            d = r*(1+.18*sin(3*b+phase)+.11*cos(4*b-phase))
            u, v = d*rx*cos(b), d*ry*sin(b)
            row.append(len(verts))
            verts.append(point(cx+u*cos(a)-v*sin(a), cy+v*cos(a)+u*sin(a), z))
            colors.append(k.mix(color, burnt, .34+.35*sin(b+phase)))
        _join(faces, last, row)
        last = row
    _join(faces, last, [len(verts)]*9)
    _paint(k, '烙花', verts+[point(cx, cy, h*1.09)], faces, colors+[burnt], .47)


def _leaf(k, rng, point, x, y, a):
    """斜切的葱叶有弯曲叶壁、浅色内芯和浸入饼皮的一侧。"""
    length, width = rng.uniform(.22, .57), rng.uniform(.09, .23)
    arc = rng.choice([.13, .28, .61, 1.36, 2.21])
    dark, light = rng.choice([('335616', '87a938'), ('4d7119', 'aecb46'),
                              ('285422', '729332'), ('567520', 'c0ce51')])
    height = rng.uniform(.041, .092)
    verts, colors, faces = [], [], []
    steps = 6 if arc > 1 else 3
    for i in range(steps+1):
        t = i/steps
        angle = (2*t-1)*arc
        radius = length/(2*arc)
        row = []
        for side, z in [(1, -.047), (-1, -.047), (-1, height*.76), (1, height)]:
            r = radius + side*min(width*.5, .67*radius)
            u, v = r*sin(angle), radius-r*cos(angle)
            row.append(len(verts))
            verts.append(point(x+u*cos(a)-v*sin(a), y+u*sin(a)+v*cos(a), z))
            colors.append(k.mix(dark, light, (.4-.37*side)*(.7+.3*t) if z > 0 else 0))
        if i:
            _join(faces, last, row)
        else:
            faces.append(row[::-1])
        last = row
    faces.append(last)
    _paint(k, '葱翠', verts, faces, colors, .43)


def _wedge(k, rng):
    phase = rng.uniform(0, tau)
    nr, na = 33, 21

    def edge(a):
        return 7.43+.071*cos(17*a+phase)+.055*sin(33*a-phase)+.13*sin(5*a+phase)

    def top(r, a):
        x, y = r*cos(a), r*sin(a)
        # 擀开后仍能看到卷酥的弧形油纹，贴锅面随纹理略微鼓起。
        spiral = tau*(r+.16*a+.14*sin(2*y+phase)+.071*sin(3*x+y))
        roll = sin(spiral)
        heat = (.48+.23*sin(2.7*x+1.4*y+phase)+.18*cos(3.8*y-.59*x)
                +.14*roll+.097*sin(7*x-6*y)+.08*cos(9*y+5*x+phase))
        crust = k.mix('ffdf91', 'ec9d34', heat*1.7)
        crust = k.mix(crust, '923613', (heat-.55)*2.1)
        z = (1.17+.067*roll+.063*sin(2.1*x+phase)+.042*cos(3.18*y)
             +.019*sin(7*x+5*y)+.081*heat)
        return (x, y, z), crust

    verts, colors, faces = [], [], []

    def idx(i, j):
        return i*(na+1)+j

    for i in range(nr+1):
        for j in range(na+1):
            a = (j/na-.5)*pi/3
            p, c = top(.14+(edge(a)-.14)*i/nr, a)
            verts.append(p)
            colors.append(c)
            if i and j:
                faces.append((idx(i-1, j-1), idx(i, j-1), idx(i, j), idx(i-1, j)))

    def point(x, y, dz):
        # 重心插值跟随实际的三角面而非连续函数，葱片和焦花始终贴住表皮。
        a = atan2(y, x)
        u = (hypot(x, y)-.14)/(edge(a)-.14)*nr
        v = (a*3/pi+.5)*na
        i, j = int(u), int(v)
        s, t = u-i, v-j
        p, q = verts[idx(i, j)], verts[idx(i+1, j+1)]
        mid = verts[idx(i+1, j) if s >= t else idx(i, j+1)]
        return tuple((1-max(s,t))*b+min(s,t)*d+abs(s-t)*c+h
                     for b, c, d, h in zip(p, mid, q, (0, 0, dz)))

    # 轮廓按两条切口、外圆边和尖端闭合。层缝轻微内收，切口露出白面芯。
    outline = ([idx(i, 0) for i in range(nr)] + [idx(nr, j) for j in range(na)] +
               [idx(i, na) for i in range(nr, 0, -1)] + [idx(0, j) for j in range(na, 0, -1)])
    last = [len(verts)]*len(outline)
    verts.append((4.4, 0, 0))
    colors.append('bb6120')
    layers = [(0, .025, 'be641d'), (.087, .005, 'e4902d'), (.16, 0, 'f8c964'),
              (.22, .017, 'a76224'), (.26, .003, 'ffdf91'), (.36, 0, 'ffedbf'),
              (.42, .019, 'ae732e'), (.47, -.004, 'ffe097'), (.57, .004, 'fff1bb'),
              (.62, .023, 'ab702b'), (.68, -.002, 'ffdc90'), (.77, 0, 'ffe899'),
              (.82, .017, 'bd7129'), (.87, -.003, 'fabc57'), (.95, .003, 'dc7622')]
    for f, pinch, tint in layers:
        row = []
        for n, h in enumerate(outline):
            x, y, z = verts[h]
            ripple = .024*sin(4*x+phase+.88*f)+.019*cos(2.1*y+5*f+phase)
            inset = pinch+.006*sin(6*x+3*y+10*f+phase)
            row.append(len(verts))
            verts.append((x+(4.36-x)*inset, y*(1-inset), z*(f+ripple*sin(pi*f))))
            toast = .15+.12*sin(5*x-3*y+phase)
            if nr <= n <= nr+na:
                toast += .4+.14*sin(11*y+phase)
            colors.append(k.mix(tint, 'ba5914', toast))
        _join(faces, last, row)
        last = row
    _join(faces, last, outline)
    _paint(k, '饼角', verts, faces, colors, .53)

    # 切口的起酥薄片和夹葱贴在真实层面边缘，不把六片用整圈装饰连在一起。
    for side in [-1, 1]:
        for _ in range(7):
            f = rng.choice([.29, .49, .70, .88])
            start = rng.randrange(3, nr-7)
            strip = []
            for i in range(start, start+rng.randrange(3, 7)):
                x, y, z = verts[idx(i, na if side > 0 else 0)]
                strip.append((x, y, z*(f+.027*sin(3.4*x+phase))))
            green = rng.random() < .34
            color = rng.choice(['6c8724', '42701f']) if green else rng.choice(['ffe6a3', 'ffc45b'])
            k.tube('葱馅' if green else '酥层', strip,
                   [.017]+[rng.uniform(.052, .083) for p in strip[1:-1]]+[.014],
                   color, sides=5, rough=.51)

    centers = []
    for i in range(48):
        r, a = rng.uniform(1.15, 6.73), rng.uniform(-.443, .443)
        x, y = r*cos(a), r*sin(a)
        if r*sin(pi/6-abs(a)) < .48 or any(hypot(x-u, y-v)<.41 for u, v in centers):
            continue
        centers.append((x, y))
        if i < 15:
            _blister(k, rng, point, x, y, a+pi/2+rng.uniform(-.78, .78),
                     rng.uniform(.16, .357), rng.uniform(.111, .207))
        else:
            _leaf(k, rng, point, x, y, rng.uniform(-pi, pi))


def scallion_pie(k):
    """六角合成一张饼；右前一角抽出，留出能看到侧面的宽切口。"""
    rng = Random(6192)
    k.plate(diameter=21.6)
    for i in range(6):
        a = -.97+i*pi/3
        d = .82 if not i else rng.uniform(.28, .43)
        yaw = .048 if not i else rng.uniform(-.017, .017)
        with k.place(offset=(d*cos(a), d*sin(a), 0), rot=(0, 0, a+yaw)):
            _wedge(k, rng)
