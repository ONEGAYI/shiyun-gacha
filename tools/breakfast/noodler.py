"""武汉热干面与鲜肉小馄饨。坐标单位为厘米。"""

from collections import defaultdict
from math import ceil, cos, exp, floor, hypot, sin, sqrt, tau
from random import Random


def _scallion(k, rng, x, y, z, size, tilt, red=False):
    """斜切的葱管，切口露出较浅的内壁；红椒圈共用切法。"""
    angle = rng.uniform(0, tau)
    lean = rng.uniform(-.45, .45)
    if red:
        rind, heart, name = "bd2911", "ff8140", "红椒"
    else:
        rind, heart, name = rng.choice([
            ("29712b", "bddd63"), ("559328", "e1f69a"), ("14632a", "8ec941"),
        ]) + ("葱花",)
    h = rng.uniform(.48, .95)
    profile = [(1, -h), (1, h), (.91, h + .08), (.57, h + .08), (.57, -h)]

    def section(u, v):
        r, height = profile[round(v * len(profile)) % len(profile)]
        a = tau * u
        return (r * cos(a), .8 * r * sin(a), height + lean * r * cos(a))

    with k.place(offset=(x, y, z), rot=(tilt, 0, angle), scale=(size,) * 3):
        return k.grid(name, 8, len(profile), section,
                      lambda a, b, c: k.mix(rind, heart, .57 + .39 * c / h - .42 * hypot(a, b)),
                      wrap_v=True, rough=.39)


def _base(x, y):
    edge = max(0., hypot(x,y)-5.65)
    return .69 - .021*(x*x+y*y) - .13*edge**2 + .12*sin(2.1*x+.7*y)*cos(1.8*y)


class _Nest:
    """按先后顺序落面。分格记录各处的面条，用相邻两根面的半径求支撑高度。"""
    def __init__(self):
        self.cells = defaultdict(list)

    def support(self, x, y, radius):
        top = _base(x, y) + radius
        for a, b, c, dx, dy, dz, d2, r in self.cells[floor(x), floor(y)]:
            t = max(0, min(1, ((x-a)*dx + (y-b)*dy) / d2))
            rise = (r + radius)**2 - (x-a-t*dx)**2 - (y-b-t*dy)**2
            if rise > 0:
                top = max(top, c + t*dz + sqrt(rise))
        return top

    def drape(self, line, radius):
        # 相邻线段的中点也探高，避免恰在交叉点两根面互穿。
        heights = [self.support(x, y, radius) for x, y in line]
        for i, ((x, y), (a, b)) in enumerate(zip(line, line[1:])):
            center = self.support((x+a)/2, (y+b)/2, radius)
            heights[i] = max(heights[i], center-.035)
            heights[i+1] = max(heights[i+1], center-.035)

        # 面条有韧劲，跨过下方的面不能急折。
        for step in (1, -1):
            indices = range(1, len(line)) if step == 1 else range(len(line)-2, -1, -1)
            for i in indices:
                j = i-step
                x, y = line[i]
                a, b = line[j]
                heights[i] = max(heights[i], heights[j] - .52*hypot(x-a, y-b))
        for _ in range(3):
            heights[1:-1] = [max(b, .3*a+.4*b+.3*c)
                             for a, b, c in zip(heights, heights[1:], heights[2:])]

        path = [(x, y, heights[i] - .42 * max(0, 1-min(i, len(line)-i-1)/3)**2)
                for i, (x, y) in enumerate(line)]
        for (x, y, z), (a, b, c) in zip(path, path[1:]):
            segment = (x, y, z, a-x, b-y, c-z, (a-x)**2 + (b-y)**2, radius)
            for ix in range(floor(min(x,a)-.6), floor(max(x,a)+.6)+1):
                for iy in range(floor(min(y,b)-.6), floor(max(y,b)+.6)+1):
                    self.cells[ix, iy].append(segment)
        return path


def _bend(knots, spacing):
    """二次曲线从一段的中点接到下一段中点，折返处也保留圆弧。"""
    path = [knots[0]]
    for i, b in enumerate(knots[1:-1], 1):
        a = path[-1]
        nxt = knots[i+1]
        c = nxt if i == len(knots)-2 else tuple((p+q)/2 for p,q in zip(b,nxt))
        length = hypot(b[0]-a[0], b[1]-a[1]) + hypot(c[0]-b[0], c[1]-b[1])
        steps = ceil(length/spacing)
        for j in range(1, steps+1):
            t = j/steps
            path.append(tuple(p + (l-p)*(1-t)**2 + (r-p)*t*t for l,p,r in zip(a,b,c)))
    return path


def _strand(k, nest, rng, line, under=False):
    # 靠碗壁轻收；碱面外的芝麻酱随弯道厚薄有别。
    r = rng.uniform(.153, .176)
    phase = rng.uniform(0, tau)
    tone = rng.uniform(-.14, .14)

    def paste(a, b, c):
        glaze = .49 + tone + .19*sin(a+1.7*b+phase) + .15*sin(3*a-b+2*c) + .063*c
        return k.mix("96360b", "ffcd77", glaze)

    inside = []
    for x, y in line:
        x += .144*sin(1.61*y+.44*x+phase)
        y += .13*cos(1.38*x-.36*y+phase)
        # 碗越深处越窄，给落桌瞬间还在滑动的面梢留出 3 mm。
        d = max(1., (hypot(x,y)/7.13)**.94)
        inside.append((x/d, y/d))
    path = nest.drape(inside, .92*r)
    radii = [r*(1+.063*sin(.91*j+phase)) for j in range(len(path))]
    return k.tube("芝麻酱碱面", path, radii, paste, sides=5 if under else 6, rough=.23)


def hot_noodles(k):
    rng = Random(8827)
    k.bowl(diameter=17, depth=6.2)
    nest = _Nest()
    # 配料比面条更细，不能靠中心线猜落点，另记每根面的真实表面。
    top = _Surface()

    def sauce(u, v):
        # 酱底被裹在面堆下。边上贴着碗腹收下去，留下干净的瓷壁。
        if v == 0:
            return 6.93*cos(tau*u), 6.93*sin(tau*u), -3.1
        r = (7.08 + .12*sin(6*u*tau))*(1-v)*9/8
        x, y = r*cos(tau*u), r*sin(tau*u)
        return x, y, _base(x, y)

    k.grid("芝麻酱底", 36, 9, sauce,
           lambda x,y,z: k.mix("773713", "d38642", .42+.19*sin(2.3*x-2*y)+.25*z), rough=.31)
    # 拌开后碗底剩下的面段，方向与长度错开，不绕碗走完整圈。
    for i, r in enumerate((6.93, 5.14, 3.6, 6.22, 2.25, 4.75, 6.8, 5.81,
                           1.36, 4.12, 6.24, 3.21, 5.34, 6.96, 6.74)):
        sweep = rng.uniform(3.4, 4.77)
        phase = rng.uniform(0, tau)
        steps = ceil(sweep*r/.84)
        path = []
        for j in range(steps+1):
            t = 2.4*i + j*sweep/steps + .46
            d = r + .38*sin(2*t+phase) + .25*cos(4*t-phase)
            path.append((d*cos(t), d*sin(t)))
        top.add(_strand(k, nest, rng, path, under=True))

    # 拌面时提起又放下的轨迹。每筷一两根，局部并拢再各自散开。
    bundles = [
        (2, [(-4,-1), (-3,-4), (4,-1), (3,2), (-3,1), (-2,-1), (.5,-.3)]),
        (2, [(-6,2), (-6,5), (-2,7), (2,6), (1,4), (-4,4), (-3,2)]),
        (2, [(3,-6), (7,-3), (7,2), (4,6), (2,4), (6,2), (4,-1)]),
        (2, [(-3,-1), (-7,-2), (-7,1), (-2,4), (3,2), (6,0)]),
        (2, [(-6,1), (-5,-4), (-1,-6), (5,-6), (4,-3), (-1,-3)]),
        (2, [(1,5), (-2,2), (-2,-3), (-5,-5), (-6,-2), (-3,1)]),
        (2, [(6,-2), (3,-4), (1,2), (5,4), (4,1), (3,-.3), (3,-1.5)]),
        (2, [(-3,-5), (1,-6), (4,-3), (0,1), (-4,1), (-4,4)]),
        (2, [(-2,-1), (-5,-1), (-6,4), (-3,6), (4,5), (6,2)]),
        (2, [(-2,5), (1,7), (3,3), (1,-2), (-1,-1), (1,3)]),
        (2, [(4,1), (6,4), (7,-1), (3,-6), (0,-4), (2,-2)]),
        (2, [(0,-2), (-4,-5), (-7,-2), (-6,2), (-3,2), (-3,-1)]),
        (2, [(-2,3), (2,2), (3,-2), (-1,-3), (-5,0), (-4,2)]),
        (2, [(-4,-2), (-4,-5), (1,-7.7), (4,-5), (1,-4)]),
        (1, [(3,1), (6,2), (7,-1), (4,-3), (4,0)]),
        (2, [(-4,4), (-1,4), (-1,6), (-4,6), (-5,3)]),
        (1, [(-3,-2), (-6,-2), (-7,1), (-4,2), (-4,0)]),
        (2, [(2,-4), (5,-5), (5,-2), (3,-1), (2,-3)]),
        (1, [(.5,3), (3,5), (5,3), (3,2), (.9,1.8)]),
        (2, [(-4,1), (-1,4), (2,2), (1,0), (-3,-1), (-1,-3)]),
        (2, [(4,-2), (4,-5), (1,-6), (-1,-3), (-4,-4), (-5,-1)]),
        (2, [(-1.2,-5.5), (1.1,-7.5), (5.6,-6.1), (6,-3), (3.5,-2.9)]),
        (2, [(-4,.2), (-7,-1.5), (-6,-4.4), (-2.3,-6.8), (-.4,-5.3)]),
        (2, [(0,-1), (2.2,1.2), (4.4,-.6), (4.7,-3.4), (2.6,-3.1)]),
        (2, [(-2.5,-2.8), (-3.1,.7), (.35,2.2), (1.5,-.61), (-.45,-2.7)]),
        (1, [(-1,-4.), (-4.8,-4.4), (-5.8,-2.6), (-3.35,-1.2), (1.5,-2.6)]),
    ]
    for i, (n, knots) in enumerate(bundles):
        under = i < 10
        for strand in range(n):
            trail = []
            for j,(x,y) in enumerate(knots):
                a, b = knots[max(0, j-1)]
                c, d = knots[min(len(knots)-1, j+1)]
                offset = (strand-(n-1)/2) * (.45 + .25*sin(2*j+i)) / hypot(c-a, d-b)
                trail.append((x-offset*(d-b)+rng.uniform(-.24,.24),
                              y+offset*(c-a)+rng.uniform(-.24,.24)))
            line = _bend(trail, .65 if under else .46)
            top.add(_strand(k, nest, rng, line, under))
    _pickles(k, rng, top)


def _pickles(k, rng, top):
    occupied = []

    def settle(part, sink):
        # 按切面最低接触点落料，略微压入湿面。
        shift = max(top(x,y)-z for x,y,z in part.verts) - sink
        part.verts = [(x,y,z+shift) for x,y,z in part.verts]
        top.add(part)

    def scatter(cx, cy, spread, n, size, *, flat=False):
        for _ in range(n*12):
            x, y = rng.gauss(cx, spread), rng.gauss(cy, spread*.76)
            z = top(x,y)
            if hypot(x,y) > 6.46 or not 1.34 < z < 3.55:
                continue
            # 芝麻落在朝上的面脊，别只靠一侧尖角挂在两根面间的陡坎上。
            if flat and any(abs(top(x+size*cos(tau*i/6), y+size*sin(tau*i/6))-z) > .12
                            for i in range(6)):
                continue
            if any(hypot(x-a, y-b) < size+s for a,b,s in occupied):
                continue
            occupied.append((x, y, size))
            yield x, y
            n -= 1
            if not n:
                return

    # 厚薄不一的脆萝卜干，切口见浅黄，带皮的边角酱色更深。
    for cx, cy, spread, count in [(.64, .60, .93, 16), (-1.79, -.67, 1.25, 6)]:
        for x, y in scatter(cx, cy, spread, count, .335):
            length, h = rng.uniform(.31,.625), rng.uniform(.12,.21)
            rind, cut = rng.choice([("8d2a0c","ffb446"), ("814014","ffba3c"), ("584015","d7bb54")])
            # 长条顺着下面两根面的落差斜搭，不让一角架住整片高悬。
            angle = rng.random()*tau
            u, v = .7*length*cos(angle), .7*length*sin(angle)
            slope = (top(x-u, y-v)-top(x+u, y+v))/(1.4*length)
            rot = (rng.uniform(-.27,.27), min(.58, max(-.58, slope)), angle)
            with k.place(offset=(x,y,0), rot=rot):
                chip = k.ell("腌萝卜丁", (0,0,0), (length, rng.uniform(.176,.243), h),
                             lambda a,b,c: k.mix(rind, cut, .28 + .33*a/length + .27*c/h),
                             seg=8, rings=4, power=.37, rough=.27)
            settle(chip, .035)

    for cx, cy, spread, count, red in [
        (-.99, .86, .77, 17, False), (1.4, -1.53, 1.54, 9, False),
        (.12, -.34, 1.28, 6, True),
    ]:
        for x, y in scatter(cx, cy, spread, count, .23):
            piece = _scallion(k, rng, x, y, 0, rng.uniform(.18,.26), rng.uniform(.1,1.3), red)
            settle(piece, .032)
    for x,y in scatter(.1, -.38, 2.9, 35, .107, flat=True):
        seed = k.ell("白芝麻", (x,y,0), (.14,.071,.048), "ffecb9", seg=5, rings=3, rough=.38,
                     rot=(0, rng.uniform(-.36,.36), rng.random()*tau))
        # 芝麻半高不足半毫米，需给手机减面后的接触误差留量。
        settle(seed, .034)


def _wonton(k, rng, x, y, level, angle, scale):
    """横躺的肉兜沿 +y 收口，余皮顺水搭下，和肉兜共用一张闭合外皮。"""
    phase = rng.uniform(0, tau)
    skew = rng.uniform(-.31, .31)
    lean = rng.uniform(-.24, .24)
    turn = rng.choice((-1, 1))
    # 由肉兜底部向外绕过皮边，再折回顶部。靠捏口的一侧展开得远，另一侧卷在兜下。
    body = [(0, -.89), (.62, -.72), (.90, -.45)]
    # 第一列是从肉兜到皮边的距离比例，第二列是湿皮上下表面到中面的偏移。
    rim = [(0, -.14), (.25, -.065), (.50, -.055), (.75, -.045), (.95, -.035), (1., 0),
           (.95, .035), (.75, .045), (.50, .055), (.25, .065), (0, .14)]
    top = [(.92, .38), (.81, .53), (.67, .65), (.47, .76), (.26, .83), (0, .86)]
    crown = len(body) + len(rim)
    rows = crown + len(top) - 1

    def lap(x, y):
        # 搭过肉兜的两层皮有厚度，也遮住下面的肉色。
        seam = y - .37 + .53*turn*x + .16*sin(4*x+phase)
        return exp(-28*seam*seam)

    def skin(u, v):
        a = tau*u
        s, d = cos(a), sin(a)
        j = round(rows*v)
        lobe = sin(4*a+phase) + .42*cos(7*a-phase)
        spread = min(1., max(0., .59+.49*d+skew*s+.19*cos(3*a+phase)))
        meat = 1 + .06*sin(3*a+phase) + .047*cos(5*a-phase)
        if len(body) <= j < crown:
            t, thickness = rim[j-len(body)]
            r = meat + t*(.12 + spread*(.98+.26*lobe+.22*turn*s))
            pleat = sin(5*a+phase+2*t) + .63*cos(3*a+phase-2*t)
            curl = .28*sin(3.9*t+phase+2*a) + .08*cos(8*a+phase)
            h = .08 - .25*t*t + thickness
            h += spread*(.13 + .28*pleat + t*curl + .15*sin(t*4.7) + .08*t**4)
        else:
            r, h = body[j] if j < len(body) else top[j-crown]
            if h > 0:
                fold = sin(5*a+phase-1.7*(1-r)) + .58*cos(3*a+phase)
                h += r*r*spread*(.06+.23*fold)
            r *= meat
        side = 1.05*s*r
        along = d*r
        above = level + h + lean*s*min(.82, r)
        if j >= crown:
            above += .16*lap(side, along) + .041*sin(8*side+phase)*cos(7*along)
        return side, along, above

    def filling(a, b, c):
        # TR01 不透光，按皮的贴合度将熟肉和脂花烘进外皮的顶点色。
        fat = .38 + .26*sin(12*a+phase)*cos(9*b-3*c) + .23*cos(13*c+9*a)
        pork = k.mix("8b3219", "f4a575", fat)
        radius = hypot(.90*a, b+.14) + .06*sin(8*a-4*b+phase)
        thin = .98*exp(-2.26*radius**2) * (1-.88*lap(a, b))
        shade = .69 + .19*c + .20*sin(6*a-3*b+phase)
        wrapper = k.mix("caac75", "fffaeb", shade)
        damp = k.mix("af945c", wrapper, .21 + 3.9*c)
        return k.mix(damp, pork, thin)

    with k.place(offset=(x, y, 0), rot=(0, 0, angle), scale=scale):
        return k.grid("鲜肉小馄饨", 36, rows, skin, filling, rough=.11)


class _Surface:
    """按半厘米分格，查给定位置最上方的实际三角面。"""

    def __init__(self):
        self.cells = defaultdict(list)

    def add(self, part):
        for i, j, k in part.faces:
            x, y, z = part.verts[i]
            a, b, c = part.verts[j]
            u, v, w = part.verts[k]
            det = (a-x)*(v-y) - (u-x)*(b-y)
            # 只留朝上的三角形；水下半厘米以内还会透出薄皮颜色。
            if det <= 1e-9 or max(z, c, w) < -.5:
                continue
            tri = x, y, z, (v-y)/det, (x-u)/det, (y-b)/det, (a-x)/det, c-z, w-z
            for ix in range(floor(2*min(x,a,u)), floor(2*max(x,a,u))+1):
                for iy in range(floor(2*min(y,b,v)), floor(2*max(y,b,v))+1):
                    self.cells[ix, iy].append(tri)

    def __call__(self, x, y):
        height = -1.
        for a, b, z, ux, uy, vx, vy, dz, dw in self.cells.get((floor(2*x), floor(2*y)), ()):
            u, v = ux*(x-a) + uy*(y-b), vx*(x-a) + vy*(y-b)
            if u >= 0 and v >= 0 and u+v <= 1:
                height = max(height, z + u*dz + v*dw)
        return height


def _broth(k, skin):
    def surface(u, v):
        # 靠近瓷壁处加密，留出弯起的窄水线。
        r = 7.88*(1-v**1.39)
        x, y = r*cos(tau*u), r*sin(tau*u)
        wave = .018*sin(2.7*x+.94*y)*cos(2.6*y-.57*x) + .008*cos(4.2*y-1.8*x)
        wet = .042*exp(-34*(skin(x,y)-wave)**2)
        return x, y, wave + .10*(1-v)**66 + wet

    def stock(x, y, z):
        # 碗壁浅处透出釉色。水下折回的皮角隔着清汤仍有一层淡影。
        rim = (hypot(x, y)/7.88)**6
        light = .39 + .16*cos(.49*x+.31*y) + .085*sin(1.38*y-.48*x) + .47*rim
        tea = k.mix("8c6931", "ffedb2", light + 3.9*z)
        depth = z - skin(x, y)
        return k.mix(tea, "fff2cf", .9-1.40*abs(depth))

    return k.grid("浅金汤", 76, 24, surface, stock, rough=.12)


def _ribbon(k, rng, top, x, y, angle, length, seaweed):
    """弯曲的蛋皮丝和皱紫菜，搁在馄饨上，低的那一头浸到汤里。"""
    phase = rng.random()*tau
    if seaweed:
        name, dark, light = "紫菜", "1d1328", "534542"
        width, waves, steps = rng.uniform(.17, .275), 2.72, 14
    else:
        name, dark, light = "蛋皮丝", "ea8714", "fff67b"
        width, waves, steps = rng.uniform(.18, .235), 1.18, 12

    sections, heights = [], []
    for j in range(steps+1):
        t = tau*j/steps
        d = length*(j/steps-.5)
        bend = .37*sin(.92*t+phase) + (.07*sin(3*t+phase) if seaweed else 0)
        spin = .78*sin(t*waves+phase) + .25*cos(1.3*t)
        w = width*(.92 + .16*sin(2*t+phase) - .24*cos(t))
        row = []
        for i in range(6):
            a = tau*i/6
            across, thick = w*cos(a), .045*sin(a)
            side = bend + across*cos(spin) - thick*sin(spin)
            up = across*sin(spin) + thick*cos(spin)
            row.append((x + d*cos(angle)-side*sin(angle), y + d*sin(angle)+side*cos(angle), up))
        sections.append(row)
        base = max(top(a,b)-z for a,b,z in row)
        heights.append(base - (.040 if base > .2 else .053) + .026*sin(1.5*t+phase))

    # 跨过相邻的褶时搭桥，不能让窄丝顺着陡边直折下去。
    heights = [max(v - abs(i-j)*length/steps for i, v in enumerate(heights))
               for j in range(steps+1)]
    points = [(x,y,z+h) for row,h in zip(sections, heights) for x,y,z in row]
    faces = []
    for j in range(steps):
        for i in range(6):
            a, b = j*6+i, j*6+(i+1)%6
            faces.append((a, b, b+6, a+6))
    faces.extend([range(5, -1, -1), range(steps*6, steps*6+6)])
    return k.mesh(name, points, faces,
                  lambda a,b,c: k.mix(dark, light, .51+.22*cos(4*a+2*b+phase)+.28*c),
                  rough=.19 if seaweed else .34)


def _garnish(k, rng, top):
    for x, y, angle, n, seaweed in [
        (-3.24, 1.81, -.84, 4, True), (3.64, -2.47, 1.31, 3, True),
        (-.47, -3.85, -.43, 2, True), ( .69, .61, .51, 4, False),
        (-3.26, -2.45, -1.10, 3, False), (3.54, 3.47, .24, 3, False),
    ]:
        for _ in range(n):
            length = rng.uniform(1.6, 2.44) if seaweed else rng.uniform(2.35, 3.52)
            strip = _ribbon(k, rng, top, x+rng.uniform(-.52,.52), y+rng.uniform(-.45,.45),
                            angle+rng.uniform(-.63,.63), length, seaweed)
            top.add(strip)

    occupied = []
    for cx, cy, count in [(-1., .61, 11), (3.43, -1.64, 7), (-2.75, -3.37, 6),
                          (2.08, 3.23, 6), (-4.67, 2.24, 4)]:
        for _ in range(count*8):
            x, y = rng.gauss(cx, 1.10), rng.gauss(cy, .91)
            r = rng.uniform(.164, .26)
            if hypot(x,y) > 7.05 or any(hypot(x-u, y-v) < r+s for u,v,s in occupied):
                continue
            ring = [top(x+r*cos(i*tau/8), y+r*sin(i*tau/8)) for i in range(8)]
            if max(ring)-min(ring) > .36:
                continue
            piece = _scallion(k, rng, x, y, 0, r, rng.uniform(.1, .81))
            bottom = max(top(a,b)-c for a,b,c in piece.verts)
            shift = bottom - (.06 if max(ring) < .1 else .024)
            piece.verts = [(a,b,c+shift) for a,b,c in piece.verts]
            occupied.append((x,y,r))
            count -= 1
            if not count:
                break

    # 只在空出的水面留油花。中心薄而亮，边上积起一圈金色。
    for _ in range(200):
        angle, d = rng.random()*tau, sqrt(rng.random())*7.29
        x, y = d*cos(angle), d*sin(angle)
        r = .044+.135*rng.random()**2
        if any(hypot(x-u, y-v) < r+s for u,v,s in occupied):
            continue
        z = top(x,y)
        if z > .04 or any(top(x+r*cos(i*tau/6), y+r*sin(i*tau/6)) > .04 for i in range(6)):
            continue
        occupied.append((x, y, r))
        k.ell("香油花", (x,y,z), (r,r,.11*r),
              lambda a,b,c: k.mix("ac5712", "ffda72", (c-z)/(.11*r)), seg=7, rings=3, rough=.10)


def wontons(k):
    rng = Random(763)
    k.bowl(diameter=17, depth=6)
    # 同一碗里有浅浮的也有沉下去的；每行是肉兜中心、吃水、朝向、大小。
    parcels = [
        (-3.64, -3.94, -.09,   .91, 1.05), (-.66, -5.53, -.28,  -.34, 1.02),
        ( 2.27, -5.03, -.01,  -.91, 1.03), (5.61, -2.44, -.25,   .84,  .94),
        ( 5.20,  1.62, -.08,  1.61, 1.08), (2.87,  4.99, -.21,  1.24,  .87),
        (-1.45,  5.23, -.06,  1.78, 1.10), (-4.6,  3.04, -.28,  2.64,  .93),
        (-5.27,  -.83, -.21,  -.32, 1.04), (-.94, -1.11, -.06,   .41, 1.09),
        ( 2.21, -1.19, -.03, -2.74,  .96), ( .21,  2.13, -.07, -1.76, 1.04),
    ]

    top = _Surface()
    for parcel in parcels:
        top.add(_wonton(k, rng, *parcel))
    broth = _broth(k, top)
    top.add(broth)
    _garnish(k, rng, top)
