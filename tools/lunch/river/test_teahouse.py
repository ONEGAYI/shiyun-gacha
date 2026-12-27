"""镜头净空和建筑实尺。普通 Python 检查网格；Blender 由调用方在 build 后调用 check。"""
from math import isfinite


def _verify(meshes):
    # 留出整段穿越的宽度，而不只是检查光心射线。逐面检查，能抓到整张封窗面。
    clear = {
        "河面进近": (-610, 62, -860, -106, -95, 125),
        "窗洞": (-62, 62, -106, -54, 4, 119),
        "餐桌": (-72, 72, -39, 39, -75.99, 119),
    }
    bounds = {}
    triangles = 0
    gables = set()
    paper = []
    lattice = []
    for name, verts, faces in meshes:
        assert verts and all(isfinite(v) for point in verts for v in point), name
        bounds[name] = tuple(v for a in zip(*verts) for v in (min(a), max(a)))
        for face in faces:
            triangles += len(face) - 2
            x, y, z = zip(*(verts[i] for i in face))
            # 入窗时会仰见右山墙。横梁上方须有承接屋面的实墙，不能露出天空。
            if min(y) <= 117 <= max(y) and min(z) <= 194 <= max(z):
                for side in (-1, 1):
                    if all(160 < side*u < 190 for u in x):
                        gables.add(side)
            if name == "Screen" and min(z) < 55 < max(z):
                # 从桌心朝 +X 望，先见细棂再见整幅窗纸。
                if max(y)-min(y) > 300:
                    paper.extend(x)
                elif 10 < min(y) < max(y) < 65:
                    lattice.extend(x)
            for purpose, (l, r, front, back, low, high) in clear.items():
                if (min(y) <= back and max(y) >= front and min(x) <= r and max(x) >= l
                        and min(z) <= high and max(z) >= low):
                    raise AssertionError((purpose, name, x, y, z))
    assert triangles < 350_000, triangles
    assert gables == {-1, 1}, ("山墙漏天", gables)
    assert max(lattice) < min(paper), ("窗纸在木格前", max(lattice), min(paper))
    l, r, front, back, low, high = bounds["Window"]
    assert -196 < l < -170 and r > 170 and front < -78 < back and back - front > 10
    assert low < 0 and high > 119
    assert bounds["Eaves"][4] >= 134 and bounds["Eaves"][2] < -125
    floor = bounds["Floor"]
    assert floor[0] < -72 and floor[1] > 72 and floor[2] < -39 and floor[3] > 39
    assert abs(floor[5] + 76) < .01
    assert 246 <= bounds["Hall"][2] < 270 < bounds["Garden"][2]
    assert bounds["Garden"][0] >= -200 and bounds["Garden"][4] < -115, "院墙越岸或悬空"
    assert 110 < bounds["Cabinet"][2] < bounds["Hall"][2] - 20
    l, r, front, back, low, high = bounds["River"]
    assert l < -900 and r > 200 and front < -860 and back > 1100
    assert -117 < low < -115 < high < -113
    assert bounds["Bank"][2] < 1250 < bounds["Bank"][3] and bounds["Bank"][5] > 270
    print(f"Tea pavilion: {len(bounds)} meshes, {triangles} triangles")


def check():
    """只看已入景的茶亭，允许同场已有灯光、相机、桌面和餐具。"""
    import bpy
    _verify((obj.name.removeprefix("Tea."), [tuple(obj.matrix_world @ v.co) for v in obj.data.vertices],
             (p.vertices[:] for p in obj.data.polygons))
            for obj in bpy.context.scene.objects if obj.type == 'MESH' and obj.name.startswith("Tea."))


if __name__ == "__main__":
    import teahouse
    _verify((part.name, part.verts, part.faces) for part in teahouse._geometry())
