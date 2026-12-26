"""从手机实际消费的 GLB 字节校验约定。python -B tools/art/porcelain/check.py"""
from io import BytesIO
import json
import os
from pathlib import Path
import struct

import numpy as np
from PIL import Image

GENERATED = Path(__file__).resolve().parents[3] / 'app/build/generated/shiyun/assets/stage'
OUT = Path(os.environ.get('SHIYUN_STAGE', GENERATED)) / 'market'
NAMES = ('noon', 'night', 'atbreakfast', 'atlunch', 'atdinner')


def unpack(path):
    data = path.read_bytes()
    magic, version, length, nj, desc = struct.unpack_from('<4sIII4s', data)
    assert (magic, version, length, desc) == (b'glTF', 2, len(data), b'JSON')
    doc = json.loads(data[20:20+nj])
    nb, binary = struct.unpack_from('<I4s', data, 20 + nj)
    assert nb + 28 + nj == len(data) and binary == b'BIN\0'
    assert doc['buffers'] == [dict(byteLength=nb)]
    mesh, = doc['meshes']
    primitive, = mesh['primitives']
    assert primitive['mode'] == 4
    material = doc['materials'][primitive['material']]
    assert material['doubleSided'] and 'KHR_materials_unlit' in material['extensions']

    def view(i):
        v = doc['bufferViews'][i]
        start, n = v['byteOffset'], v['byteLength']
        assert start % 4 == 0 and start + n <= nb and 'byteStride' not in v
        return memoryview(data)[28+nj+start:28+nj+start+n]

    def attr(i, name, code, dtype, size):
        a = doc['accessors'][i]
        assert a['type'] == name and a['componentType'] == code
        return np.frombuffer(view(a['bufferView']), dtype).reshape(a['count'], size)

    xyz = attr(primitive['attributes']['POSITION'], 'VEC3', 5126, '<f4', 3)
    uv = attr(primitive['attributes']['TEXCOORD_0'], 'VEC2', 5126, '<f4', 2)
    tri = attr(primitive['indices'], 'SCALAR', 5123, '<u2', 1).reshape(-1, 3)
    assert len(xyz) == len(uv) and tri.max() < len(xyz) and np.isfinite(xyz).all()
    assert 0 <= uv.min() and uv.max() <= 1
    a, b, c = xyz[tri.T]
    assert np.linalg.norm(np.cross(b-a, c-a), axis=1).min() > 1e-12
    image, = doc['images']
    texture = Image.open(BytesIO(view(image['bufferView'])))
    assert texture.mode == 'RGB' and max(texture.size) <= 4096
    assert max(hi-lo for lo, hi in texture.getextrema()) > 175
    return xyz, uv, tri, texture


def check():
    count = total = 0
    for name in NAMES:
        file = OUT / f'{name}.glb'
        xyz, _, tri, tex = unpack(file)
        lo, hi = xyz.min(0), xyz.max(0)
        print(name, len(tri), 'tri', file.stat().st_size, 'bytes', tex.size, lo, hi)
        assert -.0001 <= lo[1] <= .001
        if name.startswith('at'):
            assert max(-lo[0], hi[0]) <= 1.66 and -1.27 <= lo[2] and hi[2] <= 1.57
            assert np.hypot(xyz[:, 0], xyz[:, 2]).min() > 1.02 and hi[1] < .62
        else:
            assert 1.05 <= hi[1] <= 1.32 and .93 < hi[0] <= 1.14
            assert np.abs(xyz[:, 2]).max() < 1.04 and abs(lo[0]+hi[0]) < .005
            foot = xyz[xyz[:, 1] < .001]
            assert abs(np.hypot(foot[:, 0], foot[:, 2]).max() - (.45 if name == 'noon' else .565)) < .01
        count += len(tri)
        total += file.stat().st_size
    print('Total', count, 'triangles,', total, 'bytes')
    assert count <= 140000 and total <= 9000000


def check_forms():
    """GLB 不输出法线；也核对烘焙输入的管壁、菜叶朝向和筷尖着地。"""
    from market import Scene, noodle_bowl, earthenware, sides

    for name in NAMES:
        scene = Scene(name)
        {'noon': noodle_bowl, 'night': earthenware}.get(name, sides)(scene)
        for p, n, _, _, kind, _ in scene.parts:
            if kind in ('handle', 'noodle'):
                direction = p - np.mean(p[:, :-1], axis=1, keepdims=True)
                assert (direction*n).sum(-1).mean() > 0, (name, '管壁朝内')
            if kind == 'greens':
                assert n[..., 1].mean() > 0, (name, '菜叶朝下')
            if kind == 'wood':
                assert p[:4, :, 1].min() < .002 and p[-3:, :, 1].min() < .002, (name, '筷尖未着地')


if __name__ == '__main__':
    check()
    check_forms()
