"""用 Blender -b --factory-startup --python-exit-code 1 -P tools/fold/test_braise.py。"""
from math import dist
from pathlib import Path
import sys


def verify():
    sys.dont_write_bytecode = True
    import bpy
    import numpy as np
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from tools.fold import score
    bpy.ops.wm.read_factory_settings(use_empty=True)
    from tools.fold import braise
    scene = bpy.context.scene
    assert len(scene.objects) == 0
    animate = braise.bind()
    for f in range(score.COUNT):
        animate(f)

    obj = scene.objects
    assert '托圈' not in obj and '月痕' not in obj and all(o.type in ('MESH','EMPTY') for o in obj)
    root = obj['食器']
    steam = [o for o in obj if o.name.startswith('氤氲')]
    assert steam and all(o.parent is None and not o.visible_shadow for o in steam)
    for f in range(score.COUNT):
        scene.frame_set(f+1)
        dish = score.meal(f)
        assert dist(root.location, dish.xyz) < .0001, f
        assert dist(root.scale, (dish.size,)*3) < .0001, f
        assert dist(root.rotation_euler, (.5*dish.tilt, dish.tilt, dish.turn)) < .0001, f
        if f < 187:
            assert all(o.scale.length < .0001 for o in steam), f
        if f in (194,221,299):
            assert all(o.dimensions.z > 3. and o.location.z > dish.xyz[2]+6 for o in steam)

    def local(o):
        xyz = np.empty(len(o.data.vertices)*3, np.float32)
        o.data.vertices.foreach_get('co', xyz)
        m = np.array(root.matrix_world.inverted() @ o.matrix_world)
        return xyz.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]

    solids = [o for o in root.children_recursive if o.type == 'MESH']
    cloud = np.vstack([local(o) for o in solids])
    r = np.linalg.norm(cloud[:, :2], axis=1)
    z = cloud[:, 2]
    foot = r[z < .0001]
    print('食器', cloud.min(0), cloud.max(0), '半径', r.max(), '足圈', foot.min(), foot.max())
    assert abs(z.min()) < .0001 and z.max() < 7.80 and 9.30 < r.max() < 9.65
    assert dist((foot.min(),foot.max()), (4.,4.38)) < .001

    def geometry(o):
        return BVHTree.FromPolygons(local(o), [p.vertices[:] for p in o.data.polygons])

    cuts = [o for o in solids if o.name.startswith('红烧五花')]
    assert len(cuts) == 8, len(cuts)
    surfaces = []
    for o in cuts:
        xyz = local(o)
        assert min(np.ptp(xyz, axis=0)) > 2., o.name
        assert xyz[:,2].min() < 4.73 and xyz[:,2].max() > 6.65, o.name
        tree = geometry(o)
        for other_name, other in surfaces:
            assert not tree.overlap(other), (o.name, other_name)
        surfaces.append((o.name, tree))
    for page in ('05.png','06.png'):
        assert bpy.data.images[page].packed_file

    named = {o.name.removeprefix('Kitchen.'):o for o in solids}
    bowl = geometry(named['双弦饭碗'])
    bed, sauce = geometry(named['米山']), geometry(named['酱汁'])
    for name, tree in surfaces:
        assert tree.overlap(bed), name
        assert not tree.overlap(bowl), name
    assert bed.overlap(sauce)
    for other in (bed, sauce, geometry(obj['粒粒'])):
        assert not bowl.overlap(other)

    greens = geometry(obj['菜心'])
    leaf = local(obj['菜心'])
    assert leaf[:,0].min() > 2.0 and np.ptp(leaf[:,1]) > 6 and leaf[:,2].max() > 7
    assert greens.overlap(bed) and not greens.overlap(bowl)
    for name, tree in surfaces:
        assert not tree.overlap(greens), name

    rings = [geometry(o) for o in solids if o.name.startswith('葱圈')]
    assert len(rings) == 5
    for ring in rings:
        assert sum(bool(tree.overlap(ring)) for _, tree in surfaces) == 1

    # 从 F221 机位瞄向正前方的足圈，视线不能先被碗腹拦住。
    scene.frame_set(222)
    eye = root.matrix_world.inverted() @ Vector(score.camera(221).eye)
    toe = Vector((eye.x,eye.y,0)).normalized()*4.4
    toe.z = .20
    visible = bowl.ray_cast(eye, toe-eye)[0]
    assert visible is not None and visible.z < .5, visible
    print('F221 足边命中', visible, '五花',len(cuts), '葱圈',len(rings), '蒸汽',len(steam))
    print('BRAISE OK', flush=True)


if __name__ == '__main__':
    verify()
