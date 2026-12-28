"""餐垫上的一碗红烧肉饭。碗足为整个食器的原点；米、五花、青菜与碗一起运动。"""
from math import cos, pi, sin, sqrt, tau
from random import Random

from tools.fold.clay import Carving, material, mesh, turn, empty
from tools.fold.score import bed, meal, ramp
from tools.fold.seal import imprint


def bowl(parent):
    glaze = material('甜白釉', (.62,.62,.587), .22)
    ink = material('釉下灰', (.11,.148,.192), .25)
    section = [
        (0,.23), (3.82,.23), (3.92,.06), (4.,0), (4.38,0), (4.46,.07), (4.55,.45),
        (4.63,.52), (5.23,.66), (5.78,.86), (6.39,1.16), (6.92,1.5), (7.49,1.96),
        (8.,2.48), (8.39,2.99), (8.72,3.51), (8.98,4.06), (9.04,4.22), (9.14,4.49),
        (9.23,4.67), (9.31,4.77), (9.33,4.85), (9.29,4.93), (9.2,4.96), (9.1,4.92),
        (9.,4.8), (8.92,4.65), (8.89,4.58), (8.72,4.07), (8,2.8), (6.9,1.72), (5.,1.18),
        (4,.94), (0,.94)
    ]
    o = turn('双弦饭碗', (0,0,0), section, glaze, 144, bands=(ink, {5,16,20,21,22,26}))
    o.parent = parent
    # 三簇碗壁竹叶贴着同一个车削剖面走，不悬在碗外。
    c = Carving()
    for angle in (-2.68,-1.90,-.99):
        for a, y, dx, dy in [(-.15,3.92,.38,-1.44),(-.08,3.77,-.14,-1.31),
                              (.07,3.48,.14,-1.79),(.14,3.55,.36,-.54),(.04,3.8,-.10,-1.74)]:
            pts = []
            for i in range(15):
                t = i/14
                h = y+dy*t
                for j in range(7,len(section)):
                    if section[j][1] > h:
                        p, q = section[j-1], section[j]
                        r = p[0]+(q[0]-p[0])*(h-p[1])/(q[1]-p[1])+.012
                        break
                for s in (-1,1):
                    u = angle + a + dx*t + .043*sin(t*pi) + s*.029*sin(pi*t**.76)
                    pts.append((r*cos(u), r*sin(u), h))
            c.add(ink, pts, [(i,i+2,i+3,i+1) for i in range(0,28,2)])
    c.build('釉下竹', parent)


def grain(c, ink, at, angle, size):
    x,y,z = at
    pts = [(x,y,z+size*.095), (x,y,z-size*.095)]
    faces = []
    for k in range(8):
        u = .214*size*cos(k*tau/8)
        v = .097*size*sin(k*tau/8)
        pts.append((x+u*cos(angle)-v*sin(angle), y+u*sin(angle)+v*cos(angle), z))
        i, j = 2+k, 2+(k+1)%8
        faces += [(0,i,j), (1,j,i)]
    c.add(ink,pts,faces)


def rice(parent, rng):
    m = material('米饭',(.724,.711,.647),.56)
    warm = material('米粒',(.595,.564,.494),.47)
    rice = turn('米山', (0,0,0), [(0,2.25), (7.25,2.25), (8.17,3.42),
                (8.62,4.02), (8.52,4.28), (7.4,4.44), (6.4,4.54),(0,4.77)], m, 96)
    rice.parent = parent
    c = Carving()
    for _ in range(1160):
        a, r = rng.random()*tau, sqrt(rng.random())*8.44
        z = 4.80-.0062*r*r+rng.uniform(-.022,.093)
        grain(c, rng.choice((m,warm,m)), (r*cos(a), r*sin(a), z), rng.random()*pi, rng.uniform(.91,1.36))
    c.build('粒粒',parent)
    sauce = material('酱泽',(.142,.118,.102),.18)
    def puddle(a,r,z,k):
        r *= 1 + k*(.087*cos(5*a)+.061*sin(11*a))
        return r*cos(a),r*sin(a),z-.0062*r*r
    turn('酱汁',(-.48,-.25,0), [(0,4.17),(5.91,4.5,1),(6.47,4.81,1),
                              (5.8,4.87,1),(0,4.88)], sauce, 96, shape=puddle).parent = parent


def pork(parent, rng):
    skin = material('酱皮', (.122,.096,.082), .245)
    meat = material('五花', (.207,.163,.136), .33)
    fat = material('脂层', (.345,.291,.25), .28)
    seed = material('芝麻', (.86,.80,.674),.44)
    specks = Carving()
    positions = [
        (-4.72,-2.51, .46, 1.49,2.31), (-1.46,-3.78, .19, 1.57,2.30),
        (1.92,-3.3,-.26, 1.47,2.56), (-5.12,.75,-.18, 1.52,2.32),
        (-1.76,-.43,-.07, 1.58,2.89), (1.72,-.01, .14, 1.61,2.67),
        (-3.41,3.68,-.29, 1.44,2.39), (.09,3.53,.26, 1.65,2.75)
    ]
    for x,y,theta,width,h in positions:
        base = 4.38 if x*x+y*y > 18 else 4.61
        # 层间带一点爆皮起落，共用圆角方截面以免脂层像独立垫片。
        def corner(u,r,z,k):
            square = r*width*(cos(u)**6 + sin(u)**6)**(-1/6)
            d = .043*sin(3*u+x)+.027*cos(5*u+y)
            a = u+theta+.052*z
            rr = square*(1 + .03*sin(3*u+y) + k*.011*sin(11*u+x))
            return x+rr*cos(a),y+rr*sin(a),base+h*(z + k*(d+.012*sin(8*u+x)))
        section = [(0,0),(.72,0,.1),(.94,.086,.44),(.99,.22,.62),(1,.32,.89),
                   (.98,.38,.92),(.99,.56,.98),(.96,.66,.87),(.987,.73,.86),
                   (1,.81,.79),(.958,.90,.74),(.86,.966,.48),(.71,.996,.3),(.42,1.008,.34),(0,1.015)]
        o = turn('红烧五花', (0,0,0), section, meat, 52, shape=corner, bands=(fat,{3,4,6,7}))
        o.data.materials.append(skin)
        for face in o.data.polygons:
            if face.index >= 52*8:
                face.material_index = 2
        o.parent = parent
        for _ in range(4):
            point = (x+rng.uniform(-.77,.77), y+rng.uniform(-.68,.68), base+1.02*h)
            grain(specks, seed, point, rng.random()*pi, rng.uniform(.54,.8))
    specks.build('芝麻',parent)


def greens(parent):
    leaf = material('菜叶',(.104,.133,.106),.32)
    stem = material('菜梗',(.477,.511,.41),.35)
    c = Carving()
    for n, (x,y,a,w) in enumerate(((4.14,-3.58,.21,1.26),(5.26,-2.9,-.19,1.28),
                                    (4.81,-2.27,-.41,1.37))):
        for rib in (False,True):
            pts = []
            faces = []
            for j in range(24):
                t = j/23
                width = w*(.35+.84*t)*(.25+.75*sin(pi*t)**.35)
                if rib:
                    width = .41*(1-t**.72)+.034
                for k in range(9):
                    q = (k-4)/4
                    u = width*q + .32*sin(6*t+n)
                    v = t*7.42
                    z = 4.65+.24*n+1.25*sin(2.3*t)+.32*q*q+.26*sin(17*t+n)*q*q
                    if rib:
                        z += .12+.42*(1-t)*(1-q*q)
                    pts.append((x+u*cos(a)-v*sin(a), y+u*sin(a)+v*cos(a), z))
                    if k and j:
                        i = j*9+k
                        faces.append((i-10,i-9,i,i-1))
            c.add(stem if rib else leaf,pts,faces)
    c.build('小青菜',parent)
    # 葱圈，薄而有卷边。
    for i,(x,y,z) in enumerate(((-1.8,0,7.54),(-.91,-.64,7.57),(1.7,0,7.36),
                                 (.15,3.61,7.23),(-4.9,.67,6.82),(-1.63,-3.47,6.8))):
        r = .399 if i%2 else .323
        pts = [((r+k)*cos(a*tau/30), (r+k)*.76*sin(a*tau/30), h)
               for k,h in ((0,-.096),(0,.096),(.109,.096),(.109,-.096)) for a in range(30)]
        faces = [(s*30+j, s*30+(j+1)%30, (s+1)%4*30+(j+1)%30, (s+1)%4*30+j)
                 for s in range(4) for j in range(30)]
        o = mesh('葱圈',parent,pts,faces,[leaf])
        o.location = x,y,z
        o.rotation_euler = (.29*cos(i*33),.15*sin(i),i)


def vapor():
    # 薄的渐隐蒸汽，边和头尾透明。独立于碗的飞行，不随瓷器硬转。
    m = material('汽', (.89,.87,.832), .68, .67)
    bs = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    attr = m.node_tree.nodes.new('ShaderNodeAttribute')
    attr.attribute_name = 'veil'
    m.node_tree.links.new(attr.outputs['Fac'], bs.inputs['Alpha'])
    for i in range(4):
        pts, faces, alpha = [], [], []
        for row in range(42):
            t = row/41
            x = .26*sin(t*9+2*i) + .84*t*sin(t*7+i)
            for j in range(9):
                q = (j-4)/4
                pts.append((x+q*(.29+1.24*t), 0., 8.2*t))
                alpha.append(.109*(1-q*q)**2*sin(pi*t)**1.6)
                if row and j:
                    k = row*9+j
                    faces.append((k-10,k-9,k,k-1))
        o = mesh('氤氲', None, pts, faces, [m])
        weights = o.data.attributes.new('veil','FLOAT','POINT')
        weights.data.foreach_set('value',alpha)
        o.visible_shadow = False
        yield o


def bind():
    rng = Random(280)
    ceramics = empty('食器')
    bowl(ceramics)
    rice(ceramics,rng)
    pork(ceramics,rng)
    greens(ceramics)
    # 上盖的封印留成纸里的压花，腾碗时才看得见。脚圈 4.0..4.38 实落在同一圈平面。
    silver = material('嵌银',(.72,.667,.541),.39,.58)
    support = turn('托圈',(0,0,0), [(0,-.179), (4.99,-.179), (5.31,-.143),
                   (5.29,-.074), (5.13,-.059), (5.01,-.043), (4.67,0), (3.74,0),
                   (3.68,-.04), (3.56,-.045), (3.42,-.048), (0,-.048)],
                   material('压花',(.094,.109,.131),.63), 96, bands=(silver,{4,8}))
    support.name = '托圈'
    relief = imprint(silver,.015).build('月痕',support)
    relief.location.z = -.048
    relief.scale = (1.42,1.42,1)
    steam = list(vapor())

    def animate(f):
        dish = meal(f)
        ceramics.location = dish.xyz
        ceramics.scale = (dish.size,)*3
        ceramics.rotation_euler = (dish.tilt*.5, dish.tilt, dish.turn)
        support.location.z = bed(f)+.24
        support.scale = (dish.size,)*3
        for obj in (ceramics,support):
            obj.keyframe_insert('location',frame=f+1)
            obj.keyframe_insert('scale',frame=f+1)
        ceramics.keyframe_insert('rotation_euler',frame=f+1)
        for i, o in enumerate(steam):
            t = max(0., (f-214-i*5)/66)
            o.location = (-3.62+i*2.02+.63*sin(4*t+i), 1.2*sin(i*8.), dish.xyz[2]+6.24+.8*t)
            o.rotation_euler = (0, .15*sin(7*t+i), .2*cos(i))
            size = ramp(t, 0, .43)*(.9+.26*cos(5*t+i))
            o.scale = (size,size,size)
            for key in ('location','rotation_euler','scale'):
                o.keyframe_insert(key,frame=f+1)
    return animate
