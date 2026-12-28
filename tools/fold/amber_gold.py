"""折夜成席 · 一套刀口。蜡片、压在上面的弦月和最后留在纸里的金线。"""
from math import acos, cos, pi, sin, sqrt, tanh, tau

import bpy

from tools.fold.clay import Carving, material, mesh, star


PAPER = .062
SEAT = .24
RING = 3.55
RADIUS = 2.05
INNER, OFFSET, PHASE = 1.815, 1.015, .82
CUTS = (-.27, .93, 1.72, 2.55, 3.20, 4.03, 4.74, 5.4, tau-.27)


def polar(r, angle):
    return r*cos(angle), r*sin(angle)


def split(a, r):
    # 两个相邻扇区沿同一条弯折的裂隙分开，月牙的断口和蜡底上下相合。
    d = RADIUS - r
    return a + (.20*cos(a+.61)+.17)*sin(1.66*d) + .016*sin(11*d)


def surface(m):
    return next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs


def leaf():
    # 整张箔的纤维 / 冰裂纹坐标随裁片带走。拼回时每条接缝两侧仍然连续。
    m = material('月中金箔', (1, .60, .13), .39, 1)
    bs = surface(m)
    bs['Metallic'].default_value = .61
    add, link = m.node_tree.nodes.new, m.node_tree.links.new
    uv = add('ShaderNodeAttribute')
    uv.attribute_name = '箔面'
    grain = add('ShaderNodeTexNoise')
    grain.inputs['Scale'].default_value = 7.
    grain.inputs['Detail'].default_value = 3.5
    link(uv.outputs['Vector'], grain.inputs['Vector'])
    cell = add('ShaderNodeTexVoronoi')
    cell.voronoi_dimensions = '2D'
    cell.feature = 'DISTANCE_TO_EDGE'
    cell.inputs['Scale'].default_value = 2.9
    link(uv.outputs['Vector'], cell.inputs['Vector'])
    vein = add('ShaderNodeMath')
    vein.operation = 'LESS_THAN'
    link(cell.outputs['Distance'], vein.inputs[0])
    vein.inputs[1].default_value = .036
    fibers = add('ShaderNodeMath')
    fibers.operation = 'MULTIPLY_ADD'
    link(vein.outputs[0], fibers.inputs[0])
    fibers.inputs[1].default_value = -.42
    link(grain.outputs['Fac'], fibers.inputs[2])
    gold = add('ShaderNodeValToRGB')
    lo, hi = gold.color_ramp.elements
    lo.position, lo.color = .21, (.19, .036, .006, 1)
    hi.position, hi.color = .76, (1., .67, .19, 1)
    gold.color_ramp.elements.new(.46).color = (.84, .325, .052, 1)
    link(fibers.outputs[0], gold.inputs[0])
    # 从背透月光的浅金，回到嵌入靛纸、吃进底色的暖金。
    stain = add('ShaderNodeMixRGB')
    stain.blend_type = 'MULTIPLY'
    stain.inputs[2].default_value = (.69, .43, .25, 1)
    link(gold.outputs[0], stain.inputs[1])
    for key in ('Base Color', 'Emission Color'):
        link(stain.outputs[0], bs[key])
    bump = add('ShaderNodeBump')
    bump.inputs['Strength'].default_value = .31
    bump.inputs['Distance'].default_value = .024
    link(fibers.outputs[0], bump.inputs['Height'])
    link(bump.outputs[0], bs['Normal'])
    return m, stain.inputs[0]


class Inks:
    def __init__(self):
        self.moon, self.stain = leaf()
        self.edge = material('箔切边', (.69, .23, .037), .41, .38)
        self.honey = material('琥珀蜡', (.366, .127, .036), .39, .11)
        self.light = material('蜡下透光', (.68, .19, .015), .32, .43)
        self.groove = material('印槽', (.208, .058, .014), .49, .11)
        self.line = material('描金', (.95, .454, .104), .32, .74)
        self.cut = material('熔口', (.48, .142, .019), .36, .11)
        for wax in (self.honey, self.light, self.cut):
            bs = surface(wax)
            bs['IOR'].default_value = 1.42
            bs['Coat Weight'].default_value = .29
            bs['Coat Roughness'].default_value = .27
            bs['Transmission Weight'].default_value = .09
        surface(self.line)['Metallic'].default_value = .55
        self.crack = self.honey.copy()
        self.crack.name = '弧裂'
        self.paper = bpy.data.materials.get('楮纸·夜河') or material('夜河试色', (.017,.010,.041), .76)
        self.press = self.paper.copy()
        self.press.name = '瓷下回光'
        self.press.cycles.emission_sampling = 'NONE'
        surface(self.press)['Emission Color'].default_value = (1, .39, .07, 1)


def annulus(inks):
    # 只沿脚圈把同一张纸压高。中间没有盖板，露出来的是匣底本身。
    profile = [(3.65, .06), (3.76, .095), (3.89, .21), (3.96, SEAT), (4.43, SEAT),
               (4.56, .184), (4.64, .085), (4.67, .06)]
    n = 128
    pts = [(*polar(r, tau*i/n), z-SEAT) for r, z in profile for i in range(n)]
    faces = []
    for row in range(len(profile)-1):
        for j in range(n):
            a, b = n*row+j, n*row+(j+1)%n
            faces.append((a, a+n, b+n, b))
    o = mesh('托圈', None, pts, faces, [inks.paper, inks.press])
    for p in o.data.polygons:
        p.material_index = int(p.index//n == 4)
        p.use_smooth = True
    # 延续纸的法向和纤维，不能在月痕之外再投出第二道硬边。
    o.data.normals_split_custom_set_from_vertices([(0., 0., 1.)]*len(pts))
    o.visible_shadow = False
    return o


def inner(angle):
    # 以外圆圆心为极点，求偏心内圆与这条射线的交点。
    return OFFSET*cos(angle-PHASE) + sqrt(INNER**2 - (OFFSET*sin(angle-PHASE))**2)


def seam(a):
    # 在裂隙上找到月牙内缘，按从内至外的次序走刀。
    lo, hi = 0., RADIUS
    for _ in range(22):
        mid = (lo+hi)*.5
        if mid < inner(split(a, mid)):
            lo = mid
        else:
            hi = mid
    radii = [hi + (RADIUS-hi)*j/10 for j in range(11)]
    return [(r, split(a, r)) for r in radii]


def moon_parts(parent, inks):
    half = acos((RADIUS**2+OFFSET**2-INNER**2)/(2*RADIUS*OFFSET))
    cuts = [[(RADIUS, PHASE+half)], *(seam(a) for a in CUTS[3:-1]),
            [(RADIUS, PHASE+tau-half)]]
    for i, (p, q) in enumerate(zip(cuts, cuts[1:]), 2):
        path = [polar(*v) for v in p]
        path += [polar(RADIUS, p[-1][1]+(q[-1][1]-p[-1][1])*j/24) for j in range(1, 24)]
        path += [polar(*v) for v in q[::-1]]
        for j in range(1, 24):
            a = q[0][1]+(p[0][1]-q[0][1])*j/24
            path.append(polar(inner(a), a))
        t = (p[-1][1]+q[-1][1])*.5
        yield cut_leaf('弦金', path, polar((RADIUS+inner(t))*.5, t), parent, inks, i)
    rays = [(.72+x*cos(.12)-y*.79*sin(.12), .42+x*sin(.12)+y*.79*cos(.12))
            for x, y in star(0, 0, .76)]
    yield cut_leaf('四芒', rays, (.72, .42), parent, inks, 0)


def cut_leaf(name, path, center, parent, inks, i):
    x, y = center
    c = Carving()
    c.stamp(inks.moon, [(u-x, v-y) for u, v in path], 0, .11)
    o = c.build(name, parent)
    o.data.materials.append(inks.edge)
    for face in o.data.polygons:
        if face.index >= 2:
            face.material_index = 1
    co = o.data.attributes.new('箔面', 'FLOAT_VECTOR', 'POINT')
    co.data.foreach_set('vector', [v for u, w, z in c.points for v in (u+x, w+y, z)])
    return o, i, center


# 半径、蜡面高、底面高、手压起伏量、由此向外的一段用料。压线独立于蜡边。
PROFILE = [
    (.003, .4, 0, 0, 0), *[(.15*j, .4, 0, 0, 0) for j in range(1, 16)],
    (2.39, .397, 0, 0, 2), (2.50, .356, 0, 0, 2), (2.54, .387, 0, 0, 3),
    (2.57, .438, 0, 0, 3), (2.61, .45, 0, 0, 3), (2.65, .423, 0, 0, 3),
    (2.67, .372, 0, 0, 2), (2.74, .36, 0, .06, 0), (2.84, .425, 0, .21, 0),
    (3.01, .508, 0, .61, 0), (3.14, .518, .002, .79, 0),
    (3.30, .468, .017, .93, 0), (3.44, .35, .060, 1, 1),
    (3.50, .23, .119, 1, 1), (3.51, .19, .155, 1, 1)
]


def wax_part(parent, inks, i):
    # 一片蜡的三副形状共用顶点。先沿金脊卷薄，再压成弧；没有替换物或透明切换。
    a, b = CUTS[i:i+2]
    t = (a+b)*.5
    x, y = polar(1.99, t)
    rx, ry = polar(RING, t)
    wax, chip, trace = [], [], []
    steps = [0, .022, *[j/24 for j in range(1, 25)]]
    n = len(steps)
    for r, high, low, w, _ in PROFILE:
        for u in steps:
            angle = a + (b-a)*u
            v = split(angle, r)
            scallop = .028*sin(6*v+.3) + .029*cos(9*v) + .020*cos(13*v+.59)
            px, py = polar(r*(1+w*scallop), v)
            # 风中的折箔有一侧卷边，薄而有正反明暗。压平后只有一道发丝金。
            q = .91*tanh((r-2.6)*22) + .09*(r/1.76-1)
            width = (.18 + .036*sin(7*i+5*u))*(.09+sin(pi*u)**.65)
            along = (u-.5)*(1.19+.19*sin(31*i))
            cx, cy = polar(q*width + .064*sin(5*u+i), t)
            fx, fy = polar(RING+.047*q, angle)
            for z in (low, high):
                wax.append((px-x, py-y, z*(1+.051*w*sin(7*v))))
                chip.append((cx-along*sin(t), cy+along*cos(t), z*.086 + abs(q)*.091))
                trace.append((fx-rx, fy-ry, z*.033))
    faces, ids = [], []

    def quad(a, b, c, d, mat):
        faces.append((a, b, c, d))
        ids.append(mat)

    for k in range(len(PROFILE)-1):
        mat = PROFILE[k][-1]
        for j in range(n-1):
            l = (k*n+j)*2
            h = l + 2*n
            quad(l, l+2, h+2, h, 1)
            glow = j == 0 and i in (1, 4, 5) and mat == 0
            quad(l+1, h+1, h+3, l+3, 5 if glow else mat)
            if j == 0:
                quad(l, h, h+1, l+1, 4)
            if j == n-2:
                quad(l+2, l+3, h+3, h+2, 4)
    for j in range(n-1):
        l, h = j*2, len(wax) - 2*n + j*2
        quad(l, l+1, l+3, l+2, 4)
        quad(h, h+2, h+3, h+1, 1)
    o = mesh('蜜蜡', parent, wax, faces,
             [inks.honey, inks.light, inks.groove, inks.line, inks.cut, inks.crack])
    o.data.polygons.foreach_set('material_index', ids)
    for face in o.data.polygons:
        face.use_smooth = face.material_index != 4
    basis = o.shape_key_add(name='蜡块')
    for label, pts in [('卷箔', chip), ('压痕', trace)]:
        key = o.shape_key_add(name=label, from_mix=False)
        key.data.foreach_set('co', [v for p in pts for v in p])
        key.relative_key = basis
        basis = key
    return o, i, (x, y)
