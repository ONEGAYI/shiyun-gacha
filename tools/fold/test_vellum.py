"""用 Blender -b --factory-startup --python-exit-code 1 -P tools/fold/test_vellum.py 验证纸雕。"""
from math import dist
from pathlib import Path
import sys


def verify(bind):
    import bpy
    import numpy as np
    from mathutils import Vector
    from tools.fold import score

    s = bpy.context.scene
    animate = bind()
    ob = s.objects
    assert not any(o.type in ('LIGHT', 'CAMERA') for o in ob)
    for f in range(score.COUNT):
        animate(f)

    # 图样必须在有厚度的纸片上，图像随场景打包，不能靠屏幕贴片或外部缓存。
    def textures(objects):
        for o in objects:
            if o.type != 'MESH':
                continue
            for m in o.data.materials:
                for n in m.node_tree.nodes:
                    if n.type == 'TEX_IMAGE' and n.image and n.outputs[0].is_linked:
                        yield n.image

    ink = set(textures(ob))
    assert ink and all(im.packed_file for im in ink), '纸上缺少随场景打包的原画纹理'
    assert {'01.png','02.png','03.png'} <= {Path(im.filepath).name for im in ink}
    assert len(set(textures([ob['江岸']]))) >= 2, '桥塔和山纸需各有纹理'
    # 只使用桥塔、素纸和山带，不把 01、02 的月牙或 03 的月印烙在任何一面。
    for o in ob:
        if o.type != 'MESH' or not o.data.uv_layers:
            continue
        uv = o.data.uv_layers.active.data
        for face in o.data.polygons:
            m = o.data.materials[face.material_index]
            for n in m.node_tree.nodes:
                if n.type != 'TEX_IMAGE' or not n.image or n.inputs['Vector'].is_linked:
                    continue
                ref = Path(n.image.filepath).name
                for j in face.loop_indices:
                    u,v = uv[j].uv
                    x,y = 941*u, 1672*(1-v)
                    assert 0 <= u <= 1 and 0 <= v <= 1
                    if ref == '01.png':
                        assert y > 400
                    elif ref == '02.png':
                        assert y > 1120
                    elif ref == '03.png':
                        assert ((x-470)/111)**2 + ((y-712)/68)**2 > 1
    for i in range(4):
        for part in ('壁', '页'):
            leaf = ob[f'{part}{i}']
            assert len(set(textures([leaf]))) >= 2, (part, i)
            assert max(abs(v.co.z) for v in leaf.data.vertices) <= .0801, (part, i)
    city = ob['江岸']
    waves = [o for o in city.children if o.name.startswith('浮光')]
    assert len(waves) == 6
    positions = []
    for f in range(score.COUNT):
        s.frame_set(f+1)
        b = Vector((0, 0, score.bed(f)))
        assert dist(ob['匣底'].matrix_world.translation, b) < .001
        for i in range(4):
            p = score.page(i, f)
            for lid, part in enumerate(('壁', '页')):
                mat = ob[f'{part}{i}'].matrix_world
                for x, y in p.outline(lid):
                    assert dist(mat @ Vector((x,y,0)), b + Vector(p.at(x,y,lid=lid))) < .001
                if not lid:
                    # 立壁收边最宽处 9.915，侧面翻起过程中也不能穿过相邻页端。
                    dx,dy = p.direction
                    radial = min((mat @ Vector(pt)).dot(Vector((dx,dy,0)))
                                 for pt in ob[f'壁{i}'].bound_box)
                    assert radial > 9.915, (f,i,radial)
        dg = bpy.context.evaluated_depsgraph_get()
        high = 0.
        for original in [city,*waves]:
            o = original.evaluated_get(dg)
            xyz = np.empty(len(o.data.vertices)*3, np.float32)
            o.data.vertices.foreach_get('co', xyz)
            m = np.array(o.matrix_world)
            pts = xyz.reshape(-1,3) @ m[:3,:3].T + m[:3,3] - b
            if original == city and f == 0:
                # 先在 01 上认出两塔、桥冠、拱洞顶和两拱脚。随后追踪同一批实物顶点。
                targets = [(195,609),(706,617),(477,846),(478,910),(325,1003),(631,993)]
                view = score.camera(f)
                pixels = np.array([view.project(p+b) for p in pts])*(941,1672)
                marks = [np.linalg.norm(pixels-uv,axis=1).argmin() for uv in targets]
                assert np.max(np.abs(pixels[marks]-targets)) < 7
            if original == city and f == 221:
                view = score.camera(f)
                frame = np.array([view.project(p+b) for p in pts[marks]])*(540,960)
                left,right,crown,arch,l,r = frame
                opening = (l[1]+r[1])*.5 - arch[1]
                print('F221 540x960 双塔、桥冠、拱洞顶、两拱脚',frame.round(1),'洞高',opening)
                assert opening > 10, opening
                assert abs(crown[0]-270) < 15 and 582 < crown[1] < 591
                assert left[0] < 190 and right[0] > 345
                # 拱脚向两侧展开后，检查整段切口到圆心的最近距离，而非仅检查端点。
                edges = np.empty(len(o.data.edges)*2, np.int32)
                o.data.edges.foreach_get('vertices',edges)
                a,b2 = pts[edges.reshape(-1,2),:2].transpose(1,0,2)
                u = b2-a
                t = np.clip(-(a*u).sum(1)/np.maximum((u*u).sum(1),1e-12),0,1)
                nearest = np.min(np.linalg.norm(a+u*t[:,None],axis=1))
                print('F221 江岸切口最近半径 cm',nearest)
                assert nearest > 4.67
            high = max(high, pts[:,2].max())
            assert np.max(np.abs(pts[:,:2])) < 9.84, (f,o.name,pts.min(0),pts.max(0))
            if f >= 155:
                # 桥脚现在向两侧包抄：按半径检验 4.67cm 的整个承力圈，不能只看纵坐标。
                visible = pts[pts[:,2] > .0601]
                if original == city:
                    radius = np.linalg.norm(visible[:,:2],axis=1).min()
                    assert radius > 4.67, (f,radius)
                else:
                    assert np.abs(visible[:,0]).min() > 3.65
        if f <= 45:
            assert .80 < high < 1.4, (f, high)
        if f >= 139:
            assert high < .18, (f, high)
        positions.append([o.location.x for o in waves])
    assert all(max(xs)-min(xs) > .25 for xs in zip(*positions)), '六层水光均需游动'
    print('VELLUM OK', len(ink), 'packed textures;', len(city.data.polygons), 'relief faces')


if __name__ == '__main__':
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    from tools.fold import vellum
    assert not bpy.context.scene.objects
    verify(vellum.bind)
