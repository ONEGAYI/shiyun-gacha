"""样片库文件契约。python -B tools/screening/test_vault.py；不读取真实样片。"""
from io import BytesIO
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch


def sources(art, research, temp):
    return [(name, art / name) for name in ("v15", "v16") if (art / name).is_dir()]


def clip_key(alias, relative):
    if Path(relative).name.startswith("."):
        return None
    return f"{alias}-{relative}"


def describe(key, duration):
    return dict(version="V15", order=15000, title="偷看一眼", primary=True, kind="正片",
                note=key, poster=duration / 2, chapters=[dict(t=0, label="开场")], anchor=.2)


history = SimpleNamespace(sources=sources, describe=describe, clip_key=clip_key,
                          skip_directory=lambda name: name == "build")


def sample(suffix):
    with tempfile.TemporaryDirectory() as directory:
        target = Path(directory) / ("sample" + suffix)
        args = ["-f", "lavfi", "-i", "color=size=64x96:rate=10:duration=1"]
        if suffix in (".mp4", ".mov"):
            args += ["-f", "lavfi", "-i", "anullsrc=d=1", "-c:v", "libx264", "-c:a", "aac"]
        else:
            args += ["-c:v", "libvpx-vp9"]
        subprocess.run([os.getenv("FFMPEG", "ffmpeg"), "-v", "error", "-nostdin", *args, target],
                       check=True)
        return target.read_bytes()


class VaultTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.clip = sample(".mp4")

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.art = Path(directory.name)
        self.library = self.art / "screening-room"
        self.origin = self.art / "v15/animatic/镜头/初版.mp4"
        self.origin.parent.mkdir(parents=True)
        self.origin.write_bytes(self.clip)
        self.enterContext(patch.dict(sys.modules, history=history))
        self.vault = self.open()

    def open(self):
        from vault import Vault
        return Vault(self.art, self.art / "research", self.art / "temp", self.library)

    def test_history(self):
        item, = self.vault.items()
        self.assertRegex(item["id"], r"^[A-Za-z0-9_-]+$")
        self.assertEqual(self.vault.path(item["id"]), self.origin)
        self.assertEqual(item["note"], "v15-animatic/镜头/初版.mp4")
        self.assertEqual(item["poster"], .5)
        self.assertEqual((item["duration"], item["fps"], item["width"], item["height"]),
                         (1, 10, 64, 96))
        self.assertEqual(item["size"], len(self.clip))
        self.assertEqual(item["mtime"], self.origin.stat().st_mtime)
        self.assertTrue(item["audio"])
        self.assertFalse(item["favorite"] or item["managed"] or item["trashed"])
        with self.assertRaises(KeyError):
            self.vault.path(str(self.origin))
        other = self.origin.with_name("后来.mp4")
        other.write_bytes(self.clip)
        self.assertEqual(len(self.vault.items(refresh=True)), 2)
        other.unlink()
        self.assertEqual(self.open().items(), [item])

    def test_open_file_revision_matches_catalog_and_existing_urls(self):
        from vault import file_revision
        row, = self.vault.items()
        info = self.origin.stat()
        self.assertEqual(row["revision"],
                         f"{info.st_dev:x}-{info.st_ino:x}-{info.st_size:x}-{info.st_mtime_ns:x}")
        with self.origin.open("rb") as file:
            self.assertEqual(file_revision(os.fstat(file.fileno())), row["revision"])

    def test_original_changes_live_only_in_library(self):
        item, = self.vault.items()
        id = item["id"]
        original_stat = self.origin.stat()
        changes = dict(title="  留版  ", version="v12.5", favorite=True)
        edited = self.vault.change(id, "update", changes)
        self.assertEqual((edited["title"], edited["version"], edited["order"], edited["favorite"]),
                         ("留版", "V12.5", 12500, True))
        self.assertFalse(edited["primary"])
        for action, data in (("rename", {"filename": "动原件.mp4"}), ("remove", {}),
                             ("update", {"managed": True}), ("update", {"favorite": 1}),
                             ("update", {"title": "  "}), ("update", {"version": "../V15"})):
            with self.assertRaises(ValueError):
                self.vault.change(id, action, data)
        hidden = self.vault.change(id, "trash", {})
        self.assertTrue(hidden["trashed"])
        reopened = self.open()
        self.assertEqual(reopened.items(), [hidden])
        self.assertEqual(reopened.path(id), self.origin)
        self.assertEqual(reopened.change(id, "restore", {}), edited)
        self.assertEqual(self.origin.stat().st_mtime_ns, original_stat.st_mtime_ns)
        self.assertEqual(self.origin.read_bytes(), self.clip)

    def test_auto_catalog_waits_for_stable_file_and_skips_builds(self):
        import vault
        new = self.art / "v16/animatic/V16-no-caption.mp4"
        new.parent.mkdir(parents=True)
        (new.parent / ".hidden.mp4").write_bytes(self.clip)
        (new.parent / "build").mkdir()
        (new.parent / "build/work.mp4").write_bytes(self.clip)
        new.write_bytes(self.clip[:64])
        original, = self.vault.items()
        with patch("vault.monotonic", create=True) as clock, patch("vault._probe", wraps=vault._probe) as probe:
            clock.return_value = 0
            self.assertFalse(self.vault.reconcile())
            new.write_bytes(self.clip)
            os.utime(new, (10, 10))  # 即使拷贝保留旧时间，也要再次见到相同文件状态。
            clock.return_value = 3
            self.assertFalse(self.vault.reconcile())
            clock.return_value = 3.5
            self.assertFalse(self.vault.reconcile())
            self.assertEqual(self.vault.items(), [original])
            probe.assert_not_called()
            clock.return_value = 6
            self.assertTrue(self.vault.reconcile())
            found, = [r for r in self.vault.items() if r != original]
            self.assertEqual(found["relative"], "v16-animatic/V16-no-caption.mp4")
            self.assertEqual(self.vault.path(found["id"]), new)
            self.assertFalse(self.vault.reconcile())
            new.unlink()
            self.assertTrue(self.vault.reconcile())
            self.assertEqual(self.vault.items(), [original])
            with self.assertRaises(KeyError):
                self.vault.path(found["id"])
            self.assertFalse(self.vault.reconcile())
            probe.assert_called_once_with(new)
            self.assertFalse(self.library.exists())

    def test_incomplete_video_warns_once_and_recovers(self):
        import vault
        path = self.origin.with_name("cut.mp4")
        path.write_bytes(self.clip[:64])
        with patch("vault.monotonic", create=True) as clock, patch("vault._probe", wraps=vault._probe) as probe:
            clock.return_value = 0
            self.assertFalse(self.vault.reconcile())
            clock.return_value = 3
            self.assertTrue(self.vault.reconcile())
            self.assertIn("cut.mp4", self.vault.warnings[0])
            clock.return_value = 6
            self.assertFalse(self.vault.reconcile())
            probe.assert_called_once_with(path)
            path.write_bytes(self.clip)
            clock.return_value = 9
            self.vault.reconcile()
            self.assertEqual(len(self.vault.items()), 1)
            clock.return_value = 12
            self.assertTrue(self.vault.reconcile())
            self.assertEqual(len(self.vault.items()), 2)
            self.assertFalse(self.vault.warnings)
            self.assertEqual(probe.call_count, 2)

    def test_atomic_replacement_retains_id_and_edits_not_cached_media(self):
        import vault
        original, = self.vault.items()
        id = original["id"]
        self.vault.change(id, "update", dict(favorite=True))
        hidden = self.vault.change(id, "trash", {})
        before = self.origin.stat()
        tmp = self.art / "staged.mp4"
        tmp.write_bytes(self.clip)
        os.utime(tmp, ns=(before.st_atime_ns, before.st_mtime_ns))
        tmp.replace(self.origin)
        with patch("vault.monotonic", create=True) as clock, patch("vault._probe", wraps=vault._probe) as probe:
            clock.return_value = 0
            self.vault.reconcile()
            probe.assert_not_called()
            clock.return_value = 3
            self.assertTrue(self.vault.reconcile())
            probe.assert_called_once_with(self.origin)
            newer, = self.vault.items()
            self.assertEqual(newer["id"], id)
            self.assertTrue(newer["favorite"] and newer["trashed"])
            self.assertNotEqual(newer["revision"], hidden["revision"])
            self.assertEqual(self.open().items(), [newer])
            self.assertFalse(self.vault.reconcile())

    def test_in_place_rewrite_keeps_selection_but_blocks_stale_reads(self):
        original, = self.vault.items()
        id = original["id"]
        with patch("vault.monotonic") as clock:
            for t, contents in [(0, b""), (3, self.clip[:64]), (6, None), (9, self.clip)]:
                clock.return_value = t
                if contents is not None:
                    self.origin.write_bytes(contents)
                self.assertFalse(self.vault.reconcile(), t)
                self.assertEqual(self.vault.items(), [original])
                with self.assertRaises(ValueError):
                    self.vault.path(id)
            clock.return_value = 12
            self.assertTrue(self.vault.reconcile())
            newer, = self.vault.items()
            self.assertEqual(newer["id"], id)
            self.assertNotEqual(newer["revision"], original["revision"])
            self.assertEqual(self.vault.path(id), self.origin)

    def test_shared_file_grace_ends_on_timeout_or_removal(self):
        original, = self.vault.items()
        with patch("vault.monotonic") as clock:
            clock.return_value = 0
            with patch("vault._stat", side_effect=PermissionError("文件占用")):
                self.assertFalse(self.vault.reconcile())
                self.assertEqual(self.vault.items(), [original])
                with self.assertRaises(ValueError):
                    self.vault.path(original["id"])
            self.origin.write_bytes(b"")
            clock.return_value = 30
            self.assertTrue(self.vault.reconcile())
            self.assertEqual(self.vault.items(), [])
            self.assertTrue(self.vault.warnings)
            self.origin.write_bytes(self.clip)
            self.vault.items(refresh=True)
            self.origin.write_bytes(b"")
            self.assertFalse(self.vault.reconcile())
            self.origin.unlink()
            self.assertTrue(self.vault.reconcile())
            self.assertEqual(self.vault.items(), [])
            self.assertFalse(self.vault.warnings)

    def test_probe_race_does_not_publish_stale_metadata(self):
        import vault
        path = self.origin.with_name("race.mp4")
        path.write_bytes(self.clip)
        probe = vault._probe

        def writing(target):
            data = probe(target)
            target.write_bytes(b"still writing")
            return data

        with patch("vault.monotonic", create=True) as clock:
            clock.return_value = 0
            self.assertFalse(self.vault.reconcile())
            clock.return_value = 3
            with patch("vault._probe", side_effect=writing):
                self.vault.reconcile()
            self.assertEqual(len(self.vault.items()), 1)
            path.write_bytes(self.clip)
            clock.return_value = 6
            self.vault.reconcile()
            clock.return_value = 9
            self.assertTrue(self.vault.reconcile())
            self.assertEqual(len(self.vault.items()), 2)

    def test_auto_catalog_observes_foreign_edits_and_preserves_conflicts(self):
        row, = self.vault.items()
        id = row["id"]
        other = self.open()
        edited = other.change(id, "update", dict(title="留白", favorite=True))
        self.assertTrue(self.vault.reconcile())
        self.assertEqual(self.vault.items(), [edited])
        self.assertFalse(self.vault.reconcile())
        hidden = other.change(id, "trash", {})
        with self.assertRaisesRegex(ValueError, "刷新"):
            self.vault.change(id, "update", dict(title="过期"))
        self.assertTrue(self.vault.reconcile())
        self.assertEqual(self.vault.items(), [hidden])
        (self.library / "index.json").unlink()
        with self.assertRaisesRegex(ValueError, "丢失"):
            self.vault.reconcile()
        self.assertEqual(self.vault.items(), [hidden])

    def test_import(self):
        movie = sample(".webm")
        source = BytesIO(movie + b"next")
        item = self.vault.import_file("晨雾.webm", "0.2", source, len(movie))
        self.assertEqual(source.read(), b"next")
        self.assertTrue(item["managed"])
        self.assertFalse(item["audio"] or item["primary"] or item["trashed"])
        self.assertEqual((item["title"], item["version"], item["order"]), ("晨雾", "0.2", 200))
        self.assertEqual(self.vault.path(item["id"]), self.library / "media/晨雾.webm")
        self.assertIn(item, self.open().items())
        with self.assertRaises(ValueError):
            self.vault.import_file("晨雾.webm", "V16", BytesIO(movie), len(movie))
        self.assertEqual(self.vault.path(item["id"]).read_bytes(), movie)

    def test_import_limit_before_read(self):
        source = BytesIO(self.clip)
        with self.assertRaises(ValueError):
            self.vault.import_file("a.mp4", "V16", source, 2**31 + 1)
        self.assertEqual(source.tell(), 0)

    def test_frame_times_ignore_audio_and_decode_order(self):
        item, = self.vault.items()
        self.assertEqual(item["pts"], [n / 10 for n in range(10)])

    def test_vfr_offset_and_frame_limit(self):
        for count in (4, 8192, 8193):
            with self.subTest(count=count):
                path = self.art / f"{count}.mp4"
                # 将首帧移到 2 秒，第二帧比正常晚 1 拍，保留真实可变帧率。
                subprocess.run([
                    os.getenv("FFMPEG", "ffmpeg"), "-v", "error", "-nostdin", "-f", "lavfi",
                    "-i", "color=size=16x16:rate=100", "-vf", "setpts=200+N+min(N\\,1)",
                    "-frames:v", str(count), "-fps_mode", "passthrough", "-c:v", "libx264",
                    "-preset", "ultrafast", path,
                ], check=True)
                with path.open("rb") as src:
                    row = self.vault.import_file(path.name, "V16", src, path.stat().st_size)
                if count > 8192:
                    self.assertIsNone(row["pts"])
                else:
                    self.assertEqual(len(row["pts"]), count)
                    self.assertEqual(row["pts"][:4], [0, .02, .03, .04])

    def test_related_container_cannot_pass_as_another(self):
        for suffix, filename in ((".mov", "假.mp4"), (".mkv", "假.webm")):
            movie = sample(suffix)
            with self.subTest(suffix=suffix), self.assertRaises(ValueError):
                self.vault.import_file(filename, "V16", BytesIO(movie), len(movie))

    def test_reject_bad_upload(self):
        for name in ("../越界.mp4", r"..\越界.mp4", "C:片.mp4", "con.mp4", "LPT9.2.mp4",
                     "a:b.mp4", ".mp4", "隐藏.mp4 ", "坏\u202e.mp4", "a.mov", "a\n.mp4"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.vault.import_file(name, "V16", BytesIO(self.clip), len(self.clip))
        for contents, size in ((b"", 0), (b"fake", 4), (self.clip, len(self.clip) + 1)):
            with self.assertRaises(ValueError):
                self.vault.import_file("断流.mp4", "V16", BytesIO(contents), size)
        with self.assertRaises(ValueError):
            self.vault.import_file("错格式.webm", "V16", BytesIO(self.clip), len(self.clip))
        self.assertEqual(len(self.vault.items(refresh=True)), 1)
        self.assertEqual([p for p in self.library.rglob("*") if p.is_file()], [])

    def test_copy_move_and_restore(self):
        original, = self.vault.items()
        copy = self.vault.change(original["id"], "copy", {})
        second = self.vault.change(original["id"], "copy", {})
        id = copy["id"]
        self.assertNotEqual(copy["filename"], second["filename"])
        self.assertTrue(copy["managed"])
        self.assertFalse(copy["primary"])
        self.assertEqual(copy["chapters"], original["chapters"])
        first_path = self.vault.path(id)
        self.assertFalse(first_path.samefile(self.origin))
        for bad in (second["filename"], "../越界.mp4", "改格式.webm"):
            with self.assertRaises(ValueError):
                self.vault.change(id, "rename", dict(filename=bad))
        renamed = self.vault.change(id, "rename", dict(filename="一筷.mp4"))
        self.assertFalse(first_path.exists())
        target = self.library / "media/一筷.mp4"
        self.assertEqual(target, self.vault.path(id))
        self.assertEqual(renamed["filename"], target.name)
        trashed = self.vault.change(id, "trash", {})
        self.assertTrue(trashed["trashed"])
        self.assertFalse(target.exists())
        reopened = self.open()
        self.assertIn(trashed, reopened.items())
        trash = reopened.path(id)
        self.assertTrue(trash.is_relative_to(self.library / "trash"))
        self.assertEqual(trash.read_bytes(), self.clip)
        target.write_bytes(b"other")
        with self.assertRaises(ValueError):
            reopened.change(id, "restore", {})
        self.assertEqual(target.read_bytes(), b"other")
        target.unlink()
        self.assertEqual(reopened.change(id, "restore", {}), renamed)
        self.assertFalse(trash.exists())
        self.assertEqual(target.read_bytes(), self.clip)
        self.assertEqual(self.origin.read_bytes(), self.clip)

    def test_case_only_rename(self):
        item = self.vault.import_file("Shot.mp4", "V16", BytesIO(self.clip), len(self.clip))
        self.vault.change(item["id"], "rename", {"filename": "SHOT.mp4"})
        file, = (self.library / "media").iterdir()
        self.assertEqual(file.name, "SHOT.mp4")

    def test_restore_with_another_name(self):
        old = self.vault.import_file("定稿.mp4", "V16", BytesIO(self.clip), len(self.clip))
        self.vault.change(old["id"], "trash", {})
        newer = self.vault.import_file("定稿.mp4", "V17", BytesIO(self.clip), len(self.clip))
        trash = self.vault.path(old["id"])
        for name in ("定稿.mp4", "../越界.mp4", "旧版.webm"):
            with self.assertRaises(ValueError):
                self.vault.change(old["id"], "restore", dict(filename=name))
            self.assertTrue(trash.exists())
        restored = self.vault.change(old["id"], "restore", dict(filename="旧版.mp4"))
        self.assertFalse(trash.exists())
        self.assertEqual(restored["id"], old["id"])
        self.assertFalse(restored["trashed"])
        self.assertEqual(restored["filename"], "旧版.mp4")
        self.assertIn(newer, self.open().items())
        self.assertIn(restored, self.open().items())

    def test_failed_index_write_rolls_back_move(self):
        item = self.vault.import_file("留版.mp4", "V16", BytesIO(self.clip), len(self.clip))
        path = self.vault.path(item["id"])
        with patch("os.replace", side_effect=PermissionError), self.assertRaises(ValueError):
            self.vault.change(item["id"], "trash", {})
        self.assertEqual(path.read_bytes(), self.clip)
        self.assertIn(item, self.open().items())

    def test_changed_file_needs_refresh(self):
        original, = self.vault.items()
        self.origin.write_bytes(b"fake")
        with self.assertRaises(ValueError):
            self.vault.path(original["id"])
        self.assertEqual(self.vault.items(refresh=True), [])
        self.assertTrue(self.vault.warnings)

    def test_refuse_links(self):
        original, = self.vault.items()
        link = self.art / "other.mp4"
        link.hardlink_to(self.origin)
        with self.assertRaises(ValueError):
            self.vault.path(original["id"])
        self.assertEqual(self.vault.items(refresh=True), [])
        self.assertTrue(self.vault.warnings)
        link.unlink()
        self.library.mkdir()
        media = self.library / "media"
        if os.name == "nt":
            import _winapi
            _winapi.CreateJunction(str(self.origin.parent), str(media))
        else:
            media.symlink_to(self.origin.parent, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.vault.import_file("错位.mp4", "V16", BytesIO(self.clip), len(self.clip))
        self.assertEqual(list(self.origin.parent.iterdir()), [self.origin])

    def test_missing_managed_file_does_not_inherit_another_import(self):
        item = self.vault.import_file("留版.mp4", "V16", BytesIO(self.clip), len(self.clip))
        self.vault.path(item["id"]).unlink()
        self.vault.items(refresh=True)
        self.assertTrue(self.vault.warnings)
        with self.assertRaises(ValueError):
            self.vault.import_file("留版.mp4", "V17", BytesIO(self.clip), len(self.clip))

    def test_second_process_does_not_lose_first_import(self):
        # 当前实例持有空快照，另一个进程先入库。
        script = """
from test_vault import history, Path, sys
sys.modules["history"] = history
from vault import Vault
art, clip = map(Path, sys.argv[1:])
with clip.open('rb') as src:
    Vault(art, art, art, art/'screening-room').import_file('one.mp4', 'V16', src, clip.stat().st_size)
"""
        subprocess.run([sys.executable, "-B", "-c", script, self.art, self.origin],
                       cwd=Path(__file__).parent, check=True, timeout=30)
        self.vault.import_file("two.mp4", "V17", BytesIO(self.clip), len(self.clip))
        for vault in self.open(), self.vault:
            rows = [r for r in vault.items(refresh=True) if r["managed"]]
            self.assertEqual({r["filename"] for r in rows}, {"one.mp4", "two.mp4"})
            for row in rows:
                self.assertEqual(vault.path(row["id"]).read_bytes(), self.clip)

    def test_stale_edit_refused_before_move_then_refresh(self):
        initial = self.vault.import_file("one.mp4", "V16", BytesIO(self.clip), len(self.clip))
        other = self.open()
        changed = self.vault.change(initial["id"], "update", {"favorite": True})
        with self.assertRaisesRegex(ValueError, "刷新"):
            other.change(initial["id"], "trash", {})
        self.assertTrue((self.library / "media/one.mp4").exists())
        self.assertIn(changed, other.items(refresh=True))
        self.assertTrue(other.change(initial["id"], "trash", {})["favorite"])

    def test_replacement_while_waiting_for_index_lock_is_not_moved(self):
        row = self.vault.import_file("one.mp4", "V16", BytesIO(self.clip), len(self.clip))
        path = self.vault.path(row["id"])
        staged = self.art / "new.mp4"
        staged.write_bytes(self.clip)
        load = self.vault._load

        def replace_before_commit():
            staged.replace(path)
            return load()

        with patch.object(self.vault, "_load", side_effect=replace_before_commit):
            with self.assertRaisesRegex(ValueError, "刷新"):
                self.vault.change(row["id"], "trash", {})
        self.assertTrue(path.exists())
        self.assertFalse((self.library / "trash").exists())

    def test_invalid_index_cannot_replace_last_good_state(self):
        row, = self.vault.items()
        edited = self.vault.change(row["id"], "update", dict(favorite=True))
        index = self.library / "index.json"
        saved = index.read_bytes()
        index.write_bytes(b"[]")
        with self.assertRaisesRegex(ValueError, "索引"):
            self.vault.reconcile()
        self.assertEqual(self.vault.items(), [edited])
        index.write_bytes(saved)
        self.assertFalse(self.vault.reconcile())


if __name__ == "__main__":
    unittest.main()
