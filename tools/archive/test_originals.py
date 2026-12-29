"""在模拟源码树上验证七份制作原件的离线往返。"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import warnings
from zipfile import ZipFile, ZipInfo

if __package__:
    from . import originals
else:
    import originals


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "tools/archive/originals.py"
FILES = {
    "art/gust/d.png": b"plate\x00",
    "art/celestial/hand.png": b"hand",
    "art/audio/skyguest.wav": b"guest",
    "art/fold/04.png": b"wings",
    "art/audio/hand-fold.wav": b"fold",
    "art/audio/score.wav": b"score",
    "art/audio/air.wav": b"air",
}


def files(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


class OriginalsTest(unittest.TestCase):
    def setUp(self):
        (ROOT / "build").mkdir(exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=ROOT / "build")
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.source = self.work / "原件"
        self.archive = self.work / "历史 资料.zip"
        self.dest = self.work / "旧快照"
        for name, data in FILES.items():
            path = self.source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        (self.source / "art/audio/foley.wav").write_bytes(b"keep")

    def cli(self, action, root, *, fail=False):
        result = subprocess.run(
            [sys.executable, "-B", "-I", "-S", "-X", "utf8", SCRIPT, action, self.archive, "--root", root],
            cwd=self.work, capture_output=True, encoding="utf-8")
        if fail:
            self.assertNotEqual(0, result.returncode, result.stdout)
            self.assertNotIn("Traceback", result.stderr)
            return result.stderr
        self.assertEqual(0, result.returncode, result.stderr)
        return result.stdout

    def test_offline_round_trip(self):
        before = files(self.source)
        self.cli("create", self.source)
        self.assertEqual(before, files(self.source))
        with ZipFile(self.archive) as archive:
            self.assertCountEqual([*FILES, "manifest.json"], archive.namelist())
            entries = json.loads(archive.read("manifest.json"))["files"]
            self.assertEqual(FILES.keys(), entries.keys())
            for name, data in FILES.items():
                self.assertEqual(len(data), entries[name]["bytes"])
                self.assertRegex(entries[name]["sha256"], r"^[a-f0-9]{64}$")
                self.assertEqual(data, archive.read(name))
        self.cli("restore", self.dest)
        self.assertEqual(FILES, files(self.dest))

    def test_create_preserves_prior_archive_and_requires_complete_originals(self):
        self.archive.write_bytes(b"prior archive")
        self.cli("create", self.source, fail=True)
        self.assertEqual(b"prior archive", self.archive.read_bytes())
        self.archive = self.work / "新归档.zip"
        last = self.source / "art/audio/air.wav"
        last.unlink()
        self.assertIn("air.wav", self.cli("create", self.source, fail=True))
        self.assertFalse(self.archive.exists())
        last.touch()
        self.assertIn("air.wav", self.cli("create", self.source, fail=True))
        self.assertFalse(self.archive.exists())

    def test_create_does_not_write_a_zip_disguised_as_an_art_input(self):
        self.archive = self.source / "art/gust/a.png"
        self.assertIn(".zip", self.cli("create", self.source, fail=True))
        self.assertFalse(self.archive.exists())

    def make_archive(self):
        self.cli("create", self.source)
        with ZipFile(self.archive) as archive:
            return archive.read("manifest.json")

    def test_repacked_corruption_is_rejected_before_writing(self):
        manifest = self.make_archive()
        # 重新打包后 ZIP 的 CRC 已通过，最后一件的长度也没变。
        with ZipFile(self.archive, "w") as archive:
            for name, data in (FILES | {"art/audio/air.wav": b"bad"}).items():
                archive.writestr(name, data)
            archive.writestr("manifest.json", manifest)
        self.assertIn("清单", self.cli("restore", self.dest, fail=True))
        self.assertFalse(self.dest.exists())

    def test_only_exact_regular_entries_are_accepted(self):
        entries = [*FILES.items(), ("manifest.json", self.make_archive())]
        link = ZipInfo("art/gust/d.png")
        link.create_system = 3
        link.external_attr = 0o120777 << 16
        for case, bad in {
            "missing": entries[1:],
            "no manifest": entries[:-1],
            "extra": entries + [("../outside", b"x")],
            "duplicate": entries + [entries[0]],
            "link": [(link, entries[0][1]), *entries[1:]],
        }.items():
            with self.subTest(case=case):
                with warnings.catch_warnings(), ZipFile(self.archive, "w") as archive:
                    warnings.filterwarnings("ignore", message="Duplicate name:")
                    for name, data in bad:
                        archive.writestr(name, data)
                target = self.work / case
                self.cli("restore", target, fail=True)
                self.assertFalse(target.exists())
                self.assertFalse((self.work / "outside").exists())

    def test_conflict_stops_all_writes_then_only_missing_files_are_restored(self):
        self.cli("create", self.source)
        last = self.dest / "art/audio/air.wav"
        last.parent.mkdir(parents=True)
        last.write_bytes(b"old")
        (last.parent / "foley.wav").write_bytes(b"unchanged")
        before = files(self.dest)
        self.assertIn("air.wav", self.cli("restore", self.dest, fail=True))
        self.assertEqual(before, files(self.dest))

        last.write_bytes(b"air")
        os.utime(last, (1000000000, 1000000000))
        modified = last.stat().st_mtime_ns
        self.cli("restore", self.dest)
        self.cli("restore", self.dest)
        self.assertEqual(before | FILES, files(self.dest))
        self.assertEqual(modified, last.stat().st_mtime_ns)

    def test_linked_directories_cannot_import_or_export_other_trees(self):
        alias = self.work / "指向原件"
        alias.mkdir()
        outside = self.work / "另一目录"
        outside.mkdir()
        (self.dest / "art").mkdir(parents=True)
        try:
            (alias / "art").symlink_to(self.source / "art", target_is_directory=True)
            (self.dest / "art/audio").symlink_to(outside, target_is_directory=True)
        except OSError as error:
            self.skipTest(f"当前环境不能建立符号链接：{error}")
        self.cli("create", alias, fail=True)
        self.assertFalse(self.archive.exists())
        self.cli("create", self.source)
        self.cli("restore", self.dest, fail=True)
        self.assertEqual({}, files(outside))
        self.assertEqual({}, files(self.dest))

    def test_write_failure_rolls_back_only_new_files_and_directories(self):
        self.cli("create", self.source)
        self.dest.mkdir()
        (self.dest / "README.md").write_bytes(b"unrelated")
        before = set(self.dest.rglob("*"))
        blocked = self.dest / "art/audio/air.wav"
        open_file = Path.open

        def simulate_failure(path, *args, **kwargs):
            if path == blocked:
                raise OSError("写入失败")
            return open_file(path, *args, **kwargs)

        with patch.object(Path, "open", simulate_failure), self.assertRaisesRegex(OSError, "写入失败"):
            originals.restore(self.archive, self.dest)
        self.assertEqual(before, set(self.dest.rglob("*")))
        self.assertEqual(b"unrelated", (self.dest / "README.md").read_bytes())


if __name__ == "__main__":
    unittest.main()
