"""读取 V30.4 原场景网格上的刀线和形变键，保留连续的星尖、弦月和八瓣蜡。"""
from math import cos, sin, tau
import struct

import bpy
from mathutils import Vector

from tools.fold import score
from tools.fold.amber_gold import PAPER, PROFILE, RING


def ripples(waves, graph):
    # 两套纸上的静止剪片，横向游移在手机上另加；已压入纸下的三列灯不再投影。
    palette = ('水纹·砂金', '水纹·流金', '水纹·沉金', '碎银', '云母')
    pieces = []
    for j, wave in enumerate(waves):
        mesh = wave.evaluated_get(graph).data
        for face in mesh.polygons:
            if len(face.vertices) != 6 or face.normal.z <= 0:
                continue
            pts = [mesh.vertices[i].co for i in face.vertices]
            if max(p.z for p in pts) < 0:
                continue
            ink = palette.index(mesh.materials[face.material_index].name)
            coords = [round(v*2048) for p in pts for v in p[:2]]
            pieces.append(struct.pack('<BB12h', j, ink, *coords))
    return struct.pack('<H', len(pieces)) + b''.join(pieces)


def plate(obj, radius, height):
    # 正射版 F151 的四角解回物件局部，月牙在俯仰时仍绕自身的枢轴转。
    inverse = obj.matrix_world.inverted()
    return [inverse @ Vector((x*radius, y*radius, score.bed(151)+height))
            for x,y in ((-1,1), (1,1), (1,-1), (-1,-1))]


def paths(f, graph, uv, wax, leaves, flakes):
    view = score.camera(f)
    codes = []

    def path(tag, xyz, shade=255):
        xy = [round(u*k*32) for p in xyz for u, k in zip(view.project(p), (360,640))]
        codes.append(struct.pack(f'<BBB{len(xy)}h', tag, shade, len(xy)//2, *xy))

    if 138 <= f < 164:
        path(1, (wax[0].matrix_world @ p for p in uv[wax[0]]))
    if f < 164 or f >= 218:
        if f >= 218:
            path(2, [(RING*cos(i*tau/72), RING*sin(i*tau/72), score.bed(f)+PAPER+.01)
                     for i in range(72)])
        path(0, (leaves[0].matrix_world @ p for p in uv[leaves[0]]))
    # 约两秒的形变：根据实际深度排序，蜡层沿内槽卷起，压平后成为月痕外圈。
    parts = wax + leaves if 164 <= f < 218 else []
    if 169 <= f < 239:
        parts += flakes
    def layer(o):
        # 初裂仍贴着蜡面。按整块中心深度排序会让近蜡吞掉远侧弦金；翻卷后才彼此穿插。
        return (f < 172 and o in leaves, -(o.matrix_world.translation-Vector(view.eye)).length)

    for original in sorted(parts, key=layer):
        obj = original.evaluated_get(graph)
        mat, mesh = obj.matrix_world, obj.data
        n = mat.to_3x3().col[2].normalized()
        shade = round(138+117*abs(n.dot(Vector((-.4,-.2,.89)))))
        if original in wax:
            steps = len(mesh.vertices)//(2*len(PROFILE))

            def point(row, col):
                return mat @ mesh.vertices[(row*steps+col)*2+1].co

            edge = [point(r, 0) for r in (0, 3, 6, 9, 12, 16, 20, 25, 28)]
            rim = [point(28, i) for i in range(2, steps-1, 2)]
            other = [point(r, steps-1) for r in (28, 25, 20, 16, 12, 9, 6, 3, 0)]
            path(7, edge+rim+other, shade)
            if f < 176:
                path(10, (mat @ p for p in uv[original]))
            path(9, [point(20, i) for i in range(0, steps, 2)]+[point(20, steps-1)])
            if f < 177 and any(p.material_index == 5 for p in mesh.polygons):
                path(8, edge)
        elif original in leaves:
            face = mesh.polygons[1]
            star = original.name == '四芒'
            ids = list(face.vertices)
            if not star:
                ids = ids[::2]
            path(4 if star else 3, (mat @ mesh.vertices[i].co for i in ids), shade)
            if f < 176:
                path(11, (mat @ p for p in uv[original]))
        else:
            for i, face in enumerate(mesh.polygons):
                path(5+i, (mat @ mesh.vertices[j].co for j in face.vertices), shade)
    return struct.pack('<H', len(codes)) + b''.join(codes)


def traces(scene):
    scene.frame_set(152)
    obs = scene.objects
    leaves = list(obs['月牙'].children)
    wax = list(obs['月痕'].children)
    flakes = [o for o in obs if o.name.startswith('碎金')]
    waves = [o for o in obs['江岸'].children if o.name.startswith('浮光')]
    assert (len(wax), len(leaves), len(flakes), len(waves)) == (8, 7, 15, 6)
    uv = {o: plate(o, 2.5, 9.15) for o in leaves}
    uv.update({o: plate(o, 4, 9.04) for o in wax})
    gold, river = bytearray(), bytearray()
    stock = []
    for f in range(score.COUNT):
        scene.frame_set(f+1)
        graph = bpy.context.evaluated_depsgraph_get()
        gold.extend(paths(f, graph, uv, wax, leaves, flakes))
        river.extend(struct.pack('<6f', *(o.location.x for o in waves)))
        if f in (0, 221):
            stock.append(ripples(waves, graph))
    return gold, river + b''.join(stock)
