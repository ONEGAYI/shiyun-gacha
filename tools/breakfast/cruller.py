"""街口早点：热豆浆配双股油条、现切葱油饼。尺寸单位为厘米。"""

from math import atan2, cos, exp, hypot, pi, sin, tau
from random import Random

from soyware import cup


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


# 一股从中缝上沿到下沿的截面：(横距，高度，受热程度)。
# 压紧的内腰泛白，朝上的面蓬松，外侧拉出一条炸得较深的酥棱。
_CRUST = (
    (0., .42, .39), (.10, .73, .22), (.22, .88, .21), (.37, 1.06, .33),
    (.54, 1.16, .36), (.77, 1.22, .42), (1., 1.20, .47), (1.18, 1.15, .52),
    (1.32, 1.08, .61), (1.51, 1.03, .81), (1.57, .93, .85), (1.54, .73, .59),
    (1.64, .45, .63), (1.67, .16, .67), (1.63, -.19, .58), (1.58, -.53, .60),
    (1.56, -.86, .78), (1.47, -1.04, .75), (1.20, -1.14, .64), (.85, -1.21, .57),
    (.50, -1.12, .49), (.22, -.87, .29), (0., -.50, .13),
)


def _fried(k, heat):
    gold = k.mix('ffe288', 'ffab29', 2*heat)
    return k.mix(gold, '983608', (heat-.45)*1.74)


def _fry(k, verts, colors, faces, last, row, cx, cz, rng):
    """在少数褶面上直接挤出薄酥泡，泡缘焦黄，最薄的泡顶透亮。"""
    for i in range(len(row)):
        patch = (last[i-1], last[i], row[i], row[i-1])
        if rng.random() > .028 or min(verts[p][2] for p in patch) < 1.:
            faces.append(patch)
            continue
        x, y, z = (sum(verts[p][j] for p in patch)*.25 for j in range(3))
        size = rng.uniform(.42, .85)
        lift = size*rng.uniform(.024, .067)
        dx, dz = (x-cx)*lift, (z-cz)*lift
        outer, rim = [], []
        for j, p in enumerate(patch):
            for q in (patch[j-1], patch[(j+1)%4]):
                u, v, h = (.71*a+.29*b for a, b in zip(verts[p], verts[q]))
                outer.append(p)
                rim.append(len(verts))
                verts.append((x+(u-x)*size+.3*dx, y+(v-y)*size, z+(h-z)*size+.3*dz))
                colors.append(k.mix(colors[p], 'cc580f', .18))
        _join(faces, outer, rim)
        _join(faces, rim, [len(verts)]*len(rim))
        verts.append((x+dx, y, z+dz))
        colors.append('ffe397')


def _pinch(verts, colors, faces, rim, direction):
    """在两股之间收口。两肩略长，保留夹出的端头。"""
    a, b = verts[rim[0]], verts[rim[len(rim)//2]]
    cx, cy, cz = ((u+v)*.5 for u, v in zip(a, b))
    last = rim
    for scale, depth, tint in [(.91, .27, None), (.68, .49, 'dd751b'),
                               (.33, .62, 'dd751b'), (0., .67, 'ab4d13')]:
        row = []
        for i in rim:
            x, y, z = verts[i]
            dx = (x-cx)*scale
            shoulder = .6*exp(-((dx+.74)/.57)**2) + .28*exp(-((dx-.72)/.49)**2)
            p = (cx+dx, cy+(y-cy)*scale+direction*depth*(1+shoulder), cz+(z-cz)*scale)
            row.append(len(verts))
            verts.append(p)
            colors.append(tint or colors[i])
            if not scale:
                row *= len(rim)
                break
        if direction > 0:
            _join(faces, last, row)
        else:
            _join(faces, row, last)
        last = row


def _tear(verts, colors, faces, rim):
    """剖开气室：偏心的大腔撑开几层薄壁，周边各个小腔与它共用撕裂的筋。"""
    rng = Random(306)

    def add(p, color):
        verts.append(p)
        colors.append(color)
        return len(verts)-1

    def mix(a, b, t, dy=0.):
        return tuple(x+(y-x)*t+d for x, y, d in zip(a, b, (0., dy, 0.)))

    def fibers(i, j):
        a, b = verts[i], verts[j]
        fiber = []
        for t in (.28, .53, .77):
            x, y, z = mix(a, b, t, rng.uniform(-.21, .07))
            d = rng.uniform(-.027, .027)
            fiber.append(add((x+d*(a[2]-b[2]), y, z+d*(b[0]-a[0])), 'fff5cf'))
        return fiber

    def pocket(loop, depth):
        # 从面筋的亮边向内翻卷到穴底，整个孔都在外壳里面。
        center = tuple(sum(verts[i][j] for i in loop)/len(loop) for j in range(3))
        # 断筋的外棱留得尖，气孔内侧向相邻两点收圆。
        wall = [mix(verts[p], mix(verts[a], verts[b], .5), .23, rng.uniform(-.07, .04))
                for a, p, b in zip(loop[-1:]+loop[:-1], loop, loop[1:]+loop[:1])]
        last = loop
        for size, h, tint in [(.85, -.055, 'fff7d2'), (.67, .04, 'ffe9a6'),
                              (.47, .37, 'ffc364'), (.27, .71, 'dc943b')]:
            row = [add(mix(p, center, 1-size+rng.uniform(-.07, .07),
                           depth*h+rng.uniform(-.064, .064)), tint) for p in wall]
            _join(faces, row, last)
            last = row
        tip = add((center[0], center[1]+depth, center[2]), 'a66932')
        _join(faces, [tip]*len(loop), last)

    n = len(rim)//2
    for side in (-1, 1):
        arc = [rim[side*i] for i in range(n+1)]
        # joins 是筋脚在 _CRUST 上的下标；两个褶点间的插值确定内圈交点。
        # 左股多层小孔，右股保留一处开阔的大腔。
        if side < 0:
            joins = (0, 4, 10, 15, 21)
            knots = [(0, 12, .27), (0, 12, .55), (n, 12, .68), (n, 16, .5), (0, 20, .59)]
        else:
            joins = (0, 7, 11, 17, 21)
            knots = [(0, 10, .20), (0, 10, .75), (n, 12, .85), (n, 17, .78), (0, 20, .68)]
        hub = [add(mix(verts[arc[a]], verts[arc[b]], t, rng.uniform(-.15, .06)), 'fff8da')
               for a, b, t in knots]
        ribs = [fibers(arc[i], p) for i, p in zip(joins, hub)]
        inner = []
        for j, stop in enumerate(joins):
            a, b = hub[j-1], hub[j]
            strand = fibers(a, b)
            inner.extend([a, *strand])
            # 闭环时两股共用腰线，向前的面在左半边要反向绕行。
            lip = arc[joins[j-1]:stop+1] if j else arc[joins[-1]:]+arc[:1]
            cell = lip+ribs[j]+[b]+strand[::-1]+[a]+ribs[j-1][::-1]
            pocket(cell[::side], rng.uniform(.35, .62))
        pocket(inner[::side], .88)


def _cruller(k, rng, torn):
    """两股共用上下两道中缝，沿同一根弯轴翻转，鼓起的高度各不相同。"""
    verts, colors, faces = [], [], []
    bubbles = Random(967 if torn else 342)
    phase = 1.31 if torn else -.83
    front = -6.91 if torn else -7.91
    steps = 82
    for j in range(steps+1):
        t = j/steps
        y = front+(7.94-front)*t
        roll = .31*sin(7.23*t+phase) + .11*sin(14*t+.6)
        c, s = cos(roll), sin(roll)
        cx = .145*sin(7*t+phase) + .06*sin(15*t-.32)
        cz = 1.115+.55*abs(s)+.092*sin(11*t+phase)
        # 气室范围内不扭折外皮，向后略撑开，给卷入的内壁留出空间。
        tear = exp(-(max(0., t-.042)/.066)**2) if torn else 0.
        # 撕口斜向上，沿长轴缓慢回正，别把相邻两排挤到一起。
        tilt = exp(-(t/.155)**2) if torn else 0.
        pinch = .095*exp(-((1-t)/.073)**2) + .12*exp(-(t/.07)**2)
        row = []
        for side in (1, -1):
            twist = 2.3*side+phase
            width = 1-pinch+.078*sin(13*t+twist)+.054*cos(21*t+phase)
            height = 1-pinch+.118*cos(13*t+twist)+.065*sin(21*t-phase)
            # 先走右股，再反向走左股，首尾两个腰点只取一次。
            profile = _CRUST if side > 0 else _CRUST[-2:0:-1]
            for u, h, heat in profile:
                a = twist+2.3*u+.65*sin(2.9*y+3*u)
                pleat = sin(6.1*y+a)+.62*sin(11.3*y+1.6*a)
                crown = exp(-((u-.57)/.65)**2) if h > 0 else 0.
                # 炸泡直接鼓在面皮上，褶谷和小泡边缘有深浅不一的油痕。
                bubble = .098*rng.random()**9
                relief = (.069*pleat*crown + .042*cos(4.2*y+a+3*h)
                          + .03*sin(8.8*y-4*a)+bubble-.019)
                x = side*u*(width+.62*relief)
                z = h*(height+relief)
                z += .09*sin(1.83*y+2.4*u+twist)*u
                x, z = cx+x*c-z*s, cz+x*s+z*c
                if tear:
                    size = .91+.09*min(t/.06, 1.)+.024*sin(9*u+4*h)
                    x += tear*(size*(.97*side*u-.24*h)-x)
                    z += tear*(1.34+size*(.97*h+.24*side*u)-z)
                dy = .122*sin(1.3*y+1.9*side*u+h)+.049*cos(3*h+y)+rng.uniform(-.035, .035)
                dy += tilt*(.50*(z-1.34)+.08*x+.094*sin(12*u-4*h))
                row.append(len(verts))
                verts.append((x, y+dy, max(0., z)))
                heat += (.127*sin(1.69*y+twist+.58*u)+.103*cos(3.8*y+2*u+h)
                         -.133*pleat*crown - 1.35*bubble+rng.uniform(-.18, .18))
                colors.append(_fried(k, heat))
        if j:
            _fry(k, verts, colors, faces, last, row, cx, cz, bubbles)
        elif torn:
            _tear(verts, colors, faces, row)
        else:
            _pinch(verts, colors, faces, row, -1)
        last = row
    _pinch(verts, colors, faces, last, 1)
    _paint(k, '双股油条', verts, faces, colors, .32)


def soy_cruller(k):
    """两只器皿共用 z=-.8 桌面，斜置长碟以便看清前端撕口。"""
    rng = Random(1241)
    with k.place(offset=(-5.95, 3.6, -.8)):
        cup(k)
    with k.place(offset=(-1.48, 2., 0), rot=(0, 0, -.51)):
        with k.place(offset=(6.97, -.39, 0)):
            _tray(k)
            for x, yaw, torn in [(-2., .016, False), (1.99, -.013, True)]:
                with k.place(offset=(x, 0, 0), rot=(0, 0, yaw)):
                    _cruller(k, rng, torn)


def _griddle(k, side, verts, colors, rows):
    """锅底接触的部分烙出深斑，薄皮下隐约透出葱绿，少数葱叶露在褶上。"""
    rng = Random(322 if side > 0 else 661)
    nx, ny = len(rows[0])-1, len(rows)-1

    def point(x, y, dz):
        # 沿每个四边形实际采用的对角线作重心插值，叶片下沿随起伏嵌入饼皮。
        i, j = int(x), int(y)
        s, t = x-i, y-j
        p, q = verts[rows[j][i]], verts[rows[j+1][i+1]]
        mid = verts[rows[j][i+1] if s >= t else rows[j+1][i]]
        return tuple((1-max(s,t))*a+min(s,t)*b+abs(s-t)*c+d
                     for a, b, c, d in zip(p, q, mid, (0., 0., dz)))

    leaves = []
    for green, attempts in [(False, 99), (True, 83)]:
        for _ in range(attempts if side > 0 else attempts//2):
            i, j = rng.randrange(4, nx-3), rng.randrange(4, ny-3)
            x, y, _ = verts[rows[j][i]]
            a = atan2(y, x)+pi/2+rng.uniform(-.83, .83)
            if green:
                if any(hypot(i-u, j-v) < 4. for u, v in leaves):
                    continue
                leaves.append((i, j))
                tint = rng.choice(['657424', '7b9033', '567027'])
            else:
                tint = rng.choice(['9e4011', 'b7550c', '783008'])
            rx = rng.uniform(1.35, 2.73) if green else rng.uniform(.89, 2.31)
            ry = rx*rng.uniform(.36, .72)
            ca, sa = cos(a), sin(a)
            for v in range(j-3, j+4):
                for u in range(i-3, i+4):
                    dx, dy = u-i, v-j
                    d = ((dx*ca+dy*sa)/rx)**2+((dy*ca-dx*sa)/ry)**2
                    w = 1.22-d+rng.uniform(-.24, .21)
                    if w > 0:
                        p = rows[v][u]
                        colors[p] = k.mix(colors[p], tint, w*(.63 if green else .94))
                        if not green:
                            # 小泡在同一张饼皮上起伏，随后葱叶按鼓起后的三角面落位。
                            px, py, pz = verts[p]
                            verts[p] = px, py, pz+.061*w
            if green and rng.random() < .74:
                _leaf(k, rng, point, i, j, a)


def _leaf(k, rng, point, x, y, a):
    """斜切的葱叶有弯曲叶壁、浅色内芯和浸入饼皮的一侧。"""
    # 长宽以饼面的网格间距计，由 point 映射回厘米；高度是垂直偏移。
    length, width = rng.uniform(1.64, 3.24), rng.uniform(.97, 1.58)
    arc = rng.choice([.13, .28, .61, 1.36, 2.21])
    dark, light = rng.choice([('335616', '87a938'), ('4d7119', 'aecb46'),
                              ('285422', '729332'), ('567520', 'c0ce51')])
    height = rng.uniform(.033, .069)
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


_RADIUS, _BREAK = 7.32, -3.16


def _pancake_top(k, rng, x, y):
    """一张擀平的葱油面卷。卷纹在掰开前成形，两块的纹路可以接回去。"""
    r, a = hypot(x, y), atan2(y, x)
    edge = exp(-((_RADIUS-r)/.42)**2)
    split = exp(-((y-_BREAK)/.86)**2)
    # 擀面时卷距不匀，热锅将隆起的面片烙成间断的金棕色弧带。
    roll = tau*(.53*r+.012*r*r+.064*sin(3*a+.81*r)+.051*sin(1.6*x-y))-a
    strength = (1-exp(-(r/.73)**2))*(.79+.27*sin(3*a-.51*r))
    crease = strength*max(0., cos(roll))**5
    curl = strength*max(0., cos(roll+1.32))**2
    hot = (.33+.12*sin(2.31*x+.66*y)+.10*cos(2.9*y-.77*x)
           +.085*sin(5.81*x+3.82*y)+.14*edge+.44*curl-.27*crease+rng.uniform(-.136, .136))
    wheat = k.mix('fff4d1', 'f2b251', (hot-.08)*2.3)
    crust = k.mix(wheat, '96360d', (hot-.47)*2.1)
    crust = k.mix(crust, 'a17a39', .62*crease)
    z = (.95+.199*curl-.154*crease+.11*sin(1.2*x+.48*y)+.091*cos(1.35*y-.16*x)
         +.036*sin(4*x+2*y)+.14*hot-.21*edge+.27*split)
    # 外缘略收，撕口的两边保留相同的曲折。
    bulge = 1+(.18*sin(3*a+.46)+.09*cos(7*a)+.044*sin(21*a))/_RADIUS
    tear = split*(.36*sin(.65*x+.4)+.155*cos(1.92*x)+.081*sin(4.4*x))
    return (bulge*x, bulge*y+tear, z), crust


def _pancake(k, rng, side):
    """沿偏心弦掰开后留下大片卷心和小片酥边，外壳连着断面的层缝。"""
    from math import sqrt
    nx, ny = 72, 58 if side > 0 else 31
    # 网格的末排沿圆弧展开，不把卷纹和焦斑挤进同一个极点。
    end = _RADIUS*(.68 if side > 0 else -.83)
    base = []
    verts, colors, faces, rows = [], [], [], []
    for j in range(ny+1):
        v = j/ny
        chord = _BREAK+(end-_BREAK)*v
        row = []
        for i in range(nx+1):
            u = 2*i/nx-1
            x = side*u*sqrt(_RADIUS**2-chord**2)
            y = chord+v*(side*sqrt(_RADIUS**2-u*u*(_RADIUS**2-end**2))-end)
            base.append((x, y))
            p, tint = _pancake_top(k, rng, x, y)
            row.append(len(verts))
            verts.append(p)
            colors.append(tint)
        if j:
            last = rows[-1]
            faces.extend((last[i-1], last[i], row[i], row[i-1]) for i in range(1, nx+1))
        rows.append(row)
    # 圆弧尽头用内点连接角点，避免三个位于圆周上的点组成翻折的尖面。
    corner = faces[-nx]
    faces[-nx] = corner[1:]+corner[:1]

    # 轮廓从断面开始，沿外圆返回。外侧收成一圈焦边，断面露出有高低差的白芯。
    outline = rows[0]+[r[-1] for r in rows[1:]]+rows[-1][-2::-1]+[r[0] for r in rows[-2:0:-1]]
    center = 1. if side > 0 else -5.06
    # 横断面上压进面层的葱段。用未分开的坐标定位，两片断面露出同一批葱。
    filling = [(-5.63, .39, .27), (-4.09, .68, .39), (-3.36, .57, .23),
               (-2.34, .28, .34), (-1.22, .48, .42), (-.61, .56, .17),
               (.16, .76, .39), (1.5, .31, .35), (2.44, .63, .39),
               (3.14, .51, .24), (4.66, .28, .44), (5.76, .52, .32)]
    last = [len(verts)]*len(outline)
    verts.append((0., center, 0.))
    colors.append('ba641f')
    for f, inset, tint in [(0., .36, 'c77927'), (.14, .03, 'e7ac53'), (.23, -.04, 'ffebae'),
                           (.29, .19, 'ad7632'), (.38, -.08, 'fff2c7'), (.51, .015, 'ffe4a0'),
                           (.55, .22, 'ac7830'), (.66, -.075, 'fff2c6'), (.75, .15, 'b98a46'),
                           (.84, -.09, 'ffeab3'), (.93, .02, 'f1b556')]:
        row = []
        for i, v in enumerate(outline):
            x, y, z = verts[v]
            gap = max(0., min(1., i/4, (nx-i)/4))
            wave = sin(pi*f)*(.072*sin(2.58*x+4*f)+.051*cos(1.52*y+1.03*x-4*f))
            glaze = .38+.20*sin(2.1*x+.26*y)+.13*cos(4*y+3*f)
            lip = inset*(.7+.54*sin(2*x+y+7*f))+.045*sin(3.6*x+12*f)
            # 外圈受热收紧，层缝时隐时现；掰口的薄片翘起露出葱馅。
            shell = k.mix('ffedb1', 'b75317', glaze+.32*abs(2*f-1))
            color = k.mix(tint, shell, (1-gap)*.76)
            if gap:
                # 被拉开的下层向外探，断筋只在局部翻起，避免整齐等宽的夹层。
                if side > 0:
                    lip -= .32*(1-f)
                if inset < 0:
                    lip -= .24*max(0., sin(3.2*x+11*f))**5
                onion = min(((base[v][0]-u)/w)**2+((f-h)/.15)**2 for u, h, w in filling)
                if onion < 1.8:
                    leaf = k.mix('38641b', '93ac35', .45+.4*sin(11*x+18*f))
                    color = k.mix(color, leaf, 1.8-onion)
                    lip -= .115*(1-onion/1.8)
            shrink = (.32*(1-f)**9+.16*lip)/_RADIUS
            if not f:
                x, y = base[v]
                lip, shrink = 0., .055
            row.append(len(verts))
            verts.append((x*(1-shrink), y+(center-y)*shrink+side*lip*gap, z*(f+wave)))
            colors.append(color)
        _join(faces, last, row)
        last = row
    _join(faces, last, outline)
    _griddle(k, side, verts, colors, rows)
    _paint(k, '葱油饼 · 卷心' if side > 0 else '葱油饼 · 酥边', verts, faces, colors, .43)


def scallion_pie(k):
    """保留大半张卷心，向右前掰开一片，让断面朝向镜头。"""
    rng = Random(6192)
    k.plate(diameter=21.6)
    with k.place(rot=(0, 0, .38)):
        with k.place(offset=(-.13, .73, 0.), rot=(0, 0, .035)):
            _pancake(k, rng, 1)
        with k.place(offset=(.56, -.97, 0.), rot=(0, 0, -.073)):
            _pancake(k, rng, -1)
