"""早雀打滑 · 外开窗。各部件位置均按闭窗平闩时的世界坐标标注，单位 cm。"""
from math import pi, radians

import bmesh
import bpy
from mathutils import Matrix


def _clay(name, value, *, fog=False):
    mat = bpy.data.materials.new("Join." + name)
    mat.diffuse_color = (*value, 1)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    nodes.clear()
    shader = nodes.new("ShaderNodeBsdfDiffuse")
    shader.inputs['Color'].default_value = mat.diffuse_color
    shader.inputs['Roughness'].default_value = .48
    if fog:
        # 俯视盘沿和包顶的视线穿过窗扇下部；露水在上方渐退，透出窗帘。
        coords = nodes.new("ShaderNodeTexCoord")
        coords.location = (-420, 340)
        axes = nodes.new("ShaderNodeSeparateXYZ")
        axes.location = (-210, 340)
        haze = nodes.new("ShaderNodeMapRange")
        haze.location = (0, 340)
        haze.interpolation_type = 'SMOOTHSTEP'
        haze.inputs['From Min'].default_value = 32
        haze.inputs['From Max'].default_value = 43
        haze.inputs['To Min'].default_value = 0
        haze.inputs['To Max'].default_value = .30
        links.new(coords.outputs['Object'], axes.inputs[0])
        links.new(axes.outputs['Z'], haze.inputs['Value'])
        clear = nodes.new("ShaderNodeBsdfTransparent")
        clear.location = (0, -190)
        mix = nodes.new("ShaderNodeMixShader")
        mix.location = (220, 0)
        links.new(haze.outputs['Result'], mix.inputs[0])
        links.new(shader.outputs[0], mix.inputs[1])
        links.new(clear.outputs[0], mix.inputs[2])
        shader = mix
    output = nodes.new("ShaderNodeOutputMaterial")
    output.location = (440, 0)
    links.new(shader.outputs[0], output.inputs['Surface'])
    return mat


def _part(parent, name, at, bm=None, mat=None, bevel=0):
    name = 'Join.' + name
    mesh = None
    if bm is not None:
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        bm.free()
        mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = at
    if parent:
        obj.parent = parent
        obj.matrix_parent_inverse = Matrix.Translation(-parent.location)
    if bevel:
        edge = obj.modifiers.new("磨边", 'BEVEL')
        edge.width = bevel
        edge.segments = 3
        edge.harden_normals = True
    return obj


def _block(parent, name, at, size, mat, bevel=.09):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts[:])
    return _part(parent, name, at, bm, mat, bevel)


def _pin(parent, name, at, axis, radius, length, mat, bevel=.06):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=radius, radius2=radius, depth=length)
    for face in bm.faces:
        face.smooth = len(face.verts) == 4
    if axis != 'Z':
        bm.transform(Matrix.Rotation(pi / 2, 4, 'Y' if axis == 'X' else 'X'))
    return _part(parent, name, at, bm, mat, bevel)


def _ball(parent, name, at, radius, mat):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=20, radius=radius)
    for face in bm.faces:
        face.smooth = True
    return _part(parent, name, at, bm, mat)


def _frame(sash):
    timber = _clay("Timber", (.48, .45, .41))
    chalk = _clay("Chalk", (.65, .63, .59))
    _block(None, "Sill", (10, 0, -2), (91, 20, 4), chalk, .42)
    _block(None, "Apron", (10, 0, -7), (86, 14, 6), timber, .35)
    _block(None, "Head", (10, 1, 89), (88, 9, 10), timber, .38)
    _block(None, "LeftPost", (-27, 1, 42), (10, 8, 84), timber, .25)
    # 右柱退到轴心后方，留出合页卷筒和转动的外角。
    _block(None, "RightPost", (47, 3, 42), (10, 4, 84), timber, .25)
    for x in (-30.5, 48.5):
        _block(None, "Casing", (x, -1.5, 42), (5, 6, 84), chalk, .35)
    for x in (-21.8, 41.45):
        _block(None, "Stop", (x, 3.75, 42), (2.5, 1.65, 84), chalk, .13)

    _block(sash, "LeftStile", (-20, 1, 42), (3.4, 3, 83.4), timber, .24)
    _block(sash, "RightStile", (39.5, 1.25, 42), (3, 2.5, 83.4), timber, .24)
    for z in (2, 82):
        _block(sash, "Rail", (9.85, 1, z), (56.3, 3, 3.4), timber, .2)
    for x in (-18.28, 37.96):
        _block(sash, "Bead", (x, -.12, 42), (.76, .82, 76.6), chalk, .18)
    for z in (3.72, 80.28):
        _block(sash, "Bead", (9.84, -.12, z), (55.48, .82, .76), chalk, .18)


def _glazing(sash):
    # 单面薄雾：双面壳会把透射降至 9%，看不见室内风起。
    fog = _clay("Haze", (.59, .625, .65), fog=True)
    bm = bmesh.new()
    bm.faces.new([bm.verts.new((x, 0, z)) for x, z in
                  ((-18.3, 3.7), (38, 3.7), (38, 80.3), (-18.3, 80.3))])
    _part(sash, "Fog", (0, 0, 0), bm, fog)

    # 仅在外围留几簇水珠，不在啄击和扑翅的剪影上撒噪点。
    dew = bpy.data.materials.new("Join.Dew")
    surface = next(n for n in dew.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    surface.inputs['Base Color'].default_value = (.47, .5, .53, 1)
    surface.inputs['Roughness'].default_value = .16
    for x, z, r in [(-15, 48, .29), (-13, 48.8, .12), (-12.4, 45, .18),
                    (15, 37, .26), (16, 38.1, .1), (19, 55, .19), (-9, 19, .22)]:
        _ball(sash, "Dew", (x, 0, z), r, dew).scale = (1, .56, 1.32)


def _hinge(sash, h, iron, pewter):
    # 活扇接中节，框接上下两节。三者共轴，在卷筒端面留缝。
    _pin(sash, "Knuckle", (42, 0, h), 'Z', .88, 2.8, iron)
    _block(sash, "Leaf", (40.25, -.04, h), (2.9, .72, 2.44), pewter, .14)
    _pin(sash, "Tack", (39.55, -.43, h), 'Y', .34, .24, iron, .09)
    for sign in (-1, 1):
        z = h + sign * 2.16
        _pin(None, "Sleeve", (42, 0, z), 'Z', .88, 1.42, pewter)
        _pin(None, "Tip", (42, 0, h + sign * 3), 'Z', .7, .42, iron, .18)
        _block(None, "Strap", (43.95, .52, z), (3.1, 1.44, 1.42), pewter, .14)
        _pin(None, "Tack", (44.7, -.22, z), 'Y', .34, .24, iron, .09)


def _keeper(iron, pewter):
    # 从端面铸出两齿和托底，槽宽 1.84，顶沿给倾斜的短舌留出半径。
    profile = [(-11.25, 31.2), (-3.4, 31.2), (-3.4, 32.21),
               (-7.75, 32.21), (-7.75, 36.36), (-8.58, 36.36), (-8.58, 32.21),
               (-10.42, 32.21), (-10.42, 36.36), (-11.25, 36.36)]
    bm = bmesh.new()
    left, right = [[bm.verts.new((x, y, z)) for y, z in profile] for x in (-.55, .55)]
    bm.faces.new(left[::-1])
    bm.faces.new(right)
    for i in range(len(profile)):
        bm.faces.new([left[i-1], left[i], right[i], right[i-1]])
    _part(None, "Keeper", (-25, 0, 0), bm, pewter, .14)
    _block(None, "Socket", (-25, -3.27, 32), (3.35, .72, 7.9), iron, .27)
    for z in (29.3, 34.7):
        _pin(None, "Rivet", (-25, -3.68, z), 'Y', .4, .32, pewter, .13)


def _lock(sash, iron, pewter):
    _block(sash, "Backplate", (-17.6, -.77, 33), (6.7, 1.05, 4.5), pewter, .39)
    for z in (31.95, 34.05):
        _pin(sash, "Stud", (-19.9, -1.35, z), 'Y', .35, .31, iron, .1)
    _pin(sash, "Rose", (-16, -1.52, 33), 'Y', 1.69, .68, iron, .16)
    _pin(sash, "Axle", (-16, -5.22, 33), 'Y', .88, 6.88, pewter)
    _pin(sash, "Collar", (-16, -8.08, 33), 'Y', 1.31, .46, iron)

    lever = _part(sash, "Lever", (-16, -9.5, 33))
    _pin(lever, "Tongue", (-21.5, -9.5, 33), 'X', .75, 11, iron, .15)
    _pin(lever, "Rod", (-5, -9.5, 33), 'X', .85, 22, iron)
    _ball(lever, "Knob", (6, -9.5, 33), 1.6, iron)
    _pin(lever, "Hub", (-16, -9.5, 33), 'Y', 1.8, 2.36, iron, .21)
    _pin(lever, "Cap", (-16, -10.79, 33), 'Y', 1.21, .41, pewter, .15)
    _block(lever, "Slot", (-16, -11, 33), (1.45, .055, .19), iron, .025)
    return lever


def build():
    iron = _clay("Iron", (.14, .155, .17))
    pewter = _clay("Pewter", (.34, .325, .3))
    sash = _part(None, "Sash", (42, 0, 0))
    _frame(sash)
    _glazing(sash)
    for h in (14, 70):
        _hinge(sash, h, iron, pewter)
    _keeper(iron, pewter)
    lever = _lock(sash, iron, pewter)

    def pose(p):
        sash.rotation_euler.z = radians(p.opening)
        lever.rotation_euler.y = radians(p.angle)

    return pose
