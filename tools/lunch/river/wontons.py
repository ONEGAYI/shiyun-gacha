"""江南小馄饨。碗心正下方是局部原点，厘米制；只在 build 时连接 Blender。"""
from functools import lru_cache
from math import cos, exp, floor, hypot, pi, sin, tau
from random import Random


@lru_cache(None)
def _rgb(hexcode):
    return tuple(((k/255 + .055)/1.055)**2.4 if k > 10 else k/3294.6
                 for k in bytes.fromhex(hexcode))


def _wash(a, b, t, clear=0.):
    t = min(1., max(0., t))
    return tuple(i + (j-i)*t for i, j in zip(_rgb(a), _rgb(b))) + (clear,)


class _Mesh:
    """同种食材共用一个网格。截面沿逆时针走，母线从底向上，单点行收极。"""
    def __init__(self, label, finish):
        self.label = label
        self.finish = finish
        self.xyz, self.tint, self.faces = [], [], []

    def loft(self, rows, loop=False):
        rings = []
        for row in rows:
            start = len(self.xyz)
            for point, color in row:
                self.xyz.append(point)
                self.tint.append(color)
            rings.append(range(start, len(self.xyz)))
        if loop:
            rings.append(rings[0])
        for a, b in zip(rings, rings[1:]):
            for i in range(max(len(a), len(b))):
                if len(a) == 1:
                    f = a[0], b[i], b[i-1]
                elif len(b) == 1:
                    f = a[i-1], a[i], b[0]
                else:
                    f = a[i-1], a[i], b[i], b[i-1]
                self.faces.append(f)


def _porcelain():
    bowl = _Mesh('青花瓷', '釉')
    # 圈足留出不施釉的一小圈，外壁收腰，唇部内卷。第三列为釉下分水深浅。
    outside = [
        (0, .36, 0), (3.06, .36, 0), (3.2, .31, 0), (3.27, .08, 0),
        (3.31, 0, 0), (3.64, 0, 0), (3.7, .045, 0), (3.71, .18, 0),
        (3.713, .2, .91), (3.72, .28, .96), (3.721, .30, 0),
        (3.73, .5, 0), (3.8, .61, 0), (4.16, .72, 0),
        (4.76, .93, 0), (5.26, 1.17, 0), (5.88, 1.58, 0),
        (6.47, 2.10, 0), (6.94, 2.67, 0), (7.31, 3.23, 0),
        (7.65, 3.85, 0), (7.96, 4.54, 0), (8.20, 5.13, 0),
        (8.30, 5.41, 0), (8.308, 5.432, .87), (8.33, 5.50, .98),
        (8.338, 5.52, 0), (8.408, 5.73, 0), (8.418, 5.758, .92),
        (8.486, 5.94, 1.), (8.494, 5.96, 0), (8.57, 6.14, 0),
        (8.68, 6.35, 0), (8.775, 6.47, 0), (8.80, 6.54, 0),
    ]
    inside = [
        (8.786, 6.62, 0), (8.74, 6.68, 0), (8.661, 6.708, 0),
        (8.59, 6.701, 0), (8.536, 6.676, .08), (8.516, 6.659, .96),
        (8.446, 6.571, .99), (8.433, 6.55, .0), (8.388, 6.46, 0),
        (8.38, 6.442, .93), (8.36, 6.394, .93), (8.352, 6.372, .0),
        (8.224, 6.04, 0), (8.01, 5.46, 0), (7.60, 4.51, 0),
        (7.04, 3.42, 0), (6.32, 2.54, 0), (5.59, 1.96, 0),
        (4.68, 1.51, 0), (3.5, 1.20, 0), (2.72, 1.13, 0), (0, 1.12, 0),
    ]

    def turn(r, z, ink, a):
        # 弦纹不是金属嵌条。略偏心的钴料和胎体一起入釉，高光穿过笔触。
        if .1 < z < .4 or 5.25 < z < 6.5:
            z += .013*sin(3*a+z) + .007*cos(8*a-2*z)
        pigment = ink * (1.01 + .045*sin(7*a+z) + .04*cos(18*a-2*z))
        glaze = _wash('f6f6ef', '134573', pigment)
        return (r*cos(a), r*sin(a), z), glaze

    bowl.loft([[turn(r, z, k, i*tau/192) for i in range(192 if r else 1)]
               for r, z, k in outside + inside])

    # 依碗腹曲线落笔，竹叶的尖、腹、收笔分别变窄和退晕。
    def leaf(angle, x, z, dx, dz, arch, width, ink):
        start = len(bowl.xyz)
        for i in range(17):
            t = i/16
            u = x + dx*t
            v = z + dz*t + arch*sin(t*pi)
            w = width*(.012 + sin(pi*t)**.77)*(1.28-.63*t)
            for j in (-1, 0, 1):
                h = v + dx*j*w
                a = angle + (u-dz*j*w)/7.55
                for (r0, z0, _), (r1, z1, _) in zip(outside, outside[1:]):
                    if z0 <= h < z1:
                        r = r0+(r1-r0)*(h-z0)/(z1-z0)+.009
                        break
                bowl.xyz.append((r*cos(a), r*sin(a), h))
                bowl.tint.append(_wash('f6f6ef', '144578', ink*(1.-.15*t+.06*j)))
            if i:
                k = start + 3*i
                bowl.faces.extend([(k-3,k,k+1,k-2), (k-2,k+1,k+2,k-1)])

    for a in (-1.52, .63, 2.66):
        leaf(a, -3.45, 2.08, 6.87, 1.88, .46, .007, .95)
        for x, z, s, flip in [(-1.85, 2.82, .82, 1), (.31, 3.57, .94, -1),
                              (2.29, 3.88, .61, 1)]:
            for dx, dz, curl, width, ink in [
                (.62, 1.29, .13, .094, .78), (1.62, .88, .18, .072, .96),
                (1.57, -.69, .18, .1, .72), (.92, -1.05, .24, .087, .88),
            ]:
                leaf(a, x, z, flip*dx*s, dz*s, curl, width, ink)
    return bowl


# 中心位置、肉兜水深、翻倒角、水平转角、大小。错开前后叠压和长角方向。
_PIECES = [
    (-3.78, -3.58, 6.15, .95, -.44, 1.14),
    ( .54, -5.03, 6.34, 1.30, .74, 1.16),
    (4.67, -2.94, 6.04, 1.46, -.31, .96),
    (5.05,  1.67, 6.16, .85, 1.09, 1.01),
    (1.58,  4.86, 6.19, 1.26, 2.28, 1.04),
    (-3.07, 4.25, 5.93, 1.07, -.82, 1.15),
    (-5.74,  .21, 6.04, 1.39, -2.04, .92),
    (-1.61,  .35, 6.34,  .78, .01, 1.16),
    (1.86,  -.19, 6.12, 1.21, -.55, 1.09),
]


def _parcel(rng, number, x, y, depth, tilt, yaw, size):
    """肉兜与馅心共用不规则母型，沿颈部裹一圈翻向背后的褶皮。"""
    phase = rng.random()*tau
    lean = rng.uniform(-.29, .29)
    pinch = rng.uniform(.59, .81)
    flip = rng.choice((-1, 1))
    throat = rng.uniform(.65, .85)
    st, ct, sy, cy = sin(tilt), cos(tilt), sin(yaw), cos(yaw)
    skin = _Mesh(f'兜皮{number}', '薄皮')
    meat = _Mesh(f'鲜肉{number}', '鲜肉')
    close = number in (0, 1, 2, 6)  # 近景前排三只和匙旁的一只。

    def place(u, v, w):
        h = w*ct - v*st
        d = v*ct + w*st - .56
        return (x + size*(u*cy-d*sy), y + size*(u*sy+d*cy),
                depth + size*(h + lean*u))

    def pleat(a, w):
        return sin(5*a+phase+1.63*w) + .56*sin(8*a-1.56*phase-.92*w)

    def lap(a):
        # 交替从左右提角，让皮边斜过肉兜，避免整排平整的半圆切口。
        direction = 1. if number % 2 else -1.
        return max(0., -sin(a))*(.39*direction*cos(a) + .074*sin(5*a+phase))

    def belly(a, t, filling):
        r, w = cos(t), sin(t)
        p = pleat(a, w)
        r *= 1 + r*(.053*sin(3*a+phase) + .032*cos(4*a-phase) +
                    (.014+.115*max(0, w+.13)**2)*p)
        u, v = r*cos(a), r*sin(a)
        v *= 1 - .36*max(0., w)**2
        # 捏合处向一端收拢，只有紧贴的薄皮才透出带油脂花纹的熟肉。
        scale = .91 if filling else 1.
        # 在捏口下面往里收，给回折的皮角留出厚度。
        neck = max(0., w+.24) if filling else 0.
        point = place((scale-.12*neck)*1.15*u + .15*w, (scale-.25*neck)*.97*v,
                      scale*(.92*w + .085*u*v + .044*v) - .40*neck**2)
        if filling:
            fat = .41 + .27*sin(9*u+phase)*cos(15*w-4*v) + .18*sin(13*v+8*u)
            return point, _wash('b95535', 'ffbf89', fat)
        thin = max(0., .99-.73*(w-.03)**2-.64*(v+.74)**2-.41*u*u+.13*p*r)
        # 两层皮重合的边缘透出少量肉色，折回兜底的部分则乳白。
        if close:
            thin *= 1. - .48*exp(-23*(w+.28+lap(a))**2)*max(0.,-v)
            thin *= 1. - .61*exp(-42*(w+.82-.13*cos(2*a+phase))**2)
        blush = .88 + .085*sin(7*u-4*v)*cos(10*w+phase)
        return point, _wash('fff5d9', 'c86346', blush*thin, .46*thin)

    for mesh, seg, rows in [(meat, 36, 16), (skin, 64, 28)]:
        mesh.loft([[belly(i*tau/seg, (j/rows-.5)*pi, mesh is meat)
                    for i in range(1 if j in (0, rows) else seg)]
                   for j in range(rows+1)])

    # 方皮沿肉兜两侧斜向提起并捏拢；上半片皱起，下半片的长角湿重下垂。
    # 过圆钝切边再折返内面，低机位也能看到皮厚和里面的褶。
    def fold(a, t, inset):
        ca, sa = cos(a), sin(a)
        lobe = (.5 + .5*cos(4*a+phase))**2
        p = pleat(a, t)
        if t < 0:
            z = .42 + .15*sin(a+phase) + t*(.58+.38*ca**2+.16*cos(2*a+phase))
            if close:
                z += t*t*(.18*ca*ca*max(0.,-sa)-lap(a))
            r = (1-z*z)**.5*(1+.05*sin(3*a+phase)+.031*cos(4*a-phase))
            r += .034 + .075*sin(pi*(t+1)) + .029*p
            u, v = 1.15*r*ca, .97*r*sa
        else:
            z = .42 + .15*sin(a+phase)
            r = (1-z*z)**.5*(1+.05*sin(3*a+phase)+.031*cos(4*a-phase)) + .034 + .029*p
            k = 1-(1-t)**3
            u = ca*(1.15*r + (throat-1.15*r)*k + t*t*(1.11+.32*lobe+.16*ca*flip))
            v = sa*(.97*r + (.24-.97*r)*k + t*t*(pinch+.17*lobe))
            v += t*(.26*p+.18*sin(2*a+phase)) + t*t*(.47*ca**2+.26*ca*flip)
            z += t*(1.22+.48*lobe+.23*ca*flip+.17*sin(2*a+phase))
            z += t*t*(.30*sa - .75*ca*ca + .14*p)
        u += .15*min(.84,z) + .11*max(0.,t)*sin(phase+3*t)
        crease = .045*sin(12*a+phase+3*t)*sin(t*pi)
        v += sa*crease
        color = _wash('ce9350', 'fff8dd', .68+.14*t+.1*p+.09*ca, .22+.05*sa)
        if close and t < -.5 and sa < 0:
            f = (2*t+1)**2*(-sa)
            color = _wash('db8863', 'fff2d1', .69-.19*f+.08*p, .22+.05*sa+.13*f)
        return place(u-inset*ca, v-inset*sa, z), color

    path = [(i/8, 0.) for i in range(-8, 0)] + [(i/17, 0.) for i in range(18)]
    path += [(1.012, .017), (1.012, .044)]
    path += [(i/17, .061) for i in range(17,-1,-1)] + [(i/8, .061) for i in range(-1,-9,-1)]
    skin.loft([[fold(i*tau/72, t, inset) for i in range(72)] for t, inset in path], loop=True)
    return skin, meat


def _waterline(skins):
    """汤沿由真实皮褶和液面相交的位置拉起，在褶边形成一圈细小弧光。"""
    near = {}
    for skin in skins:
        for face in skin.faces:
            x, y, z = skin.xyz[face[-1]]
            for index in face:
                u, v, w = skin.xyz[index]
                if z < 6. <= w:
                    t = (6.-z)/(w-z)
                    a, b = x+t*(u-x), y+t*(v-y)
                    i, j = floor(a*2), floor(b*2)
                    for col in range(i-1,i+2):
                        for row in range(j-1,j+2):
                            near.setdefault((col,row), []).append((a,b))
                x, y, z = u, v, w

    def level(x, y):
        d = min(((u-x)**2 + (v-y)**2 for u,v in near.get((floor(x*2),floor(y*2)), ())),
                default=1.)
        lip = .11*exp(min(0.,(hypot(x,y)-8.3)*10))
        ripple = .018*sin(2.7*x+y)*cos(2.8*y-.69*x)+.006*sin(3.9*y-1.75*x)
        return 6. + lip + ripple + .067*exp(-34*d)
    return level


def _broth(level):
    broth = _Mesh('清汤', '汤')

    def point(r, a):
        x, y = r*cos(a), r*sin(a)
        color = .52 + .22*sin(.66*x+.39*y) + .13*cos(1.4*y-.35*x) - .38*max(0.,r-7.4)
        return (x, y, level(x,y)), _wash('bb6012', 'ffe398', color)

    radii = [8.36, 8.30, 8.27, 8.23, 8.18, 8.11] + [i*.14 for i in range(57,-1,-1)]
    broth.loft([[point(r, i*tau/192) for i in range(192 if r else 1)] for r in radii])
    return broth


def _surface(parcels, level):
    """从上往下找挂住葱圈、蛋丝的实际湿面；薄皮角不能用中心球近似。"""
    tiles = {}
    for parcel in parcels:
        for face in parcel.faces:
            x, y, z = parcel.xyz[face[0]]
            for j in range(2, len(face)):
                b, c = parcel.xyz[face[j-1]], parcel.xyz[face[j]]
                u, v, w = b[0]-x, b[1]-y, b[2]-z
                s, t, r = c[0]-x, c[1]-y, c[2]-z
                det = u*t-v*s
                if det <= 1.e-9 or max(z,b[2],c[2]) < 5.95:
                    continue
                tri = x, y, z, t/det, -s/det, -v/det, u/det, w, r
                for col in range(floor(3*min(x,b[0],c[0])), floor(3*max(x,b[0],c[0]))+1):
                    for row in range(floor(3*min(y,b[1],c[1])), floor(3*max(y,b[1],c[1]))+1):
                        tiles.setdefault((col,row), []).append(tri)

    def height(x, y):
        top = level(x, y)
        for a, b, z, ux, uy, vx, vy, u, v in tiles.get((floor(3*x),floor(3*y)), ()):
            i = ux*(x-a) + uy*(y-b)
            j = vx*(x-a) + vy*(y-b)
            if min(i,j) >= 0 and i+j <= 1:
                top = max(top, z + u*i + v*j)
        return top
    return height


def _ribbons(rng, top, seaweed):
    mesh = _Mesh('紫菜', '藻') if seaweed else _Mesh('蛋皮丝', '蛋')
    # 细金丝和深色的紫菜在不同位置成小撮，不把每道褶子都遮满。
    if seaweed:
        bunches = [(-2.4,-2.1, .97, 5), (3.7, 2.85, -.39, 4), (5.75,-.81, 1.15, 2)]
    else:
        bunches = [(.58, 2.39, .38, 6), (2.52,-2.1, 1.17, 5), (-4.74,1.98, -.57, 3)]
    for cx, cy, angle, count in bunches:
        for _ in range(count):
            x, y = cx+rng.uniform(-.55,.55), cy+rng.uniform(-.55,.55)
            phase = rng.random()*tau
            a = angle+rng.uniform(-.83,.83)
            length = rng.uniform(1.06,2.02) if seaweed else rng.uniform(1.57,3.42)
            width = rng.uniform(.21,.39) if seaweed else rng.uniform(.106,.164)
            rows = []
            for j in range(25):
                t = j/24
                p = t*tau + phase
                u = (t-.5)*length
                v = .26*sin(p) + (.078*sin(3*p) if seaweed else 0.)
                h = top(x+u*cos(a)-v*sin(a), y+u*sin(a)+v*cos(a))
                rows.append((u, v, h))
            # 让两端垂回汤里，跨褶的部分平滑搭桥。
            for j, (u, v, h) in enumerate(rows):
                rows[j] = (u, v, max(h, max(r[2]-.084*abs(j-k) for k,r in enumerate(rows))))

            def section(j, b):
                t = j/24
                p = t*tau + phase
                u, v, h = rows[j]
                spin = .84*cos((3.7 if seaweed else 1.37)*p) + .43*sin(p)
                w = width*(.92 + .17*sin(2*p) - .42*(2*t-1)**6)
                side = w*cos(b)
                up = (.032 if seaweed else .045)*sin(b)
                v += side*cos(spin)-up*sin(spin)
                h += side*sin(spin)+up*cos(spin) + .12 + .059*sin(1.5*p)
                h += .067*sin(5*p)*cos(b) if seaweed else 0.
                h -= .24*(2*t-1)**6
                color = (_wash('140e1b','48333d', .44+.26*cos(p*3+b)) if seaweed else
                         _wash('df7a09','ffd239', .65+.22*sin(b)+.08*sin(3*p)))
                return (x+u*cos(a)-v*sin(a), y+u*sin(a)+v*cos(a), h), color

            slices = [[section(j,b*tau/10) for b in range(10)] for j in range(25)]
            mesh.loft(slices)
            end = len(mesh.xyz)
            mesh.faces.extend([tuple(range(end-241,end-251,-1)), tuple(range(end-10,end))])
    return mesh


def _greens(rng, top):
    greens = _Mesh('葱花', '葱')
    placed = []
    for cx, cy, n in [(-.47,.69,13), (2.31,-3.25,7), (-4.44,-1.09,6),
                      (-1.80,4.20,5), (4.82,1.38,4), (-1.15,-4.8,6)]:
        for _ in range(5*n):
            x, y = rng.gauss(cx,1.03), rng.gauss(cy,.94)
            r = rng.uniform(.184,.324)
            if hypot(x,y) > 7.56 or any(hypot(x-i,y-j)<r+s for i,j,s in placed):
                continue
            samples = [top(x+r*cos(k*tau/12),y+r*sin(k*tau/12)) for k in range(12)]
            if max(samples)-min(samples) > .40:
                continue
            h, a = rng.uniform(.16,.41), rng.random()*tau
            skew = rng.uniform(-.41,.41)
            color = rng.choice(['18772c','2e8a2a','63ac27','146031'])

            def cut(t, dh, inner, theta):
                b = theta+a
                u = r*t*cos(theta)
                v = r*t*sin(theta)*(.84+.12*sin(2*theta+a))
                z = dh*h + skew*u + .044*cos(2*b)
                dye = _wash(color,'d6ef82', inner + .07*sin(7*b))
                return (x+u*cos(a)-v*sin(a),y+u*sin(a)+v*cos(a),z), dye

            rows = [[cut(t,dh,inner,tau*i/18) for i in range(18)]
                    for t,dh,inner in [(1.,0.,0.),(1.,.94,.03),(.94,1.,.52),
                                       (.66,1.,.86),(.61,.94,.37),(.61,0.,.25)]]
            z = max(top(u,v)-w for row in rows for (u,v,w), dye in row)
            sink = .072 if z < 6.21 else .027
            greens.loft([[((u,v,z+w-sink), dye) for (u,v,w),dye in row] for row in rows], loop=True)
            placed.append((x,y,r))
            n -= 1
            if not n:
                break
    return greens


def _oil(rng, top, level):
    oil = _Mesh('金油花', '油')
    drops = []
    for _ in range(380):
        if len(drops) == 112:
            break
        a = rng.random()*tau
        d = 7.84*rng.random()**.46
        x, y = d*cos(a), d*sin(a)
        size = .054+.227*rng.random()**3
        if any(hypot(x-u,y-v)<size+r+.026 for u,v,r in drops):
            continue
        if any(top(u,v) > level(u,v) for u,v in [(x,y), (x+size,y), (x-size,y),
                                                   (x,y+size), (x,y-size)]):
            continue
        drops.append((x,y,size))
        levels = [(0.,-.09),(.86,-.04),(1.,0.),(.93,.11),(.59,.18),(0.,.21)]
        rows = []
        for r,h in levels:
            row = []
            for i in range(14 if r else 1):
                b = tau*i/14
                u, v = x+r*size*cos(b), y+.91*r*size*sin(b)
                z = level(u,v)+h*size
                row.append(((u,v,z), _wash('b24503','ffca1e',1.-.8*r)))
            rows.append(row)
        oil.loft(rows)
    return oil


def _course():
    rng = Random(4429)
    yield _porcelain()
    skins = []
    for i, pose in enumerate(_PIECES):
        skin, meat = _parcel(rng, i, *pose)
        skins.append(skin)
        yield skin
        yield meat
    level = _waterline(skins)
    yield _broth(level)
    top = _surface(skins, level)
    yield _ribbons(rng, top, True)
    yield _ribbons(rng, top, False)
    yield _greens(rng, top)
    yield _oil(rng, top, level)


def _material(finish):
    import bpy

    # 尺度为厘米。水膜的高光跟场景窗光走，色透不靠黑玻璃或屏幕叠层。
    rough, coat, relief = {
        '釉': (.21,.32,0.), '汤': (.078,.48,0.), '油': (.073,.49,0.),
        '薄皮': (.225,.41,.008), '鲜肉': (.42,.05,.017),
        '蛋': (.38,.16,.009), '藻': (.28,.19,.014), '葱': (.31,.18,.004),
    }[finish]
    mat = bpy.data.materials.new('小馄饨 · '+finish)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    link = mat.node_tree.links.new
    surface = nodes.get('Principled BSDF')
    surface.inputs['Roughness'].default_value = rough
    surface.inputs['Coat Weight'].default_value = coat
    surface.inputs['Coat Roughness'].default_value = .12
    surface.inputs['IOR'].default_value = 1.34 if finish == '汤' else 1.46
    color = nodes.new('ShaderNodeAttribute')
    color.attribute_name = 'Tint'
    color.location = (-780,290)
    link(color.outputs['Color'], surface.inputs['Base Color'])
    if relief:
        coords = nodes.new('ShaderNodeTexCoord')
        noise = nodes.new('ShaderNodeTexNoise')
        bump = nodes.new('ShaderNodeBump')
        coords.location = (-1000,-120)
        noise.location = (-760,-120)
        bump.location = (-440,-120)
        noise.inputs['Scale'].default_value = 8.
        noise.inputs['Detail'].default_value = 2.
        bump.inputs['Strength'].default_value = .42
        bump.inputs['Distance'].default_value = relief
        link(coords.outputs['Object'], noise.inputs['Vector'])
        link(noise.outputs['Fac'], bump.inputs['Height'])
        link(bump.outputs['Normal'], surface.inputs['Normal'])
    if finish in ('薄皮', '汤', '油'):
        clear = nodes.new('ShaderNodeBsdfTransparent')
        clear.inputs[0].default_value = (1., .82, .52, 1.) if finish == '汤' else (1.,.97,.88,1.)
        clear.location = (180,-140)
        mix = nodes.new('ShaderNodeMixShader')
        mix.location = (460,230)
        dst = nodes.get('Material Output')
        dst.location = (720,230)
        if finish == '薄皮':
            link(color.outputs['Alpha'], mix.inputs[0])
        else:
            mix.inputs[0].default_value = .71 if finish == '汤' else .12
        link(surface.outputs[0], mix.inputs[1])
        link(clear.outputs[0], mix.inputs[2])
        link(mix.outputs[0], dst.inputs['Surface'])
    return mat


def build(parent):
    """在传入的 Empty 下建一份菜；不操作场景的相机、选择、时间或灯光。"""
    import bpy

    pivot = bpy.data.objects.new('小馄饨 · 水线', None)
    pivot['river_float'] = True
    pivot.parent = parent
    pivot.location.z = 6.
    bpy.context.collection.objects.link(pivot)
    finishes = {}
    for p in _course():
        mesh = bpy.data.meshes.new('小馄饨 · '+p.label)
        mesh.from_pydata(p.xyz, [], p.faces)
        mesh.update()
        mesh.polygons.foreach_set('use_smooth', [True]*len(p.faces))
        tint = mesh.color_attributes.new(name='Tint', type='FLOAT_COLOR', domain='POINT')
        tint.data.foreach_set('color', [k for color in p.tint for k in color])
        if p.finish not in finishes:
            finishes[p.finish] = _material(p.finish)
        mesh.materials.append(finishes[p.finish])
        obj = bpy.data.objects.new(mesh.name, mesh)
        obj['river_part'] = p.label
        if p.finish == '釉':
            obj.parent = parent
        else:
            obj.parent = pivot
            obj.location.z = -6.
        bpy.context.collection.objects.link(obj)


def animate(parent, frame):
    """绝对 60 fps 帧号。端盘 6.85 秒落座，绕水线中心涌向左前，再回荡。"""
    pivot, = [ob for ob in parent.children if ob.get('river_float')]
    t = (frame - 411)/60.
    swell = 0.
    if 0. < t < .8:
        end = min(1., (.8-t)/.22)
        swell = .022*sin(16.9*t)*exp(-5.8*t)*end*end*(3.-2.*end)
    pivot.rotation_euler = (-.36*swell, .933*swell, 0.)
    pivot.keyframe_insert('rotation_euler', frame=frame)
