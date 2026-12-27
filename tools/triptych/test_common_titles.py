"""审片包的两个字版必须能按朱砂原稿的三块印模逐字取用。"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageStat


class CommonTitles(unittest.TestCase):
    def test_printed_dishes(self):
        font = os.environ.get("SHIYUN_CALLIGRAPHY", "simkai.ttf")
        face = ImageFont.truetype(font, 400)
        with tempfile.TemporaryDirectory() as dest:
            subprocess.run([sys.executable, "-B", Path(__file__).with_name("titles.py"),
                            "--out", dest, "--font", font], check=True)
            for take, dish in [(2, "鲜肉包"), (3, "水蒸蛋")]:
                with self.subTest(dish=dish), Image.open(Path(dest) / f"title{take}.png") as sheet:
                    self.assertEqual(sheet.mode, "RGBA")
                    self.assertEqual(sheet.size, (1250, 430))
                    for char, x, end in zip(dish, (0, 440, 790), (440, 790, 1250)):
                        block = sheet.crop((x, 0, end, 430))
                        mask = block.getchannel("A")
                        l, t, r, b = mask.getbbox()
                        self.assertTrue(0 < l < r < block.width and 0 < t < b < 430)
                        self.assertEqual(ImageStat.Stat(block.convert("RGB"), mask).extrema,
                                         [(255, 255), (247, 247), (220, 220)])
                        # 按字检查内容与顺序，容许题字的笔锋、砂眼和仰角。
                        ref = Image.new("L", (512, 512))
                        ImageDraw.Draw(ref).text((20, 20), char, fill=255, font=face)
                        ref = ref.crop(ref.getbbox()).resize((96, 96))
                        glyph = mask.crop(mask.getbbox()).resize(ref.size)
                        overlap = sum(ImageChops.darker(ref, glyph).getdata())
                        self.assertGreater(overlap / sum(ref.getdata()), .62, char)


if __name__ == "__main__":
    unittest.main()
