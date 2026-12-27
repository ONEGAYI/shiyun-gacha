import unittest
from shoot import CUTS, validate_frame, stereo
from PIL import Image
import numpy as np

class ProjectorTest(unittest.TestCase):
    def test_edition_is_consistent(self):
        self.assertEqual(len(CUTS),5)
        self.assertEqual(len({c.title for c in CUTS.values()}),5)
        self.assertEqual({c.version for c in CUTS.values()},{'20.'+str(x) for x in range(1,6)})
        for c in CUTS.values():
            self.assertAlmostEqual(c.duration*30,round(c.duration*30))
            self.assertGreater(c.duration-c.reveal,2.5)

    def test_reject_wrong_resolution_and_audio(self):
        with self.assertRaises(ValueError):
            validate_frame(Image.new('RGB',(1200,540)))
        with self.assertRaises(ValueError):
            stereo(np.ones((25,2)),9.)
        with self.assertRaises(ValueError):
            stereo(np.full((48000,2),np.nan),1.)
        self.assertEqual(len(stereo(np.zeros((48000,2)),1.)),192000)

if __name__=='__main__':
    unittest.main()
