"""制图取向、标尺、出图范围。"""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from PIL import Image, ImageDraw
import sheet


class Sheet(unittest.TestCase):
    def test_scale_and_rects(self):
        with TemporaryDirectory() as d:
            p=Path(d)
            (p/'size-mm.txt').write_text('130.0\n45.0865\n38.8511\n')
            for name,w in [('top',1500),('profile',1500),('front',600)]:
                im=Image.new('RGBA',(w,600))
                ImageDraw.Draw(im).rectangle((100,80,w-100,520),fill='#f9f9f5')
                im.save(p/(name+'.png'))
            Image.new('RGB',(960,1640),'#163845').save(p/'lacquer.png')
            result=sheet.board(p)
            self.assertEqual(result.mode,'RGB')
            self.assertEqual(result.size,(2320,1640))
            self.assertEqual(result.getpixel((2319,100)),(22,56,69))
            # 三视图全用同一标尺，拒绝缩放过的素材。
            Image.new('RGBA',(480,480)).save(p/'front.png')
            with self.assertRaises(ValueError):
                sheet.board(p)


if __name__=='__main__':
    unittest.main()
