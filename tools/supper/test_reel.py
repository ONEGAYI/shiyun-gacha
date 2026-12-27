import unittest
import numpy as np
from reel import render_frames, panels
from stage import COUNT


class Take(unittest.TestCase):
    def test_boundaries(self):
        a=np.zeros((1280,720,3),np.uint8)
        times=[]
        for im in render_frames(lambda t:times.append(t) or a):
            self.assertEqual(im.shape,(1280,720,3))
        self.assertEqual((len(times),times[0],times[-1]),(COUNT,0,(COUNT-1)/30))
        with self.assertRaises(ValueError):
            next(render_frames(lambda t:a[:128]))

    def test_compare(self):
        im=panels([np.full((1280,720,3),k,np.uint8) for k in (15,65,125,230)])
        self.assertEqual(im.shape,(900,1728,3))
        self.assertEqual(list(im[476,216::432,0]),[15,65,125,230])
        self.assertGreater(im[:100].std(),15)

    def test_missing_input(self):
        with self.assertRaises(ValueError):
            panels([None]*4)
