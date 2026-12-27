"""blender -b --factory-startup --python-exit-code 1 -P tools/sparrow/test_feather.py"""
from math import radians
from pathlib import Path
import sys
from types import SimpleNamespace


def check():
    import bpy
    from mathutils import Matrix, Vector

    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    scene = bpy.context.scene
    before = set(scene.objects)
    import feather
    assert set(scene.objects) == before
    pose = feather.build()
    bird = set(scene.objects) - before
    assert before <= set(scene.objects)
    assert all(o.type in ('EMPTY', 'MESH') for o in bird)
    assert all(not o.constraints and not o.animation_data and not o.modifiers for o in bird)
    meshes = {o.name: o.data for o in bird if o.type == 'MESH'}
    assert all(m.materials and not m.validate() for m in meshes.values())
    for mat in {m.materials[0] for m in meshes.values()}:
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        assert bsdf.inputs["Base Color"].default_value[:] == mat.diffuse_color[:], mat.name
        assert bsdf.inputs["Roughness"].default_value == mat.roughness, mat.name

    def vertices(label):
        obj = scene.objects['Bird.' + label]
        return [obj.matrix_world @ v.co for v in obj.data.vertices]

    def extent(label, axis):
        xs = [p[axis] for p in vertices(label)]
        return max(xs) - min(xs)

    def show(**kwargs):
        p = SimpleNamespace(t=0., body=(0, 0, 0), yaw=0., tilt=0., squash=1., wing=0., blink=0.,
                            grip=(1., 1.), feet=((1.7, 0, -7.2), (-1.7, 0, -7.2)), opening=0., angle=0.)
        vars(p).update(kwargs)
        pose(p)
        bpy.context.view_layer.update()
        assert set(scene.objects) == before | bird
        assert meshes == {o.name: o.data for o in bird if o.type == 'MESH'}
        rot = Matrix.Rotation(radians(p.yaw), 3, 'Z') @ Matrix.Rotation(radians(-p.tilt), 3, 'Y')
        tip = Vector(p.body) + rot @ Vector((9.5, 0, 4))
        assert min((v - tip).length for v in vertices('beak')) < 1e-4
        for i, side in enumerate(('near', 'far')):
            # 掌底真落在杆顶；抓握的前趾与后趾要绕过杆腰，离杆后落台不能插穿平面。
            base = Vector(p.feet[i])
            frame = (Matrix.Rotation(radians(p.opening), 3, 'Z')
                     @ Matrix.Rotation(radians(p.angle), 3, 'Y')) if p.grip[i] else Matrix.Identity(3)
            contact = base + frame @ Vector((0, 0, .85))
            palm = vertices('palm.' + side)
            assert min((v - contact).length for v in palm) < 1e-4
            toes = [frame.transposed() @ (v - base)
                    for j in range(4) for v in vertices(f'toe.{side}.{j}')]
            if p.grip[i]:
                assert min((v.y**2 + v.z**2)**.5 for v in toes) > .84
                assert all(any(v.y * d > .75 and v.z < -.3 for v in toes) for d in (-1, 1))
            else:
                assert min(v.z for v in toes) > .849
            leg = vertices('leg.' + side)
            assert min((v - Vector(p.body)).length for v in leg) < 4.9
            assert min((v - contact).length for v in leg) < .45
        return {o.name: o.matrix_world.copy() for o in bird}

    folded = show()
    for axis, diameter in enumerate((11.2, 9.2, 10.2)):
        assert abs(extent('belly', axis) - diameter) < .01
    # 越过肩部后，颈背应持续上升，避免后脑和身体像两颗球相交。
    assert max(v.z for o in bird if o.type == 'MESH' for v in (o.matrix_world @ a.co for a in o.data.vertices)
               if -.90 < v.x < -.50) > 5.80
    assert extent('eye.near', 2) > 1.2
    assert extent('glint.near', 2) > .25
    assert max(v.z for v in vertices('primary.near.0')) < 3
    show(wing=1., blink=1.)
    assert extent('eye.near', 2) < .23
    assert extent('glint.near', 2) < .02
    for side in ('near', 'far'):
        assert max(v.z for v in vertices('primary.' + side + '.0')) > 8
    show(body=(-9.4, -12, 31.6), yaw=71, tilt=-17, squash=.81, angle=59.5, opening=16,
         feet=((-7.1, -10.2, 23.6), (-8.5, -10.9, 26.1)), grip=(1., 0.), wing=.6)
    show(body=(1, -7, 6), yaw=90, tilt=25, squash=1.1, angle=59.5, opening=77,
         feet=((2, -8, -.85), (-1, -8, -.85)), grip=(0., 0.))
    assert show() == folded, "乱序取帧不能改变几何或积累姿势"
    print(f"Feather OK: {len(meshes)} meshes, {sum(len(m.vertices) for m in meshes.values())} vertices")


if __name__ == '__main__':
    check()
