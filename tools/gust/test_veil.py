"""blender -b -t 2 --factory-startup --python-exit-code 1 -P tools/gust/test_veil.py"""
import sys
from math import radians, cos, sin
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import lens


def check():
    import bpy
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree

    scene = bpy.context.scene
    existing = set(scene.objects)
    import veil
    veil.build()
    assert existing <= set(scene.objects)
    objects = set(scene.objects) - existing
    assert len(objects) == 2 and all(o.type == 'MESH' and o.data.shape_keys for o in objects)
    silk = next(o for o in objects if len(o.data.materials) == 2)
    # 两条相隔的滚边应和布面一起变形。
    bands = [p.material_index for p in silk.data.polygons]
    assert sum(a != b for a, b in zip(bands, bands[1:])) == 4

    previous = None
    axes = []
    first_clear = None
    # 用真实烘焙网格检查，包含穿窗前后两个帧间时刻，不能仅检验动作函数。
    frames = sorted([*range(lens.COUNT), *(t*lens.FPS for t in (7.03, 7.08, 7.95))])
    for f in frames:
        t = f/lens.FPS
        scene.frame_set(int(f)+1, subframe=f-int(f))
        deps = bpy.context.evaluated_depsgraph_get()
        front, back = (BVHTree.FromObject(o, deps) for o in (silk, next(iter(objects - {silk}))))
        eye, look, right, up, mm = lens.basis(t)
        eye, look, right, up = map(Vector, (eye, look, right, up))
        # 包住盘沿、包子顶部和前后缘，兼查低机位。
        if t <= 7.1 or t >= 7.95:
            for x in range(-12, 13, 3):
                for y in range(29, 54, 3):
                    for z in (-2, 3, 7):
                        v = Vector((x, y, z)) - eye
                        hit = any(b.ray_cast(eye, v, v.length)[0] for b in (front, back))
                        assert hit == (t <= 7.1), ('餐盘', f, x, y, z)
        mesh = silk.evaluated_get(deps).data
        if f == 0:
            anchors = [v.index for v in mesh.vertices if v.co.z > 73.99]
            assert anchors
            rest = [mesh.vertices[i].co.copy() for i in anchors]
        if t < 4.6:
            continue
        assert all((mesh.vertices[i].co-p).length < .001 for i, p in zip(anchors, rest)), ('帘头移动', f)
        if f in (186, 191, 195, 198):
            # 逆光贴近时，大角度的相邻法向会把圆弧打成一道道短折痕。
            visible = {v.index for v in mesh.vertices
                       if all(0 <= q <= 1 for q in lens.project(t, v.co))}
            for edge in mesh.edges:
                a, b = edge.vertices
                if a in visible and b in visible:
                    assert mesh.vertices[a].normal.angle(mesh.vertices[b].normal) < radians(25), ('硬褶', f)
        left, right_leaf = map(radians, lens.opening(t))
        for vert in mesh.vertices:
            x, y, z = vert.co
            if y < 4:
                angle = left if x < 0 else right_leaf
                assert abs(x) < 32 and 0 < z < 70, ('窗框', f, x, y, z)
                assert (32-abs(x))*sin(angle) + y*cos(angle) > 1, ('窗扇', f, x, y, z)
        if t < 6.2:
            continue
        center = front.ray_cast(eye, look)[3]
        if t <= 7.1:
            assert center is not None and center > 1, ('光轴', f, center)
            axes.append(center)
        if 6.2 <= t <= 6.55:
            # 衬纱可在小雀背后，但迎面的宽带不能把左下眼睛糊住。
            for u in (.12, .19, .25):
                v = look + (right*(u-.5) - up*(.78-.5)*lens.H/lens.W)*(36/mm)
                assert front.ray_cast(eye, v)[0] is None, ('雀眼', f, u)

        def covered(i, j):
            v = look + (right*(i/36-.5) + up*(.5-j/64)*lens.H/lens.W)*(36/mm)
            return any(b.ray_cast(eye, v)[0] is not None for b in (front, back))

        mask = {(i, j) for j in range(65) for i in range(37) if covered(i, j)}
        area = len(mask)/(37*65)
        print('F%06.2f  %.3fs  轴=%s cm  覆盖=%5.1f%%' %
              (f, t, '   --' if center is None else '%5.2f' % center, 100*area))
        if 6.6 <= t <= 7.1:
            assert area > .89, ('掠镜覆盖', f, area)
        if 6.85 <= t <= 7.1:
            assert area == 1, ('未满幅', f, area)
        if t >= 7.13:
            if previous is not None:
                assert mask <= previous, ('掀开后返场', f, len(mask-previous))
                assert len(previous-mask)/(37*65) < .15, ('跳切', f)
            if (18, 32) not in mask and first_clear is None:
                first_clear = f
            previous = mask
        if t >= 7.95:
            assert not mask, ('末尾余帘', f)
    assert 7.24 <= first_clear/lens.FPS <= 7.8, first_clear
    print('掠镜轴距 %.2f..%.2f cm，光轴揭开 F%d' % (min(axes), max(axes), first_clear))


if __name__ == '__main__':
    check()
