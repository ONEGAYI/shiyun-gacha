"""在 Blender -b 下核对减面后真正装入手机食器的米饭。可传 -- <已有输出目录>。"""
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory


def grains(faces):
    # 以实际连通关系分粒，不要求每粒使用相同拓扑或连续的点号。
    neighbors = {}
    for a, b, c in faces:
        neighbors.setdefault(a, set()).update((b, c))
        neighbors.setdefault(b, set()).update((c, a))
        neighbors.setdefault(c, set()).update((a, b))
    while neighbors:
        i, todo = neighbors.popitem()
        ids = [i]
        while todo:
            j = todo.pop()
            if j in neighbors:
                ids.append(j)
                todo.update(neighbors.pop(j))
        yield ids


def check(folder):
    import numpy as np
    from mathutils.bvhtree import BVHTree

    data = (folder / 'braise.tray').read_bytes()
    magic, n, size, _ = struct.unpack_from('<4siii', data)
    assert magic == b'TR01'
    v = np.frombuffer(data, '<f4', n*14, 16).reshape(-1, 14)
    f = np.frombuffer(data, '<u4', size, 16 + n*56).reshape(-1, 3)
    xyz = v[:, :3] * 18.66  # TR01 手机坐标，+Y 朝上，厘米
    pearl = np.isclose(v[:, 9], .30)
    grain_faces = f[pearl[f[:, 0]]]
    bed_faces = f[np.isclose(v[f[:, 0], 9], .44)]
    points = xyz.tolist()
    bed = BVHTree.FromPolygons(points, bed_faces.tolist(), all_triangles=True)
    grains_mesh = BVHTree.FromPolygons(points, grain_faces.tolist(), all_triangles=True)
    touching = {grain_faces[i, 0] for i, _ in grains_mesh.overlap(bed)}
    sauce_faces = f[np.isclose(v[f[:, 0], 9], .18)]
    sauce = BVHTree.FromPolygons(points, sauce_faces.tolist(), all_triangles=True)
    stained = {grain_faces[i, 0] for i, _ in grains_mesh.overlap(sauce)}
    gradients, dims = [], []
    clusters = list(grains(grain_faces))
    for ids in clusters:
        assert not touching.isdisjoint(ids), '米粒未贴合饭团'
        if not stained.isdisjoint(ids):
            gradients.append(np.ptp(v[ids, 8]))
        if np.median(v[ids, 8]) <= .65:
            continue
        p = xyz[ids]
        # 随机朝向的卧粒，以水平主轴测长短径；酱里被盖住的米不计。
        xz = p[:, ::2]
        _, axes = np.linalg.eigh(np.cov(xz.T))
        width, length = np.ptp(xz @ axes, axis=0)
        dims.append((length, width, np.ptp(p[:, 1])))
    assert dims and gradients, '需要露出的白饭和与酱汁接触的米粒'
    length, width, height = np.asarray(dims).T
    print('贴合饭底', len(clusters), '其中白粒', len(length), '长宽高 cm', np.median(dims, axis=0).round(3),
          '长宽比', round(np.median(length/width), 2), '长高比', round(np.median(length/height), 2))
    # 蒸胀的米粒要有明确长轴和扁厚度，不能减成小方粒或碎三角。
    assert .43 < np.median(length) < .75
    assert np.median(length / width) > 1.6 and np.median(length / height) > 2.

    # 跨过几个小饭团应有约一粒厚的高低差；同半径测量，剔除整碗的拱面。
    covered, reliefs = [], []
    for radius in (7.2, 7.6, 8.25):
        heights = []
        for a in np.linspace(0., 2*np.pi, 180, endpoint=False):
            eye = (radius*np.cos(a), 8., radius*np.sin(a))
            hit = bed.ray_cast(eye, (0., -1., 0.))[0]
            grain = grains_mesh.ray_cast(eye, (0., -1., 0.))[0]
            heights.append(hit.y)
            covered.append(grain is not None and grain.y > hit.y)
        reliefs.append(np.ptp(np.quantile(heights, [.10, .90])))
    relief = np.median(reliefs)
    print('饭团起伏 cm', round(relief, 3), '表层卧粒覆盖率', round(np.mean(covered), 3))
    assert .12 < relief < .45
    assert np.mean(covered) > 2/3, '外圈仍是光滑饭底上零星撒米'

    # 白饭染成琥珀色时，蓝通道下降最明显。外沿加上接触影仍应浅亮。
    outside = np.hypot(xyz[:, 0], xyz[:, 2]) > 7.6
    dry = np.isclose(v[:, 9], .44) & (v[:, 4] > .5) & outside
    blue = np.median(v[dry, 8] * v[dry, 10])
    stain = np.quantile(gradients, .75)
    print('外沿 B×可见度', round(blue, 3), '酱边单粒 B 极差 P75', round(stain, 3))
    assert blue > .65 and stain > .10


def verify():
    sys.dont_write_bytecode = True
    if '--' in sys.argv:
        check(Path(sys.argv[sys.argv.index('--') + 1]))
    else:
        root = Path(__file__).resolve().parents[2]
        sys.path.insert(0, str(root))
        from tools.fold import tray
        (root / 'build').mkdir(exist_ok=True)
        with TemporaryDirectory(dir=root / 'build') as temp:
            tray.export(Path(temp))
            check(Path(temp))
    print('BRAISE RICE OK', flush=True)


if __name__ == '__main__':
    verify()
