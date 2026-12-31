"""把早市早餐、手机原片的青花盘和茶叶蛋装成可实时投影的 TR01 网格。

blender --background --factory-startup --disable-autoexec -t 8 --python-exit-code 1 \
    -P tools/breakfast/tray_mesh.py -- <输出目录> <exports/breakfast> <stage/acting>
"""
import argparse
from math import hypot, pi, sqrt
from pathlib import Path
import struct
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from recipes import MENU, dish


# 整块食物连同夹馅、葱花一起轻移。碗里只有固体配料跟随惯性，液面不离碗壁。
RIGID = {
    "青釉", "釉碗", "长碟", "杯弦纹", "描金口", "靛青线", "青弦纹", "蒸笼纸",
    "豆浆", "浮沫", "豆香泡沫", "酸奶", "蒸蛋", "米糜", "胡椒汤", "浅金汤",
    "红油花", "香油花", "芝麻酱底", "咖啡", "可乐", "豉油", "汤底", "酱汁底",
}

# TR01 的 u < 0 表示无贴图，此时 v 存面皮柔光权重；有贴图的青花与茶纹仍用原 UV。
DOUGH_LIGHT = {
    "鲜肉包1": .80, "鲜肉包2": .80, "鲜肉包3": .80,
    "鲜肉小馄饨": 1., "荷叶薄皮": 1.,
}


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
    # 油条撕口在平底折回，两个扇区的顶角恰好抵消；取面积占优的一侧。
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
    # V19 从 (.11, -1) 望向原点；将这个正面转向 +Z，盘底落到 Y=0。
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


def from_kitchen(kitchen):
    parts = []
    for part in kitchen.parts:
        mobile = part.name.split("·")[0].strip() not in RIGID
        v = _rows(part.verts, np.asarray(part.colors)/255., part.rough, mobile)
        v[:, 13] = DOUGH_LIGHT.get(part.name, -1.)
        f = np.asarray(part.faces)
        if not part.smooth:
            v = v[f.ravel()]
            f = np.arange(len(v)).reshape(-1, 3)
        parts.append((v, f))
    return _assemble(parts)


def _pixels(obj):
    image = next(n.image for n in obj.active_material.node_tree.nodes if n.type == "TEX_IMAGE")
    w, h = image.size
    rgba = np.empty((h, w, 4), np.float32)
    image.pixels.foreach_get(rgba.ravel())
    return rgba


def _egg_white(points, pose):
    # 原片是绕局部 Z 轴旋成的卵形。剥壳后横断面略偏椭圆，钝端气室留下一小片平肩。
    radii = .5*np.ptp(points, axis=0)
    x, y, z = (points/radii).T
    breadth = 1. - .024*z + .014*(y*y-x*x) + .018*x*y
    pocket = .062*np.maximum(-z, 0.)**3 * np.exp(-8*(x*x+(y+.12)**2))
    white = radii * np.column_stack([x*breadth + .015*z*z, y*breadth, z+pocket])
    rotation = pose[:3, :3]
    # 先摆回原来的斜卧姿态，再对齐接触面，不能沿蛋的长轴补高度。
    world = white @ rotation.T
    world[:, 2] += (points @ rotation[2]).min() - world[:, 2].min()
    return world + pose[:3, 3]


def _tea_pattern(image):
    # 只重绘官方 egg-v1 槽。沿球面找相邻两块碎壳的交界，敲击处的碎片更密。
    h, w = image.shape[:2]
    lon = np.linspace(0., 2*pi, w, dtype=np.float32)
    lat = np.linspace(pi/2, -pi/2, h, dtype=np.float32)[:, None]  # Blender 缓冲区底行是蛋尖
    x, y, z = np.sin(lon)*np.cos(lat), np.cos(lon)*np.cos(lat), np.sin(lat)
    grain = np.sin(83*y+57*z)*np.cos(110*x-26*y)
    u = x + .033*np.sin(10*y+5*z) + .009*np.sin(39*x-32*z) + .003*grain
    v = y + .032*np.sin(8*z-6*x) + .007*np.sin(34*y+43*x) + .003*np.sin(67*y-86*z)
    t = z + .018*np.sin(12*x+4*y) + .007*np.sin(47*z-23*y) - .002*grain
    sites = np.random.default_rng(886).normal(size=(174, 3)).astype(np.float32)
    sites[-47:] = sites[-47:]*.23 + [-.57, .79, -.25]
    sites /= np.linalg.norm(sites, axis=1, keepdims=True)
    # 太近的两点会让整片蛋白都被误当成缝。
    close = np.linalg.norm(sites[:, None] - sites[None, :], axis=2) < .088
    sites = sites[~np.triu(close, 1).any(axis=0)]
    first = second = np.full_like(x, 10.)
    for a, b, c in sites:
        d = (u-a)**2 + (v-b)**2 + (1.18*(t-c))**2
        second = np.minimum(second, np.maximum(first, d))
        first = np.minimum(first, d)
    gap = np.sqrt(second) - np.sqrt(first)

    # 浸透处缝心色深，外围的琥珀晕宽而软；亮斑由实时灯光给出，不画在纹理上。
    soak = .44 + .34*np.sin(4*x+5*z) + .22*np.sin(8*y-3*z) + .12*np.cos(16*u+10*v)
    soak = np.clip(soak+.015*grain, 0., 1.)
    tea = .02 + .20*soak**2
    tea += (.07+.33*soak)*np.exp(-(gap/(.04+.082*soak))**2)
    tea += (.07+.67*soak)*np.exp(-(gap/(.007+.023*soak))**2)
    # 原片最深的细裂只留淡痕，接合 JPEG 两侧的色差，在两极收束。
    trace = np.maximum(.79-image[:, :, 1], 0.)
    trace[:, 0] = trace[:, -1] = .5*(trace[:, 0]+trace[:, -1])
    tea += .20*trace*np.cos(lat)
    rgba = image.copy()
    transmission = np.exp(-tea[:, :, None]*[.64, 1.39, 2.6])
    rgba[:, :, :3] = [.16, .075, .022] + [.84, .91, .91]*transmission
    return rgba


def from_actors(objects):
    import bpy

    # 原 JPEG 为 sRGB，按原分辨率拼版；盘在上、蛋在下，留出 mip 采样边。
    images = [_pixels(obj) for obj in objects]
    pad = 16
    width = max(im.shape[1] for im in images)
    height = sum(im.shape[0] + 2*pad for im in images)
    atlas = np.empty((height, width, 4), np.float32)
    parts = []
    top = 0
    for mobile, (obj, im) in enumerate(zip(objects, images)):
        mesh = obj.data
        if mobile:
            im = _tea_pattern(im)
            xyz = _egg_white(np.array([p.co for p in mesh.vertices]), np.array(obj.matrix_world))
        else:
            xyz = np.array([obj.matrix_world @ p.co for p in mesh.vertices])
        h, w, _ = im.shape
        atlas[top:top+h+2*pad] = np.pad(im[::-1], ((pad, pad), (0, width-w), (0, 0)), mode="edge")
        # glTF 纹理按面角存储 UV；同一点跨接缝时不能互相覆盖。
        loops = np.array([(l.vertex_index, *uv.uv)
                          for l, uv in zip(mesh.loops, mesh.uv_layers.active.data)])
        corners, ids = np.unique(loops, axis=0, return_inverse=True)
        # 复用 V19 卤汁的线性乘色，转换到着色器约定的 sRGB 乘子。
        rgb = 1.055*np.array([1., .79, .56])**(1/2.4)-.055 if mobile else 1.
        v = _rows(xyz[corners[:, 0].astype(int)], rgb, .17 if mobile else .24, mobile)
        v[:, 12] = corners[:, 1]*w/width
        v[:, 13] = (top + pad + (1.-corners[:, 2])*h)/height
        parts.append((v, ids.reshape(-1, 3)))
        top += h + 2*pad
    # Blender 图像缓冲区从底行开始，手机 UV 从 PNG 顶行开始。
    target = bpy.data.images.new("青花与茶纹", width, height, alpha=False)
    target.pixels.foreach_set(atlas[::-1].ravel())
    target.pack()
    return *_assemble(parts, textured=True), target.packed_file.data


def refine_tops(v, f):
    # 碟心和豆浆面是很宽的三角扇。只细分朝上的承影面，用共边中点保留原轮廓及 UV。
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
    header = struct.pack("<4siii", b"TR01", len(v), f.size, len(png))
    return header + v.astype("<f4").tobytes() + f.astype("<u4").tobytes() + png


def main():
    from feast_plates import soy_milk, tea_egg

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("native", type=Path)
    parser.add_argument("actors", type=Path)
    menu = {recipe.slug: recipe for recipe in MENU}
    trays = ("tea_egg", "soy_milk", *menu)
    parser.add_argument("--only", nargs="+", choices=trays)
    opt = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    opt.out.mkdir(parents=True, exist_ok=True)
    for slug in opt.only or trays:
        path = opt.out / (slug + ".tray")
        if path.exists():
            raise FileExistsError(path)
        png = b""
        if slug == "tea_egg":
            objects, _ = tea_egg(opt.actors)
            v, f, png = from_actors(objects)
        else:
            k = soy_milk() if slug == "soy_milk" else dish(menu[slug], opt.native)
            v, f = from_kitchen(k)
        v, f = refine_tops(v, f)
        bake(v, f)
        data = pack(v, f, png)
        with path.open("xb") as out:
            out.write(data)
        print("TRAY", slug, len(v), "vertices", len(f), "triangles", len(data), "bytes", flush=True)


if __name__ == "__main__":
    main()
