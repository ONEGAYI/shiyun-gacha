"""采样时只用已有拟音，接触点不能被剪掉，结束后须回到静音。"""
import unittest
import numpy as np
from feast_worktop import cues, lacquer

class TableTest(unittest.TestCase):
    def test_separate_and_settle_are_short_and_have_room_for_the_music(self):
        sounds=cues()
        self.assertEqual(set(sounds),{'lift','set'})
        for name,take in sounds.items():
            self.assertEqual(take.shape[1],2)
            self.assertTrue(4000 < len(take) < 24000)
            self.assertTrue(np.isfinite(take).all())
            self.assertLess(np.max(abs(take[-40:])),.002)
            self.assertTrue(.025<np.max(abs(take))<.23)
        peak=np.argmax(np.abs(sounds['set']).max(axis=1))
        self.assertLess(peak,1600)
    def test_lacquer_keeps_the_meal_lighter_than_its_table(self):
        im=np.array(lacquer(360,800))
        self.assertEqual((800,360,3),im.shape)
        self.assertGreater(im.std(),7)
        self.assertLess(np.percentile(im,99),155)
        self.assertTrue(im[:,:,1].mean()>im[:,:,0].mean())
