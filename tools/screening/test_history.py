"""本地样片目录契约，不依赖真实用户素材。"""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import history
from vault import Vault


class Sources(unittest.TestCase):
    def test_star_clips_join_the_shelf_only_as_their_files_arrive(self):
        with tempfile.TemporaryDirectory() as d, patch("vault._probe", return_value={"duration": 2}), \
                patch("vault.monotonic", return_value=0) as now:
            art = Path(d)
            shelf = Vault(art, art / "research", art / "temp", art / "screening-room")
            files = [art / f"v17.{i}/animatic/V17.{i}-stars.mp4" for i in range(1, 5)]
            for path in files:
                path.parent.mkdir(parents=True)
            self.assertEqual(shelf.items(refresh=True), [])
            for i, path in enumerate(files, 1):
                path.write_bytes(b"sample")
                self.assertFalse(shelf.reconcile())
                now.return_value += 2
                self.assertTrue(shelf.reconcile())
                self.assertCountEqual([c["filename"] for c in shelf.items() if c["primary"]],
                                      [p.name for p in files[:i]])
            files[1].unlink()
            self.assertTrue(shelf.reconcile())
            self.assertCountEqual([c["version"] for c in shelf.items()], ["V17.1", "V17.3", "V17.4"])

    def test_only_screening_roots_and_no_nested_duplicates(self):
        with tempfile.TemporaryDirectory() as d:
            art, research, temp = (Path(d) / p for p in ("art", "research", "temp"))
            self.assertEqual(history.sources(art, research, temp), [])
            expected = {
                "v15": art / "v15",
                "v14": art / "v14",
                "v13": art / "v13",
                "android-13": art / "production/android-13/delivery",
                "android-14": art / "production/android-14/delivery",
                "board-12": research / "storyboard-v12",
                "board-12_5": research / "storyboard-v12.5",
                "qa-v13-locked": temp / "v13-locked/qa",
                "qa-android-13": temp / "android-13/qa",
                "qa-android-14": temp / "android-14/qa",
            }
            for path in (*expected.values(), art / "v15/animatic", art / "v14/delivery/evidence",
                         art / "v13/qa", art / "v13/delivery", art / "v13/story",
                         art / "originals/research", art / "migration", art / "v13/source-build",
                         art / "screening-room/media", art / "video/delivery",
                         research / "storyboard-v11", temp / "android-15/qa"):
                path.mkdir(parents=True)
            self.assertCountEqual(history.sources(art, research, temp), expected.items())
            new = art / "v16-chopsticks"
            (new / "delivery").mkdir(parents=True)
            roots = history.sources(art, research, temp)
            self.assertEqual(len(roots), len(expected) + 1)
            alias, = [key for key, path in roots if path == new]
            self.assertRegex(alias, r"^[a-z0-9_-]+$")
            self.assertEqual(dict(roots), {**expected, alias: new})
            extra = history.describe(history.clip_key(alias, "delivery/V14-simulator.mp4"), 2.5)
            self.assertEqual(extra["version"], "V16")
            self.assertGreater(extra["order"], 15000)
            self.assertIsNone(extra["anchor"])
            self.assertLess(extra["poster"], 2.5)
            self.assertFalse(extra["primary"])

    def test_existing_keys_still_address_the_same_clips(self):
        for alias, relative, expected in [
            ("v15", "animatic/V15-animatic.mp4", "v15-animatic/V15-animatic.mp4"),
            ("v14", "Delivery/evidence/b-compact.webm", "v14-delivery/evidence/b-compact.webm"),
            ("v13", "qa/a-pair.mp4", "v13-qa/a-pair.mp4"),
            ("v16_5-test", "evidence/镜头/留版.mp4", "v16_5-test-evidence/镜头/留版.mp4"),
            ("board-12_5", "Shiyun-v12.5.mp4", "board-12_5/Shiyun-v12.5.mp4"),
            ("android-13", "Shiyun-walkthrough.mp4", "android-13/Shiyun-walkthrough.mp4"),
            ("qa-android-14", "vhalf-live.webm", "qa-android-14/vhalf-live.webm"),
            ("qa-v13-locked", "c-pair.mp4", "qa-v13-locked/c-pair.mp4"),
        ]:
            with self.subTest(expected=expected):
                self.assertEqual(history.clip_key(alias, relative), expected)

    def test_future_versions_accept_root_and_nested_clips_without_aliasing_main_cut(self):
        with tempfile.TemporaryDirectory() as d:
            art = Path(d)
            folder = art / "V17.5-cut_a"
            folder.mkdir()
            (alias, root), = history.sources(art, art, art)
            self.assertEqual(root, folder)
            paths = ["留版.mp4", "story/留版.mp4", "samples/留版.mp4",
                     "preview/留版.mp4", "放映/混剪/留版.WEBM"]
            keys = {history.clip_key(alias, path) for path in paths}
            self.assertEqual(len(keys), len(paths))
            for key in keys:
                clip = history.describe(key, 3)
                self.assertEqual((clip["version"], clip["title"], clip["order"]), ("V17.5", "留版", 17500))
                self.assertFalse(clip["primary"])
                self.assertIsNone(clip["anchor"])
        # v15-animatic 是合法版本目录名，直属同名文件不能顶替 v15/animatic 下的原片。
        copy = history.clip_key("v15-animatic", "V15-animatic.mp4")
        self.assertFalse(history.describe(copy, 9)["primary"])
        self.assertIsNotNone(history.clip_key("v17", "samples/part-1.mp4"))

    def test_excluded_directories_are_pruned_even_inside_delivery(self):
        for folder in ("originals", "Research", "references", "source-build", "src", "worktree",
                       "build", "temp", "tmp", "cache", ".hidden", "__pycache__", "node_modules",
                       "screening-room", "media", "trash", "$RECYCLE.BIN"):
            with self.subTest(folder=folder):
                self.assertTrue(history.skip_directory(folder))
                self.assertIsNone(history.clip_key("v16", f"delivery/{folder}/试拍.mp4"))
        for name in (".hidden.mp4", "~clip.webm", "试拍.tmp.mp4", "试拍.PART.webm", "试拍.mp4.partial"):
            self.assertIsNone(history.clip_key("v16", "story/" + name))


class Catalogue(unittest.TestCase):
    def test_opening_keeps_the_earlier_take_and_has_its_own_slow_pass(self):
        old = history.describe(history.clip_key("v19_1", "animatic/V19.1-端上桌.mp4"), 36.54)
        take = history.describe(history.clip_key("v19_2", "animatic/V19.2-出笼跟镜.mp4"), 36)
        pair = history.describe(history.clip_key("v19_2", "animatic/V19.2-出笼对照.mp4"), 13)
        self.assertEqual(("V19.2", "实录", True), (take["version"], take["kind"], take["primary"]))
        self.assertTrue(old["primary"])
        self.assertGreater(take["order"], pair["order"])
        self.assertGreater(pair["order"], old["order"])
        self.assertAlmostEqual(take["chapters"][1]["t"] + 270/60, take["anchor"])
        self.assertIn("出笼", [item["label"] for item in take["chapters"]])
        self.assertEqual([("出笼原速", 0), ("跟镜慢放", 3.8), ("整餐重抽", 9.8)],
                         [(item["label"], item["t"]) for item in pair["chapters"]])
        self.assertIsNone(pair["anchor"])
        self.assertEqual("对照", pair["kind"])

    def test_trays_have_their_own_take_and_synchronous_comparison(self):
        main = history.describe(history.clip_key("v19_1", "animatic/V19.1-端上桌.mp4"), 40)
        pair = history.describe(history.clip_key("v19_1", "animatic/V19.1-端盘对照.mp4"), 21)
        old = history.describe(history.clip_key("v19", "animatic/V19-开席入格.mp4"), 35)
        self.assertEqual(("V19.1", "实录", True), (main["version"], main["kind"], main["primary"]))
        self.assertTrue(old["primary"])
        self.assertEqual(("V19.1", "对照"), (pair["version"], pair["kind"]))
        self.assertGreater(main["order"], old["order"])
        self.assertGreaterEqual(main["order"], pair["order"])
        chapters = main["chapters"]
        self.assertEqual(["搭配", "开席", "入格", "换一道", "整餐重抽", "食单"], [c["label"] for c in chapters])
        self.assertAlmostEqual(main["anchor"], chapters[1]["t"]+4.5)
        self.assertIn("云上来客", main["note"])
        self.assertIn("烧卖", pair["note"])
        self.assertEqual(["连抽入格", "换一道", "整餐重抽", "半速看换菜"], [c["label"] for c in pair["chapters"]])
        self.assertIsNone(pair["anchor"])
        for clip in (main, pair):
            beats = clip["chapters"]
            self.assertTrue(all(c["t"] <= c["still"] for c in beats))
            self.assertTrue(all(a["still"] < b["t"] for a, b in zip(beats, beats[1:])))

    def test_feast_is_an_interactive_recording_with_separate_replacement_and_redraw(self):
        key = history.clip_key("v19", "animatic/V19-开席入格.mp4")
        clip = history.describe(key, 40.0)
        self.assertTrue(clip["primary"])
        self.assertEqual(("V19", "实录"), (clip["version"], clip["kind"]))
        chapters = clip["chapters"]
        self.assertEqual(["搭配", "开席", "入格", "换一道", "整餐重抽", "食单"],
                         [ch["label"] for ch in chapters])
        self.assertAlmostEqual(clip["anchor"], chapters[1]["t"] + 4.5)
        self.assertTrue(all(a["t"] < b["t"] for a, b in zip(chapters,chapters[1:])))
        self.assertIn("云上来客", clip["note"])

    def test_v18_3_preserves_existing_clip_keys_and_names_the_skyguest_soundtrack(self):
        base=history.describe("v18_2-animatic/V18.2-skyguest.mp4",684/60)
        for i,dish in enumerate(("茶叶蛋","鲜肉包","水蒸蛋")):
            with self.subTest(dish=dish):
                key=history.clip_key("v18_3",f"animatic/V18.3-晨光-{dish}.mp4")
                item=history.describe(key,684/60)
                self.assertTrue(item["primary"])
                self.assertEqual(item["title"],"云上来客 · "+dish)
                self.assertEqual(item["order"],18302-i)
                for field in ("version","title","note"):
                    self.assertNotEqual(base[field],item[field])
                self.assertEqual(item["version"],"V18.3")
                self.assertEqual(item["anchor"],base["anchor"])
                self.assertEqual([c["t"] for c in item["chapters"]],
                                 [c["t"] for c in base["chapters"]])
                self.assertIn("共用",item["note"])
                self.assertIn("《云上来客》",item["note"])

    def test_three_dish_comparison_opens_on_first_distinct_frame(self):
        item = history.describe("v18_3-animatic/V18.3-三菜同屏.mp4", 11.4)
        self.assertEqual(item["title"], "云上来客 · 三菜同屏")
        self.assertIn("《云上来客》",item["note"])
        self.assertEqual(item["kind"], "对照")
        self.assertEqual(item["anchor"], 4.5)
        self.assertFalse(item["primary"])
        self.assertIn((443/60, "揭晓"), [(c["t"], c["label"]) for c in item["chapters"]])

    def test_v18_2_market_morning_keeps_the_lake_and_seal_timeline(self):
        lake = history.describe("v18_1-animatic/V18.1-morning.mp4", 684 / 60)
        for mix, name, order in (("morning", "晨光版", 18201), ("skyguest", "云上来客", 18200)):
            with self.subTest(mix=mix):
                key = history.clip_key("v18_2", f"animatic/V18.2-{mix}.mp4")
                cut = history.describe(key, 684 / 60)
                self.assertEqual((cut["version"], cut["title"], cut["order"]),
                                 ("V18.2", "早市晴光 · " + name, order))
                for field in ("primary", "kind", "anchor", "poster", "posterY", "chapters"):
                    self.assertEqual(cut[field], lake[field], field)
                for word in ("出云", "湖心岛", "片尾街巷", "通透", "朱砂"):
                    self.assertIn(word, cut["note"])

    def test_v18_1_first_light_keeps_seal_marks_and_leads_with_morning(self):
        seal = history.describe("v18-animatic/V18-morning.mp4", 684 / 60)
        for mix, name, order in (("morning", "晨光版", 18101), ("skyguest", "云上来客", 18100)):
            with self.subTest(mix=mix):
                key = history.clip_key("v18_1", f"animatic/V18.1-{mix}.mp4")
                cut = history.describe(key, 684 / 60)
                self.assertEqual((cut["version"], cut["title"], cut["order"]),
                                 ("V18.1", "初照湖心 · " + name, order))
                for field in ("primary", "kind", "anchor", "poster", "posterY", "chapters"):
                    self.assertEqual(cut[field], seal[field], field)
                for word in ("朱砂", "湖心岛", "出云时的竹色", "触梁"):
                    self.assertIn(word, cut["note"])

    def test_v18_defaults_to_morning_and_keeps_the_full_six_beats(self):
        morning, guest = [
            history.describe(history.clip_key("v18", f"animatic/V18-{mix}.mp4"), 684 / 60)
            for mix in ("morning", "skyguest")
        ]
        self.assertEqual(morning["title"], "朱砂拓印 · 晨光版")
        self.assertEqual(guest["title"], "朱砂拓印 · 云上来客")
        self.assertGreater(morning["order"], guest["order"])
        self.assertGreaterEqual(guest["order"], 18000)
        for cut in (morning, guest):
            self.assertEqual(cut["version"], "V18")
            self.assertTrue(cut["primary"])
            self.assertIn("茶叶蛋", cut["note"])
            self.assertEqual(cut["anchor"], 270 / 60)
            self.assertEqual(cut["poster"], 588 / 60)
            self.assertTrue(0 <= cut["posterY"] <= 8)
        self.assertEqual(morning["chapters"], guest["chapters"])
        cues = morning["chapters"]
        self.assertEqual([(c["label"], c["t"]) for c in cues], [
            ("执筷", 0), ("湖心", 140 / 60), ("触梁", 270 / 60),
            ("撞镜", 334 / 60), ("推盘", 464 / 60), ("偷看", 589 / 60)])
        self.assertTrue(570 / 60 <= cues[4]["still"] < cues[5]["t"])
        self.assertTrue(0 <= cues[4]["y"] <= 8)
        self.assertEqual(cues[5]["y"], 100)

    def test_star_studies_use_their_own_two_second_timeline(self):
        for i, title in enumerate(("金错云衡", "点翠映月", "朱砂拓印", "凝露星窗"), 1):
            with self.subTest(title=title):
                key = history.clip_key(f"v17_{i}", f"animatic/V17.{i}-stars.mp4")
                item = history.describe(key, 120 / 60)
                self.assertEqual(item["title"], "星仪 · " + title)
                self.assertIn("五星", item["note"])
                self.assertEqual((item["version"], item["order"]), (f"V17.{i}", 17000 + 100 * i))
                self.assertTrue(item["primary"])
                self.assertIsNone(item["anchor"])
                self.assertEqual(item["poster"], (588 - 492) / 60)
                self.assertTrue(0 <= item["posterY"] <= 10)
                cues = item["chapters"]
                self.assertEqual([(c["t"], c["label"]) for c in cues],
                                 [(0, "起势"), (.3, "星现"), (.9, "题字")])
                for cue, end in zip(cues, (.3, .9, 2)):
                    self.assertTrue(cue["t"] <= cue["still"] < end)
                self.assertTrue(40 <= cues[0]["y"] <= 55)  # 起势看盘中茶叶蛋
                self.assertTrue(all(0 <= c["y"] <= 20 for c in cues[1:]))

    def test_three_sky_performances_have_their_own_marks(self):
        for i, (file, title, count, beat) in enumerate([
            ("V16.1-for-you.mp4", "第一筷，给你 · 原声版", 684, "推盘"),
            ("V16.2-caught.mp4", "神筷偷嘴", 756, "偷嘴"),
            ("V16.3-one-ring.mp4", "千钧一葱", 744, "落葱"),
        ], 1):
            with self.subTest(file=file):
                path = history.clip_key(f"v16_{i}", "animatic/" + file)
                item = history.describe(path, count / 60)
                self.assertEqual((item["title"], item["version"]), (title, f"V16.{i}"))
                self.assertTrue(item["primary"])
                self.assertEqual(item["order"], 16000 + i * 100)
                self.assertEqual(item["anchor"], 270 / 60)
                cues = {cue["label"]: cue for cue in item["chapters"]}
                self.assertEqual(cues["触梁"]["t"], item["anchor"])
                self.assertEqual(cues["撞镜"]["t"], 334 / 60)
                self.assertIn(beat, cues)
                self.assertEqual(cues["执筷"]["t"], 0)
                self.assertTrue(all(0 <= c["still"] < count / 60 for c in cues.values()))
                self.assertEqual(len(cues), 6)
        compare = history.describe("v16-animatic/V16-triptych.mp4", 756 / 60)
        self.assertEqual((compare["kind"], compare["primary"], compare["anchor"]), ("对照", False, 4.5))

    def test_v16_1_morning_leads_without_replacing_the_original(self):
        original_key = history.clip_key("v16_1", "animatic/V16.1-for-you.mp4")
        self.assertEqual(original_key, "v16_1-animatic/V16.1-for-you.mp4")
        original = history.describe(original_key, 684 / 60)
        morning = history.describe(history.clip_key("v16_1", "animatic/V16.1-morning.mp4"), 684 / 60)
        self.assertEqual(morning["title"], "第一筷，给你 · 晨光版")
        self.assertIn("同画不同声", morning["note"])
        self.assertTrue(morning["primary"])
        self.assertLess(original["order"], morning["order"])
        self.assertLess(morning["order"], 16200)
        self.assertEqual((original["poster"], original["posterY"]), (56 / 60, 25))
        for field in ("version", "kind", "anchor", "poster", "posterY", "chapters"):
            self.assertEqual(morning[field], original[field], field)

    def test_v16_1_skyguest_leads_and_shares_the_morning_timeline(self):
        key = history.clip_key("v16_1", "animatic/V16.1-skyguest.mp4")
        self.assertEqual(key, "v16_1-animatic/V16.1-skyguest.mp4")
        guest = history.describe(key, 684 / 60)
        morning = history.describe("v16_1-animatic/V16.1-morning.mp4", 684 / 60)
        self.assertEqual(guest["title"], "第一筷，给你 · 云上来客")
        self.assertEqual(guest["note"], "同一份早餐，换一首为这 11.4 秒写的曲子。听筷子穿云、竹盖滑落和递到面前的那一刻。")
        self.assertTrue(guest["primary"])
        self.assertLess(morning["order"], guest["order"])
        self.assertLess(guest["order"], 16200)
        for field in ("version", "kind", "anchor", "poster", "posterY", "chapters"):
            self.assertEqual(guest[field], morning[field], field)

    def test_v16_no_caption_uses_the_original_timing_but_a_distinct_cover(self):
        key = history.clip_key("v16", "animatic/V16-no-caption.mp4")
        self.assertEqual(key, "v16-animatic/V16-no-caption.mp4")
        old = history.describe("v15-animatic/V15-animatic.mp4", 9)
        item = history.describe(key, 9)
        self.assertEqual((item["version"], item["title"]), ("V16", "去批注试样"))
        self.assertTrue(item["primary"])
        self.assertGreater(item["order"], old["order"])
        self.assertEqual(item["anchor"], old["anchor"])
        self.assertEqual(item["chapters"], old["chapters"])
        self.assertEqual(item["poster"], 502 / 60)
        self.assertTrue(50 <= item["posterY"] <= 60)
        self.assertIn("流星", item["note"])
        self.assertIn("V16.1", item["note"])

    def test_seven_cuts_use_video_seconds_not_animation_clock(self):
        cases = [
            ("v15-animatic/V15-animatic.mp4", "V15", 9, 231 / 60),
            ("v14-delivery/V14-simulator.mp4", "V14", 12.12, .90933 + 4),
            ("v13-delivery/V13-simulator.mp4", "V13", 11.95, 1.065 + 4),
            ("board-12_5/Shiyun-v12.5.mp4", "V12.5", 21.30, 14.15),
            ("board-12/breakfast-plunge.mp4", "V12", 9.35, 4),
            ("android-14/Shiyun-river.mp4", "0.2", 21.33, 14 + 11 / 60),
            ("android-13/Shiyun-walkthrough.mp4", "0.1", 17.82, None),
        ]
        previous = float("inf")
        for key, version, duration, anchor in cases:
            with self.subTest(key=key):
                item = history.describe(key, duration)
                self.assertEqual(set(item), set("version title kind primary order poster posterY chapters anchor note".split()))
                self.assertEqual(item["version"], version)
                self.assertLess(item["order"], previous)
                previous = item["order"]
                self.assertTrue(item["primary"])
                self.assertTrue(0 < item["poster"] < duration)
                self.assertTrue(0 <= item["posterY"] <= 100)
                self.assertTrue(4 <= len(item["chapters"]) <= 6)
                times = [c["t"] for c in item["chapters"]]
                self.assertEqual(times, sorted(set(times)))
                self.assertTrue(0 <= times[0] < times[-1] < duration)
                for chapter in item["chapters"]:
                    self.assertTrue(2 <= len(chapter["label"]) <= 5)
                    self.assertTrue(0 <= chapter["still"] < duration)
                    self.assertTrue(0 <= chapter["y"] <= 100)
                if anchor is None:
                    self.assertIsNone(item["anchor"])
                else:
                    self.assertAlmostEqual(item["anchor"], anchor)
                    hit, = [c for c in item["chapters"] if c["label"] == "触梁"]
                    self.assertEqual(hit["t"], item["anchor"])
                    self.assertTrue(0 < hit["t"] - hit["still"] < .3)
        board = history.describe(cases[0][0], 9)
        self.assertEqual(board["title"], "偷看一眼")
        self.assertTrue(180 <= board["poster"] * 60 <= 196)
        self.assertEqual(history.describe(cases[1][0], 12.12)["title"], "一笼山河")

    def test_landscape_crops_do_not_move_seek_points(self):
        item = history.describe("v15-animatic/V15-animatic.mp4", 9)
        self.assertEqual([c["t"] for c in item["chapters"]], [0, 2, 2.9, 3.85, 4.55, 472 / 60])
        cues = {c["label"]: c for c in item["chapters"]}
        self.assertEqual(cues["偷看"]["still"], 502 / 60)
        self.assertEqual(cues["偷看"]["y"], 100)
        self.assertTrue(190 <= cues["俯冲"]["still"] * 60 <= 210)
        for clip in (item, history.describe("board-12/breakfast-plunge.mp4", 9.35)):
            self.assertTrue(74 <= clip["posterY"] <= 90)
        self.assertNotIn("posterY", history.describe("v15-animatic/V15-half-speed.mp4", 18))

    def test_v11_survives_only_as_comparison(self):
        pair = history.describe("board-12/plunge-comparison.mp4", 7.8)
        self.assertEqual((pair["version"], pair["kind"], pair["primary"]), ("V12", "对照", False))
        self.assertIn("V11", pair["title"])
        self.assertIn("左", pair["note"])

    def test_cropped_and_slow_motion_clocks(self):
        for key, duration, anchor in [
            ("v15-animatic/V15-half-speed.mp4", 18, 231 / 30),
            ("v13-delivery/V13-detail-half.mp4", 10.9, (240 - 94) / 30),
        ]:
            item = history.describe(key, duration)
            self.assertAlmostEqual(item["anchor"], anchor)
            self.assertEqual(item["kind"], "慢放")
            self.assertFalse(item["primary"])

    def test_unconfirmed_anchors_and_short_files(self):
        for key in ("v14-delivery/evidence/b-compact.webm", "qa-android-14/cold-fixed.mp4",
                    "v15-animatic/copy/V15-animatic.mp4", "v15-animatic/V15-animatic.mp4"):
            item = history.describe(key, .05)
            self.assertTrue(0 <= item["poster"] < .05)
            self.assertIsNone(item["anchor"])
            self.assertTrue(all(c["t"] < .05 for c in item["chapters"]))
            self.assertTrue(all(c["still"] < .05 for c in item["chapters"]))
        self.assertEqual(history.describe("qa-android-14/vhalf-live.webm", 21.43)["version"], "V12.5")
        self.assertIsNone(history.describe("qa-android-14/cold-fixed.mp4", 6)["anchor"])


if __name__ == "__main__":
    unittest.main()
