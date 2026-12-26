"""矩形参数曲面、半球遮挡烘焙，输出一个不需额外材质的 StageMesh。"""
from io import BytesIO
import json
import struct

from numba import njit
import numpy as np
from PIL import Image

from check import OUT

TAU = 2 * np.pi
UP = np.array([0., 1., 0.])
FRONT = np.array([0., 0., 1.])


def unit(a):
    return a / np.maximum(1e-12, np.linalg.norm(a, axis=-1, keepdims=True))


def xyz(x, y, z):
    return np.stack(np.broadcast_arrays(x, y, z), axis=-1)


def turn(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, 0, -s], [0, 1, 0], [s, 0, c]])


def tilt(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[1, 0, 0], [0, c, s], [0, -s, c]])


def wheel(profile, n=96):
    r, y = np.array(profile).T[..., None]
    a = np.linspace(-np.pi, np.pi, n+1)
    return xyz(r*np.sin(a), y, r*np.cos(a))


def pipe(points, radius, n=10, guide=UP):
    p = np.array(points, float)
    tangent = unit(np.gradient(p, axis=0))
    right = unit(np.cross(tangent, guide))
    back = np.cross(tangent, right)
    a = np.linspace(0, TAU, n+1)[:, None]
    return p[:, None] + np.asarray(radius).reshape(-1, 1, 1) * (
        right[:, None]*np.cos(a) + back[:, None]*np.sin(a))


def ellipsoid(size, n=18, steps=10):
    a = np.linspace(-np.pi/2, np.pi/2, steps+1)
    return wheel(xyz(np.cos(a), np.sin(a), a)[:, :2], n)*size


def grid(p, u, v):
    def lerp(t, k):
        s = t * (k-1)
        i = np.clip(s.astype(int), 0, k-2)
        return i, (s-i)[..., None]
    x, dx = lerp(u, p.shape[1])
    y, dy = lerp(v, p.shape[0])
    row = p[:, x]*(1-dx) + p[:, x+1]*dx
    return row[y]*(1-dy[:, None]) + row[y+1]*dy[:, None]


@njit
def raster(projected, triangles, zbuf, texcoord, surface, atlas):
    """正交遮挡走纯深度路径；本地试拍走透视校正的 UV 路径。"""
    height, width = zbuf.shape
    for i, j, k in triangles:
        x, y, z = projected[i]
        x1, y1, z1 = projected[j]
        x2, y2, z2 = projected[k]
        a, b, c, d = x1-x, y1-y, x2-x, y2-y
        det = a*d - b*c
        if abs(det) < 1e-9:
            continue
        for py in range(max(0, int(min(y, y1, y2))), min(height, int(max(y, y1, y2))+1)):
            for px in range(max(0, int(min(x, x1, x2))), min(width, int(max(x, x1, x2))+1)):
                v = ((px-x)*d - (py-y)*c)/det
                w = (a*(py-y) - b*(px-x))/det
                u = 1-v-w
                if min(u, v, w) < -1e-6:
                    continue
                depth = z*u + z1*v + z2*w
                if depth <= zbuf[py, px]:
                    continue
                zbuf[py, px] = depth
                if atlas is not None:
                    coord = (texcoord[i]*z*u + texcoord[j]*z1*v + texcoord[k]*z2*w)/depth
                    surface[py, px] = atlas[int(coord[1]*atlas.shape[0]), int(coord[0]*atlas.shape[1])]


def occlusion(verts, tri, samples):
    """球面 Fibonacci 采样；以法线偏移避免把自身曲面当成遮挡物。"""
    size = 768
    p, n = samples[:, :3], samples[:, 3:]
    ao = np.zeros(len(p))
    rays = 54
    for i in range(rays):
        t = i * 2.399963
        y = 2*(i+.5)/rays - 1
        direction = np.sqrt(1-y*y)*np.array([np.sin(t), 0, np.cos(t)]) + UP*y
        right = unit(np.cross(UP, direction))
        basis = np.array([right, np.cross(direction, right), direction]).T * size/3.9
        shift = np.array([size/2, size/2, 0]) - np.array([0, .65, .16]) @ basis
        depth = np.full((size, size), -1.e6)
        raster(verts @ basis + shift, tri, depth, None, None, None)
        x, h, z = ((p+.006*n) @ basis + shift).T
        ix, iy = np.clip(np.rint([x, h]).astype(int), 0, size-1)
        diff = depth[iy, ix] - z
        ao += np.maximum(0., n @ direction) * (diff > .55)
    return np.clip(ao*4/rays, 0, 1)


def save_glb(name, vertices, uvs, tri, tex):
    path = OUT / f'{name}.glb'
    views, data = [], bytearray()

    def put(chunk):
        views.append(dict(buffer=0, byteOffset=len(data), byteLength=len(chunk)))
        data.extend(chunk)
        data.extend(bytes(-len(data) % 4))
        return len(views) - 1

    assert len(vertices) < 65535
    pos = vertices.astype('<f4')
    accessors = [
        dict(bufferView=put(pos.tobytes()), componentType=5126, type='VEC3', count=len(pos),
             min=pos.min(0).tolist(), max=pos.max(0).tolist()),
        dict(bufferView=put(uvs.astype('<f4').tobytes()), componentType=5126, type='VEC2', count=len(pos)),
        dict(bufferView=put(tri.astype('<u2').tobytes()), componentType=5123, type='SCALAR', count=tri.size)
    ]
    jpeg = BytesIO()
    tex.save(jpeg, 'JPEG', quality=94, subsampling=0, optimize=True)
    image = dict(bufferView=put(jpeg.getvalue()), mimeType='image/jpeg')
    material = dict(doubleSided=True, extensions=dict(KHR_materials_unlit={}),
                    pbrMetallicRoughness=dict(baseColorTexture=dict(index=0)))
    primitive = dict(attributes=dict(POSITION=0, TEXCOORD_0=1), indices=2, material=0, mode=4)
    doc = dict(asset=dict(version='2.0'), scene=0, scenes=[dict(nodes=[0])], nodes=[dict(mesh=0)],
               meshes=[dict(primitives=[primitive])], extensionsUsed=['KHR_materials_unlit'],
               materials=[material], textures=[dict(source=0)], images=[image],
               accessors=accessors, bufferViews=views, buffers=[dict(byteLength=len(data))])
    header = json.dumps(doc, separators=(',', ':')).encode()
    header += b' ' * (-len(header) % 4)
    with path.open('wb') as out:
        out.write(struct.pack('<4sIII4s', b'glTF', 2, 28+len(header)+len(data), len(header), b'JSON'))
        out.write(header)
        out.write(struct.pack('<I4s', len(data), b'BIN\0'))
        out.write(data)
    print(name, len(vertices), 'verts,', len(tri), 'tri,', tex.size, path.stat().st_size, 'bytes', flush=True)


class Scene:
    def __init__(self, name):
        self.name = name
        self.parts = []
        self.rng = np.random.default_rng(73)

    def add(self, p, material, size, *, seam=True, flip=False):
        p = np.array(p, float)
        h, w = p.shape[:2]
        du = np.gradient(p, axis=1)
        if seam:
            du[:, 0] = du[:, -1] = p[:, 1]-p[:, -2]
        n = unit(np.cross(du, unit(np.gradient(p, axis=0))))
        for end in (0, -1):
            if np.ptp(p[end], axis=0).max() < 1e-8:
                n[end] = unit(n[1+end*3, :-1].mean(0))
        if flip:
            n *= -1
        edges = np.linalg.norm(np.diff(p, axis=0), axis=-1).mean(1)
        v = np.r_[0, np.cumsum(edges)] / edges.sum()
        uv = np.stack(np.meshgrid(np.linspace(0, 1, w), v), axis=-1)
        idx = np.arange(h*w).reshape(h, w)[:-1, :-1].ravel()
        tri = (idx[:, None] + [0, 1, w, 1, w+1, w]).reshape(-1, 3)
        a, b, c = p.reshape(-1, 3)[tri.T]
        good = np.linalg.norm(np.cross(b-a, c-a), axis=1) > 1e-10
        self.parts.append((p, n, uv, tri[good], material, size))

    def bake(self, shade):
        # 阶梯状排版，每张岛屿外扩四像素，防线性过滤渗色。
        width = 1280 if self.name.startswith('at') else 3072
        x = y = bottom = offset = 0
        jobs, vertices, triangles, uvs, probes = [], [], [], [], []
        for p, n, uv, tri, material, (w, h) in sorted(self.parts, key=lambda obj: -obj[-1][1]):
            if x+w+8 > width:
                x, y = 0, bottom
            assert w+8 <= width
            vertices.append(p.reshape(-1, 3))
            triangles.append(tri + offset)
            offset += p.shape[0]*p.shape[1]
            uvs.append(uv.reshape(-1, 2)*[w-1, h-1]+[x+4.5, y+4.5])
            u = np.linspace(0, 1, w)
            v = np.interp(np.linspace(0, 1, h), uv[:, 0, 1], np.linspace(0, 1, len(p)))
            field = np.concatenate((p, n), axis=-1)
            probe = grid(field, np.linspace(0, 1, 2+w//6),
                         np.interp(np.linspace(0, 1, 2+h//6), uv[:, 0, 1], np.linspace(0, 1, len(p))))
            probes.append(probe.reshape(-1, 6))
            jobs.append((x, y, field, material, u, v, probe.shape[:2]))
            x += w+8
            bottom = max(bottom, y+h+8)
        height = (bottom+15)//16*16
        atlas = Image.new('RGB', (width, height), (93, 57, 36))
        verts, tri = np.concatenate(vertices), np.concatenate(triangles)
        print(self.name, 'baking', tri.shape, atlas.size, flush=True)
        occ = occlusion(verts, tri, np.concatenate(probes))
        for x, y, field, material, u, v, (h, w) in jobs:
            ao, occ = occ[:h*w].reshape(h, w, 1), occ[h*w:]
            shadow = grid(ao, u, np.linspace(0, 1, len(v)))
            samples = grid(field, u, v)
            rgb = shade(self, material, samples[..., :3], unit(samples[..., 3:]), shadow)
            patch = np.clip(rgb, 0, 255).astype('uint8')
            atlas.paste(Image.fromarray(np.pad(patch, ((4, 4), (4, 4), (0, 0)), 'edge')), (x, y))
        save_glb(self.name, verts, np.concatenate(uvs)/[width, height], tri, atlas)
