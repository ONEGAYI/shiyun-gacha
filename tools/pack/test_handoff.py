"""公开交付的逐文件替换和跨目录回滚契约。"""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from handoff import publish_files


class HandoffTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_only_closed_exclusive_files_from_the_target_parent_are_published(self):
        source = self.root / "work"
        source.write_bytes(b"pack")
        target = self.root / "成品" / "dish.sypack"
        index = self.root / "目录" / "index.json"
        created = {}
        mkstemp, replace = tempfile.mkstemp, Path.replace

        def create(*args, **kwargs):
            fd, name = mkstemp(*args, **kwargs)
            created[Path(name)] = fd
            return fd, name

        def install(candidate, dest):
            self.assertEqual(dest.parent, candidate.parent)
            self.assertIn(candidate, created)
            with self.assertRaises(OSError):
                os.fstat(created[candidate])
            return replace(candidate, dest)

        with patch.object(tempfile, "mkstemp", create), patch.object(Path, "replace", install):
            publish_files({target: source, index: b"{}"})
        self.assertFalse(target.samefile(source))
        self.assertEqual({source: b"pack", target: b"pack", index: b"{}"},
                         {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()})

    def test_incomplete_staging_never_touches_previous_files(self):
        target = self.root / "dish.sypack"
        target.write_bytes(b"previous")
        with patch.object(Path, "replace", side_effect=AssertionError("未备齐就开始替换")):
            with self.assertRaises(FileNotFoundError):
                publish_files({target: b"next", self.root / "index": self.root / "missing"})
        self.assertEqual([target], list(self.root.iterdir()))
        self.assertEqual(b"previous", target.read_bytes())

    def test_reject_non_file_destination_before_installing_anything(self):
        first = self.root / "a"
        directory = self.root / "b"
        directory.mkdir()
        with patch.object(Path, "replace", side_effect=AssertionError("不应开始替换")):
            for operation in (None, b"new"):
                with self.subTest(operation=operation), self.assertRaisesRegex(ValueError, "普通文件"):
                    publish_files({first: b"next", directory: operation})
        self.assertEqual([directory], list(self.root.iterdir()))

    def test_failed_restore_keeps_the_only_copy_of_the_old_file(self):
        first, locked, last = (self.root / name for name in ("a", "b", "c"))
        first.write_bytes(b"old a")
        locked.write_bytes(b"old b")
        replace = Path.replace

        def busy(source, target):
            if target == last:
                raise PermissionError("交付中断")
            if target == locked and source.read_bytes() == b"old b":
                raise PermissionError("原位恢复被占用")
            return replace(source, target)

        with patch.object(Path, "replace", busy), self.assertRaisesRegex(PermissionError, "原位恢复被占用"):
            publish_files({first: b"a", locked: b"b", last: b"c"})
        self.assertEqual(b"old a", first.read_bytes())
        self.assertEqual([b"old b"], [p.read_bytes() for p in self.root.iterdir() if p not in (first, locked)])

    def test_retire_old_assets_only_if_the_batch_succeeds(self):
        old = self.root / "dish-egg-1.0.0.sypack"
        absent = self.root / "dish-egg-0.9.0.sypack"
        new = self.root / "dish-egg-1.0.1.sypack"
        old.write_bytes(b"v1")
        release = {old: None, absent: None, new: b"v2"}
        replace = Path.replace

        def busy(source, target):
            if target == new:
                self.assertFalse(old.exists())
                raise PermissionError("占用")
            return replace(source, target)

        with patch.object(Path, "replace", busy), self.assertRaisesRegex(PermissionError, "占用"):
            publish_files(release)
        self.assertEqual([old], list(self.root.iterdir()))
        self.assertEqual(b"v1", old.read_bytes())
        publish_files(release)
        self.assertEqual([new], list(self.root.iterdir()))
        self.assertEqual(b"v2", new.read_bytes())

    def test_busy_last_output_restores_the_batch_in_reverse_order(self):
        first = self.root / "a"
        second = self.root / "b"
        fresh = self.root / "新目录" / "c"
        busy = self.root / "d"
        for file in (first, second, busy):
            file.write_bytes(b"old")
        events = []
        replace, unlink = Path.replace, Path.unlink

        def install(source, target):
            self.assertEqual(target.parent, source.parent)
            events.append(target)
            if target == busy:
                raise PermissionError("末件被占用")
            if target != fresh:
                self.assertTrue(target.is_file(), "替换前旧文件应一直可读")
            return replace(source, target)

        def remove(path, *args, **kwargs):
            if path == fresh:
                events.append(path)
            return unlink(path, *args, **kwargs)

        with patch.object(Path, "replace", install), patch.object(Path, "unlink", remove):
            with self.assertRaisesRegex(PermissionError, "末件被占用"):
                publish_files({first: b"one", second: b"two", fresh: b"three", busy: b"four"})
        self.assertEqual([first, second, fresh, busy, fresh, second, first], events)
        self.assertEqual({first: b"old", second: b"old", busy: b"old"},
                         {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()})
