"""导出 V12 合盖蒸笼，视锥限定为 F114..F240。"""
import json
from math import cos, sin, pi
import os
from pathlib import Path
import struct

import bpy
import numpy as np

BUILD = Path(__file__).resolve().parents[3] / 'app/build'
CACHE = Path(os.environ.get('SHIYUN_WORK', BUILD / 'tmp/shiyun/bamboo')) / 'assets'
OUTPUT = Path(os.environ.get('SHIYUN_STAGE', BUILD / 'generated/shiyun/assets/stage')) / 'assets.glb'
OUTPUT.parent.mkdir(parents=True, exist_ok=True)
bpy.context.scene.frame_set(196)
points = {}
indices = []


def uv(point, zone):
    # 正投影与 atlas.py 的分区及顺时针旋转对应。笼前朝 Blender -Y。
    x, y, z = point
    if zone == 'lid':
        return 832 + x * 1664/2.10, 832 - y * 1664/2.10
    if zone == 'arch':
        return 1856 + (z - 1.123) * 1560, 312 + x * 1560
    if zone == 'arch_top':
        return 1888 + y * 1560, 936 + x * 1560
    if zone == 'cord':
        return 1856 + x * 416/.35, 1456 - (z - .37) * 416/.35
    angle = zone * pi / 3
    return (174 + 340*zone + (x*cos(angle) + y*sin(angle)) * 368/1.2,
            1856 - (z - .55) * 368/1.2)


def triangle(corners, zone):
    for p in corners:
        x, y, z = p
        u, v = uv(p, zone)
        key = (x, z, -y, u/2048, v/2048)
        indices.append(points.setdefault(key, len(points)))


def details():
    # 不用平面代替提梁：逐面保留实景竹芯、斜缠篾、绳结与黄铜。
    for o in bpy.data.collections['01 · 竹笼与早餐'].objects:
        if o.type != 'MESH':
            continue
        weave = o.name.startswith('交错竹篾')
        arch = o.name.startswith('提梁')
        cord = o.name.startswith(('绳结', '垂绳', '尾结', '绳头铜环', '结芯'))
        if not (weave or arch or cord):
            continue
        xyz = [tuple(o.matrix_world @ v.co) for v in o.data.vertices]
        rotation = o.matrix_world.to_3x3()
        for f in o.data.loop_triangles:
            normal = rotation @ f.normal
            corners = [xyz[i] for i in f.vertices]
            if weave:
                # 去掉盖篾底面和完全陷入盖箍的面；竖直篾边保留侧视厚度。
                if normal.z < -.5 or min(x*x + y*y for x, y, _ in corners) > .89**2:
                    continue
                zone = 'lid'
            elif arch:
                zone = 'arch_top' if normal.z > .65 else 'arch'
            else:
                zone = 'cord'
            triangle(corners, zone)


def body():
    # 按 V12 各层箍、压线、圆角的外轮廓并成连续旋转面，内侧收至盖下遮光。
    profile = [
        (.942,.004), (.950,.012), (.950,.040), (.973,.040), (.987,.054),
        (.987,.062), (1,.070), (1.001,.137),
        (.992,.147), (.987,.147), (.987,.418), (1.003,.429), (1.003,.507),
        (.995,.515), (.987,.515), (.987,.804), (1.008,.812),
        (1.008,.894), (1.002,.902), (.993,.924), (1.004,.931), (1.021,.945),
        (1.021,.970), (1.016,.976), (1.016,1.080), (1.018,1.086),
        (1.013,1.098), (1,1.104), (.987,1.098), (.915,1.098), (.903,1.086),
        (.890,1.084), (.877,1.079), (.869,1.063), (.882,1.042), (.882,.977),
        (0,.977)
    ]
    steps = 120
    rim = profile.index((1.018,1.086))

    def strip(i):
        a = (i % steps) * 2*pi / steps - pi/6
        return [(r*sin(a), -r*cos(a), z) for r, z in profile]

    for i in range(steps):
        a, b = strip(i), strip(i+1)
        for j in range(len(profile) - 1):
            zone = i * 6 // steps if j < rim else 'lid'
            triangle((a[j], b[j], a[j+1]), zone)
            if profile[j+1][0]:
                triangle((b[j], b[j+1], a[j+1]), zone)


def write_glb():
    assert len(points) < 65536
    verts = np.asarray(list(points), dtype='<f4')
    faces = np.asarray(indices, dtype='<u2')
    views, data = [], bytearray()

    def append(chunk):
        views.append(dict(buffer=0, byteOffset=len(data), byteLength=len(chunk)))
        data.extend(chunk)
        data.extend(bytes(-len(data) % 4))
        return len(views) - 1

    xyz = verts[:, :3]
    accessors = [
        dict(bufferView=append(xyz.tobytes()), componentType=5126, type='VEC3', count=len(verts),
             min=xyz.min(axis=0).tolist(), max=xyz.max(axis=0).tolist()),
        dict(bufferView=append(verts[:, 3:].tobytes()), componentType=5126, type='VEC2', count=len(verts)),
        dict(bufferView=append(faces.tobytes()), componentType=5123, type='SCALAR', count=len(faces))
    ]
    jpeg = append((CACHE / 'atlas.jpg').read_bytes())
    doc = dict(
        asset=dict(version='2.0'), scene=0, scenes=[dict(nodes=[0])], nodes=[dict(mesh=0)],
        meshes=[dict(primitives=[dict(attributes=dict(POSITION=0, TEXCOORD_0=1),
                                      indices=2, material=0, mode=4)])],
        extensionsUsed=['KHR_materials_unlit'],
        materials=[dict(doubleSided=True, extensions=dict(KHR_materials_unlit={}),
                        pbrMetallicRoughness=dict(baseColorTexture=dict(index=0)))],
        textures=[dict(source=0)], images=[dict(bufferView=jpeg, mimeType='image/jpeg')],
        accessors=accessors, bufferViews=views, buffers=[dict(byteLength=len(data))]
    )
    header = json.dumps(doc, separators=(',', ':')).encode('utf8')
    header += b' ' * (-len(header) % 4)
    with OUTPUT.open('wb') as out:
        out.write(struct.pack('<4sIII4s', b'glTF', 2, 28 + len(header) + len(data), len(header), b'JSON'))
        out.write(header)
        out.write(struct.pack('<I4s', len(data), b'BIN\0'))
        out.write(data)
    print(OUTPUT, len(verts), 'vertices,', len(faces)//3, 'triangles,', OUTPUT.stat().st_size, 'bytes')


details()
body()
write_glb()
