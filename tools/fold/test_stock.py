"""小尺寸纯色试纸只校验版面方向，实际分版用 test_pressroom.py。"""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image, ImageDraw


class StockTest(unittest.TestCase):
    def test_front_and_back_meet_at_the_same_hinge_and_the_wings_are_separate(self):
        from tools.fold import stock

        build = Path(__file__).resolve().parent/'build'
        build.mkdir(exist_ok=True)
        with TemporaryDirectory(dir=build) as tmp:
            source = Path(tmp)
            # F0 左内盖：正面 x 负的一端在画面下方，背版制版时已绕局部 y 翻转。
            page = Image.new('RGBA', (600, 600), 'navy')
            ImageDraw.Draw(page).rectangle((15, 320, 110, 410), 'red')
            page.save(source/'front.png')
            page.transpose(Image.Transpose.FLIP_TOP_BOTTOM).save(source/'back.png')
            for name in ('mat','quay','table','window','lamp','hills','cup','moon','wax'):
                page.save(source/(name+'.png'))
            stock.cut(source, source/'stock')
            files = {p.stem for p in (source/'stock').glob('*.webp')}
            self.assertEqual(files, {f'{s}{i}' for s in ('a', 'b') for i in range(8)}
                             | {'river','mat','quay','table','window','lamp','hills','cup','moon','wax'})
            for side in ('a', 'b'):
                with Image.open(source/'stock'/f'{side}4.webp') as image:
                    w, h = image.size
                    self.assertGreater(image.getpixel((w//8, h//3))[0], 220)
                    self.assertLess(image.getpixel((w*7//8, h//3))[0], 30)
                    self.assertLess(image.getpixel((w//8, 2))[0], 30)
