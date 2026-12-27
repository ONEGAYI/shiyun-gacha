"""双镜共用的物理交接；原 V20 五版入口保持可用。"""
import unittest

import numpy as np
from PIL import Image

import glaze
from shoot import CUTS, PAIR
from studio import Studio
from foley import sound


class PairHandoff(unittest.TestCase):
    def test_festival_and_alternates_are_distinct(self):
        self.assertEqual(len(CUTS), 5)
        self.assertEqual(set(PAIR), {'return_glaze', 'through_window'})
        self.assertEqual([p.version for p in PAIR.values()], ['21.1', '21.2'])
        for take in PAIR.values():
            self.assertEqual((take.duration, take.reveal), (9., 5.9))

    def test_petal_can_change_course_without_changing_the_old_flight(self):
        frame = Image.new('RGB', (540, 1200), '#233322')
        other = frame.copy()
        glaze.petal(frame, 4.12)
        glaze.draw_petal(other, *glaze.flight(4.12))
        self.assertEqual(other.tobytes(), frame.tobytes())

    def test_new_plate_advances_and_settles_under_its_own_weight(self):
        stage = Studio()
        before = stage.serve_pose(5.90)
        mid = stage.serve_pose(6.36)
        land = stage.serve_pose(6.70)
        after = stage.serve_pose(6.74)
        self.assertGreater(before.x - before.width*.55, 540)
        self.assertGreater(mid.x, land.x)
        self.assertGreater(mid.lift, land.lift)
        self.assertEqual(land.lift, 0.)
        self.assertGreater(after.lift, 0.)
        self.assertGreater(stage.serve_pose(8.7).pitch, land.pitch)
        same = stage.lunch_table(6.)
        original = stage.base(6., tilt=-122, zoom=1.2, bowl=False, spoon=False, props=False)
        self.assertEqual(same.tobytes(), original.tobytes())
        stage.serve(same, 5.90)
        self.assertEqual(same.tobytes(), original.tobytes())
        stage.serve(same, 6.70)
        self.assertNotEqual(same.tobytes(), original.tobytes())

    def test_new_foley_follows_the_earlier_glaze_contact(self):
        # 改镜后 0.75 秒已在釉上吃水，不能沿用 0.92 秒的旧落点。
        for name in PAIR:
            audio = sound(name)
            peak = np.abs(audio[round(.74*48000):round(.78*48000)]).max()
            self.assertGreater(peak, .23)
            self.assertGreater(peak, np.abs(audio[round(.86*48000):round(.96*48000)]).max())

    def test_new_tracks_match_pictures_and_leave_foley_space(self):
        tracks = [sound(key) for key in PAIR]
        for track in tracks:
            self.assertEqual(track.shape, (432000, 2))
            self.assertLess(np.abs(track).max(), .9)
            self.assertGreater(abs(track[321120:322560]).max(), .25)
        np.testing.assert_allclose(tracks[0][:144000], tracks[1][:144000], atol=.0001)
        self.assertGreater(np.mean(abs(tracks[0][200000:260000]-tracks[1][200000:260000])), .01)
