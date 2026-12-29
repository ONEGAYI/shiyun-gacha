"""午餐《一匙载舟》1.0：核对 Android 画布的预乘颜色和原 JPEG 像素。"""
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image, JpegImagePlugin
from tools.lunch.river import mobile


def swatch():
    # 同时覆盖全透明、半透明和不透明的墨色。
    image = Image.new('RGBA', (71, 47))
    image.putdata([((7*x + 3*y) % 256, (x + 11*y) % 256, 2*y + x, (0, 1, 127, 254, 255)[(x+y) % 5])
                   for y in range(image.height) for x in range(image.width)])
    return image


class PigmentTest(unittest.TestCase):
    def test_webp_matches_the_premultiplied_png_on_android(self):
        source = swatch()
        with TemporaryDirectory() as folder:
            out = Path(folder)
            mobile.save_layer(out, 'bridge', source)
            path = out / 'bridge.webp'
            with Image.open(path) as layer:
                self.assertEqual(layer.format, 'WEBP')
                self.assertEqual(layer.size, source.size)
                self.assertEqual(layer.mode, 'RGBA')
                # 旧 PNG 在 Android 取整到最近一档，避免桥、柳的半透明边缘偏暗。
                def pixel(r, g, b, a):
                    return (*(round(c * a / 255) for c in (r, g, b)), a)

                self.assertEqual(list(layer.getdata()), [pixel(*p) for p in source.getdata()])

    def test_real_ink_bridge_is_smaller_than_original_png(self):
        # 规则色卡用来核对舍入，并不代表水乡的压缩率。按实际画幅比较桥面。
        from tools.lunch import glaze
        source = mobile.ink_layer(glaze, glaze.bridge(), 1470)
        baseline = BytesIO()
        source.save(baseline, 'PNG')
        with TemporaryDirectory() as folder:
            out = Path(folder)
            mobile.save_layer(out, 'bridge', source)
            self.assertLess((out / 'bridge.webp').stat().st_size, len(baseline.getvalue()))

    def test_jpeg_shrinks_without_changing_quantization_sampling_or_pixels(self):
        source = swatch().convert('RGB')
        for name, frame, previous in (
            ('glaze', 0, dict(quality=93, subsampling=0)),
            ('shore', '', dict(quality=94)),
            ('room', 258, dict(quality=92, subsampling=0)),
        ):
            with self.subTest(view=name), TemporaryDirectory() as folder:
                baseline = BytesIO()
                source.save(baseline, 'JPEG', **previous)
                mobile.save_view(Path(folder), name, source, frame)
                path = Path(folder) / f'{name}{frame}.jpg'
                with Image.open(baseline) as old, Image.open(path) as new:
                    self.assertEqual(new.format, 'JPEG')
                    self.assertNotIn('progressive', new.info)
                    self.assertEqual(new.size, old.size)
                    self.assertEqual(new.quantization, old.quantization)
                    self.assertEqual(JpegImagePlugin.get_sampling(new), JpegImagePlugin.get_sampling(old))
                    self.assertEqual(new.tobytes(), old.tobytes())
                self.assertLess(path.stat().st_size, len(baseline.getvalue()))
