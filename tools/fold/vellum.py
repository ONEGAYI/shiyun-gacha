"""折夜成席 · 纸雕层。与 V28 的 paper.bind() 同机位、同铰链、同拍点。"""
from math import atan2, cos, hypot, pi, sin
from random import Random

import numpy as np

from tools.fold import score
from tools.fold.clay import ellipse, turn
from tools.fold.vellum_quay import ripples, village
from tools.fold.vellum_stock import Cut, Inks


# 03 里每道山带的上下刀线，按原画上的列 (x, 上, 下) 定位。避开中间的印蜡。
BANDS = (
    [(200,724,725),(218,711,725),(245,700,723),(257,694,719),(270,683,713),
     (284,673,701),(300,669,693),(317,666,691),(334,657,683),(350,639,670),
     (362,627,655),(376,615,642),(388,608,632),(404,605,620),(421,598,613),
     (434,589,606),(451,581,596)],
    [(511,889,906),(525,874,900),(547,851,884),(558,841,877),(577,835,873),
     (596,824,862),(609,814,848),(623,796,840),(635,782,837),(649,774,831),
     (665,772,822),(683,771,812),(710,774,811),(730,767,809),(750,759,802),
     (769,757,788),(784,751,775),(801,742,753),(814,733,737)],
    [(167,796,797),(194,797,809),(219,797,826),(232,798,837),(245,804,846),
     (258,814,851),(271,819,855),(285,820,858),(308,821,862),(335,819,861),
     (349,822,868),(362,832,876),(375,843,889),(389,852,900),(404,861,905),
     (414,871,909),(428,889,919),(446,902,931),(461,912,938),(479,929,948),
     (495,941,951)],
    [(462,540,544),(479,548,568),(492,554,585),(505,564,592),(520,574,603),
     (535,581,612),(555,585,614),(579,599,617),(596,604,624),(617,608,641),
     (636,616,652),(650,622,654),(667,638,657),(687,643,672),(701,650,677),
     (718,655,681),(738,675,685),(752,687,689)],
)
WALL = (
    [(78,854,885),(104,879,903),(130,888,917),(156,903,939),(182,919,944),
     (195,921,947),(221,920,963),(234,925,974),(247,936,990),(260,952,1007),
     (273,970,1018),(286,988,1027),(312,1017,1047),(325,1026,1052),(351,1035,1065),
     (377,1050,1073),(403,1056,1092),(416,1064,1102),(442,1084,1112),(468,1090,1119),
     (494,1112,1129),(507,1122,1138)],
    [(540,1117,1160),(559,1104,1150),(585,1076,1124),(598,1070,1107),(624,1051,1091),
     (650,1037,1064),(676,1009,1042),(702,971,1017),(715,951,990),(731,930,965),(751,904,941),
     (773,894,928),(794,886,919),(818,864,893),(844,842,872),(864,820,850)],
)


def unfold(corners, height):
    """用 03 的四个纸角把刀线解回本页纸坐标，不将窗、桌或月印投上去。"""
    a, b = [], []
    for (u,v),(x,y) in zip(corners, ((-9.84,0),(9.84,0),(9.84,height),(-9.84,height))):
        a += [[u,v,1,0,0,0,-u*x,-v*x], [0,0,0,u,v,1,-u*y,-v*y]]
        b += [x,y]
    return np.array([*np.linalg.solve(a,b),1.]).reshape(3,3)


def blade(c, m, x, y, length, rise, z):
    factor = .067/hypot(length,rise)
    path = [(x,y),(x+length*.35-factor*rise,y+rise*.35+factor*length),(x+length,y+rise),
            (x+length*.59+factor*rise,y+rise*.59-factor*length)]
    c.stamp(m, path, z, .006 if z>0 else -.006)


def verso(c, m, i, lid, h):
    a,b,d,e = (447,507),(50,738),(525,1019),(887,697)
    if lid:
        corners = ((b,a,e,d),(e,d,b,a),(d,b,a,e),(a,e,d,b))[i]
        warp, band = unfold(corners,19.68), BANDS[i]
    else:
        corners = ((869,887),(528,1227),d,e) if i%2 else ((516,1227),(79,947),b,d)
        warp, band = unfold(corners,h), WALL[i%2]

    def page(x, y, shift=0.):
        u,v,w = warp @ (x,y,1.)
        t = min(h-.25, max(.22, v/w + shift))
        width = (9.61-t if lid else 9.62)
        return max(-width,min(width,u/w)), t

    high = [(x,y) for x,y,_ in band]
    low = [(x,y) for x,_,y in band[::-1]]
    path = high + low
    # 侧逆光下仍要看出两重山。背衬与亮面是分离的纸片，暗面从后面探出。
    shadow = [page(x,y,.48+.32*sin(n*.93+i)) for n,(x,y) in enumerate(path)]
    c.stamp(m.smoke, shadow, -.060, -.005, edge=m.cut)
    xy = [page(x,y) for x,y in path]
    c.stamp(m.band if lid else m.flank, xy, -.061, -.010, print_xy=path, edge=m.cut)
    c.line(m.blush, xy[:len(high)], .026, -.071, -.005)
    if lid:
        for x,y,w in ((-3.8,4.86,1.81),(-3.1,5.23,1.34),(1.45,5.92,2.47),(1.96,5.51,1.23)):
            blade(c, m.cloud, x,y,w,.34,-.072)
    else:
        blade(c,m.cloud,-7.5,h*.76,2.4,.51,-.071)
        blade(c,m.cloud,2.1,h*.69,2.7,.63,-.071)


def recto(c, m, i, lid, h):
    rng = Random(140+2*i+lid)
    if i == 3:
        for _ in range(27 if lid else 34):
            y = rng.uniform(.38,h-.66)
            w = 9.42-y if lid else 9.44
            r = rng.uniform(.022,.048)
            c.stamp(m.lights if r>.031 else m.wire, ellipse(rng.uniform(-w,w),y,r,r,7),
                    .061, .015)
        if not lid:
            blade(c,m.cloud,-6.17,.32,4.32,.13,.062)
            blade(c,m.cloud,3.33,.42,4.58,.17,.062)
    elif i < 2:
        orient = 1 if i==0 else -1
        top, near, shade = [], [], []
        for j in range(65):
            y = .111 + (h-.13)*j/64
            u = (y + (score.page(i,0).height if lid else 0)) * (1 if i==0 else -1)
            x = .38*sin(u*1.61) + .19*sin(u*3.46) + .088*cos(7*u)
            top.append((orient*(x+.85),y))
            near.append((orient*(x-.62+.11*sin(u*2)),y))
            shade.append((orient*(x-1.06+.16*cos(u*2)),y))
        c.stamp(m.smoke, top + shade[::-1], .060, .006, edge=m.cut)
        c.stamp(m.hills[0], top + near[::-1], .066, .006, edge=m.cut)
        c.line(m.blush, top, .026, .072, .005)
        for j in range(6):
            c.stamp(m.lights, ellipse(orient*2.40,h*(j+.5)/6,.142,.10,16), .061, .015)
        for x,y,w in ((-4.7,.26,2.56),(-5.3,.42,1.6),(-5.69,.67,.95)):
            blade(c,m.cloud,orient*x,h*y,.23*orient,w,.061)


def strands(c, m, i, lid, h):
    """裱浆时夹住的少量长纤维。两头散尖，暗面没有规整的花边。"""
    rng = Random(518+2*i+lid)
    for j in range(13 if lid else 24):
        y = rng.uniform(1.1,h-1.1)
        w = 8.74-y*.96 if lid and i>=2 else 8.74
        x = rng.uniform(-w,w)
        z = -.063 if j%2 else .063
        a = rng.uniform(-1.2,.7)
        dx,dy = cos(a),sin(a)
        n = rng.randrange(4,13)
        path = []
        for k in range(n):
            dist = (k-n/2)*.117
            bias = .041*sin(.93*k+j) + .028*rng.random()
            path.append((x+dx*dist-dy*bias,y+dy*dist+dx*bias))
        width = rng.uniform(.009,.022)
        cut = path + [(u-dy*width*sin(pi*k/(n-1)),v+dx*width*sin(pi*k/(n-1)))
                      for k,(u,v) in reversed(list(enumerate(path))[1:-1])]
        c.stamp(m.husk,cut,z,z*.065)


def edge(c, m, poly, front):
    sign = 1 if front else -1
    y0 = sum(y for _,y in poly)/4
    line = [(x*.995, y+.008*(y0-y)) for x,y in poly]
    for j,pt in enumerate(line):
        if front and j%2:
            continue
        c.line(m.ochre if front else m.wire, [pt,line[j-1]], .038, sign*.060, sign*.013)


def leaf(bottom, m, i, lid):
    p = score.page(i,0)
    poly = p.outline(lid)
    c = Cut()
    top = m.sky if i==3 else (m.lining if i==2 else m.river)
    if i == 2 and not lid:
        c.stamp(m.front, poly, -.059,.119, edge=m.ochre,
                print_xy=[(811,1147),(185,1188),(186,1465),(871,1418)])
    else:
        c.stamp(top, poly, -.059,.119, edge=m.ochre)
    c.stamp(m.indigo if lid else m.wall, poly, -.059,-.001, edge=m.ochre)
    if not lid:
        # 纸芯收边。合匣时内侧垫条挡住透缝中的江面碎光。
        for x in (-9.915,9.835):
            c.box(m.smoke,x,.10,.08,p.height-.2,.048,.031)
    strands(c,m,i,lid,poly[2][1])
    verso(c, m, i, lid, poly[2][1])
    recto(c, m, i, lid, poly[2][1])
    for side in (False,True):
        edge(c,m,poly,side)
    page = c.build(('页' if lid else '壁')+str(i), bottom)
    dx,dy = p.direction
    page.rotation_euler.z = atan2(-dx, dy)
    hinge = turn('折痕',(-9.84,0,0),[(0,0),(.085,0),(.085,19.68),(0,19.68)],
                 m.lining,32)
    hinge.data.materials.append(m.ochre)
    for face in hinge.data.polygons:
        if face.index%32 in (0,15,16,31):
            face.material_index = 1
    hinge.rotation_euler.y = pi/2
    hinge.parent = page
    return page


def lay_quay(x, y, sections):
    """餐笺按抬碗时的视线铺开。同一组纸片各收各的，拱洞和塔檐不能一并压扁。"""
    hills, gate, towers, walls, bridge = sections
    az = score.camera(221).az

    def press(part, across, deep):
        x[part] = across*cos(az) - deep*sin(az)
        y[part] = across*sin(az) + deep*cos(az)

    # 山色不动；桥下的灯仍留在拱中。桥脚拉开到承力圈外，栏杆贴近碗足下沿。
    sky = 4.05 + .60*y[hills] - .236*x[hills]
    y[hills] = sky - .83*np.minimum(sky-4.30,0) - .73*np.maximum(sky-8.60,0)
    press(gate, 1.22*x[gate], 4.20+.34*(y[gate]+.04*x[gate]))
    press(bridge, 1.48*x[bridge], 2.62+1.01*(y[bridge]+.04*x[bridge]))
    # 近塔比远塔略靠外；堤岸向两侧让出窗火。
    press(towers, .83*x[towers] + 3.30*np.sign(x[towers]),
          3.09+.69*(y[towers]+.07*x[towers]))
    press(walls, np.where(x[walls]<0,.74*x[walls]-3.64,.31*x[walls]+5.34),
          3.42+.42*(y[walls]+.07*x[walls]))


def recess(o, sections=None):
    """匣盖遮严才收成餐笺：桥留在远岸，托圈正中露底纸，岸边灯影延长。"""
    o.shape_key_add(name='开卷')
    key = o.shape_key_add(name='餐笺')
    data = np.empty(len(key.data)*3, np.float32)
    key.data.foreach_get('co', data)
    x,y,z = data.reshape(-1,3).T
    if sections is None:
        # 只藏起正中的三列波光，整体沉入纸中，绝不裁断浮光。
        bank = np.abs(x)>2.3
        z[~bank] -= .21
        x[bank] = x[bank]*.76 + np.sign(x[bank])*2.23
        y[:] = (y+9.8)*(1.251 - .011*x) - 9.8
    else:
        lay_quay(x,y,sections)
    key.data.foreach_set('co', data)
    for f,value in ((136,0.),(143,1.)):
        key.value = value
        key.keyframe_insert('value',frame=f+1)


def bind():
    m = Inks()
    c = Cut()
    c.box(m.river,-9.91,-9.91,19.82,19.82,-.06,.12)
    bottom = c.build('匣底', bevel=.022)
    city, sections = village(bottom,m)
    waves = ripples(city,m)
    recess(city,sections)
    for wave in waves:
        recess(wave)
    wings = [(leaf(bottom,m,i,False),leaf(bottom,m,i,True)) for i in range(4)]

    def animate(f):
        bottom.location.z = score.bed(f)
        bottom.keyframe_insert('location',frame=f+1)
        for i,(wall,lid) in enumerate(wings):
            p = score.page(i,f)
            wall.location = p.at(0,0)
            lid.location = p.at(0,0,lid=True)
            wall.rotation_euler.x = p.angle
            lid.rotation_euler.x = p.angle+p.fold
            lid.keyframe_insert('location',frame=f+1)
            for o in (wall,lid):
                o.keyframe_insert('rotation_euler',index=0,frame=f+1)
        city.scale.z = 1-.91*score.ramp(f,67,126)
        city.keyframe_insert('scale',index=2,frame=f+1)
        for j,layer in enumerate(waves):
            layer.location.x = .157*sin(j*6.56+.128*f) + .084*cos(j*2.3+.25*f)
            layer.keyframe_insert('location',index=0,frame=f+1)
    return animate
