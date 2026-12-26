"""用 Python 3 标准库验收移动采样器的 lane.glb。"""
import json
import math
import os
from pathlib import Path
import struct
import zlib


BUILD = Path(__file__).resolve().parents[3] / 'app/build'
TARGET = Path(os.environ.get('SHIYUN_STAGE', BUILD / 'generated/shiyun/assets/stage')) / 'lane.glb'


def check(path=TARGET):
    raw = path.read_bytes()
    assert len(raw) < 6 * 1024**2
    assert struct.unpack_from('<4sII', raw) == (b'glTF', 2, len(raw))
    n, tag = struct.unpack_from('<I4s', raw, 12)
    assert tag == b'JSON' and n % 4 == 0
    doc = json.loads(raw[20:20+n])
    size, kind = struct.unpack_from('<I4s', raw, 20+n)
    data = raw[28+n:]
    assert kind == b'BIN\0' and size == len(data) and size % 4 == 0
    assert doc['buffers'] == [{'byteLength': size}]
    assert doc['nodes'] == [{'mesh': 0}] and doc['scenes'][doc['scene']]['nodes'] == [0]
    mesh, = doc['meshes']
    prim, = mesh['primitives']
    assert prim['mode'] == 4 and prim['material'] == 0
    material, = doc['materials']
    assert material['pbrMetallicRoughness']['baseColorTexture']['index'] == 0
    assert doc['textures'][0]['source'] == 0
    image, = doc['images']
    assert image['mimeType'] == 'image/png' and 'uri' not in image

    def view(i):
        v = doc['bufferViews'][i]
        a, b = v.get('byteOffset', 0), v['byteLength']
        assert v['buffer'] == 0 and a % 4 == 0 and 0 < a+b <= size
        assert 'byteStride' not in v
        return data[a:a+b]

    png = view(image['bufferView'])
    assert png.startswith(b'\x89PNG\r\n\x1a\n')
    w, h, depth, color = struct.unpack_from('>IIBB', png, 16)
    assert max(w, h) <= 2048 and (depth, color) == (8, 2)
    off, pixels = 8, b''
    while off < len(png):
        n, tag = struct.unpack_from('>I4s', png, off)
        chunk = png[off+8:off+8+n]
        assert struct.unpack_from('>I', png, off+8+n)[0] == zlib.crc32(tag + chunk)
        if tag == b'IDAT':
            pixels += chunk
        off += 12+n
    assert off == len(png) and tag == b'IEND'
    assert len(zlib.decompress(pixels)) == h*(3*w+1)

    def read(i, shape, component, fmt):
        a = doc['accessors'][i]
        assert (a['type'], a['componentType'], a.get('byteOffset', 0)) == (shape, component, 0)
        values = list(struct.iter_unpack('<'+fmt, view(a['bufferView'])))
        assert len(values) == a['count'] and values
        return values

    attr = prim['attributes']
    pos = read(attr['POSITION'], 'VEC3', 5126, 'fff')
    uv = read(attr['TEXCOORD_0'], 'VEC2', 5126, 'ff')
    assert len(pos) == len(uv) and all(0 <= c <= 1 for pair in uv for c in pair)
    assert all(math.isfinite(c) for p in pos for c in p)
    idx = read(prim['indices'], 'SCALAR', 5125, 'I')
    assert len(idx) % 3 == 0 and len(idx)//3 <= 60000
    assert {i for i, in idx} == set(range(len(pos)))

    # 只计真实入模采样点；坐标已变为 X 向右、Y 向上、Z 负向深入晨巷。
    assert any(abs(x+1.55) < .01 and abs(z+1.07) < .01 and .32 < y < .34 for x,y,z in pos)
    assert any(abs(x+1.0) < .01 and .47 < y < .49 and abs(z+1.07) < .01 for x,y,z in pos)
    assert any(x < -2.5 and 3.2 < y < 3.8 and -4.4 < z < -4 for x,y,z in pos)
    assert any(-2.5 < x < -1.8 and y > 5 and -6 < z < -5 for x,y,z in pos)
    assert any(-88 < z < -80 and abs(x+6) < 1 and -.3 < y < .4 for x,y,z in pos)
    for side in (-1, 1):
        assert any(x*side > 5 and -70 < z < -20 and y > 3 for x,y,z in pos)
    assert all(z < -3.5 or (-2.12 < x < -.98 and 0 <= y <= .481 and -1.64 < z < -.50)
               for x,y,z in pos)
    # 石板错缝下也应有街基，不能从脚下的砖缝看到天空。
    ground = []
    for i in range(0, len(idx), 3):
        tri = [pos[j] for j, in idx[i:i+3]]
        if all(y < -5.5 for _, y, _ in tri):
            ground.append([(x, z) for x, _, z in tri])

    def covers(tri, x, z):
        (a, b), (c, d), (e, f) = tri
        if not min(a,c,e) <= x <= max(a,c,e) or not min(b,d,f) <= z <= max(b,d,f):
            return False
        edges = [(s-x)*(v-z)-(t-z)*(u-x) for (s,t), (u,v) in zip(tri, tri[1:]+tri[:1])]
        return min(edges) >= 0 or max(edges) <= 0

    for i in range(60):
        x, z = (i % 7)-3, -6.2-i*1.12
        assert any(covers(t, x, z) for t in ground), f'街基透空: {x}, {z}'
    print(f'OK: {len(pos)} vertices, {len(idx)//3} triangles, {w}x{h} PNG, {len(raw)} bytes')


if __name__ == '__main__':
    check()
