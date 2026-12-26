"""三联审片不能用补空帧修掉编号断档，也不能拿错音轨。"""
import tempfile
import unittest
from pathlib import Path
import csv

import finish


HERE=Path(__file__).resolve().parent


class Takes(unittest.TestCase):
    def test_all_durations_and_order(self):
        self.assertEqual([t.count for t in finish.TAKES],[684,756,744])
        self.assertEqual([t.key for t in finish.TAKES],["V16.1","V16.2","V16.3"])
        for i,t in enumerate(finish.TAKES,1):
            self.assertIn(t.key,t.filename)
            self.assertEqual(t.sound,f"t{i}.ogg")
            with (HERE / f"take{i}.csv").open() as f:
                frames={r['beat']:int(r['frame']) for r in csv.DictReader(f)}
            self.assertEqual((frames["handle"],frames["glass"]),(270,334))
            self.assertEqual(frames["end"]+1,t.count)

    def test_rebuild_panels_from_each_sound_edition_without_an_android_build(self):
        with tempfile.TemporaryDirectory() as d:
            films = Path(d)
            sound = films / "not-built"
            (films / "V16.1-for-you.mp4").touch()
            self.assertEqual(finish.select_takes(sound, films, "panels"), finish.TAKES)
            (films / "V16.1-morning.mp4").touch()
            self.assertEqual(finish.select_takes(sound, films, "panels")[0].filename,
                             "V16.1-morning.mp4")
            (films / "V16.1-skyguest.mp4").touch()
            self.assertEqual(finish.select_takes(sound, films, "panels")[0].filename,
                             "V16.1-skyguest.mp4")
            for only in ("2", "3"):
                self.assertEqual(finish.select_takes(sound, films, only), finish.TAKES)

    def test_breakfast_plates_are_distinct_from_the_original_edits(self):
        original=finish.TAKES
        with tempfile.TemporaryDirectory() as d:
            for only in ("2","3","panels"):
                files=finish.select_takes(Path(d),Path(d),only,breakfast=True)
                self.assertEqual(files[0],original[0])
                self.assertEqual([t.title for t in files[1:]],["神筷偷嘴","揭盖见鲜"])
                for cut,name in zip((1,2),("鲜肉包","肉末水蒸蛋")):
                    self.assertIn(name,files[cut].filename)
                    self.assertNotEqual(files[cut].filename,original[cut].filename)
                    self.assertEqual(files[cut].count,original[cut].count)
                    self.assertEqual(files[cut].sound,original[cut].sound)
        self.assertEqual(original[2].filename,"V16.3-one-ring.mp4")

    def test_no_missing_duplicate_or_extra_images(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            for i in (0,2):
                (p/f"{i:04}.png").touch()
            with self.assertRaises(ValueError):
                finish.verify_roll(p,3)
            (p/"0001.png").touch()
            finish.verify_roll(p,3)
            (p/"0003.png").touch()
            with self.assertRaises(ValueError):
                finish.verify_roll(p,3)

    def test_comparison_never_speeds_a_shorter_take_up(self):
        graph=finish.panels(finish.TAKES)
        self.assertIn("stop=72",graph)
        self.assertIn("stop=12",graph)
        self.assertNotIn("setpts",graph)
        self.assertIn("hstack=inputs=3",graph)
        self.assertEqual(graph.count("scale=540:1200"),3)

if __name__=="__main__":
    unittest.main()
