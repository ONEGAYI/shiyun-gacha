"""V30.4 手机版只携带同源铰链和投影，不再使用纸翼位图遮挡表。"""
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest

from tools.fold import hinges, mobile, score


class HingesTest(unittest.TestCase):
    def test_two_rails_reproduce_the_same_lids_at_full_camera_precision(self):
        build = Path(__file__).resolve().parents[2] / 'build'
        build.mkdir(exist_ok=True)
        with TemporaryDirectory(dir=build) as tmp:
            hinges.write(Path(tmp))
            self.assertEqual({p.name for p in Path(tmp).iterdir()}, {'rail.bin', 'hinges.bin'})
            self.assertEqual((Path(tmp) / 'rail.bin').read_bytes(), mobile.rail())
            rows = list(struct.iter_unpack('<130f', (Path(tmp) / 'hinges.bin').read_bytes()))
        self.assertEqual(len(rows), 300)
        for f, row in enumerate(rows):
            view = score.camera(f)
            self.assertAlmostEqual(row[-1], score.bed(f), places=5)
            order = row[120:129]
            self.assertEqual(sorted(order), list(range(9)))
            if 136 <= f <= 171:
                self.assertGreater(order.index(6), order.index(4))  # 近尖压在左内盖上
                self.assertGreater(order.index(7), order.index(5))
            for n in range(8):
                p = score.page(n % 4, f)
                for i, (x, y) in enumerate(p.outline(n >= 4)):
                    a, b, c = p.at(x, y, lid=n >= 4)
                    pt = (a, b, c + score.bed(f))
                    u, v = view.project(pt)
                    start = 12 + 12*n + i*3
                    sx, sy, depth = row[start:start+3]
                    self.assertGreater(depth, 0)
                    self.assertAlmostEqual(360*u, sx, delta=.0002)
                    self.assertAlmostEqual(640*v, sy, delta=.0002)
                    # 环境与折页分开绘制，但共用同一台投影相机。
                    w = [sum(a*b for a, b in zip(row[j:j+4], (*pt, 1))) for j in (0, 4, 8)]
                    self.assertAlmostEqual(sx, w[0]/w[2], delta=.001)
                    self.assertAlmostEqual(sy, w[1]/w[2], delta=.001)


if __name__ == '__main__':
    unittest.main()
