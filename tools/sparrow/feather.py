"""《早雀打滑》灰模。厘米制；面朝 +X，近翼在 -Y。"""
from math import cos, pi, radians, sin, tau

import bpy
from mathutils import Vector


def _node(name, parent=None, at=(0, 0, 0), mesh=None):
    obj = bpy.data.objects.new('Bird.' + name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent
    obj.location = at
    return obj


def _clay(name, value, roughness=.74):
    mat = bpy.data.materials.new('Bird.' + name)
    mat.diffuse_color = (value, value * .985, value * .965, 1.)
    mat.roughness = roughness
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = mat.diffuse_color
    bsdf.inputs["Roughness"].default_value = roughness
    return mat


def _loft(name, parent, mat, rings):
    """两端收尖，中间各圈等分；沿轴看去，截面的两个基向量叉积指向末端。"""
    n = len(rings[1])
    verts = [v for row in rings for v in row]
    end = len(verts) - 1
    faces = []
    for i in range(n):
        a, b = 1 + i, 1 + (i + 1) % n
        faces.append((0, b, a))
        for _ in range(len(rings) - 3):
            faces.append((a, b, b+n, a+n))
            a, b = a+n, b+n
        faces.append((a, b, end))
    mesh = bpy.data.meshes.new('Bird.' + name)
    mesh.from_pydata(verts, [], faces, shade_flat=False)
    mesh.materials.append(mat)
    return _node(name, parent, mesh=mesh)


def _oval(name, parent, mat, center, radii, n=24, cap=None):
    # 让帽沿与脸颊共用一圈顶点，不叠两层曲面。后脑压低，额头留白。
    x, y, z = radii
    k = n // 2
    rings = [[(0, 0, -z)]]
    for j in range(1, k):
        row = []
        for i in range(n):
            a = tau * i / n
            h = j * 2 / k - 1
            lat = pi / 2 * h
            if cap:
                lat += (1 - abs(h)) * (.12 + .32 * cos(a))
            row.append((x * cos(a) * cos(lat), y * sin(a) * cos(lat), z * sin(lat)))
        rings.append(row)
    rings.append([(0, 0, z)])
    obj = _loft(name, parent, mat, rings)
    obj.location = center
    if cap:
        obj.data.materials.append(cap)
        for face in obj.data.polygons:
            face.material_index = int(face.index % k >= k // 2)
    return obj


def _plume(name, parent, mat, normal, rows, n=12):
    """沿中脊铺橄榄形截面。每排为 x,y,z,半宽,半厚，首尾只给尖点坐标。"""
    spine = [Vector(row[:3]) for row in rows]
    rings = [[spine[0]]]
    for i, row in enumerate(rows[1:-1], 1):
        axis = (spine[i+1] - spine[i-1]).normalized()
        wide = axis.cross(normal).normalized()
        thin = wide.cross(axis)
        rings.append([spine[i] + thin * (row[4] * cos(tau*j/n)) + wide * (row[3] * sin(tau*j/n))
                      for j in range(n)])
    return _loft(name, parent, mat, rings + [[spine[-1]]])


def _face(body, m):
    _oval('head', body, m['cream'], (3.34, 0, 4.33), (4.12, 4.15, 3.98), 56, cap=m['cap'])
    # 喙上缘圆拱，下缘近直线；合口留一线暗部。啄窗触点在上喙最后一排。
    _plume('beak', body, m['bill'], (0, 0, 1), [
        (6.65, 0, 4.13), (7.03, 0, 4.31, 1.26, .70), (7.52, 0, 4.33, 1.18, .55),
        (8.17, 0, 4.26, .86, .38), (9.30, 0, 4.06, .22, .095), (9.5, 0, 4)], 20)
    _plume('chin', body, m['foot'], (0, 0, 1), [
        (6.78, 0, 3.63), (7.24, 0, 3.59, 1.07, .37), (7.91, 0, 3.71, .87, .28),
        (8.87, 0, 3.89, .32, .135), (9.36, 0, 3.97)], 16)
    _oval('bib', body, m['ink'], (6.68, 0, 2.38), (.38, 1.22, 1.28)).rotation_euler.y = .54
    # 冠羽向后搭，刻意留一撮短而逆向的翘尖。
    for i, (y, dx, dy, z) in enumerate([(-.77, -2.65, -1.1, 9.07), (.06, -1.77, .46, 9.71),
                                       (.93, -2.32, 1.02, 8.81), (-.34, .92, -.42, 8.96)]):
        _plume(f'crest.{i}', body, m['cap'], (0, 1, 0), [
            (3., y, 7.15), (3., y, 7.98, .65, .72),
            (3.+dx*.20, y+dy*.16, (8.4+z)*.50, .46, .55),
            (3.+dx*.46, y+dy*.47, z-.08, .31, .39),
            (3.+dx*.78, y+dy*.81, z+.04, .16, .24), (3.+dx, y+dy, z-.06)])
    eyes = []
    for side, s in (('near', -1), ('far', 1)):
        # 树麻雀的黑颊斑和短眼纹。眼球在自身切面内眨动，不随肚子挤扁。
        _plume('cheek.' + side, body, m['ink'], (0, 1, 0), [
            (2.0, s*3.71, 3.09), (2.48, s*3.86, 3.18, .43, .20),
            (3.38, s*3.99, 3.42, .67, .21), (3.96, s*3.99, 3.51, .43, .155), (4.20, s*3.91, 3.59)], 16)
        _plume('stripe.' + side, body, m['bark'], (1, 0, 0), [
            (5.38, s*3.46, 4.44), (6.17, s*2.96, 4.46, .44, .22),
            (6.9, s*2., 4.34, .33, .18), (7.24, s*1.18, 4.23, .24, .16), (7.37, s*.74, 4.21)])
        pivot = _node('blink.' + side, body, (5.59, s*3.47, 4.53))
        pivot.rotation_euler.z = -s * .56
        _oval('rim.' + side, pivot, m['bark'], (0, 0, 0), (.94, .26, .98))
        _oval('eye.' + side, pivot, m['eye'], (0, .13*s, 0), (.816, .49, .874), 32)
        gleam = _node('gleam.' + side, pivot)
        _oval('glint.' + side, gleam, m['light'], (.23, s*.563, .26), (.185, .086, .186), 16)
        _oval('spark.' + side, gleam, m['light'], (-.26, s*.56, -.15), (.085, .06, .084), 12)
        eyes.append((pivot, gleam))
    return eyes


def _nape(body, m):
    # 背披由尾根连到后脑，X 截面逐次上扬，起伏独立于腹部压簧。
    rings = [[(-5.49, 0, .12)]]
    for x, z, w, h in [(-5.31, .6, 1.34, 1.17), (-4.6, 1.26, 2.53, 1.98),
                       (-3.6, 1.72, 3.3, 2.56), (-2.0, 2.35, 3.95, 3.03),
                       (-.7, 2.77, 4.18, 3.42), (.35, 3.74, 3.7, 3.31), (1.56, 4.12, 3.3, 3.32)]:
        rings.append([(x, w*cos(tau*i/40), z+h*sin(tau*i/40)) for i in range(40)])
    _loft('nape', body, m['back'], rings + [[(2.75, 0, 4.13)]])


def _wing(body, m, side, s):
    shoulder = _node('shoulder.' + side, body, (.82, s*3.42, 1.38))
    mantle = _oval('mantle.' + side, shoulder, m['cap'], (-.87, s*.62, -1.10), (2.98, 1.15, 2.16), 32)
    mantle.rotation_euler.y = -.23
    # 飞羽根藏在覆羽下。打开时不仅抬肩，长短几片还各自张成一把扇。
    fan = []
    for i in range(6):
        reach = 7.54 - i*.68
        z = .86 - i*.71
        name = f'primary.{side}.{i}'
        vane = _plume(name, shoulder, m['bark' if i % 2 else 'flight'], (0, 1, 0), [
            (0, 0, 0), (-1.5, s*.44, z*.38, .79, .37),
            (-reach*.64, s*.32, z*.75-.18, .73, .29),
            (-reach*.89, -s*.24, z-.13, .48, .19),
            (-reach*.97, -s*.39, z-.04, .26, .14), (-reach, -s*.46, z)])
        vane.location = (-1.3, .2*s, -.78)
        fan.append(vane)
    for i, (x, z) in enumerate([(-5., .28), (-4.88, -.58), (-4.54, -1.4), (-4., -2.18), (-3.31, -2.76)]):
        _plume(f'bar.{side}.{i}', shoulder, m['sand'], (0, 1, 0), [
            (-.75, s*1.04, -.72), (x*.56, s*1.33, z*.60-.16, .56, .29),
            (x*.86, s*1.04, z*.9-.06, .49, .235), (x*.964, s*.93, z*.976-.02, .29, .15), (x, s*.89, z)])
        _plume(f'cover.{side}.{i}', shoulder, m['back'], (0, 1, 0), [
            (.1, s*1.35, -.63), (x*.35, s*1.65, z*.53-.14, .59, .26),
            (x*.66, s*1.46, z*.76, .49, .24), (x*.755, s*1.31, z*.82, .31, .17),
            (x*.80, s*1.17, z*.85)])
    return shoulder, fan


def _tail(body, m):
    tail = _node('tail', body, (-3.4, 0, -.25))
    for i in range(-2, 3):
        x, z = -7.65 + .32*abs(i), 1.46 - .27*abs(i)
        _plume(f'tail.{i}', tail, m['flight' if i % 2 else 'bark'], (0, 0, 1), [
            (0, 0, 0), (-2.3, i*.42, z*.23, .85, .35), (-5.27, i*.85, z*.61, .87, .28),
            (x+.51, i*1.07, z-.13, .71, .2), (x+.13, i*1.08, z-.05, .47, .12), (x, i*1.09, z)])
    return tail


def _foot(m, side):
    # 转轴穿过掌心。趾尖沿半径 1.06 绕过横闩，张开时从两侧翻上来。
    palm = _node('ankle.' + side)
    _oval('palm.' + side, palm, m['foot'], (0, 0, 0), (.67, .47, .21), 20)
    arch = _node('arch.' + side, palm)
    toes = []
    for i, (x, d) in enumerate([(-.39, 1), (0, 1), (.39, 1), (0, -1)]):
        rows = [(x, 0, 0)]
        for angle, r in [(8, .19), (25, .18), (43, .20), (62, .17), (82, .18), (99, .15), (110, .09)]:
            a = radians(angle)
            rows.append((x * (1+angle*.006), d*1.06*sin(a), 1.06*(cos(a)-1), r, r))
        rows.append((x*1.71, d*.88, -1.55))
        toes.append((_plume(f'toe.{side}.{i}', arch, m['foot'], (1, 0, 0), rows), d))
    leg = _plume('leg.' + side, None, m['foot'], (1, 0, 0), [
        (0, 0, 0), (0, 0, .05, .33, .33), (0, 0, .42, .24, .24),
        (0, 0, .88, .20, .20), (0, 0, .97, .25, .25), (0, 0, 1)])
    leg.rotation_mode = 'QUATERNION'
    return palm, arch, toes, leg


def build():
    """只创建一次网格；返回按总装世界坐标定位的无状态 pose(p)。"""
    m = {k: _clay(k, v) for k, v in dict(cream=.78, cap=.231, sand=.71, back=.315, flight=.18,
                                        bark=.125, ink=.061, bill=.054, foot=.202, light=.94).items()}
    m['eye'] = _clay('eye', .015, .245)
    body = _node('body')
    belly = _oval('belly', body, m['cream'], (0, 0, 0), (5.6, 4.6, 5.1), 48)
    _nape(body, m)
    eyes = _face(body, m)
    tail = _tail(body, m)
    sides = (('near', -1), ('far', 1))
    wings = [_wing(body, m, side, s) for side, s in sides]
    feet = [_foot(m, side) for side, s in sides]

    def pose(p):
        body.location = p.body
        body.rotation_euler = (0, -radians(p.tilt), radians(p.yaw))
        rot = body.rotation_euler.to_matrix()
        belly.scale.z = p.squash
        tail.rotation_euler.y = radians(-15*p.wing)
        tail.scale.y = 1 + .32*p.wing
        for i, (_, s) in enumerate(sides):
            eye, gleam = eyes[i]
            eye.scale = (1, 1-.59*p.blink, 1-.89*p.blink)
            gleam.scale = (1, 1-.44*p.blink, 1-.98*p.blink)
            shoulder, fan = wings[i]
            shoulder.rotation_euler = (0, radians(43*p.wing), -s*radians(63*p.wing))
            shoulder.scale = (1+.19*p.wing, 1, 1+.14*p.wing)
            for j, feather in enumerate(fan):
                feather.rotation_euler.y = radians((12-5*j)*p.wing)

            palm, arch, toes, leg = feet[i]
            grip = p.grip[i]
            palm.rotation_euler = (0, radians(p.angle*grip), radians(p.opening*grip))
            palm.location = Vector(p.feet[i]) + palm.rotation_euler.to_matrix() @ Vector((0, 0, 1.06))
            arch.scale.z = .60 + .40*grip
            for toe, direction in toes:
                toe.rotation_euler.x = direction*radians(49.25*(1-grip))
            leg.location = Vector(p.body) + rot @ Vector((.32, 1.66*s, -3.8*p.squash))
            reach = palm.location - leg.location
            leg.scale.z = reach.length
            leg.rotation_quaternion = reach.to_track_quat('Z', 'Y')

    return pose
