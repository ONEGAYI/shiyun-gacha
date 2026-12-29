"""折夜成席 · 釉下梅梢和一碗红烧肉饭。厘米制，以足圈的接触面为原点。"""
from math import atan2, cos, exp, hypot, pi, sin, sqrt, tau
from pathlib import Path
from random import Random

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

from tools.fold.clay import empty, material, mesh, turn
from tools.fold.score import meal, pulse, ramp


ART = Path(__file__).resolve().parents[2] / 'art/fold'


def surface(m):
    return next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')


def tint(m, color):
    tree = m.node_tree
    bsdf = surface(m)
    tree.links.new(color, bsdf.inputs['Base Color'])
    tree.links.new(color, bsdf.inputs['Emission Color'])


def project(obj, name, pixels):
    """把原画上选出的局部，从左上角像素坐标换成网格 UV，视角变化时不重投。"""
    data = obj.data
    idx = np.empty(len(data.loops), np.int32)
    data.loops.foreach_get('vertex_index', idx)
    uv = np.asarray(pixels, np.float32) / np.array((941., -1672.), np.float32)
    uv[:, 1] += 1.
    layer = data.uv_layers.new(name=name)
    layer.uv.foreach_set('vector', uv[idx].ravel())


def swatch(m, page, uv):
    img = bpy.data.images.load(str(ART / page), check_existing=True)
    if not img.packed_file:
        img.pack()
    tree = m.node_tree
    node = tree.nodes.new('ShaderNodeTexImage')
    node.image = img
    coord = tree.nodes.new('ShaderNodeUVMap')
    coord.uv_map = uv
    tree.links.new(coord.outputs[0], node.inputs['Vector'])
    return node.outputs['Color']


def attribute(m, name, output='Fac'):
    node = m.node_tree.nodes.new('ShaderNodeAttribute')
    node.attribute_name = name
    return node.outputs[output]


def weight(o, name, values):
    layer = o.data.attributes.new(name, 'FLOAT', 'POINT')
    layer.data.foreach_set('value', values)


def painted(name, parent, pts, faces, m, colors):
    o = mesh(name, parent, pts, faces, [m])
    o.data.polygons.foreach_set('use_smooth', np.ones(len(faces), bool))
    layer = o.data.color_attributes.new(name='染色', type='FLOAT_COLOR', domain='POINT')
    layer.data.foreach_set('color', np.asarray(colors, np.float32).ravel())
    if not surface(m).inputs['Base Color'].is_linked:
        tint(m, attribute(m, '染色', 'Color'))
    return o


def pebbles(m, scale, depth):
    tree = m.node_tree
    noise = tree.nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = scale
    noise.inputs['Detail'].default_value = 2.5
    bump = tree.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = .32
    bump.inputs['Distance'].default_value = depth
    tree.links.new(noise.outputs[0], bump.inputs['Height'])
    tree.links.new(bump.outputs[0], surface(m).inputs['Normal'])


def porcelain(parent):
    # 足圈仍落在 4.00–4.38 cm；稍收碗腹，视线从 F221 看得到露出的足边。
    glaze = material('象牙釉', (.81,.665,.492), .26, .12)
    surface(glaze).inputs['Coat Weight'].default_value = .24
    plum = material('梅紫弦', (.118,.035,.06), .23, .12)
    section = [
        (0,.23), (3.82,.23), (3.92,.06), (4.,0), (4.38,0), (4.46,.07), (4.55,.90),
        (4.63,1.), (5.23,1.20), (5.78,1.48), (6.39,1.84), (6.92,2.18), (7.49,2.58),
        (8.,2.99), (8.39,3.34), (8.72,3.70), (8.98,4.06), (9.04,4.22), (9.14,4.49),
        (9.17,4.56), (9.199,4.619), (9.23,4.67), (9.31,4.77), (9.33,4.85),
        (9.29,4.93), (9.2,4.96), (9.1,4.92), (9.,4.8), (8.92,4.65), (8.89,4.58),
        (8.72,4.07), (8,3.32), (6.9,2.51), (5.,1.58), (4,1.31), (0,1.31)
    ]
    o = turn('双弦饭碗', (0,0,0), section, glaze, 192, bands=(plum, {19,28}))
    o.parent = parent
    # 碗脚下的一线纸面反光，飞起时和碗腹拉开明度。
    o.data.materials.append(material('釉足', (.84,.545,.308), .31, .28))
    for face in o.data.polygons:
        if face.index // 192 in (4,5):
            face.material_index = 2
    # 05 的一撇釉下彩。只用暗墨的密度，不把瓷的原始高光和阴影贴死在碗上。
    uv = []
    for v in o.data.vertices:
        x, y, z = v.co
        a = (atan2(y,x) + 1.92 + pi) % (2*pi) - pi
        u = max(340., min(578., 470 + 254*a))
        limit = 883. - max(0., (393-u)*.28)
        uv.append((u, max(831., min(limit, 1032.-46*z)) if y < 0 else 831.))
    project(o, '釉下', uv)
    tree = glaze.node_tree
    mask = tree.nodes.new('ShaderNodeMapRange')
    for key, value in [('From Min', .021), ('From Max', .050), ('To Min', 1.), ('To Max', 0.)]:
        mask.inputs[key].default_value = value
    tree.links.new(swatch(glaze, '05.png', '釉下'), mask.inputs[0])
    noise = tree.nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 68.
    noise.inputs['Detail'].default_value = 3.
    clay = tree.nodes.new('ShaderNodeMixRGB')
    clay.inputs[1].default_value = (.51,.30,.23,1)
    clay.inputs[2].default_value = (.92,.70,.51,1)
    tree.links.new(noise.outputs[0], clay.inputs[0])
    ink = tree.nodes.new('ShaderNodeMixRGB')
    ink.inputs[2].default_value = (.068,.016,.038,1)
    tree.links.new(mask.outputs[0], ink.inputs[0])
    tree.links.new(clay.outputs[0], ink.inputs[1])
    tint(glaze, ink.outputs[0])


def rice(parent, bases):
    def bed(r):
        return 4.82 - .00615*r*r

    # 边缘与米山相接，中心只略高于米粒，浸到酱的米染成蜜色。
    sx, sy = -.68,-.25

    def spill(a):
        return 6.41 + .27*cos(5*a) + .18*sin(8*a) + .12*sin(15*a) + .081*cos(31*a)

    def margin(x, y):
        u,v = x-sx,y-sy
        return spill(atan2(v,u))-hypot(u,v)

    def ivory(x, y, light, wick=0.):
        # 以真实的酱边为准，由粒缝的浅金过渡到浸透的琥珀色。
        seep = .27*sin(1.84*x+2.9*y)*cos(1.75*x-.85*y) + .16*cos(4*x-3*y)
        wet = ramp(margin(x,y) + wick + seep, -.85,.34)
        return (light*(.875-.54*wet*wet), light*(.827-.729*wet),
                light*(.753*(1.-wet)**2 + .015*wet), 1.)

    def mound(a, r, z, _=0):
        x,y = r*cos(a), r*sin(a)
        if z <= 4.03:
            return x, y, z
        # 饭勺松过的地方略高，内壁旁往下收，中心仍托住五花。
        swell = (.246 + .158*sin(1.73*y-.77*x) + .115*sin(1.69*x+1.24*y)*cos(2*y-.62*x)
                 + .068*cos(3*x+2*y))
        lift = ramp(.36*sin(2.3*x-3.2*y)-margin(x,y), -.68,.59)
        rim = ramp(r,8.1,8.62)
        return x, y, min(4.83, z + lift*max(0.,swell)*(1-.72*rim) - .064*rim)

    # 把剖面留给饭面。正好 1024 个三角形，手机不用再减面改变支撑高度。
    hill = [(0,2.97),(7.3,2.97),(8.55,4.03)]
    hill.extend((r,bed(r)) for r in (8.62,8.36,7.90,7.23,6.43,5.47,0.))
    white = material('白饭', (.79,.74,.68), .44, .12)
    mass = turn('米山', (0,0,0), hill, white, 64, shape=mound)
    mass.parent = parent
    colors = [ivory(x,y,.905+.045*sin(4*x-y)) for x,y,z in (v.co for v in mass.data.vertices)]
    layer = mass.data.color_attributes.new(name='染色', type='FLOAT_COLOR', domain='POINT')
    layer.data.foreach_set('color', np.asarray(colors, np.float32).ravel())
    tint(white, attribute(white, '染色', 'Color'))
    support = BVHTree.FromPolygons([v.co for v in mass.data.vertices],
                                  [t.vertices[:] for t in mass.data.loop_triangles], all_triangles=True)

    def pool(a, t, depth, _=0):
        r = spill(a)*t
        x,y = r*cos(a),r*sin(a)
        z = bed(hypot(x+sx,y+sy)) + depth
        return x, y, z + .013*sin(7*x)*sin(5*y) + .019*cos(3*x+2*y)

    gravy = material('赤酱', (.138,.015,.004), .18, .13)
    pebbles(gravy, 37., .044)
    profile = [(0,4.18),(.87,-.25),(.996,-.12),(1.,0),(.995,.051),(.98,.09)]
    profile.extend((j/23,.107) for j in reversed(range(24)))
    turn('酱汁', (sx,sy,0), profile, gravy, 176, shape=pool).parent = parent

    # 将面数留给露在表面的卧粒。每粒四圈，圆钝的两端各收成一个极点。
    rng = Random(194)
    grains = material('珍珠米', (.98,.87,.728), .30, .13)
    pts, faces, colors = [], [], []
    count = 1760
    section = [(0.,1.),(-1.,.04),(0.,-.94),(1.,.04)]
    profile = [(-1.,0.),(-.81,.67),(-.37,.96),(.32,1.),(.81,.73),(1.,0.)]
    n = len(section)
    for i in range(count):
        a = i*2.39996323
        r = 8.52*sqrt(i/count)
        x,y = r*cos(a)+rng.uniform(-.09,.09),r*sin(a)+rng.uniform(-.09,.09)
        radius = hypot(x,y)
        if radius > 8.51 or any(hypot(x-u, y-v)<1.18 for u,v in bases):
            continue
        edge = margin(x,y)
        if edge > .32 + 1.27*rng.random()**3.2:
            continue
        wick = rng.uniform(-.24,.24)
        hit, normal, _, _ = support.ray_cast((x,y,6.), (0,0,-1))
        z = hit.z + rng.uniform(-.038,.083)
        length, width = rng.uniform(.247,.36),rng.uniform(.142,.177)
        tilt = rng.uniform(-.073,.073)
        shade = rng.uniform(.82,1.10)
        # 成团的相邻几粒大体顺向，间或有一粒横搭，最外层顺着碗壁卧下。
        a = 1.45*sin(.8*x+.4*y) + 1.16*cos(1.1*y-.45*x) + rng.uniform(-1.1,1.1)
        if radius > 8.40:
            a = atan2(y,x) + pi/2 + .40*cos(23*x+17*y)
        u,v = cos(a),sin(a)
        slope = -(u*normal.x + v*normal.y)/normal.z
        tilt += length*max(-.16, min(.16,slope))
        first = len(pts)
        bow = .25*sin(7*y+3*x)
        for t, w in profile:
            for side,up in section if w else [(0.,0.)]:
                dx,dy = length*t, width*(w*side+bow*t*t)
                dz = .72*width*w*up + tilt*t
                px,py = x+dx*u-dy*v, y+dx*v+dy*u
                pts.append((px,py,z+dz))
                colors.append(ivory(px,py,shade*(.94+.09*up),wick-dz))
        for j in range(n):
            p,q = first+1+j, first+1+(j+1)%n
            faces.append((first,q,p))
            for _ in range(len(profile)-3):
                faces.append((p,q,q+n,p+n))
                p,q = p+n,q+n
            faces.append((p,q,len(pts)-1))
    painted('粒粒', parent, pts, faces, grains, colors)


# 从 06 取前三块、05 取另两块的四边形：后左、后右、前右、前左。侧面从皮到瘦肉。
# 皮面和切面各自有连续坐标，在圆肩上过渡，随镜头沉下去才看见脂层。
RIND = (
    ((226,835), (322,801), (369,839), (270,879)),
    ((397,842), (502,806), (553,850), (445,891)),
    ((564,785), (649,776), (688,819), (583,838)),
    ((311,695), (359,672), (417,690), (355,714)),
    ((442,682), (509,662), (552,676), (485,702)),
)
BELLY = (
    ((271,884), (374,846), (381,918), (283,951)),
    ((448,896), (551,856), (558,925), (454,967)),
    ((580,846), (687,836), (688,902), (577,915)),
)


def quad(corners, u, v):
    a, b, c, d = corners
    return tuple((1-v)*((1-u)*p+u*q) + v*((1-u)*s+u*r)
                 for p,q,r,s in zip(a,b,c,d))


def caramel(page):
    m = material('糖色五花', (.36,.047,.019), .20, .19)
    bs = surface(m)
    bs.inputs['Specular IOR Level'].default_value = .074
    bs.inputs['Specular Tint'].default_value = (1.,.68,.53,1.)
    bs.inputs['Coat Weight'].default_value = .019
    bs.inputs['Coat Roughness'].default_value = .15
    tree = m.node_tree
    mix = tree.nodes.new('ShaderNodeMixRGB')
    tree.links.new(attribute(m, '搭肩'), mix.inputs[0])
    tree.links.new(swatch(m, '06.png', '切面'), mix.inputs[1])
    tree.links.new(swatch(m, page, '肉皮'), mix.inputs[2])
    glaze = tree.nodes.new('ShaderNodeMixRGB')
    glaze.blend_type = 'MULTIPLY'
    glaze.inputs[2].default_value = (.17,.14,.14,1)
    tree.links.new(attribute(m, '收汁'), glaze.inputs[0])
    tree.links.new(mix.outputs[0], glaze.inputs[1])
    # 糖色压暗，只留原画中最亮的油花。大块反光由现场的灯给。
    sugar = tree.nodes.new('ShaderNodeMapRange')
    sugar.inputs['From Min'].default_value = .32 if page == '05.png' else .24
    sugar.inputs['From Max'].default_value = .50
    tree.links.new(mix.outputs[0], sugar.inputs[0])
    sheen = tree.nodes.new('ShaderNodeMixRGB')
    sheen.blend_type = 'ADD'
    sheen.inputs[2].default_value = (.45,.216,.068,1.)
    tree.links.new(sugar.outputs[0], sheen.inputs[0])
    tree.links.new(glaze.outputs[0], sheen.inputs[1])
    tint(m, sheen.outputs[0])
    pebbles(m, 21., .047)
    return m


def pork(parent):
    colors = (caramel('06.png'),caramel('05.png'))
    # 中间摞高半层。各刀的走向、长短和皮面受热后卷缩的程度不同。
    # x, y, 走向, 半宽, 半深, 顶, 肉皮和侧面的取样号
    cuts = [
        (-4.01,-2.82, .35, 1.51,1.46,7.08, 0,0),
        ( -.45,-3.99, .28, 1.56,1.49,7.21, 1,1),
        ( 2.92,-3.06,-.09, 1.48,1.51,7.06, 2,2),
        (-4.58,  .58,-.18, 1.53,1.48,7.01, 4,1),
        ( -.97, -.54, .05, 1.59,1.56,7.36, 1,0),
        ( 2.45,  .25, .11, 1.56,1.49,7.16, 0,1),
        (-2.61, 3.72,-.29, 1.52,1.42,7.09, 3,2),
        (  .85, 3.20, .23, 1.51,1.44,7.32, 2,0),
    ]
    # 同一剖面连续走过瘦肉、两层琥珀脂和膨起的皮，不堆叠独立方块。
    profile = [
        (0,0),(.68,.007),(.87,.031),(.942,.072),(.982,.136),
        (.996,.205),(.997,.273),(.989,.335),(.97,.38),(.956,.405),
        (.984,.46),(.994,.53),(.979,.574),(.97,.6),(.987,.635),
        (.99,.68),(.976,.727),(.955,.761),(.976,.792),(.999,.831),
        (1.,.87),(.98,.914),(.95,.946),(.89,.968),(.80,.982),
        (.70,.99),(.59,.993),(.47,.998),(.35,.999),(.22,1.0),(.1,1.),(0,1.),
    ]
    pieces = []
    for i,(x,y,angle,w,d,top,skin,side) in enumerate(cuts):
        base = 4.38 if x*x+y*y > 18 else 4.55
        seed = 2.27*i
        n = 5.1 + .65*sin(seed)
        rind, belly, mask, sauce = [(289,829)], [(308,915)], [0.], [.93]

        def shape(a, r, t, _=0):
            c, s = cos(a), sin(a)
            q = r*(abs(c)**n + abs(s)**n)**(-1/n)
            u, v = c*q, s*q
            # 横切的纹理随肥瘦界面弯曲，表皮的小起伏在顶心连续。
            fold = (.034*sin(3*a+seed)+.018*cos(5*a+y)+.013*sin(11*a+x))
            h = t + r*fold*(.31+.67*sin(pi*t))*ramp(t,0.,.08)
            blister = (.011*sin(6*u+seed)*cos(7*v+y) + .007*sin(12*v+u+seed)
                       + .004*sin(16*u-11*v+x))
            h += ramp(t,.6,1.) * (.018*cos(x)*u + .017*sin(y)*v + blister)
            swell = (1 + .024*sin(a*3+seed) + .013*cos(7*a+seed+t*5)
                     + .011*sin(13*a+x+3*t) + .008*cos(19*a+seed+7*t))
            phi = angle + .064*(t-.5)*cos(x)
            dx = w*swell*u + .065*t*sin(y)
            dy = d*swell*v + .086*t*cos(x)
            # 每个侧面都有一刀完整的层理，在圆角处折返。
            k = abs((a*4/tau+.04*sin(i)) % 2 - 1)
            vcut = min(1.05 if side == 1 else .97, max(0., (.938-t)*1.42))
            belly.append(quad(BELLY[side], .04+.92*k, vcut))
            if i >= 3:
                u, v = -v, u
            rind.append(quad(RIND[skin], .5+.49*u, .5-.49*v))
            mask.append(ramp(t,.848,.969))
            sauce.append(.58 - (.14 if side == 1 else .31)*ramp(t,.27,.46)
                         + (.26 if side == 1 else .43)*ramp(t,.7,.966))
            return (dx*cos(phi)-dy*sin(phi), dx*sin(phi)+dy*cos(phi), (top-base)*h)

        o = turn('红烧五花', (x,y,base), profile, colors[0 if skin < 3 else 1], 88, shape=shape)
        o.name = f'红烧五花{i+1}'
        o.parent = parent
        project(o, '肉皮', rind)
        project(o, '切面', belly)
        weight(o, '搭肩', mask)
        weight(o, '收汁', sauce)
        pieces.append(o)
    return pieces


def scallions(parent, pieces):
    # 切口是黄绿的，葱皮是深绿的。底边按每块肉的实测起伏落下。
    spring = material('葱青', (.33,.57,.014), .28, .20)
    peel, rim, inside = (.181,.255,.008), (.59,.62,.068), (.269,.328,.022)
    section = [(.68,.12,inside),(.76,0.,inside),(.95,0.,peel),(1.,.11,peel),
               (.99,.77,peel),(.97,.92,peel),(.93,1.,rim),(.74,1.,rim),(.68,.9,inside)]
    slices = [(.57,.03,.67,.16),(.24,.02,.72,-.42),(-.25,-.16,.66,.33),
              (.73,-.51,.48,-.53),(.04,-.1,.53,.09)]
    for i,(cut,(x,y,r,a)) in enumerate(zip(pieces[3:],slices)):
        # 正中的一片是顺着切口卷回来的葱白，端头分开。
        curl = i == 1
        n = 61 if curl else 44
        tree = BVHTree.FromPolygons([v.co for v in cut.data.vertices],
                                    [p.vertices[:] for p in cut.data.polygons])
        pts, faces, colors = [], [], []
        z = 0.
        for k,(scale,h,c) in enumerate(section):
            for j in range(n):
                b = j*tau*(1.41/(n-1) if curl else 1/n)
                w = scale*r*(1+.047*sin(3*b+i)+.029*cos(5*b-i))
                if curl:
                    w *= 1-.48*ramp(j/(n-1),.31,.96)
                u,v = w*cos(b),w*(.72+.12*cos(i))*sin(b)
                dx,dy = x+u*cos(a)-v*sin(a), y+u*sin(a)+v*cos(a)
                dz = h*(.207+.027*cos(3*b+i)) + (.13+.19*sin(i*3.9))*v+.032*sin(2*b+i)
                hit = tree.ray_cast((dx,dy,4.), (0,0,-1))[0]
                z = max(z,hit.z-dz)
                pts.append((dx,dy,dz))
                colors.append((*c,1.))
                p = k*n+j
                q = k*n+(j+1)%n
                if not curl or j != n-1:
                    faces.append((p,q,(q+n)%(len(section)*n),(p+n)%(len(section)*n)))
        if curl:
            faces.append(tuple(range(0,len(pts),n)))
            faces.append(tuple(range(len(pts)-1,-1,-n)))
        o = painted(f'葱圈{i+1}', parent, pts, faces, spring, colors)
        o.location = cut.location
        o.location.z += z-.008


def bok_choy(parent):
    # 一棵从球根抽出来的菜，青梗到菜叶是同一截面，主脉收细后长出斜向叶脉。
    jade = material('翠玉白', (.16,.24,.036), .28, .12)
    pebbles(jade, 32., .018)
    surface(jade).inputs['Specular IOR Level'].default_value = .175
    pts, faces, colors = [], [], []
    # 梗、叶尖 x，长度、叶尖高度、半宽、中脊的拱起量。
    leaves = [(5.31,3.89,6.91,6.81,.87, .16), (6.36,6.28,7.04,6.96,.82,.14),
              (5.91,4.98,8.18,7.43,.91,.0), (6.13,5.53,7.58,7.38,.80,.48),
              (5.83,5.05,6.64,7.23,.66,.77)]
    n = 48
    for i,(stalk,tip,length,height,span,arch) in enumerate(leaves):
        start = len(pts)
        phase = i*2.271
        for row in range(73):
            t = row/72
            blade = ramp(t,.33,.79)
            waist = .32 + .21*(1-ramp(t,.1,.4))
            bulb = .14 + .86*ramp(sqrt(t),0.,.31)
            taper = .03+.97*(1-ramp(t,.84,1.))**.39
            w = ((1-blade)*waist + span*blade) * bulb * taper
            x = stalk + (tip-stalk)*t**1.55 + .103*sin(7*t+phase)
            y = -2.86 + length*t + .18*cos(phase)*(1-t)
            z = 4.92 + (height-4.92)*t**1.4 + arch*sin(pi*t)
            z += (.0,.21,.33,.42,.56)[i]*(1-t)**3
            for j in range(n):
                a = j*tau/n
                q = cos(a)*abs(cos(a))**.36
                rib = (1-abs(q))**12
                vein = (.5+.5*cos(43*t-4.5*abs(q)+phase+q))**8
                ripple = sin(27*t+phase+q)+.43*cos(41*t-9*q+i)
                edge = blade*q*q*ripple
                h = .53*(1-ramp(t,.075,.39)) + .033 + .059*(1-blade) + .101*rib
                curl = blade*(.23*q*q+.135*sin(9*t+phase)*q+.052*vein)
                dx = w*q*(1+.086*edge)
                dz = h*sin(a)*bulb*taper + (.128*edge+curl)*taper
                pts.append((x+dx, y, z+dz))
                green = ramp(t,.08,.52)
                dark = ramp(t,.29+.27*rib,.56+.30*rib)
                milk = (.84,.62,.121)
                lime = (.265,.386,.032)
                leaf = (.024,.084,.012)
                light = .91+.16*ripple*blade+(.62*blade-.45)*q*q+blade*(.85*vein+1.38*rib)
                rgb = [(1-green)*a + green*(b+(c-b)*dark)
                       for a,b,c in zip(milk,lime,leaf)]
                colors.append(tuple(v*light for v in rgb)+(1.,))
            if row:
                lo = len(pts)-2*n
                for j in range(n):
                    p,r = lo+j,lo+(j+1)%n
                    faces.append((p,p+n,r+n,r))
        faces.append(tuple(range(start,start+n)))
        faces.append(tuple(reversed(range(len(pts)-n,len(pts)))))
    painted('菜心', parent, pts, faces, jade, colors)


def wisps():
    # 热气只加一点侧光，不靠逐样本随机的透明裁切，也不在饭上投影。
    m = bpy.data.materials.new('灯下薄汽')
    m.cycles.emission_sampling = 'NONE'
    tree = m.node_tree
    tree.nodes.clear()
    light = tree.nodes.new('ShaderNodeEmission')
    light.inputs['Color'].default_value = (1.,.714,.544,1.)
    tree.links.new(attribute(m, '雾'), light.inputs['Strength'])
    add = tree.nodes.new('ShaderNodeAddShader')
    tree.links.new(tree.nodes.new('ShaderNodeBsdfTransparent').outputs[0], add.inputs[0])
    tree.links.new(light.outputs[0], add.inputs[1])
    tree.links.new(add.outputs[0], tree.nodes.new('ShaderNodeOutputMaterial').inputs[0])

    # sin(A-t) 分解成两张正交形态键，弯曲往上游走，根部保持在饭上。
    for i,(lean,height,width,opacity) in enumerate([
        (1.24,9.54,1.45,.031), (1.88,7.79,1.02,.024), (-.58,9.14,2.4,.013)
    ]):
        pts, faces, fog = [], [], []
        shapes = [[],[]]
        for k in range(57):
            t = k/56
            a = (10+i)*t+1.78*i
            w = (.225+t*width)*(1+.22*sin(14*t+i))
            for j in range(25):
                q = j/12-1
                x, y, z = lean*t*t+w*q, .34*sin(7*t+i+q), t*height
                pts.append((x,y,z))
                air = .32 + .76*exp(-64*(q+.32*cos(a))**2) + .39*exp(-75*(q-.45)**2)
                fog.append(opacity*air*(1-q*q)**2*sin(pi*t)**1.45)
                for phase, shape in zip((0.,-pi/2),shapes):
                    dx = t*(.87*sin(a+phase+.22*q) + .18*cos(19*t+i+phase))
                    shape.append((x+dx,y+.19*t*cos(a+phase),z))
                if k and j:
                    p = k*25+j
                    faces.append((p-26,p-25,p,p-1))
        o = mesh('氤氲', None, pts, faces, [m])
        weight(o, '雾', fog)
        o.visible_shadow = o.visible_diffuse = o.visible_glossy = False
        o.shape_key_add(name='汽')
        keys = []
        for name, shape in zip(('升','散'),shapes):
            key = o.shape_key_add(name=name, from_mix=False)
            key.slider_min = -1.
            key.data.foreach_set('co', np.asarray(shape, np.float32).ravel())
            keys.append(key)
        yield o, keys


def bind():
    root = empty('食器')
    porcelain(root)
    pieces = pork(root)
    rice(root, [o.location[:2] for o in pieces])
    bok_choy(root)
    scallions(root, pieces)
    steam = list(wisps())

    def animate(f):
        dish = meal(f)
        root.location = dish.xyz
        root.scale = (dish.size,)*3
        root.rotation_euler = (dish.tilt*.5, dish.tilt, dish.turn)
        for key in ('location','rotation_euler','scale'):
            root.keyframe_insert(key, frame=f+1)
        # 两扇内盖先让开，拍桌时蒸汽压短，脱座后才舒展成两缕。
        size = ramp(f,187,196)
        stretch = (.74+.65*pulse(f,187,194,202)-.42*pulse(f,195,203,216)
                   + .32*ramp(f,230,266))
        for i,(o,keys) in enumerate(steam):
            t = (f-187)*(.093+.021*i)
            o.scale = (size,size,size*stretch)
            o.location = (dish.xyz[0]+(-2.64,.48,-.71)[i]+.22*sin(t*.53+i),
                          dish.xyz[1]+(2.17,.93,1.87)[i], dish.xyz[2]+6.91)
            o.keyframe_insert('scale', frame=f+1)
            o.keyframe_insert('location', frame=f+1)
            for key, value in zip(keys,(cos(t),sin(t))):
                key.value = value
                key.keyframe_insert('value', frame=f+1)

    return animate
