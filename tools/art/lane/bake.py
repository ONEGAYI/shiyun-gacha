"""从只读 V12 场景制作用于移动实时镜头的左檐、茶碗与晨巷。

blender -b --factory-startup --disable-autoexec <scene.blend> --python-exit-code 1 -P tools/art/lane/bake.py
scene.blend 与 flight.json 同目录。仅写 lane.glb，无网络、外部纹理或插件。
"""
from pathlib import Path
import json
import struct
import sys
import zlib

import bpy
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from check import check, TARGET

# 同一图集中的小块色阶，横向是表面受光，纵向是空气透视。
# 对同材质的整列建筑，插值的 UV 同时表达明暗过渡和从近到远的雾化。
SWATCH = {
    '瓷': ('6e6266', 'e6dbcc', 'fff9e6'),
    '钴': ('172442', '547194', 'afc0c9'),
    '乳': ('ad8060', 'ebceaa', 'fff0d4'),
    '沫': ('ba875a', 'f7e2c3', 'fff9e9'),
    '柱': ('201c27', '6d3625', 'c47c4d'),
    '布': ('572632', 'be5628', 'ffa341'),
    '瓦': ('151322', '3a4050', 'c4a998'),
    '湿石黛': ('181723', '343445', '7f8394'),
    '湿石青': ('1c1b29', '403d4e', '9394a3'),
    '湿石浅': ('23222d', '484557', '9a9cab'),
    '烟白粉墙': ('2b2734', '787078', 'd1b99e'),
    '灰泥垛': ('282538', '666171', 'c1ac96'),
    '榉木': ('151523', '433035', '9a6043'),
    '门栓': ('1d1927', '573635', '9c6546'),
    '铜扣': ('392126', '9a5d36', 'deb578'),
    '帘后': ('121321', '292334', '5d4b4f'),
    '纸窗晨火': ('63302b', 'c96332', 'ffcf87'),
    '窗底暖色': ('4a2523', '9c4f34', 'e5995d'),
    '鱼鳞瓦': ('131520', '2b2a3b', '726068'),
    '瓦当': ('171a26', '353343', '7c6f70'),
    '远柳': ('192730', '424a47', '768581'),
}
CELL = 128
COLS = 4
ROWS = (len(SWATCH)+COLS-1)//COLS
MARGIN = 12
FOG = np.array([104, 126, 157])


def atlas():
    raster = np.zeros((ROWS*CELL, COLS*CELL, 3), np.uint8)
    t = np.clip((np.arange(CELL)-MARGIN)/(CELL-2*MARGIN-1), 0, 1)
    mist = t[:, None, None]
    for k, ramp in enumerate(SWATCH.values()):
        y, x = divmod(k, COLS)
        stops = np.array([list(bytes.fromhex(rgb)) for rgb in ramp])
        shade = np.stack([np.interp(t, [0, .58, 1], c) for c in stops.T], -1)
        raster[y*CELL:y*CELL+CELL, x*CELL:x*CELL+CELL] = np.rint(shade*(1-mist)+mist*FOG)

    def chunk(tag, b):
        return struct.pack('>I', len(b))+tag+b+struct.pack('>I', zlib.crc32(tag+b))

    header = struct.pack('>IIBBBBB', COLS*CELL, ROWS*CELL, 8, 2, 0, 0, 0)
    pixels = b''.join(b'\0'+row.tobytes() for row in raster)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', header)
            + chunk(b'IDAT', zlib.compress(pixels, 9)) + chunk(b'IEND', b''))


def write_glb(vertices, indices):
    views, accessors, blob = [], [], bytearray()

    def add(data, target=None):
        view = dict(buffer=0, byteOffset=len(blob), byteLength=len(data))
        if target:
            view['target'] = target
        views.append(view)
        blob.extend(data)
        blob.extend(bytes((-len(blob)) % 4))
        return len(views)-1

    def accessor(values, kind, attr=True):
        view = add(values.tobytes(), 34962 if attr else 34963)
        a = dict(bufferView=view, componentType=5126 if attr else 5125, type=kind, count=len(values))
        if kind == 'VEC3':
            a.update(min=values.min(0).tolist(), max=values.max(0).tolist())
        accessors.append(a)
        return len(accessors)-1

    pos = accessor(vertices[:, :3], 'VEC3')
    uv = accessor(vertices[:, 3:], 'VEC2')
    ids = accessor(indices, 'SCALAR', False)
    tex = add(atlas())
    prim = dict(attributes={'POSITION': pos, 'TEXCOORD_0': uv}, indices=ids, mode=4, material=0)
    material = dict(doubleSided=True, extensions={'KHR_materials_unlit': {}},
                    pbrMetallicRoughness=dict(baseColorTexture=dict(index=0), metallicFactor=0))
    glb = dict(asset=dict(version='2.0'), scene=0, scenes=[dict(nodes=[0])], nodes=[dict(mesh=0)],
               meshes=[dict(primitives=[prim])], materials=[material], extensionsUsed=['KHR_materials_unlit'],
               textures=[dict(source=0, sampler=0)], images=[dict(bufferView=tex, mimeType='image/png')],
               samplers=[dict(magFilter=9729, minFilter=9729, wrapS=33071, wrapT=33071)],
               accessors=accessors, bufferViews=views, buffers=[dict(byteLength=len(blob))])
    body = json.dumps(glb, separators=(',', ':')).encode()
    body += b' '*((-len(body)) % 4)
    header = struct.pack('<4sIIII', b'glTF', 2, 28+len(body)+len(blob), len(body), 0x4E4F534A)
    TARGET.parent.mkdir(exist_ok=True, parents=True)
    TARGET.write_bytes(header+body+struct.pack('<I4s', len(blob), b'BIN\0')+blob)


def points(mesh):
    raw = np.empty(len(mesh.vertices)*3, np.float32)
    mesh.vertices.foreach_get('co', raw)
    return raw.reshape(-1, 3).astype(float)


def grid(n, m, loop=True):
    a = np.arange(n*m).reshape(n, m)[:-1]
    b = np.roll(a, -1, axis=1)
    faces = np.stack([a, b, b+m, a+m], -1)
    return (faces if loop else faces[:, :-1]).reshape(-1, 4)


def triangles(quads):
    return quads[:, [[0, 1, 2], [0, 2, 3]]].reshape(-1, 3)


def normalized(v):
    return v/np.maximum(1e-12, np.linalg.norm(v, axis=-1, keepdims=True))


def to_stage(p):
    return p[..., [0, 2, 1]]*[1, 1, -1]


def mist(depth):
    return .15+.85*(1-np.exp(-.015*depth))


def visible(p, faces, flight):
    # 整镜头并集；把过屏边缘及较宽屏幕一并留在裁切余量内。
    keep = np.zeros(len(faces), bool)
    for frame in flight[178:241:2]:
        x, y, z = ((to_stage(p)-frame['camera']) @ frame['axes']).T
        f = frame['lens']/.0225
        keep |= ((z < -.02)[faces].any(1)
                 & ((f*x+530*z) <= 0)[faces].any(1) & ((-f*x+530*z) <= 0)[faces].any(1)
                 & ((f*y+880*z) <= 0)[faces].any(1) & ((-f*y+880*z) <= 0)[faces].any(1))
    return keep


class Lane:
    def __init__(self, flight):
        self.flight = flight
        self.parts = []

    def emit(self, p, faces, paint, light, haze=0):
        xyz = to_stage(p[faces])
        offset = np.array(divmod(list(SWATCH).index(paint), COLS)[::-1])*CELL
        u, v, _ = np.broadcast_arrays(light, haze, xyz[..., 0])
        uv = (offset + MARGIN + .5 + np.clip(np.stack([u, v], -1), 0, 1)*(CELL-2*MARGIN-1))
        self.parts.append(np.concatenate([xyz, uv/[COLS*CELL, ROWS*CELL]], -1))

    def bowl(self):
        def data(name):
            return points(bpy.data.objects['11 · '+name].data)

        # V12 拉坯层保留到液面下首圈，环向隔点采样，双叶仍沿真实锥面。
        ring = data('青花碗').reshape(-1, 160, 3)[:29, ::2]
        p = ring.reshape(-1, 3)
        faces = triangles(grid(len(ring), 80))
        band = np.isin(np.arange(len(faces))//160, [3, 11, 13, 15, 22, 26])
        x, y, z = p.T
        a = np.arctan2(y-1.07, x+1.55)
        rim = np.exp(-((z-.48)/.018)**2)
        glint = np.maximum(0, np.cos(a+1.4))**28 + .7*np.maximum(0, np.cos(a-2.4))**24
        light = .15+.42*z/.48+.09*np.cos(a+.46)+rim*(.12+.29*glint)
        light += .13*(np.arange(len(p))//80 >= 21)
        self.emit(p, faces[~band], '瓷', light[faces[~band]], .10)
        self.emit(p, faces[band], '钴', light[faces[band]], .10)

        leaves = data('青花 · 双叶').reshape(-1, 11, 2, 3)[:, ::2]
        # 微推离瓷面，避免移动深度缓冲下叶尖闪烁。
        leaves[..., :2] += np.where(leaves[..., 2:] > .387, -.0014, .0014)*normalized(leaves[..., :2]-[-1.55, 1.07])
        quads = grid(6, 2, False)[None, :, :] + np.arange(len(leaves))[:, None, None]*12
        self.emit(leaves.reshape(-1, 3), triangles(quads.reshape(-1, 4)), '钴', .56)

        soy = data('豆浆')
        rings = soy[1:].reshape(-1, 128, 3)[[17, 40, 58, 66, 69, 71], ::2]
        p = np.vstack([soy[:1], rings.reshape(-1, 3)])
        fan = np.stack([np.zeros(64, int), np.arange(64)+1, np.roll(np.arange(64)+1, -1)], 1)
        faces = np.vstack([fan, triangles(grid(len(rings), 64))+1])
        x, y, z = p.T
        light = .58+.17*(x+1.55)+.08*(y-1.07)-.20*(np.hypot(x+1.55, y-1.07)/.482)**9+18*(z-.328)
        self.emit(p, faces, '乳', light[faces], .09)

        bubbles = data('碗沿浮沫').reshape(-1, 73, 3)[:, [0, 2, 4, 6, 8, 10, 72]]
        fan = np.stack([np.arange(6), np.roll(np.arange(6), -1), np.full(6, 6)], 1)
        faces = (fan[None, :, :]+np.arange(len(bubbles))[:, None, None]*7).reshape(-1, 3)
        self.emit(bubbles.reshape(-1, 3), faces, '沫', [.43, .41, .98])

    def stall(self):
        cloth = points(bpy.data.objects['11 · 橘棚'].data).reshape(61, 257, 3)
        # 保留受力角的高频褶皱以及两侧折边，中段稀疏采样。
        cloth = cloth[np.r_[0:40:4, 40:43, 44:59:3, 59:61]][:, np.r_[0:48, 48:256:4, 256]]
        p = cloth.reshape(-1, 3)
        faces = triangles(grid(*cloth.shape[:2], False))
        faces = faces[visible(p, faces, self.flight)]
        n = normalized(np.cross(*np.gradient(cloth, axis=(0, 1)))).reshape(-1, 3)
        n *= np.sign(n[:, 2:]+.001)
        x, y, z = p.T
        light = .55+.26*n[:, 0]-.19*n[:, 2]+.13*(4.1-z)+.06*np.sin(6*x+2*y)
        light += .13*np.exp(-((x+2.61)/.07)**2)
        light.reshape(cloth.shape[:2])[[-2, 11]] -= .10
        self.emit(p, faces, '布', light[faces], .09)
        print('橘棚', len(faces))

        # 半圆筒瓦：保留弧形开口、各级压缝与厚度，去掉截面间相距 4 cm 的重复环。
        tiles = points(bpy.data.objects['11 · 瓦檐'].data).reshape(-1, 3, 2, 13, 3)
        tiles = tiles[:, ::2, :, ::2, :].reshape(-1, 2, 14, 3)
        side = grid(2, 14)
        end = np.array([[i, i+1, 12-i, 13-i] for i in range(6)])
        shape = triangles(np.vstack([side, end, end+14]))
        faces = (shape[None, :, :]+28*np.arange(len(tiles))[:, None, None]).reshape(-1, 3)
        p = tiles.reshape(-1, 3)
        faces = faces[visible(p, faces, self.flight)]
        a, b, c = p[faces].transpose(1, 0, 2)
        n = normalized(np.cross(b-a, c-a))
        n *= np.sign(np.sum(n*([2, -3, 5]-a), axis=1, keepdims=True))
        light = .31+.24*(n @ [.35, -.43, .81])[:, None]+.045*np.cos(9*p[faces, 0])
        light += .37*np.maximum(n @ [.36, -.72, .61], 0)[:, None]**9
        light += .27*(p[faces, 1] < 5.19)*np.maximum(n[:, 2:], 0)
        self.emit(p, faces, '瓦', light, .11)
        print('瓦檐', len(faces))

    def street_base(self):
        # 原来的水渠底板在石面下约四米。简化时去掉了每块石材的竖边，
        # 这里在石缝下沿用 V12 的街道坡度做暗色衬底，不影响桥下的纵深。
        p = np.array([(x, y, -5.94-.068*np.clip(y-7, 0, 57))
                      for y in [3.6, 7, 22, 40, 64, 86, 110, 125]
                      for x in [-36., 36.]])
        f = triangles(grid(len(p)//2, 2, False))
        self.emit(p, f, '湿石黛', .15, mist(p[f, 1]))

    def willow(self, p, faces, ids):
        # 原树每一束垂梢由五段管组成；保留主梢作一张尖叶，删掉亚像素细枝。
        indices = np.unique(faces[ids == 1])
        twigs = p[indices].reshape(-1, 5, 2, 4, 3)[:, 0].mean(2)
        a, b = twigs.transpose(1, 0, 2)
        half = np.array([.14, 0, 0])
        v = np.stack([a-half, a+half, b], 1).reshape(-1, 3)
        f = np.arange(len(v)).reshape(-1, 3)
        self.emit(v, f, '远柳', [.43, .45, .25], mist(v[f, 1]))

    def architecture(self, ob):
        street = ob.name.startswith('巷 · ')
        if not street:
            ob = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
        mesh = ob.data
        p = points(mesh)
        mat = np.array(ob.matrix_world)
        p = p @ mat[:3, :3].T + mat[:3, 3]
        faces = np.empty(len(mesh.loop_triangles)*3, np.int32)
        mesh.loop_triangles.foreach_get('vertices', faces)
        faces = faces.reshape(-1, 3)
        ids = np.empty(len(faces), np.int32)
        mesh.loop_triangles.foreach_get('material_index', ids)
        center = p[faces].mean(1)
        a, b, c = p[faces].transpose(1, 0, 2)
        norm = normalized(np.cross(b-a, c-a))
        keep = np.ones(len(faces), bool)
        if street:
            depth = center[:, 1]
            keep &= (p[faces, 1].min(1) > 3.5) & (depth < 125)
            # 封闭建筑背面和远处亚像素构件按类别剔除，保留完整屋面、桥体与门窗。
            keep &= np.sum(norm*([1, -2, 3]-center), 1) > -2.7
            if '石板路' in ob.name:
                keep &= norm[:, 2] > .5
            if '滴水筒瓦' in ob.name:
                keep &= depth < 40
            if '窗棂' in ob.name or '檐椽' in ob.name:
                keep &= depth < 56
            if '垂柳' in ob.name:
                self.willow(p, faces, ids)
                keep &= ids == 0
        faces, norm, ids = faces[keep], norm[keep], ids[keep]
        keep = visible(p, faces, self.flight)
        faces, norm, ids = faces[keep], norm[keep], ids[keep]
        print(ob.name, len(faces))
        for i in np.unique(ids):
            f, n = faces[ids == i], norm[ids == i]
            x, y, z = p[f].transpose(2, 0, 1)
            if street:
                paint = mesh.materials[i].name.split(' · ')[-1]
                # 晨光只上屋脊，低层留在冷色遮阴里。以米为单位取景深雾。
                haze = mist(y)
                light = .29+.15*(n @ [.44, -.54, .82])[:, None]+.021*np.clip(z, -5, 16)
                light += .046*np.sin(.48*x+.73*y+.11*z)
                if paint in ('纸窗晨火', '窗底暖色'):
                    light = .69+.15*np.cos(y*.74+z*.49)
                if '石板路' in ob.name:
                    light += .105+.18*np.exp(-((x+2)/5)**2)
            else:
                paint, haze = '柱', .08
                light = .24+.19*(n @ [.8, -.3, .46])[:, None]+.09*np.cos(1.1*z)
                light += .13*np.exp(-((z-2)/1.7)**2)+.03*np.sin(49*x+3*y)
            self.emit(p, f, paint, light, haze)

    def build(self):
        self.bowl()
        self.stall()
        self.street_base()
        for name in ('立杆', '撑杆', '杆头榫', '桁', '檐柱', '檐托', '檐枕', '封檐板', '山面压条'):
            self.architecture(bpy.data.objects['11 · '+name])
        for ob in bpy.data.collections['11 · 江南晨巷'].objects:
            if ob.name.startswith('巷 · ') and '桌腿' not in ob.name:
                self.architecture(ob)
        raw = np.concatenate(self.parts).reshape(-1, 5).astype('<f4')
        vertices, idx = np.unique(raw, axis=0, return_inverse=True)
        write_glb(vertices, idx.ravel().astype('<u4'))
        check()


if __name__ == '__main__':
    scene = Path(bpy.data.filepath)
    bpy.context.scene.frame_set(189)
    Lane(json.loads(scene.with_name('flight.json').read_text(encoding='utf8'))).build()
