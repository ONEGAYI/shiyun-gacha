"""《早雀打滑》外景灰模。窗台顶为零高；两扇各自以外侧竖轴为物体原点。"""
from math import cos, pi, radians, sin, sqrt

import bmesh
import bpy
from mathutils import Matrix, Vector

import lens


def _clay(name, rgb, roughness=.55):
    mat = bpy.data.materials.new('Garden.' + name)
    mat.diffuse_color = (*rgb, 1)
    shader = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    shader.inputs['Base Color'].default_value = mat.diffuse_color
    shader.inputs['Roughness'].default_value = roughness
    return mat


def _part(name, bm, mat, bevel=0, origin=(0, 0, 0)):
    mesh = bpy.data.meshes.new('Garden.' + name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(mesh.name, mesh)
    obj.location = origin
    bpy.context.scene.collection.objects.link(obj)
    if bevel:
        edge = obj.modifiers.new('磨边', 'BEVEL')
        edge.width = bevel
        edge.segments = 4
        edge.harden_normals = True
    return obj


def _box(bm, center, size):
    transform = Matrix.Translation(center) @ Matrix.Diagonal((*size, 1))
    bmesh.ops.create_cube(bm, size=1, matrix=transform)


def _begonia(bm, x, z):
    """从花心向外取四个圆瓣的最远交点。内外两道轮廓间通榫，花心全空。"""
    rings = []
    for i in range(96):
        a = 2 * pi * i / 96
        u, v = cos(a), sin(a)
        d = 2.86 * max(abs(u), abs(v))
        inner, outer = [d + sqrt(r*r - 2.86**2 + d*d) for r in (3.02, 4.10)]
        rings.append([bm.verts.new((x + u*r, y, z + 1.12*v*r))
                      for r, y in ((inner, -.58), (outer, -.58), (outer, .58), (inner, .58))])
    for i, ring in enumerate(rings):
        prev = rings[i - 1]
        for j in range(4):
            f = bm.faces.new((prev[j-1], prev[j], ring[j], ring[j-1]))
            f.smooth = j in (0, 2)


def _sash(name, pivot, wood):
    bm = bmesh.new()
    x = -pivot / 2
    for sign in (-1, 1):
        _box(bm, (x + sign*14.72, 0, 35), (2.4, 2, 69.52))
        _box(bm, (x + sign*13.34, 0, 35), (.36, 1.66, 62.64))
    for z in (1.96, 68.04):
        _box(bm, (x, 0, z), (27.04, 2, 3.44))

    # 两层花心之间及上下只留短直棂，不让密格切碎雀的剪影。
    for z in (22, 48):
        _begonia(bm, x, z)
        for sign in (-1, 1):
            _box(bm, (x, 0, z + sign*8.25), (26.32, 1.42, 1.32))
            _box(bm, (x + sign*9.94, 0, z), (6.44, 1.06, 1.13))
    for lo, hi in ((3.68, 13.09), (30.91, 39.09), (56.91, 66.32)):
        for dx in (-6.8, 6.8):
            _box(bm, (x + dx, 0, (lo + hi)/2), (1.03, 1.12, hi - lo))
    return _part(name, bm, wood, .085, (pivot, 0, 0))


def _facade(wood):
    lime = _clay('Lime', (.62, .60, .56))
    stone = _clay('Stone', (.41, .405, .39), .28)
    sill = bmesh.new()
    _box(sill, (0, -6, -2), (88, 20, 4))
    _part('Sill', sill, stone, .16)

    wall, frame = bmesh.new(), bmesh.new()
    _box(wall, (0, -3, -64), (400, 14, 120))
    _box(wall, (0, 0, 112), (400, 8, 72))
    _box(frame, (0, 0, 73), (74, 8, 6))
    for sign in (-1, 1):
        _box(wall, (sign*122, -3, -2), (156, 14, 4))
        _box(wall, (sign*118.5, 0, 38), (163, 8, 76))
        # 洞口内宽 64；前脸内退，给绕外轴甩出的后角留出圆弧。
        _box(frame, (sign*34.5, 2, 35), (5, 4, 70))
        _box(frame, (sign*35.1, -2, 35), (3.8, 4, 70))
        _box(frame, (sign*36, -4.35, 35), (1.7, .7, 70))
    _part('Wall', wall, lime)
    _part('Jamb', frame, wood, .14)


def _dew():
    water = _clay('Water', (.53, .535, .525), .085)
    bm = bmesh.new()
    for x, y, r in ((-19, -8.4, .29), (-17.7, -8.6, .13), (-13.3, -13, .42),
                    (-12.3, -12.7, .095), (-9.5, -5.6, .17), (4.6, -9.3, .38),
                    (5.6, -9.8, .14), (7, -6, .21), (9.8, -14, .24), (13.4, -7.2, .43),
                    (14.5, -7, .13), (21, -11.4, .26)):
        shape = Matrix.Translation((x, y, -.035)) @ Matrix.Diagonal((1, .87, .53, 1))
        bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=r, matrix=shape)
    for face in bm.faces:
        face.smooth = True
    _part('Dew', bm, water)


def _bamboo():
    """外开半径之外的一枝近竹，起镜和后撤时露出几片叶尖。"""
    bm = bmesh.new()
    start = Vector((-43, -36, 56))
    end = Vector((-9, -35, 36))
    stem = end - start
    transform = Matrix.Translation((start+end)/2) @ stem.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    bmesh.ops.create_cone(bm, segments=10, radius1=.34, radius2=.105,
                          depth=stem.length, cap_ends=True, matrix=transform)
    for t, dx, dy, dz, width in (
        (.28, 3, -1, -11, .84), (.28, 9, 2, -8, .93), (.56, -2, 1, -10, .76),
        (.56, 4, -1, -9, .89), (.56, 9, -2, -8, .81), (.78, 7, 2, 1, .6),
        (.78, 2, -.5, -10, .89), (1, 6, 1, -3, .63), (1, 4, -1, -7.5, .79),
        (1, -.4, 2, -8, .72),
    ):
        root = start + t*stem
        across = Vector((-dz, 2, dx)).normalized()
        prev = None
        for i in range(11):
            u = i / 10
            point = root + u*Vector((dx, dy, dz)) + Vector((0, 0, 4*u*(1-u)))
            half = across*(.015 + width*sin(pi*u)*(1.25 - .65*u))
            pair = (bm.verts.new(point - half), bm.verts.new(point + half))
            if prev:
                bm.faces.new((*prev, *reversed(pair))).smooth = True
            prev = pair
    _part('Bamboo', bm, _clay('Leaves', (.27, .27, .245)))


def build():
    wood = _clay('Timber', (.285, .257, .229))
    _facade(wood)
    _dew()
    _bamboo()
    left = _sash('Left', -32, wood)
    right = _sash('Right', 32, wood)

    def pose(t):
        a, b = lens.opening(t)
        left.rotation_euler.z = -radians(a)
        right.rotation_euler.z = radians(b)

    return pose
