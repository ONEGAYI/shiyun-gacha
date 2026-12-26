"""不需要 Blender 或旧成品即可验证构建目录隔离。"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from PIL import Image

ART = Path(__file__).resolve().parents[1]


class BuildPaths(unittest.TestCase):
    def test_atlas_from_private_work(self):
        with tempfile.TemporaryDirectory(prefix='蒸笼 cache ') as tmp:
            work = Path(tmp) / 'assets'
            work.mkdir()
            tile = Image.new('RGBA', (8, 8), 'red')
            for name in ['lid', 'arch', 'arch_top', 'cord', *(f'side{i}' for i in range(6))]:
                tile.save(work / (name + '.png'))
            subprocess.run([sys.executable, '-B', ART / 'assets/atlas.py'], cwd=tmp,
                           env=dict(os.environ, SHIYUN_WORK=tmp), check=True)
            with Image.open(work / 'atlas.jpg') as result:
                self.assertEqual(result.size, (2048, 2048))
                self.assertGreater(result.getpixel((3, 3))[0], 220)


if __name__ == '__main__':
    unittest.main()
