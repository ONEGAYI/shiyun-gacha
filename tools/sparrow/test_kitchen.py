"""blender -b --factory-startup --python-exit-code 1 -P tools/sparrow/test_kitchen.py"""
from importlib.util import module_from_spec, spec_from_file_location
from math import hypot, isfinite
from pathlib import Path
from types import SimpleNamespace


def check():
    import bmesh
    import bpy

    scene = bpy.context.scene
    old = set(scene.objects)
    camera, world = scene.camera, scene.world
    spec = spec_from_file_location("sparrow_kitchen", Path(__file__).with_name("kitchen.py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    assert old == set(scene.objects), "导入厨房不得修改场景"

    pose = module.build()
    assert callable(pose)
    objects = set(scene.objects) - old
    assert old <= set(scene.objects) and all(o.type == "MESH" for o in objects)
    assert camera == scene.camera and world == scene.world

    def snapshot(t):
        pose(SimpleNamespace(t=t))
        bpy.context.view_layer.update()
        assert set(scene.objects) == old | objects
        return {o.name: (o.data, o.matrix_world.copy()) for o in objects}

    end = snapshot(9)
    snapshot(0)
    snapshot(5.16)
    assert snapshot(9) == end, "跳帧后布景不一致"
    # Blender 5.3 的材质默认带节点，单改视口颜色会让 Cycles 输出一片白。
    for mat in {m for obj in objects for m in obj.data.materials}:
        bsdf = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        assert bsdf.inputs["Base Color"].default_value[:] == mat.diffuse_color[:], mat.name
        assert bsdf.inputs["Roughness"].default_value >= .7, mat.name
    bounds = {}
    triangles = 0
    for obj in objects:
        assert obj.data.materials, obj.name
        mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        points = [obj.matrix_world @ v.co for v in mesh.vertices]
        assert points and all(isfinite(c) for v in points for c in v), obj.name
        bounds[obj.name] = tuple(round(x, 4) for axis in zip(*points) for x in (min(axis), max(axis)))
        assert bounds[obj.name][2] >= 12, ("侵入窗前", obj.name)
        triangles += sum(len(f.vertices) - 2 for f in mesh.polygons)
        if obj.name.startswith(("Kitchen.Bao", "Kitchen.Plate")):
            bm = bmesh.new()
            bm.from_mesh(mesh)
            assert all(e.is_manifold and e.is_contiguous for e in bm.edges), obj.name
            assert bm.calc_volume(signed=True) > 0, obj.name
            bm.free()

    left, right, front, back, _, top = bounds["Kitchen.Table"]
    assert left == -right and (front, back, top) == (15, 95, -2)
    assert bounds["Kitchen.Plate"][:5] == (-12, 12, 29, 53, top)
    plate = scene.objects["Kitchen.Plate"]
    buns = [o for o in objects if o.name.startswith("Kitchen.Bao")]
    assert len(buns) == 3
    assert buns[0].active_material.diffuse_color[1] > plate.active_material.diffuse_color[1] > (
        scene.objects["Kitchen.Table"].active_material.diffuse_color[1])
    circles = []
    for bun in buns:
        x, y, _ = bun.location
        radius = max(hypot(v.co.x, v.co.y) for v in bun.data.vertices)
        assert hypot(x, y - 41) + radius < 11, ("压到碟口", bun.name)
        for xx, yy, rr in circles:
            assert hypot(xx - x, yy - y) >= rr + radius, ("包子相交", bun.name)
        circles.append((x, y, radius))
        # 沿实物底面四周向下投射，既要贴碟，也不能嵌入倾斜的碟沿。
        low = bounds[bun.name][4]
        assert 5 < bounds[bun.name][5] < 8
        for dx, dy in ((0, 0), (2, 0), (-2, 0), (0, 2), (0, -2)):
            origin = (x+dx-plate.location.x, y+dy-plate.location.y, low+.03-plate.location.z)
            hit, point, _, _ = plate.ray_cast(origin, (0, 0, -1))
            assert hit and abs(point.z + plate.location.z - low) < .001, bun.name
    print(f"Kitchen: {len(objects)} meshes, {triangles} triangles, plate {bounds['Kitchen.Plate']}, "
          f"bun tops {[bounds[o.name][5] for o in buns]}")


if __name__ == "__main__":
    check()
