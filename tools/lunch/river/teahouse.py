"""水榭。厘米制、定景；一扇临水长窗正对后院的一轮月洞。"""
from math import cos, sin, pi, tau, sqrt
from random import Random


# 木作顺纹分料。色值为 sRGB，后三项为顺纹缩放（每厘米）。
_FINISH = {
    "beam": ("391b15", "9c542b", .34, (.022, .4, .37)),
    "post": ("311916", "864329", .36, (.44, .35, .019)),
    "board": ("653422", "bf814c", .43, (.38, .018, .41)),
    "rose": ("5b2314", "b6602e", .32, (.23, .34, .017)),
    "dark": ("1f1411", "542b22", .39, (.22, .24, .05)),
    "elm": ("97491f", "df9859", .38, (.03, .38, .32)),
    "plaster": ("c9b897", "fffae6", .85, (.048,) * 3),
    "chalk": ("cad4cb", "fff8dc", .84, (.023,) * 3),
    "tile": ("192731", "52636c", .44, (.07,) * 3),
    "ridge": ("293443", "71848c", .47, (.09,) * 3),
    "stone": ("414a48", "a19880", .74, (.046,) * 3),
    "slate": ("2b4042", "7c8077", .72, (.08,) * 3),
    "wet": ("142827", "465a48", .35, (.063,) * 3),
    "brass": ("996125", "ffe3a4", .29, (.8,) * 3),
    "silk": ("ba3e16", "ff9c2f", .55, (1.5,) * 3),
    "red": ("741919", "bf301a", .40, (.44,) * 3),
    "milk": ("e4c58f", "f9e8bd", .74, (.08,) * 3),
    "ware": ("aed5d2", "edfff9", .19, (.35,) * 3),
    "jade": ("307876", "97cfb7", .21, (.14,) * 3),
    "clay": ("622c20", "ac5130", .49, (.32,) * 3),
    "cobalt": ("0e2847", "175682", .23, (.7,) * 3),
    "willow": ("567722", "bed948", .56, (.05,) * 3),
    "moss": ("1a4928", "6b9b3a", .64, (.025,) * 3),
    "sprout": ("367536", "d3df6a", .58, (.04,) * 3),
    "bark": ("332822", "716046", .78, (.16, .2, .045)),
    "water": ("094a4e", "53a79b", .105, (.012, .032, .01)),
}


def _linear(rgb):
    def decode(v):
        return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4
    return (*[decode(n / 255) for n in bytes.fromhex(rgb)], 1.)


def _material(name):
    import bpy
    lo, hi, roughness, grain = _FINISH[name]
    mat = bpy.data.materials.new("Pavilion." + name)
    mat.diffuse_color = _linear(hi)
    mat.use_nodes = True
    nodes, link = mat.node_tree.nodes, mat.node_tree.links.new
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = roughness
    tex = nodes.new("ShaderNodeTexCoord").outputs["Object"]

    def fibres(scale, detail, drift=False):
        stretch = nodes.new("ShaderNodeVectorMath")
        stretch.operation = 'MULTIPLY'
        link(tex, stretch.inputs[0])
        stretch.inputs[1].default_value = scale
        noise = nodes.new("ShaderNodeTexNoise")
        link(stretch.outputs[0], noise.inputs["Vector"])
        noise.inputs["Scale"].default_value = 1.
        noise.inputs["Detail"].default_value = detail
        if drift:
            clock = nodes.new("ShaderNodeValue")
            clock.name = "RiverClock"
            for f in (0, 600):
                clock.outputs[0].default_value = f / 60
                clock.outputs[0].keyframe_insert(data_path="default_value", frame=f)
            speed = nodes.new("ShaderNodeMath")
            speed.operation = 'MULTIPLY'
            link(clock.outputs[0], speed.inputs[0])
            speed.inputs[1].default_value = .42
            noise.noise_dimensions = '4D'
            link(speed.outputs[0], noise.inputs["W"])
        return noise.outputs["Fac"]

    tone = fibres(grain, 3.)
    ramp = nodes.new("ShaderNodeValToRGB")
    for stop, rgb, pos in zip(ramp.color_ramp.elements, (lo, hi), (.22, .81)):
        stop.color, stop.position = _linear(rgb), pos
    link(tone, ramp.inputs[0])
    link(ramp.outputs[0], bsdf.inputs["Base Color"])
    strength, depth = .20, .036
    if name == "brass":
        bsdf.inputs["Metallic"].default_value = .82
    if name in ("silk", "milk"):
        link(ramp.outputs[0], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = .52 if name == "silk" else .26
    if name == "water":
        # 透明水体在此尺度下会露出世界底色，用青绿漫返与掠射反光表现水深。
        bsdf.inputs["IOR"].default_value = 1.34
        bsdf.inputs["Metallic"].default_value = .19
        tone, strength, depth = fibres((.056, .23, .05), 2., True), .65, .83
    elif name in ("plaster", "chalk", "stone", "slate", "wet", "tile", "ridge"):
        tone, strength, depth = fibres((.84,) * 3, 3.), .28, .12
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = depth
    link(tone, bump.inputs["Height"])
    link(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _unit(v):
    n = sqrt(sum(x*x for x in v))
    return tuple(x/n for x in v)


def _cross(a, b):
    x, y, z = a
    X, Y, Z = b
    return y*Z-z*Y, z*X-x*Z, x*Y-y*X


def _circle(n):
    return [(cos(tau*i/n), sin(tau*i/n)) for i in range(n)]


class _Mesh:
    """分区批合，顶点直接落在世界空间；不需逐物体修改器或应用变换。"""
    def __init__(self, name):
        self.name = name
        self.verts = []
        self.faces = []
        self.finishes = []
        self.smooth = []

    def add(self, material, verts, faces, smooth=False):
        offset = len(self.verts)
        self.verts.extend(verts)
        for f in faces:
            self.faces.append(tuple(i+offset for i in f))
            self.finishes.append(material)
            self.smooth.append(smooth)

    def grid(self, material, rows, solid=False, smooth=True):
        n, last = len(rows[0]), (len(rows)-1)*len(rows[0])
        faces = []
        for start in range(0, last, n):
            for i in range(n if solid else n-1):
                a, b = start+i, start+(i+1) % n
                faces.append((a, b, b+n, a+n))
        self.add(material, (p for row in rows for p in row), faces, smooth)
        if solid:
            start = len(self.verts) - last - n
            self.faces.extend((tuple(range(start+n-1, start-1, -1)),
                               tuple(range(start+last, start+last+n))))
            self.finishes.extend([material]*2)
            self.smooth.extend([False]*2)

    def box(self, mat, x, y, z, w, d, h, bevel=0):
        """近处木石十二棱倒角，远处仅六面。"""
        a, b, c = w/2, d/2, h/2
        q = min(bevel, a*.85, b*.85, c*.85)
        if not q:
            ring = [(-a,-b), (a,-b), (a,b), (-a,b)]
            self.grid(mat, [[(x+i,y+j,z+k) for i,j in ring] for k in (-c,c)], True, False)
            return
        body = [(-a+q,-b), (a-q,-b), (a,-b+q), (a,b-q),
                (a-q,b), (-a+q,b), (-a,b-q), (-a,-b+q)]
        edge = [(-a+q,-b+q), (a-q,-b+q), (a-q,b-q), (-a+q,b-q)]
        rows = [(edge,-c), (body,-c+q), (body,c-q), (edge,c)]
        fs = [(3,2,1,0), (20,21,22,23)]
        for i in range(4):
            a, b, j = 4+2*i, 4+(2*i+2)%8, (i+1)%4
            fs.extend([(a,a+1,a+9,a+8), (a+1,b,b+8,a+9),
                       (i,j,a+1,a), (j,b,a+1), (a+8,a+9,20+j,20+i), (a+9,b+8,20+j)])
        self.add(mat, [(x+i,y+j,z+k) for ring,k in rows for i,j in ring], fs)

    def turn(self, mat, x, y, z, profile, n=20):
        circle = _circle(n)
        self.grid(mat, [[(x+r*a,y+r*b,z+h) for a,b in circle] for h,r in profile], True)

    def pipe(self, mat, path, radii, n=8):
        """沿折线搬运截面，给挑檐瓦垄、树枝及茶壶曲柄用。"""
        rows, circle = [], _circle(n)
        for i, p in enumerate(path):
            a, b = path[max(0,i-1)], path[min(len(path)-1,i+1)]
            axis = _unit(tuple(t-s for s,t in zip(a,b)))
            if i == 0:
                normal = (0,0,1) if abs(axis[2]) < .91 else (1,0,0)
            u = _unit(_cross(normal, axis))
            normal = _cross(axis, u)
            r = radii[i] if isinstance(radii, (tuple, list)) else radii
            rows.append([tuple(t+r*(s*h+c*k) for t,h,k in zip(p,u,normal)) for s,c in circle])
        self.grid(mat, rows, True)

    def place(self, x, y, yaw):
        c, s = cos(yaw), sin(yaw)
        self.verts = [(x+c*u-s*v, y+s*u+c*v, z) for u,v,z in self.verts]
        return self

    def link(self, materials):
        import bpy
        data = bpy.data.meshes.new("Tea." + self.name)
        data.from_pydata(self.verts, [], self.faces)
        ids = {}
        for key in dict.fromkeys(self.finishes):
            if key not in materials:
                materials[key] = _material(key)
            ids[key] = len(data.materials)
            data.materials.append(materials[key])
        data.polygons.foreach_set("material_index", [ids[k] for k in self.finishes])
        data.polygons.foreach_set("use_smooth", self.smooth)
        data.update()
        obj = bpy.data.objects.new(data.name, data)
        bpy.context.scene.collection.objects.link(obj)
        return obj


def _frame(m, x, y, z, width, depth, height, trim, wood="post", beam="beam", bevel=.2):
    for side in (-1, 1):
        m.box(wood, x+side*(width-trim)/2, y, z, trim, depth, height, bevel)
        m.box(beam, x, y, z+side*(height-trim)/2, width-2*trim, depth, trim, bevel)


def _lattice(m, x, y, z, w, h):
    """步步锦：两叠攒边，心格长短错接，不糊玻璃。"""
    _frame(m, x,y,z,w,5.4,h,3.4, "rose", "beam", .35)
    _frame(m, x,y,z,w-6.8,3.8,h-6.8,1.1, "elm", "elm", .14)
    w, h = w-9, h-9
    for sign in (-1,1):
        for f in (.5, 1.):
            m.box("rose", x+sign*w*.245*f*2, y,z,1.12,2.6,h,.13)
        for k in (.5,1.5):
            m.box("beam", x,y,z+sign*(h/2-k*w*.245),w,2.7,1.32,.16)
        m.box("beam", x,y,z+sign*(h/2-2.5*w*.245),w*.49,2.8,1.36,.13)
        m.box("rose", x,y,z+sign*(h/2-.75*w*.245),1.24,2.6,w*.245*1.5,.1)
        m.box("brass", x,y-1.52,z+sign*(h/2-1.5*w*.245),1.48,.35,1.56,.09)


def _window():
    m = _Mesh("Window")
    for x in (-174, 174):
        m.turn("post", x, -78, -76, [(0,9), (11,9), (14,8.5), (218,8.1)], 24)
        m.turn("stone", x, -78, -76, [(0,11), (4,11), (8,9), (12,9), (13,10)], 16)
        for z in (-5, 116, 122):
            m.turn("brass", x,-78,z, [(0,8.58), (1.3,8.58)], 24)
    # 修长的窗台自成近景，板心在栏楣后退两寸。
    m.box("dark", 0,-76,-41,334,7,69)
    for x in (-124.5,-41.5,41.5,124.5):
        m.box("post", x,-80,-38,78,2,58,.5)
        _frame(m,x,-82,-38,77,4.3,57,4,"rose","beam",.52)
        _frame(m,x,-81.5,-38,65,1.7,45,1.4,"elm","elm")
        _frame(m,x,-81.5,-38,56,1.9,36,1.2)
        for side in (-1,1):
            for sign in (-1,1):
                m.box("beam",x+side*29,-82.7,-38+sign*16,6,1,2,.2)
                m.box("post",x+side*26,-82.7,-38+sign*19,2,1,6,.2)
    for x in (-83,0,83):
        m.box("post",x,-82,-38,7,9,63,.7)
    for z,d,h,key in ((-70,17,11,"beam"),(-8,16,8,"beam"),(-4,21,2,"elm"),(-1,25,5,"beam"),
                      (126,16,10,"beam"),(132,22,4,"dark")):
        m.box(key,0,-78,z,336,d,h,.52)
    for s in (-1,1):
        m.box("post",72*s,-78,61,9,14,120,.58)
        m.box("elm",67.3*s,-82,61,1.2,4,120,.2)
        for x in (99,143):
            _lattice(m,s*x,-78,61.2,44,119.7)
    return m


def _roof(m, x, y, z, width, depth, close=False):
    # 弯椽由檐口徐徐加陡，角部起翘。共用同一截面放瓦、滴水和承椽。
    count = round(width/(11 if close else 21))
    height = depth*(.187 if close else .224)

    def point(u, v, up=0):
        bend = abs(u*2)**5*(.32+.68*abs(v)**2)
        return (x+width*u, y+depth*.5*v,
                z+height*(1-abs(v))*(1-.4*abs(v))+width*.05*bend+up)

    sections = range(-6,7) if close else range(-3,4)
    vs = [i/max(sections) for i in sections]
    us = [i/count-.5 for i in range(count+1)]
    m.grid("tile", [[point(u,v) for u in us] + [point(u,v,-6) for u in reversed(us)]
                    for v in vs], True, False)
    for i,u in enumerate(us):
        r = 3.2 if close else 4.5
        m.pipe("ridge" if i%4 else "tile", [point(u,v,1.2) for v in vs], r, 8 if close else 5)
        if close:
            X, Y, Z = point(u,-1)
            m.pipe("ridge",[(X,Y-2,Z),(X,Y+1,Z)],4,12)
            m.pipe("tile",[(X,Y-2.4,Z),(X,Y-2,Z)],3.1,12)
            m.pipe("ridge",[(X,Y-2.8,Z),(X,Y-2,Z)],1.43)
            if i < count:
                m.pipe("beam",[point(u+.5/count,v,-7.1) for v in vs],3.45,8)
                tip = point(u+.5/count,-1,-7.1)
                m.pipe("elm",[(tip[0],tip[1]-1,tip[2]),tip],2.7)
    for v in (-.94,.94):
        m.pipe("beam", [point(u,v,-11) for u in us], 5)
    m.pipe("ridge", [point(u,0,5) for u in us], 8, 10)
    for sign in (-1,1):
        m.pipe("tile", [point(sign*.5,v,3) for v in vs], 6)
        m.pipe("tile", [point(sign*u,0,d) for u,d in ((.46,5),(.5,8),(.515,16),(.52,25))],
               (9,8,6,2))
        # 山墙沿弯椽收头。近景薄墙内保留梁架进深，远岸房屋在屋面下封山。
        if close:
            X = x+sign*175
            wall = []
            for v in [-.73, *vs[2:-2], .73]:
                _, Y, Z = point(175/width, v, -3)
                wall.append([(X-5,Y,Z), (X+5,Y,Z), (X+5,Y,z), (X-5,Y,z)])
            m.grid("plaster", wall, True, False)
            m.box("beam",x,y+sign*172,z+7,348,15,20,.42)
    if not close:
        m.grid("dark", [[(x+d,y+v*depth/2,h) for d,h in
                         ((27-width/2,point(0,v,-3)[2]), (width/2-27,point(0,v,-3)[2]),
                          (width/2-27,z-11), (27-width/2,z-11))]
                        for v in (-.8,-.666,-.333,0,.333,.666,.8)], True, False)


def _eaves():
    m = _Mesh("Eaves")
    _roof(m,0,94,157,492,478,True)
    for y in (-78, 94, 262):
        m.box("beam",0,y,147,385,19,25,.9)
    m.box("beam",0,-113,149,369,14,12,.6)
    m.box("beam",0,94,232,364,15,17,.72)
    for x in (-175,0,175):
        m.box("post",x,94,192,16,15,67,.72)
    for x in (-175,175):
        m.box("board",x,94,149,21,432,19,1.)
        m.box("board",x,94,164,14,383,14,.65)
        for y in (-78,94,262):
            m.box("beam",x,y,139,45,23,9,.6)
            m.box("elm",x,y,144,31,26,3,.35)
    return m


def _lantern(m, x, y, top, scale):
    """竹骨绢灯，短穗。"""
    def lathe(mat, profile, n=20):
        m.turn(mat,x,y,top,[(h*scale,r*scale) for h,r in profile],n)
    lathe("dark",[(-13, .75),(0,.75)],8)
    lathe("brass",[(-14,7), (-11,7),(-10,3)])
    lathe("silk",[(-49,6),(-47,10),(-41,14),(-33,15),(-25,14.6),(-18,12),(-13,6)])
    for h,r in ((-45,12),(-40,14.45),(-35,15.16),(-30,15.1),(-25,14.89),(-20,13.1)):
        lathe("red",[(h-.23,r), (h+.23,r)])
    lathe("dark",[(-51,7),(-48,7)])
    lathe("brass",[(-55,2),(-52,2.6),(-51,6.8)])
    lathe("red",[(-70,1.75),(-57,1),(-55,2)],10)


def _house():
    m = _Mesh("Floor")
    m.box("dark",0,94,-83,368,362,7,.5)
    for i in range(-9,10):
        m.box("board",19*i,94,-78,18.94,352,4,.16)
    m.box("beam",0,-87,-81,368,14,10,.72)
    yield m

    m = _Mesh("Quay")
    rng = Random(772)
    for row in range(4):
        z = -130+12.2*row
        x = -189
        while x < 189:
            w = min(rng.uniform(38,63),189-x)
            m.box("wet" if row < 2 else rng.choice(("slate","stone")),x+w/2,
                  -84+rng.uniform(-.6,.6),z,w-.16,22,12.18,.67)
            x += w
        for i in range(7):
            m.box("wet" if row < 2 else "slate",-179,-45+51*i,z,20,50.84,12.2,.68)
    m.box("stone",0,-86,-88,383,26,6,.85)
    yield m

    for side in (-1,1):
        # 临水一侧开敞进光，右厢以隔扇截断视线。
        m = _Mesh("OpenSide" if side < 0 else "Screen")
        for x in (-162,0,162):
            m.turn("post",x,0,-76,[(0,8),(13,9),(18,7.5),(216,7.5)])
            m.turn("stone",x,0,-76,[(0,12),(6,12),(11,10),(18,9)])
        m.box("plaster",0,0,-44,336,10,64)
        m.box("beam",0,0,-11,342,14,8,.42)
        m.box("beam",0,0,127,340,16,15,.68)
        for bay in (-81,81):
            for dx in (-54,-18,18,54):
                if side > 0 or bay*side < 0 or abs(dx) > 20:
                    _lattice(m,bay+dx,0,56,36,126)
        if side > 0:
            m.box("milk",0,-4,56,334,1,126)
        yield m.place(side*175,94,side*pi/2)

    m = _Mesh("Trim")
    for x in (-174,174):
        for sign in (-1,1):
            # 梁下撑拱；两侧都能读出进深。
            m.pipe("beam", [(x,-78,93),(x,-78+sign*10,113),(x,-78+sign*22,134)],
                   (5,5,6))
            m.pipe("rose", [(x,-78,109),(x,-78+sign*6,116),(x,-78+sign*19,129)], 3)
        m.pipe("beam",[(x,-79,94),(.91*x,-79,114),(.75*x,-79,128)],5)
    _lantern(m,141,-113,144,.87)
    _lantern(m,-125,94,142,.69)
    yield m


def _moon():
    """白墙与真洞同网格扣出，圆洞内口包木，墙后有一座独立光庭。"""
    m = _Mesh("Hall")
    x, z, r = 39, 43, 71
    # 每行由洞口连至外方框，闭合成厚 16 厘米的圈墙。
    rings = []
    for i in range(97):
        t = i*tau/96
        s, c = sin(t), cos(t)
        k = 91/max(abs(c),abs(s))
        rings.append([(x+u*c,y,z+u*s) for u,y in ((r,257),(k,257),(k,273),(r,273))])
    m.grid("plaster", rings, True, False)
    m.box("plaster",-117,265,43,130,16,182)
    m.box("plaster",156,265,43,52,16,182)
    m.box("post",0,263,-62,362,20,28,.4)
    for x0 in (-171,-53,130,171):
        m.box("post",x0,254,33,10,12,206,.48)
    for radius,depth,thick,key in ((71,265,8,"dark"), (71,256,4.3,"beam"),(76,256,1.15,"elm")):
        m.pipe(key, [(x+radius*cos(i*tau/96),depth,z+radius*sin(i*tau/96))
                     for i in range(97)], thick)
    for h in (-48,130):
        m.box("beam",0,253,h,365,14,9,.58)
    return m


def _ceramics(m, x, y, z, material, tall=False):
    if tall:
        profile = [(0,5),(1,5.3),(3,6),(10,9),(18,8.9),(22,6),(26,3.2),(34,3.3),(36,4.4)]
        m.turn(material,x,y,z,profile)
        for h,r in ((1,5.5),(17,9.1),(19,8.4),(35,4.23)):
            m.turn("cobalt",x,y,z,[(h,r),(h+.68,r)])
    else:
        m.turn(material,x,y,z,[(0,4),(.8,4),(1.3,5.6),(5,7.4),(7,7),(9,5),(9.6,4)])
        m.turn(material,x,y,z,[(9.6,5),(10.4,4.7),(11,1.3),(12,1.4),(12.6,1)])
        m.pipe(material,[(x+4,y,z+3),(x+8,y,z+4),(x+10,y,z+8),(x+13,y,z+10)],
               [3,2,1.3,1.2])
        m.pipe(material,[(x-5,y,z+1.8),(x-9,y,z+2.6),(x-10,y,z+6),
                         (x-8.8,y,z+9),(x-4,y,z+8)], .83)


def _cabinet():
    m = _Mesh("Cabinet")
    for x in (-152,-42):
        for y in (182,222):
            m.box("post",x,y,3,6,7,158,.49)
    for z in (-63,-9,26,62,84):
        m.box("beam",-97,202,z,126,49,4,.56)
        m.box("elm",-97,177,z,121,1,1.4,.14)
    for x in (-123,-71):
        m.box("post",x,186,-36,51.65,4,50,.52)
        _frame(m,x,183,-36,46,2,42,2.1)
        m.pipe("brass", [((x+97)*.23-97,y,-27) for y in (180,186)], 1.56,12)
    for x,z in ((-100,8.5),(-80,44),(-118,73)):
        m.box("post",x,202,z,3.8,43,31 if z < 60 else 18,.35)
    for x,z,mat in ((-127,-7,"clay"),(-73,-7,"jade"),(-125,28,"ware"),(-94,28,"clay")):
        _ceramics(m,x,191,z,mat)
    _ceramics(m,-136,203,86,"ware",True)
    _ceramics(m,-62,208,64,"jade")
    for x,z in ((-92,64),(-108,64),(-64,28),(-51,28)):
        for h in (0,3,6):
            m.turn("ware",x,190,z+h,[(0,2.6),(1,3),(4.5,5.6),(5,5.4)],16)
            m.turn("cobalt",x,190,z+h,[(4,5.4),(4.45,5.6)],16)
    # 方格开架之后仍有留白；右面用一道矮些的隔扇框景。
    for i in range(2):
        _lattice(m,111+39*i,176,21,39,194)
    return m


def _on_branch(path, f):
    """叶柄贴在实际低多边形枝条上，不取与折线有偏差的解析曲线。"""
    s = f*(len(path)-1)
    i = min(int(s),len(path)-2)
    return tuple(a+(s-i)*(b-a) for a,b in zip(path[i],path[i+1]))


def _leaf(m, a, b, width, ang, mat):
    mid = tuple(.53*u+.47*v for u,v in zip(a,b))
    x, y, z = mid
    u, v = width*cos(ang), width*sin(ang)
    m.add(mat, [a,(x+u,y+v,z+.32*width), b,(x-u,y-v,z+.32*width),
                (x+.28*v,y-.28*u,z+width*.86)],
          [(0,1,4),(1,2,4),(2,3,4),(3,0,4)])


def _garden():
    m, rng = _Mesh("Garden"), Random(3321)
    # 从水上侧看，后罩墙退进护岸，留一条可种柳的石埠。顶层有压瓦。
    m.box("stone",72,423,-97,514,304,74)
    m.box("chalk",88,561,61,478,22,242)
    m.box("tile",88,559,183,493,38,11)
    m.box("chalk",-125,414,38,16,281,196)
    m.box("slate",-125,414,-46,21,281,32)
    m.box("tile",-125,416,137,33,289,10)
    for i in range(20):
        y = 279+14.5*i
        m.pipe("ridge",[(-143,y,140),(-125,y,145),(-107,y,140)],3.65)
    for j in range(4):
        for i in range(6):
            m.box("wet" if j == 0 else "slate",-184,296.5+51*i,-121+17.5*j,
                  16,50.73,17.4,.86)
    m.box("stone",-182,424,-62,27,306,6,1.3)
    for i in range(3):
        m.box("slate",-181+21*i,278,-66,21,14,12,.5)
    # 石隙斜竹，保留月洞中央的亮部，便于读清叶子与瓷釉的剪影。
    for x, y, r, h in ((113,396,46,95),(73,380,26,58),(-25,429,45,70),(-77,392,43,111)):
        rings = []
        for k, scale in ((0,.85),(.31,1.),(.79,.82),(1.,.5)):
            rings.append([(x+r*c*scale+rng.uniform(-5,5)+.2*k*r,
                           y+r*s*scale+rng.uniform(-5,5),-65+h*k+rng.uniform(-5,5))
                          for c,s in _circle(9)])
        m.grid("slate", rings, True, False)
    for start in (-93,-71,-46,-27,-18,2,110,125,143,169,186):
        lean = rng.uniform(-53,57)
        depth = rng.uniform(333,514)
        rise = rng.uniform(198,334)
        dia = rng.uniform(1.65,3.6)
        def bamboo(t):
            return start+lean*t**1.5, depth+14*t, -63+rise*t
        for j in range(9):
            a, b = bamboo(j/9), bamboo((j+1)/9)
            size = dia*(1-j*.07)
            m.pipe("moss",[a,b],[size,size*.93])
            m.pipe("sprout",[a,bamboo((j+.042)/9)],size*1.16)
            if j < 2:
                continue
            sign = rng.choice((-1,1))
            x, y, z = a
            d = rng.uniform(25,60)
            tip = (x+sign*d,y-12,z+rng.uniform(17,48))
            branch = [a,(x+sign*d*.5,y-7,z+9),tip]
            m.pipe("moss", branch, [.71,.48,.18],5)
            for i in range(12):
                p = _on_branch(branch,rng.uniform(.22,1.))
                q = (p[0]+sign*rng.uniform(-8,24),p[1]+rng.uniform(-12,12),p[2]+rng.uniform(-28,12))
                _leaf(m,p,q,rng.uniform(1.2,2.6),rng.uniform(-1.5,1.5),
                      rng.choice(("moss","sprout","willow")))
    return m


def _willow(m, x, y, scale, seed):
    rng = Random(seed)
    def p(u,v,w):
        return x+scale*u,y+scale*v,-62+scale*w
    m.pipe("bark",[p(0,0,0),p(-12,-8,87),p(-4,-26,128),p(13,-32,176)],
           [25*scale,18*scale,16*scale,12*scale],10)
    for arm in range(10):
        a = arm*2.4
        dx,dy = rng.uniform(89,169)*cos(a), rng.uniform(56,100)*sin(a)
        h = rng.uniform(234,347)
        root = p(13,-32,172)
        knee = p(dx*.52,-31+dy*.39,h-21)
        tip = p(dx,dy-32,h)
        m.pipe("bark",[root,knee,tip],[10*scale,6*scale,1.7*scale],7)
        # 扇状枝冠接细长垂丝，末端参差，叶簇留间隙露粉墙。
        for branch in range(10):
            t = rng.random()
            start = tuple((1-t)*u+t*v for u,v in zip(knee,tip))
            u,v,w = start
            length = scale*rng.uniform(69,218)
            s = rng.uniform(-1.7,1.7)
            def frond(f):
                return (u+scale*(49*s*f**.6+13*sin(5*f)*s),
                        v+scale*(26*sin(6*f+a+s)*f-29*f**.41),
                        w+scale*27*sin(4*f)-length*f**1.9)
            strand = [frond(j/7) for j in range(8)]
            m.pipe("moss",strand,scale*.98,4)
            shade = rng.choice(("willow","willow","moss","sprout"))
            for i in range(21):
                f = rng.uniform(.05,1.)
                a0 = _on_branch(strand,f)
                b0 = (a0[0]+scale*rng.uniform(-23,23), a0[1]+scale*rng.uniform(-15,15),
                      a0[2]-scale*rng.uniform(12,34))
                _leaf(m,a0,b0,scale*rng.uniform(2.5,6),rng.uniform(-1.12,1.12),shade)


def _village(m, x, y, width, height, wall, storeys, gable):
    depth = 310
    base = -53
    m.box(wall,x,y+depth/2,base+height/2,width,depth,height)
    _roof(m,x,y+depth/2,base+height+11,width+54,depth+77)
    # 马头墙沿山面五阶收头，压以黑瓦。
    if gable:
        for i in range(5):
            h = height+38+31*(2-abs(i-2))
            edge = x+width/2-6
            v = y+depth*(i+.5)/5
            m.box("chalk",edge,v,base+h/2,14,depth/5,h)
            m.box("tile",edge,v,base+h,28,depth/5+9,10)
            m.box("ridge",edge,v,base+h+6,19,depth/5+13,6)
    m.box("slate",x,y-4,base+18,width,10,36)
    bays = round(width/120)
    for i in range(bays):
        x0 = x+width*((i+.5)/bays-.5)
        m.box("post",x0-width/bays/2,y-6,base+height/2,9,17,height)
        for j in range(storeys):
            z = base+height*(j+.49)/storeys
            door = j == 0 and i == 1
            w = .75*width/bays
            h = height/storeys*(.95 if door else .56)
            m.box("dark",x0,y-4,z,w,10,h)
            if not door:
                m.box("milk" if i == 0 and j == 1 else "tile",x0,y-9.4,z,w-8,1,h-9)
            _frame(m,x0,y-12,z,w+7,10,h+7,6,bevel=0)
            for k in range(-2,3):
                m.box("post",x0+k*w/6,y-11,z,3.8,6,h)
            for k in (-.31,.28):
                m.box("beam",x0,y-13,z+k*h,w,6,5)
            m.box("beam",x0,y-14,z-h/2,w+16,18,8)
    if storeys == 2:
        z = base+height*.5
        m.box("beam",x,y-34,z-7,width,74,16)
        for dx in range(10,int(width),29):
            m.box("post",x-width/2+dx,y-65,z+29,5,6,62)
        m.box("beam",x,y-65,z+55,width,8,6)
        m.box("beam",x,y-66,z+16,width,8,6)
        for side in (-1,1):
            _lantern(m,x+side*width*.32,y-28,z-17,1.39)


def _bank():
    m, rng = _Mesh("Bank"), Random(733)
    m.box("stone",-544,1357,-104,2912,505,96)
    for j in range(3):
        for i in range(34):
            m.box(rng.choice(("slate","stone")) if j else "wet",-1956+85*i,
                  1104+rng.uniform(-1,1),-117+j*24,84,37,23.78,1.1)
    for village in ((-1760,1182,413,303,"plaster",1,False),
                    (-1298,1225,467,460,"chalk",2,True),
                    (-842,1244,358,283,"plaster",1,True),
                    (-353,1247,538,447,"plaster",2,False),
                    (132,1214,398,258,"chalk",1,True),
                    (580,1230,449,528,"plaster",2,True)):
        _village(m,*village)
    for i in range(5):
        m.box("slate",-583,988+i*23,-116+13*i,189,24,16,1.62)
    for x in (-689,-485,-291,-243):
        m.turn("bark",x,969,-126,[(0,7),(100,7.5),(101,6)],10)
    # 河道左转，靠镜头这一岸打断横向一字排楼。
    m.box("stone",-1384,453,-92,432,1336,83)
    for y in (-103,71,326,544,721,905):
        m.turn("post",-1168,y,-126,[(0,9),(112,8)],10)
    yield m
    wall = _Mesh("Lane")
    _village(wall,-219,0,413,318,"chalk",1,True)
    _village(wall,245,44,470,451,"plaster",2,False)
    yield wall.place(-1257,515,pi/2)

    willow = _Mesh("Willow")
    _willow(willow,-982,1127,1.24,15)
    _willow(willow,-78,1121,1.1,42)
    _willow(willow,-1182,221,1.39,54)
    _willow(willow,-159,454,.88,72)
    yield willow


def _river():
    m = _Mesh("River")
    def point(x,y):
        z = (.65*sin(.074*y+.7*sin(x*.037)+x*.016)
             + .37*sin(.053*x-.097*y) + .29*sin(.031*y+.014*x)
             + .28*sin(.206*y+.062*x+1.2*cos(x*.071+.031*y)))
        return (x,y,-115+z)
    # 路径下方加密：近水小波的视差由几何负责，远水只调微法线。
    xs = [*range(-1740,-1090,25), *range(-1090,263,11), *range(263,1020,25)]
    ys = [*range(-1400,-1200,20), *range(-1200,-80,7), *range(-80,1330,15)]
    m.grid("water", [[point(x,y) for x in xs] for y in ys])
    return m


def _geometry():
    yield _window()
    yield _eaves()
    yield from _house()
    yield _moon()
    yield _cabinet()
    yield _garden()
    yield from _bank()
    yield _river()


def build():
    """在当前 Blender 场景中创建水榭、河岸和水体，不接管全局摄影、光照或时钟。"""
    materials = {}
    return [part.link(materials) for part in _geometry()]
