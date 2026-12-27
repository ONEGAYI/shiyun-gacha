"""在 Blender 中对 build(parent) 的成品调用 check(parent)。直接运行检查源几何和倾角。"""
from math import hypot, isfinite


def _check(parts):
    assert {'青花瓷', '清汤', '金油花', '葱花', '紫菜', '蛋皮丝'} <= parts.keys()
    tris = 0
    for label, (xyz, faces) in parts.items():
        assert xyz and faces and all(isfinite(c) for p in xyz for c in p), label
        tris += sum(len(f) - 2 for f in faces)
        if label != '青花瓷':
            assert max(hypot(x, y) for x, y, z in xyz) < 8.4, label
            assert min(p[2] for p in xyz) > 3., label
    assert tris <= 200_000, tris

    bowl, _ = parts['青花瓷']
    for axis in (0, 1):
        lo, hi = min(p[axis] for p in bowl), max(p[axis] for p in bowl)
        assert abs(hi + lo) < .04 and 17.2 <= hi - lo <= 18., (axis, lo, hi)
    assert 6.4 <= max(z for x, y, z in bowl) <= 7.
    assert abs(min(z for x, y, z in bowl)) < .001
    foot = [(x, y) for x, y, z in bowl if abs(z) < .001]
    assert min(hypot(x, y) for x, y in foot) > 2.
    assert all(max(s*p[i] for p in foot) > 2.8 for i in (0, 1) for s in (-1, 1))

    water, _ = parts['清汤']
    assert all(5.9 < z < 6.2 for x, y, z in water)
    assert max(hypot(x, y) for x, y, z in water) > 8.
    for label in ('金油花', '紫菜', '蛋皮丝', '葱花'):
        levels = [z for x, y, z in parts[label][0]]
        assert min(levels) < 6.02 < max(levels), label

    parcels = [label for label in parts if label.startswith('兜皮')]
    assert 7 <= len(parcels) <= 10
    tops = []
    for label in parcels:
        skin = parts[label][0]
        assert min(p[2] for p in skin) < 5.9
        tops.append(max(p[2] for p in skin))
        core = parts[label.replace('兜皮', '鲜肉')][0]
        for axis in (0, 1, 2):
            for sign in (-1, 1):
                assert max(sign*p[axis] for p in core) < max(sign*p[axis] for p in skin), label
    assert min(tops) > 6.25 and max(tops) - min(tops) > .35, tops
    return dict(parcels=len(parcels), triangles=tris, height=max(tops))


def check(parent):
    """只看这份菜，坐标相对托盘上的碗心，和摄影机、托盘变换无关。"""
    from mathutils.bvhtree import BVHTree

    pivot, = [ob for ob in parent.children if ob.get('river_float')]
    assert pivot.type == 'EMPTY' and abs(pivot.location.z-6.) < 1.e-4
    parts = {}
    for ob in parent.children_recursive:
        label = ob.get('river_part')
        if not label:
            continue
        assert ob.parent == (parent if label == '青花瓷' else pivot), label
        assert ob.type == 'MESH' and not ob.modifiers, label
        assert ob.active_material.use_nodes and not ob.hide_render, label
        m = ob.matrix_local if ob.parent == parent else pivot.matrix_local @ ob.matrix_local
        assert label not in parts
        parts[label] = ([tuple(m @ v.co) for v in ob.data.vertices],
                        [tuple(f.vertices) for f in ob.data.polygons])
    result = _check(parts)
    bowl = BVHTree.FromPolygons(*parts['青花瓷'])
    assert bowl.overlap(BVHTree.FromPolygons(*parts['清汤'])), '汤沿与碗壁脱开'
    skins = {}
    for label in parts:
        if label.startswith('兜皮'):
            skin = BVHTree.FromPolygons(*parts[label])
            meat = BVHTree.FromPolygons(*parts[label.replace('兜皮', '鲜肉')])
            assert not skin.overlap(meat), label + '露馅'
            assert not bowl.overlap(skin), label + '穿碗'
            for other, tree in skins.items():
                assert not skin.overlap(tree), f'{label}与{other}相穿'
            skins[label] = skin
    _check_animation()
    return result


def _check_animation():
    from wontons import animate

    class Pivot:
        def get(self, key):
            return key == 'river_float'

        def keyframe_insert(self, data_path, frame):
            assert data_path == 'rotation_euler'
            if frame in samples:
                assert samples[frame] == tuple(self.rotation_euler)
            samples[frame] = tuple(self.rotation_euler)

    class Bowl:
        children = [Pivot()]

    samples = {}
    # 允许在实拍中单独寻到任一帧。落座时向运动方向（-X,-Y）涌起，再回荡。
    for frame in [525, 416, 380, *range(411, 465)]:
        animate(Bowl(), frame)
    assert all(samples[i] == (0., 0., 0.) for i in [380,411,464,525])
    assert samples[416][0] < 0 < samples[416][1] and samples[428][1] < 0
    assert .08 < max(hypot(x,y)*8.3 for x,y,z in samples.values()) < .15
    assert max(hypot(x,y)*8.3 for i,(x,y,z) in samples.items() if i>445) < .01


if __name__ == '__main__':
    from wontons import _course

    print(_check({p.label: (p.xyz, p.faces) for p in _course()}))
    _check_animation()
