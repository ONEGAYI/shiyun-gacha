"""从 Kitchen 几何装配 TR01 手机食器。仅 bake 需要 Blender 的 mathutils。"""
from math import hypot, pi, sqrt
import struct

import numpy as np


# Kitchen.plate() 和 bowl() 生成的碗碟及釉下彩，始终随底足一起移动。
TABLEWARE = frozenset({"青釉", "描金口", "靛青线", "青弦纹"})


def _rows(points, rgb, rough, mobile):
    # 位置、法线、sRGB、粗糙度、环境可见度、惯性、UV。
    v = np.zeros((len(points), 14))
    v[:, :3] = points
    v[:, 6:9] = rgb
    v[:, 9:12] = rough, 1., mobile
    v[:, 12:] = -1.
    return v


def _normals(points, faces):
    # 顶角加权，不让瓷碟的大扇面把圆角法线拉平。硬边在装配时已经拆点。
    a, b, c = points[faces].transpose(1, 0, 2)
    cross = np.cross(b-a, c-a)
    area = np.linalg.norm(cross, axis=1)
    if not (area > 0).all():
        raise ValueError("存在零面积三角形")
    axis = cross / area[:, None]
    total = np.zeros_like(points)
    for i in range(3):
        angle = np.arctan2(area, np.einsum("ij,ij->i", b-a, c-a))
        np.add.at(total, faces[:, i], axis * angle[:, None])
        a, b, c = b, c, a
    length = np.linalg.norm(total, axis=1)
    # 薄片折回时两个扇区的顶角可能恰好抵消；取面积占优的一侧。
    for j in np.flatnonzero(length <= 1e-10):
        total[j] = cross[(faces == j).any(axis=1)].sum(axis=0)
        length[j] = np.linalg.norm(total[j])
    if not (length > 1e-10).all():
        raise ValueError("孤立顶点或相消法线")
    return total / length[:, None]


def _assemble(parts, textured=False):
    vertices, triangles = [], []
    base = 0
    for v, f in parts:
        vertices.append(v)
        triangles.append(f + base)
        base += len(v)
    v = np.concatenate(vertices)
    f = np.concatenate(triangles)
    # 从 (.11, -1) 望向原点；将这个正面转向 +Z，盘底落到 Y=0。
    x, y, z = v[:, :3].T.copy()
    v[:, 0] = (x + .11*y) / hypot(1., .11)
    v[:, 1] = z - z.min()
    v[:, 2] = (.11*x - y) / hypot(1., .11)
    horizontal = v[:, :3:2]
    horizontal -= .5 * (horizontal.max(0) + horizontal.min(0))
    diameter = np.ptp(horizontal, axis=0).max()
    horizontal /= diameter
    v[:, 1] /= max(diameter, np.ptp(z)/.65)
    if textured:
        # UV 经线与极点处保留不同纹理坐标，只在计算法线时焊接同位置的点。
        _, ids, weld = np.unique(v[:, :3].round(6), axis=0, return_index=True, return_inverse=True)
        v[:, 3:6] = _normals(v[ids, :3], weld[f])[weld]
    else:
        v[:, 3:6] = _normals(v[:, :3], f)
    return v, f


def from_kitchen(kitchen, *, rigid=(), dough_light=None):
    """装配为直径 1、底足 Y=0 的顶点表和面表。

    rigid 按部件名的「·」前缀补充刚性分组（如汤汁），其余部件随惯性轻移。
    dough_light 以部件全名指定无纹理面皮的柔光权重；未指定时关闭。
    """
    fixed = TABLEWARE.union(rigid)
    soft = {} if dough_light is None else dough_light
    parts = []
    for part in kitchen.parts:
        mobile = part.name.split("·")[0].strip() not in fixed
        v = _rows(part.verts, np.asarray(part.colors)/255., part.rough, mobile)
        v[:, 13] = soft.get(part.name, -1.)
        f = np.asarray(part.faces)
        if not part.smooth:
            v = v[f.ravel()]
            f = np.arange(len(v)).reshape(-1, 3)
        parts.append((v, f))
    return _assemble(parts)


def refine_tops(v, f):
    # 碟心和液面是很宽的三角扇。只细分朝上的承影面，用共边中点保留原轮廓及 UV。
    midpoints = {}
    while True:
        up = (v[:, 4] > .8) & (v[:, 11] == 0.)
        other = np.roll(f, -1, axis=1)
        lengths = np.linalg.norm(v[f, :3] - v[other, :3], axis=2)
        lengths[~(up[f] & up[other])] = 0.
        split = lengths.max(axis=1) > .045
        if not split.any():
            return v, f
        start = lengths[split].argmax(axis=1)
        order = (start[:, None] + np.arange(3)) % 3
        a, b, c = np.take_along_axis(f[split], order, axis=1).T
        # 同一条共边未必在相邻两面上同时成为最长边，因此跨轮次复用中点。
        new = []
        m = np.empty_like(a)
        for i, edge in enumerate(map(tuple, np.sort(np.column_stack([a, b]), axis=1))):
            if edge not in midpoints:
                midpoints[edge] = len(v) + len(new)
                new.append(edge)
            m[i] = midpoints[edge]
        if new:
            mid = v[new].mean(axis=1)
            mid[:, 3:6] /= np.linalg.norm(mid[:, 3:6], axis=1, keepdims=True)
            v = np.vstack([v, mid])
        f = np.vstack([f[~split], np.column_stack([a, m, c]), np.column_stack([m, b, c])])


def bake(v, f):
    """在 Blender 中将环境可见度原位写入顶点表第 11 列。"""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree

    # 低差异球面采样，余弦加权。只烘近处遮挡，不烘桌面、灯向或镜头高光。
    p, n = v[:, :3], v[:, 3:6]
    tree = BVHTree.FromPolygons(p.tolist(), f.tolist(), all_triangles=True)
    origin = [Vector(x) for x in p + .00065*n]
    occluded = np.zeros(len(v))
    weight = np.zeros(len(v))
    samples = 40
    for i in range(samples):
        y = 1. - (2*i+1)/samples
        radius = sqrt(1. - y*y)
        angle = pi*(3. - sqrt(5.))*i
        direction = Vector((radius*np.cos(angle), y, radius*np.sin(angle)))
        cosine = np.maximum(0., n @ direction)
        weight += cosine
        for j in np.flatnonzero(cosine):
            distance = tree.ray_cast(origin[j], direction, .24)[3]
            if distance is not None:
                occluded[j] += cosine[j] * (1. - distance/.24)
    shade = occluded / weight
    # 只在相近且同向的顶点间平滑，保留碗沿、收褶和肉末接触边的明暗分界。
    i, j = f.ravel(), np.roll(f, 1, axis=1).ravel()
    align = np.maximum(0., np.einsum("ij,ij->i", n[i], n[j]))
    w = align**4 / (1. + (np.linalg.norm(p[i]-p[j], axis=1)/.026)**2)
    count = np.bincount(i, w, len(v)) + np.bincount(j, w, len(v))
    adjacent = np.bincount(i, w*shade[j], len(v)) + np.bincount(j, w*shade[i], len(v))
    v[:, 10] = 1. - .68*(6*shade + adjacent)/(6 + count)


def pack(v, f, png=b""):
    """以小端写入 TR01，返回完整模型字节；可选尾部 PNG 图集。"""
    header = struct.pack("<4siii", b"TR01", len(v), f.size, len(png))
    return header + v.astype("<f4").tobytes() + f.astype("<u4").tobytes() + png
