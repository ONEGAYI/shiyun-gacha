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
        self.assertTrue(all(c.fps == 30 for c in CUTS.values()))
        self.assertTrue(all(c.fps == 60 and c.duration*c.fps == 540 for c in PAIR.values()))
        self.assertEqual(len(CUTS), 5)
        self.assertEqual(set(PAIR), {'return_glaze', 'through_window'})
        self.assertEqual([p.version for p in PAIR.values()], ['21.1', '21.2'])
        for take in PAIR.values():
            self.assertEqual((take.duration, take.reveal), (9., 5.45))

    def test_petal_can_change_course_without_changing_the_old_flight(self):
        frame = Image.new('RGB', (540, 1200), '#233322')
        other = frame.copy()
        glaze.petal(frame, 4.12)
        glaze.draw_petal(other, *glaze.flight(4.12))
        self.assertEqual(other.tobytes(), frame.tobytes())

    def test_old_bowl_keeps_a_visible_table_behind_its_lower_arc(self):
        from unittest.mock import patch
        import return_glaze
        stage = Studio()
        with patch.object(stage, "_table") as table:
            for t in [4.80, 5., 5.16, 5.31]:
                stage.lunch_table(t)
                edge = table.call_args.args[2]
                _, cy, radius, _ = return_glaze._camera(t)
                self.assertLess(edge, cy+.21*radius)

    def test_new_plate_advances_and_settles_under_its_own_weight(self):
        stage = Studio()
        before = stage.serve_pose(5.45)
        mid = stage.serve_pose(5.90)
        land = stage.serve_pose(6.43)
        after = stage.serve_pose(6.47)
        self.assertGreater(before.x - before.width*.55, 540)
        self.assertGreater(mid.x, land.x)
        self.assertGreater(mid.lift, land.lift)
        self.assertEqual(land.lift, 0.)
        self.assertGreater(after.lift, 0.)
        self.assertGreater(stage.serve_pose(8.7).pitch, land.pitch)
        self.assertLess(mid.x, 530.)
        self.assertGreater(stage.serve_pose(5.70).x - stage.serve_pose(6.0).x, 140.)
        # 去掉金叶，桌面、餐具本身也必须在扫动，5.9 秒前已有菜进入右框。
        a, b = stage.lunch_table(5.68), stage.lunch_table(5.97)
        self.assertGreater(np.mean(abs(np.array(a).astype(float)-np.array(b))), 10)
        # 与同一机位的空餐位比，排除窗光造成的假阳性及碗背暗部的影响。
        from unittest.mock import patch
        with patch.object(stage, "serve"):
            empty = stage.lunch_table(5.68)
        delta = abs(np.asarray(a).astype(float) - np.asarray(empty))
        self.assertGreater(np.count_nonzero(delta[557:806,430:].max(2) > 48), 4500)
        prev = stage.food
        stage.food = None
        stage.lunch_table(5.44)
        stage.food = prev
        self.assertEqual(stage.lunch_table(5.97), b)

    def test_shutter_tracks_the_instant_without_softening_the_title(self):
        from glaze_pair import exposure
        times = []

        def marker(t, _):
            times.append(t)
            frame = Image.new("RGB", (45, 1), "black")
            frame.putpixel((round(22+(t-.7)*750), 0), (255, 255, 255))
            return frame

        a = np.asarray(exposure(marker, .7, None))[0, :, 0]
        self.assertGreater(len(times), 2)
        self.assertAlmostEqual(np.mean(times), .7)
        self.assertGreater(np.count_nonzero(a), 2)
        self.assertEqual(int(np.argmax(a)), 22)
        self.assertLess(max(times)-min(times), 1/60)
        self.assertEqual(exposure(lambda t, _: t, 8., None), 8.)

    def test_final_settles_but_heat_keeps_moving_above_the_bowl(self):
        stage = Studio()
        def sample(t):
            image = Image.new("RGB", (540,1200), (28,68,62))
            stage.serve(image,t)
            return np.asarray(image).astype(float)
        a, b = sample(8.46), sample(8.93)
        # 题签和碗足停稳后，只有冒出的热气还在舒展。
        np.testing.assert_equal(a[240:397], b[240:397])
        self.assertGreater(np.mean(abs(a[412:529,145:392]-b[412:529,145:392])), 1.)
        self.assertLess(np.mean(abs(a[774:848]-b[774:848])), .1)

    def test_gold_leaf_no_longer_crosses_the_hero_bowl(self):
        from glaze_pair import camera
        studio = Studio()
        # 扣掉完整同机位底片，在真正的渲染结果上找叶片，不靠假定叶心坐标。
        for name in PAIR:
            shot = camera(name)
            for t in (5.85, 5.93, 6., 6.10, 6.18, 6.25):
                base = np.asarray(studio.lunch_table(t)).astype(int)
                actual = np.asarray(shot(t, studio)).astype(int)
                y, x = np.where((actual[:,:,0]-base[:,:,0] > 42) & (actual[:,:,0] > 218))
                self.assertGreater(len(y), 30)
                pose = studio.serve_pose(t)
                self.assertGreater(y.min(), pose.y-pose.lift+pose.width*.108,
                                   (name, t, y.min()))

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
            self.assertGreater(abs(track[308160:309600]).max(), .25)
        np.testing.assert_allclose(tracks[0][:144000], tracks[1][:144000], atol=.0001)
        self.assertGreater(np.mean(abs(tracks[0][200000:260000]-tracks[1][200000:260000])), .01)
