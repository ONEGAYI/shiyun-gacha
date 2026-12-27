"""《早雀打滑》窗内。厘米制静景，背窗只用明度，主光和虚焦交给摄影。"""
from math import cos, sin, tau

import bpy


def _clay(name, rgb):
    mat = bpy.data.materials.new("Kitchen." + name)
    mat.diffuse_color = (*rgb, 1)
    mat.roughness = .82
    bsdf = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    bsdf.inputs["Base Color"].default_value = mat.diffuse_color
    bsdf.inputs["Roughness"].default_value = mat.roughness
    return mat


def _mesh(name, at, verts, faces, material):
    data = bpy.data.meshes.new("Kitchen." + name)
    data.from_pydata(verts, [], faces)
    data.materials.append(material)
    obj = bpy.data.objects.new(data.name, data)
    bpy.context.collection.objects.link(obj)
    obj.location = at
    return obj


def _block(name, at, size, material, bevel=.35):
    x, y, z = (d / 2 for d in size)
    vertices = [(a, b, h) for h in (-z, z) for a, b in ((-x, -y), (x, -y), (x, y), (-x, y))]
    faces = [(3, 2, 1, 0), (4, 5, 6, 7)] + [(i, (i+1) % 4, (i+1) % 4 + 4, i+4) for i in range(4)]
    obj = _mesh(name, at, vertices, faces, material)
    edge = obj.modifiers.new("刨圆", "BEVEL")
    edge.width = bevel
    edge.segments = 3
    return obj


def _turn(name, at, section, material, n=48, *, shape=None, bands=None):
    """剖面从底心沿外壁走至顶心，首尾各只用一个极点。bands 按剖面区间换料。"""
    vertices = [(0, 0, section[0][1])]
    faces = []
    for r, z, *detail in section[1:-1]:
        for i in range(n):
            a = tau*i/n
            vertices.append(shape(a, r, z, *detail) if shape else (r*cos(a), r*sin(a), z))
    top = len(vertices)
    cap = section[-1][1]
    vertices.append(shape(0, 0, cap, 0) if shape else (0, 0, cap))
    for row in range(len(section)-1):
        for i in range(n):
            j = (i+1) % n
            lo = 1 + n*(row-1)
            if row == 0:
                faces.append((0, 1+j, 1+i))
            elif row == len(section)-2:
                faces.append((lo+i, lo+j, top))
            else:
                faces.append((lo+i, lo+j, lo+n+j, lo+n+i))
    obj = _mesh(name, at, vertices, faces, material)
    if bands:
        obj.data.materials.append(bands[0])
    for face in obj.data.polygons:
        face.use_smooth = True
        if bands and face.index // n in bands[1]:
            face.material_index = 1
    return obj


def _bao(x, y, scale, height, pleats, phase, dough):
    # 从平底到束口再内翻；第三列是向内压褶的深度，气鼓的下腹不刻纹。
    section = [
        (0, 0), (2.23, 0, 0), (2.56, .02, 0), (2.88, .10, 0), (3.28, .28, 0),
        (3.65, .57, 0), (4.00, 1.04, 0), (4.24, 1.63, 0), (4.36, 2.27, .01),
        (4.39, 2.85, .018), (4.36, 3.46, .05), (4.25, 4.06, .11),
        (4.04, 4.67, .23), (3.72, 5.24, .40), (3.30, 5.72, .52),
        (2.81, 6.08, .55), (2.36, 6.37, .51), (1.97, 6.61, .45),
        (1.73, 6.86, .38), (1.57, 7.08, .32), (1.38, 7.26, .28),
        (1.14, 7.39, .22), (.90, 7.44, .17), (.65, 7.41, .12),
        (.51, 7.28, .085), (.41, 7.06, .06), (.30, 6.94, .03), (.18, 6.90, .01), (0, 6.89),
    ]

    def pinch(u, radius, z, depth):
        # 手指沿同一方向赶面。每道褶一边陡一边缓，越近收口，褶越偏向压低顶面。
        t = z / 7.44
        a = u + phase + .05*sin(3*u+phase) + .035*sin(5*u) + .96*t**3
        wave = pleats*u
        valley = (.5 + .5*cos(wave + .56*(1-cos(wave))))**3
        fold = depth*(valley-.23)*(1+.21*cos(4*u+phase))
        r = radius*(1+.018*cos(2*a+phase)+.009*sin(5*a)) - fold
        h = z - fold*t + t**3*min(1, radius/.8)*(.15*sin(3*u+phase)+.06*cos(7*u))
        return (scale*(r*cos(a) + .17*t*t), scale*r*sin(a), height*h)

    return _turn("Bao", (x, y, -1.12), section, dough, n=12*pleats, shape=pinch)


def _breakfast(glaze, ink):
    # 足圈落在桌面，平盘一直延伸到三个包底以外。口沿内外各一道细弦纹。
    plate = [
        (0, .40), (5.24, .40), (5.40, .31), (5.47, .06), (5.55, 0), (5.86, 0),
        (5.95, .07), (6.06, .36), (6.22, .44), (8.28, .51), (9.04, .60),
        (9.78, .78), (10.53, 1.07), (11.26, 1.50), (11.77, 1.89),
        (11.95, 2.10), (12, 2.22), (11.96, 2.33), (11.85, 2.37),
        (11.66, 2.31), (11.42, 2.12), (11.33, 2.05), (10.87, 1.72),
        (10.31, 1.39), (9.75, 1.13), (9.10, .95), (8.44, .88), (0, .88),
    ]
    _turn("Plate", (0, 41, -2), plate, glaze, 144, bands=(ink, {16, 17, 20}))
    dough = _clay("Dough", (.81, .765, .694))
    _bao(-.55, 35.60, 1.015, .99, 12, .62, dough)
    _bao(-4.70, 44.05, .987, 1.06, 11, 2.83, dough)
    _bao(4.76, 43.64, 1.00, 1.02, 13, 4.18, dough)


def _tea(glaze, ink, wood):
    cup = [
        (0, .22), (1.80, .22), (1.95, 0), (2.27, 0), (2.42, .42), (2.98, 1.03),
        (3.47, 2.04), (3.78, 3.40), (3.86, 4.65), (3.88, 4.86), (3.98, 5.29),
        (3.94, 5.39), (3.77, 5.39), (3.68, 5.25), (3.57, 4.48), (0, 4.47),
    ]
    _turn("Tea", (-14.8, 56, -2), cup, glaze, 72, bands=(ink, {8, 14}))
    # 筷尾搭在桥上，窄端着桌。两根从桌边向盘后微微张开。
    _block("Rest", (14.7, 47, -1.52), (4.3, 1.7, .96), glaze, .42)
    for side in (-1, 1):
        stick = _turn("Stick", (14+side*.52, 31, -1.80),
                      [(0, 0), (.16, 0), (.20, .08), (.35, 21.3), (.35, 21.55),
                       (.35, 22.8), (.30, 22.9), (0, 22.9)], wood, 12, bands=(glaze, {3}))
        stick.rotation_euler = (-tau/4 + .068, 0, -.044 - side*.015)


def _steamer(wood, trim):
    # 笼盖压在两层薄篾圈上，留出一线深色接缝。
    basket = [
        (0, 0), (10.9, 0), (11.2, .25), (11.2, .78), (11.02, .92),
        (11.02, 4.46), (11.2, 4.60), (11.2, 5.1), (10.92, 5.28),
        (11.2, 5.46), (11.2, 6.03), (11.02, 6.16), (11.02, 9.78),
        (11.2, 9.94), (11.2, 10.44), (11.0, 10.59), (11.38, 10.83),
        (11.38, 12.40), (11.20, 12.63), (10.77, 12.63), (10.54, 12.17),
        (7.00, 12.83), (3.60, 13.29), (0, 13.40),
    ]
    _turn("Steamer", (26, 73, -2), basket, wood, 72, bands=(trim, {4, 7, 8, 11, 15, 16}))
    for x in (23.8, 28.2):
        _block("Loop", (x, 73, 12), (.70, 1.7, 2), wood, .23)
    _block("Handle", (26, 73, 13), (5.1, 1.7, .70), wood, .34)


def _room(wood, trim, glaze, ink):
    plaster = _clay("Plaster", (.38, .39, .40))
    paper = _clay("Paper", (.73, .746, .755))
    _block("Floor", (0, 107, -80), (600, 188, 4), wood)
    _block("Wall", (0, 201, 70), (600, 4, 304), plaster)
    _block("Screen", (-56, 198, 73), (84, 1.8, 108), paper)
    for x in (-98, -77, -56, -35, -14):
        _block("Lattice", (x, 195.5, 73), (2.6, 3, 108), wood)
    for z in (19, 34, 91, 112, 127):
        _block("Rail", (-56, 194, z), (88, 4, 2.9), wood)
    _block("Sill", (-56, 191, 17), (94, 15, 4), trim)

    _block("Cupboard", (0, 176, -38), (219, 40, 80), wood)
    _block("Counter", (0, 175, 4), (224, 46, 4), trim, .85)
    for x in range(-90, 91, 36):
        _block("Drawer", (x, 155, -9), (35, 2, 20), trim)
        _block("Pull", (x, 153, -8), (9, 3, 2), wood, .9)

    # 老灶边的陶罐和一摞饭碗靠两边摆，中间让给碟口的轮廓。
    jar = [(0, 0), (6, 0), (8, 3), (9, 11), (8, 15), (5.6, 18), (5.6, 19),
           (6.4, 19.4), (6.4, 20), (6, 20.2), (6, 20.6), (2, 21.7), (1.4, 23), (0, 23)]
    for x, y, s in [(-57, 169, 1.23), (-39, 165, .76), (67, 173, 1)]:
        _turn("Crock", (x, y, 6), [(s*r, s*z) for r, z in jar], ink, bands=(wood, {9, 10, 11, 12}))
    _block("Shelf", (52, 185, 52), (86, 25, 3), wood)
    for x in (19, 85):
        _block("Bracket", (x, 190, 45), (4, 14, 11), trim)
    for x, y, z, count in [(32, 170, 6, 4), (27, 184, 53.5, 2), (64, 184, 53.5, 5)]:
        for i in range(count):
            _turn("Bowl", (x, y, z + 2.4*i), [(0, 0), (4, 0), (4.3, 1.3), (7, 3.2),
                  (9, 6.6), (9, 7), (8.6, 7), (6.6, 3.8), (3.5, 1.6), (0, 1.6)], glaze,
                  bands=(ink, {4}))


def build():
    wood = _clay("Wood", (.215, .193, .170))
    trim = _clay("Bamboo", (.345, .307, .264))
    glaze = _clay("Glaze", (.56, .59, .60))
    ink = _clay("Ink", (.137, .156, .176))
    _room(wood, trim, glaze, ink)
    _block("Table", (0, 55, -4), (108, 80, 4), _clay("Board", (.32, .29, .26)), .80)
    _block("Apron", (0, 55, -11), (98, 70, 10), wood)
    for x in (-45, 45):
        for y in (24, 86):
            _block("Leg", (x, y, -47), (7, 7, 62), wood, .55)
    _breakfast(glaze, ink)
    _tea(glaze, ink, wood)
    _steamer(wood, trim)

    def pose(p):
        """静物不随风起，飘带过镜时保留稳定的空间参照。"""

    return pose
