"""在仓库根目录运行 python tools/art/assets/test_assets.py；需要 Pillow。"""
import io
import json
import struct
import unittest
import os
from pathlib import Path

from PIL import Image

BUILD = Path(__file__).resolve().parents[3] / 'app/build'
TARGET = Path(os.environ.get('SHIYUN_STAGE', BUILD / 'generated/shiyun/assets/stage')) / 'assets.glb'


def parse(blob):
    magic, version, size, length, kind = struct.unpack_from('<4sIII4s', blob)
    assert magic == b'glTF' and version == 2 and size == len(blob)
    assert kind == b'JSON' and not length % 4
    doc = json.loads(blob[20:20 + length])
    size, kind = struct.unpack_from('<I4s', blob, 20 + length)
    binary = memoryview(blob)[28 + length:]
    assert kind == b'BIN\0' and size == len(binary) and not size % 4
    assert doc['buffers'] == [{'byteLength': size}]
    return doc, binary


class TestSteamer(unittest.TestCase):
    def test_mobile_asset(self):
        blob = TARGET.read_bytes()
        self.assertLess(len(blob), 6 * 1024**2)
        doc, binary = parse(blob)
        self.assertEqual(doc['asset']['version'], '2.0')
        self.assertEqual(doc['scenes'][doc['scene']]['nodes'], [0])
        self.assertEqual(doc['nodes'], [{'mesh': 0}])
        mesh, = doc['meshes']
        primitive, = mesh['primitives']
        self.assertEqual(primitive['mode'], 4)
        self.assertEqual(primitive['material'], 0)
        self.assertEqual(set(primitive['attributes']), {'POSITION', 'TEXCOORD_0'})

        def view(i):
            v = doc['bufferViews'][i]
            start = v.get('byteOffset', 0)
            self.assertEqual(v['buffer'], 0)
            self.assertNotIn('byteStride', v)
            self.assertEqual(start % 4, 0)
            self.assertLessEqual(start + v['byteLength'], len(binary))
            return binary[start:start + v['byteLength']]

        def values(i, ty, key, fmt):
            a = doc['accessors'][i]
            self.assertEqual((a['componentType'], a['type']), (ty, key))
            self.assertEqual(a.get('byteOffset', 0), 0)
            result = list(struct.iter_unpack('<' + fmt, view(a['bufferView'])))
            self.assertEqual(len(result), a['count'])
            return result

        pos_id = primitive['attributes']['POSITION']
        p = values(pos_id, 5126, 'VEC3', '3f')
        uv = values(primitive['attributes']['TEXCOORD_0'], 5126, 'VEC2', '2f')
        ix = values(primitive['indices'], 5123, 'SCALAR', 'H')
        self.assertEqual(len(p), len(uv))
        self.assertEqual(len(ix) % 3, 0)
        self.assertLessEqual(len(ix) // 3, 100000)
        self.assertEqual(set(v for v, in ix), set(range(len(p))))
        self.assertTrue(all(0 < u < 1 and 0 < v < 1 for u, v in uv))
        self.assertTrue(all(abs(x) < 1.04 and 0 < y < 1.21 and abs(z) < 1.07 for x, y, z in p))
        for op in (min, max):
            self.assertEqual([op(c) for c in zip(*p)], doc['accessors'][pos_id][op.__name__])
        # 提梁有挑空和厚度，正面挂结与盖上两组斜编的高度不能在减面时丢失。
        handle = [(x, z) for x, y, z in p if y > 1.12]
        self.assertGreater(len(handle), 1000)
        self.assertTrue(all(abs(x) < .19 and abs(z) < .03 for x, z in handle))
        self.assertGreater(max(z for _, z in handle) - min(z for _, z in handle), .05)
        self.assertGreater(sum(z > 1.03 and .22 < y < .52 for x, y, z in p), 150)
        self.assertGreater(sum(x*x + z*z < .72 and 1 < y < 1.105 for x, y, z in p), 3500)
        material, = doc['materials']
        self.assertEqual(material['pbrMetallicRoughness']['baseColorTexture']['index'], 0)
        self.assertEqual(doc['textures'][0]['source'], 0)
        im, = doc['images']
        self.assertNotIn('uri', im)
        self.assertEqual(im['mimeType'], 'image/jpeg')
        atlas = Image.open(io.BytesIO(view(im['bufferView'])))
        self.assertEqual((atlas.size, atlas.mode), ((2048, 2048), 'RGB'))
        atlas.verify()


if __name__ == '__main__':
    unittest.main()
