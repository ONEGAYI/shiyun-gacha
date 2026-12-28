"""Blender -b --factory-startup --python-exit-code 1 -P tools/fold/test_tray.py [-- <已有输出目录>]"""
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory


def colors(tmp, png, v, f):
    import bpy
    import numpy as np

    # Android 以 PNG 顶边为 v=0，GL_CLAMP_TO_EDGE 不会绕回另一侧。
    assert png.startswith(b'\x89PNG\r\n\x1a\n') and png.endswith(b'IEND\xaeB`\x82')
    path = Path(tmp) / 'atlas.png'
    path.write_bytes(png)
    image = bpy.data.images.load(str(path))
    w, h = image.size
    pixels = np.empty((h, w, 4), np.float32)
    image.pixels.foreach_get(pixels.ravel())
    bpy.data.images.remove(image)
    uv = v[:, 12:]
    ink = uv[:, 0] >= 0
    assert np.all(uv[~ink] == -1) and np.all(ink[f] == ink[f[:, :1]])
    assert np.all(np.ptp(uv[f], axis=1) < .1)  # 不能用一个三角形跨过图集接缝
    xy = uv[ink] * [w, h]
    assert np.all(xy >= 16) and np.all(xy <= [w-16, h-16])
    mobile = v[:, 11] == 1
    assert np.all(xy[~mobile[ink], 1] <= 256-16)
    cuts = xy[mobile[ink]] - [0, 256]
    assert np.all(cuts[:, 1] >= 16)
    margin = cuts % [320, 192]
    assert np.all(margin >= 16) and np.all(margin <= [320-16, 192-16])
    u, t = xy.astype(int).T
    paint = v[:, 6:9].copy()
    paint[ink] *= pixels[h-1-t, u, :3]

    # 糖色不是常量棕块：既有压暗的肉皮，也有透亮的脂层。米粒分干、湿两色。
    pork = paint[ink & mobile]
    glaze = paint[ink & ~mobile]
    grains = np.isclose(v[:, 9], .30)
    rice = paint[grains]
    leaves = paint[~ink & mobile]
    assert np.ptp(pork[:, 0]) > .45 and np.median(pork[:, 0] - pork[:, 1]) > .25
    assert .5 < np.median(glaze[:, 1]) < .85 and glaze[:, 0].min() < .35
    assert rice[:, 2].max() > .65 and rice[:, 2].min() < .20
    assert np.count_nonzero(leaves[:, 1] > leaves[:, 0] + .08) > 100
    print('atlas', w, h, 'median sRGB', {name: np.median(rgb, axis=0).astype(float).round(3).tolist()
          for name, rgb in [('肉', pork), ('釉', glaze), ('米', rice), ('青', leaves)]})

    # F239、F299 近景：不能把瓷器的整条窗格光照在切面上（strip 从 gloss=.62 开始）。
    sides = ink & mobile & (np.abs(v[:, 4]) < .12)
    assert sides.any() and (1. - v[sides, 9]).max() <= .62
    # 外圈白饭在足量环境反光下仍可读成一粒粒米，不被相邻米粒的 AO 压成灰砂。
    white = grains & (paint[:, 2] > .65)
    assert np.median(v[white, 10]) > .8


def placement(v, f):
    import numpy as np
    from mathutils.bvhtree import BVHTree

    points = (v[:, :3] * 18.66).tolist()

    def surface(mask):
        return BVHTree.FromPolygons(points, f[mask[f[:, 0]]].tolist(), all_triangles=True)

    moving = v[:, 11] == 1
    ink = v[:, 12] >= 0
    meat = surface(moving & ink)
    # 原版八块肉，-Y 侧的三块在最前；若额外叠加早餐偏航，中心剖面也会偏移。
    for x, z in [(-4.01, 2.82), (-.45, 3.99), (2.92, 3.06), (-4.58, -.58),
                 (-.97, .54), (2.45, -.25), (-2.61, -3.72), (.85, -3.20)]:
        top = meat.ray_cast((x, 9., z), (0., -1., 0.))[0]
        assert top is not None and 6.8 < top.y < 7.45, (x, z, top)
    rice = surface(~moving & ~ink)
    bowl = surface(~moving & ink)
    greens = surface(moving & ~ink)
    assert meat.overlap(rice) and greens.overlap(rice) and greens.overlap(meat)
    assert not any(bowl.overlap(food) for food in (rice, meat, greens))
    print('八块五花在位，葱圈接肉、菜心落饭，食材不穿碗')


def verify():
    sys.dont_write_bytecode = True
    import numpy as np

    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(root))
    (root / 'build').mkdir(exist_ok=True)
    with TemporaryDirectory(dir=root / 'build') as tmp:
        if '--' in sys.argv:
            folder = Path(sys.argv[sys.argv.index('--') + 1])
        else:
            from tools.fold import tray
            folder = Path(tmp) / 'mesh'
            tray.export(folder)
            assert [p.name for p in folder.iterdir()] == ['braise.tray']

        # 按 TrayGLMesh 的小端布局独立读取，预算与早餐实物检查一致。
        data = (folder / 'braise.tray').read_bytes()
        magic, count, size, png = struct.unpack_from('<4siii', data)
        print('TR01', count, 'vertices', size//3, 'triangles', png, 'PNG bytes')
        assert magic == b'TR01' and 0 < count < 65536
        assert 0 < size <= 75000*3 and size % 3 == 0
        assert 16 + count*56 + size*4 + png == len(data)
        v = np.frombuffer(data, '<f4', count*14, 16).reshape(-1, 14)
        f = np.frombuffer(data, '<u4', size, 16 + count*56).reshape(-1, 3)
        np.testing.assert_array_equal(np.unique(f), np.arange(count))
        assert np.isfinite(v).all() and ((0 <= v[:, 6:12]) & (v[:, 6:12] <= 1)).all()
        assert .31 <= v[:, 10].min() < .85 and v[:, 10].max() > .97
        np.testing.assert_allclose(np.linalg.norm(v[:, 3:6], axis=1), 1., atol=1e-5)
        a, b, c = v[f, :3].astype(float).transpose(1, 0, 2)
        cross = np.cross(b-a, c-a)
        assert np.all(np.linalg.norm(cross, axis=1) > 0) and (cross*a).sum() > 0

        # 以月印处为支点。口径和足圈来自原作，手机使用 +Y 朝上、+Z 朝前。
        x, height, front = v[:, :3].T * 18.66
        radius = np.hypot(x, front)
        foot = radius[height < .0001]
        np.testing.assert_allclose([foot.min(), foot.max(), height.min()], [4., 4.38, 0], atol=.0001)
        np.testing.assert_allclose([np.ptp(x), np.ptp(front)], 18.66, atol=.0001)
        assert 7.45 < height.max() < 7.8
        moving = v[:, 11]
        assert set(moving) == {0., 1.} and np.all(np.ptp(moving[f], axis=1) == 0)
        assert np.all(moving[(height < 4.) | (radius > 8.8)] == 0)
        assert np.all(moving[height > 5.1] == 1)

        colors(tmp, data[len(data)-png:], v, f)
        placement(v, f)
        print('BRAISE TRAY OK', flush=True)


if __name__ == '__main__':
    verify()
