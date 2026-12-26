"""从三张生产原画独立打包，核对手机资源路径、取景和透明度。"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from PIL import Image, ImageChops, ImageStat


class IllustrationTest(unittest.TestCase):
    def test_build_from_originals(self):
        script = Path(__file__).resolve().with_name('bake.py')
        originals = script.parents[3] / 'art/illustrations'
        with tempfile.TemporaryDirectory(prefix='插画 ') as tmp:
            root = Path(tmp)
            env = dict(os.environ, SHIYUN_STAGE=str(root/'stage'), SHIYUN_RES=str(root/'res'),
                       SHIYUN_WORK=str(root/'work'))
            subprocess.run([sys.executable, '-B', script], cwd=root, env=env, check=True)
            expected = {
                'stage/market/bridge.webp': ('horizons', (3, 3, 721, 721)),
                'stage/market/willow.webp': ('horizons', (727, 3, 1445, 721)),
                'stage/market/festival.webp': ('horizons', (1451, 3, 2169, 721)),
                'res/drawable-nodpi/fortune.webp': ('fortune', (597, 3, 1189, 1319)),
            }
            title = 'res/drawable-nodpi/wordmark.webp'
            self.assertEqual({p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()},
                             set(expected) | {title})
            for name, (source, box) in expected.items():
                with self.subTest(name=name), Image.open(root/name) as image, \
                        Image.open(originals/f'{source}.png') as original:
                    crop = original.crop(box)
                    self.assertEqual((image.format, image.mode, image.size), ('WEBP', 'RGB', crop.size))
                    diff = ImageChops.difference(image, crop)
                    self.assertLess(max(ImageStat.Stat(diff).mean), 5)
            with Image.open(root/title) as image:
                self.assertEqual((image.format, image.mode, image.size), ('WEBP', 'RGBA', (1100, 375)))
                self.assertEqual(image.getchannel('A').getextrema(), (0, 254))
                self.assertEqual(image.getbbox(), (9, 0, 1080, 368))


if __name__ == '__main__':
    unittest.main()
