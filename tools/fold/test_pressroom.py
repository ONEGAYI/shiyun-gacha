"""在 Blender 里检查原物分版；在生成目录检查最终纸片和金箔几何。"""
from pathlib import Path
import struct
import sys
import unittest


@unittest.skipUnless('bpy' in sys.modules, '需 Blender 的原始 V30 物件')
class PlatesTest(unittest.TestCase):
    def test_same_wax_moon_and_shavings_split_and_return_above_the_river(self):
        from tools.fold import filigree, mobile
        scene = mobile.empty_stage()
        gold, waves = filigree.traces(scene)
        offset = 0
        for f in range(300):
            count, = struct.unpack_from('<H', gold, offset)
            offset += 2
            styles = []
            for _ in range(count):
                style, _, points = struct.unpack_from('<BBB', gold, offset)
                offset += 3 + 4*points
                styles.append(style)
                self.assertGreater(points, 1)
            if f < 138:
                self.assertEqual(styles, [0])
            elif f < 164:
                self.assertEqual(styles, [1, 0])
            elif f < 218:
                self.assertEqual(styles.count(3), 6)
                self.assertEqual(styles.count(4), 1)
                self.assertEqual(styles.count(7), 8)
                if f == 170:
                    self.assertGreater(styles.count(8), 0)
                if f == 164:
                    # 蜡底整块的中心有时比远侧的弦月离相机更近，不能因此反盖月牙。
                    self.assertLess(max(i for i,t in enumerate(styles) if t == 7), styles.index(3))
                    self.assertEqual(styles.count(10), 8)
                    self.assertEqual(styles.count(11), 7)
                if f == 194:
                    self.assertEqual(styles.count(5), 15)
            else:
                self.assertIn(2, styles)
                self.assertIn(0, styles)
                if f >= 239:
                    self.assertEqual(styles, [2, 0])
        self.assertEqual(offset, len(gold))
        self.assertLess(len(gold), 600000)
        rows = list(struct.iter_unpack('<6f', waves[:300*24]))
        for x in zip(*rows):
            self.assertGreater(max(x)-min(x), .25)
        offset = 300*24
        counts = []
        for _ in range(2):
            n, = struct.unpack_from('<H', waves, offset)
            counts.append(n)
            offset += 2 + n*(2+12*2)
        self.assertGreater(counts[0], counts[1])  # 碗底三列沉入纸中
        self.assertGreater(counts[1], 120)
        self.assertEqual(offset, len(waves))

    def test_only_isolated_paper_and_room_props_are_photographed(self):
        from tools.fold import mobile, pressroom
        scene = mobile.empty_stage()
        shots = {}

        def inspect(name, *_):
            self.assertEqual(scene.camera.data.type, 'ORTHO')
            if name == 'back':
                self.assertTrue(scene.objects['桌畔'].hide_render)
            if name == 'table':
                self.assertFalse(scene.objects['桌畔'].hide_render)
            shots[name] = {o.name for o in scene.objects if o.type == 'MESH' and not o.hide_render}

        pressroom.capture(scene, inspect)
        self.assertEqual(set(shots), {'front', 'back', 'quay', 'mat', 'table', 'window',
                                      'hills', 'cup', 'lamp', 'moon', 'wax'})
        wings = {f'{part}{i}' for part in ('壁', '页') for i in range(4)}
        for name in ('front', 'back'):
            self.assertTrue(wings.issubset(shots[name]))
        self.assertEqual(shots['mat'], {'匣底', '江岸', '托圈'})
        self.assertEqual(shots['quay'], {'江岸'})
        self.assertIn('四芒', shots['moon'])
        self.assertEqual(len(shots['wax']), 8)
        for name, objects in shots.items():
            self.assertTrue(objects, name)
            self.assertNotIn('食器', objects)
            self.assertFalse(any(o.startswith(('浮光', '碎金')) for o in objects))
            if name not in ('front', 'back'):
                self.assertFalse(wings.intersection(objects))
            if name != 'moon':
                self.assertNotIn('四芒', objects)


if __name__ == '__main__':
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    if not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful():
        raise RuntimeError('折夜分版不符')
