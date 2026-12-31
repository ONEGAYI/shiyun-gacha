"""只用临时附件和模拟的 git、gh；失败时不能补传、重发或删草稿。"""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import local_publish


REPO = "ONEGAYI/shiyun-gacha"
TAG = "v1.2.3"
COMMIT = "a" * 40
MAIN = "b" * 40
OLD_TAG = "v0.9.0"
OLD_OID = "d" * 40
URL = f"https://github.com/{REPO}/releases/tag/{TAG}"
TAG_REF = f"/git/ref/tags/{TAG}"
MAIN_REF = "/git/ref/heads/main"
COMPARE = f"/compare/{COMMIT}...{MAIN}"
LIST = "/releases?per_page=100"
REFS = "/git/matching-refs/tags/v"
DETAIL = f"/releases/tags/{TAG}"
NOTES = "这次可以离线安装。\n\n### 新增\n\n- 家庭菜谱\n"
FILES = {"shiyun-v1.2.3.apk": b"signed", "shiyun-base-0.9.2.sypack": b"pack",
         "shiyun-drinks-soups-1.0.0.sypack": b"tea", "shiyun-western-2.0.1.sypack": b"burger",
         "shiyun-pack-kit-v1.2.3.zip": b"kit"}


def ref(name, sha, kind="commit"):
    return {"ref": f"refs/{name}", "object": {"type": kind, "sha": sha}}


class LocalPublishTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory(prefix="发版 # ")))
        self.inputs = {**FILES, "notes.md": NOTES.encode()}
        for name, data in self.inputs.items():
            (self.folder / name).write_bytes(data)
        self.assets = [{"name": name, "size": len(data), "state": "uploaded"}
                       for name, data in reversed(FILES.items())]
        self.api = {
            "": {"full_name": REPO, "private": False, "permissions": {"push": True}},
            TAG_REF: ref("tags/" + TAG, COMMIT),
            MAIN_REF: ref("heads/main", MAIN),
            COMPARE: {"status": "ahead", "merge_base_commit": {"sha": COMMIT}},
            LIST: [[{"tag_name": OLD_TAG, "draft": False}]],
            REFS: [[ref("tags/" + TAG, COMMIT)], [ref("tags/" + OLD_TAG, OLD_OID, "tag")]],
            DETAIL: {"tag_name": TAG, "name": f"食运降临 {TAG}", "html_url": URL,
                     "draft": False, "prerelease": False, "published_at": "2026-12-29T10:00:00Z",
                     "body": NOTES.replace("\n", "\r\n").rstrip("\r\n"), "assets": self.assets},
        }
        self.merged = {OLD_TAG: OLD_OID, TAG: COMMIT}
        self.create_result = URL + "\n"
        self.after_create = {}
        self.events = []
        self.enterContext(patch.object(os, "environ", {"GH_HOST": "other.invalid", "GH_REPO": "else/where",
                                                       "ANDROID_KEYSTORE_PASSWORD": "dummy"}))
        self.run = self.enterContext(patch.object(subprocess, "run", side_effect=self.command))

    def command(self, argv, **kwargs):
        self.assertFalse(kwargs.get("shell"))
        self.assertTrue(kwargs["check"])
        self.assertNotIn("ANDROID_KEYSTORE_PASSWORD", kwargs["env"])
        if argv[:2] == ["git", "tag"]:
            self.assertEqual(["--merged", "refs/remotes/origin/main", "--format=%(refname) %(objectname)",
                              "--list", "v*.*.*"], argv[2:])
            self.events.append("merged")
            result = "".join(f"refs/tags/{name} {oid}\n" for name, oid in self.merged.items())
        elif argv[:2] == ["gh", "api"]:
            self.assertEqual(["--hostname", "github.com"], argv[2:4])
            self.assertTrue(argv[4].startswith("repos/" + REPO))
            endpoint = argv[4].removeprefix("repos/" + REPO)
            self.assertEqual(["--paginate", "--slurp"] if endpoint in (LIST, REFS) else [], argv[5:])
            self.assertIn(endpoint, self.api)
            self.events.append(endpoint)
            result = self.api[endpoint]
            if isinstance(result, (dict, list)):
                result = json.dumps(result, ensure_ascii=False)
        else:
            self.assertEqual(["gh", "release", "create", TAG, "--repo", "github.com/" + REPO,
                              "--verify-tag", "--title", "食运降临 " + TAG, "--notes-file", "notes.md",
                              *FILES], argv)
            self.assertEqual(self.folder, kwargs["cwd"])
            self.events.append("create")
            self.api.update(self.after_create)
            result = self.create_result
        if isinstance(result, Exception):
            raise result
        return subprocess.CompletedProcess(argv, 0, result)

    def publish(self):
        return local_publish.publish(TAG, COMMIT, self.folder)

    def test_checks_before_and_after_one_create_with_only_signed_assets(self):
        self.assertEqual(URL, self.publish())
        before = self.events[:self.events.index("create")]
        after = self.events[self.events.index("create") + 1:]
        self.assertCountEqual(["", TAG_REF, MAIN_REF, COMPARE, LIST, REFS, "merged"], before)
        self.assertCountEqual([TAG_REF, DETAIL], after)

    def test_annotated_tag_at_main_tip(self):
        oid = "c" * 40
        self.api[TAG_REF] = ref("tags/" + TAG, oid, "tag")
        tag = {"sha": oid, "object": {"type": "commit", "sha": COMMIT}}
        self.api["/git/tags/" + oid] = tag
        self.api[MAIN_REF] = ref("heads/main", COMMIT)
        local_publish.preflight(TAG, COMMIT)
        self.assertIn("/git/tags/" + oid, self.events)
        with patch.dict(tag, {"sha": MAIN}), self.assertRaises(RuntimeError):
            local_publish.preflight(TAG, COMMIT)
        with patch.dict(tag["object"], {"sha": MAIN}), self.assertRaises(RuntimeError):
            local_publish.preflight(TAG, COMMIT)

    def test_bad_input_is_rejected_before_gh(self):
        for tag, commit in ((TAG + "/extra", COMMIT), ("v1.02.3", COMMIT), (TAG, "abc")):
            with self.subTest(tag=tag, commit=commit), self.assertRaises(ValueError):
                local_publish.preflight(tag, commit)
        for changed, remove in [({"extra": b"x"}, ""), ({"notes.md": b"  "}, ""),
                                ({"shiyun-v1.2.3.apk": b""}, ""), ({}, "shiyun-pack-kit-v1.2.3.zip"),
                                ({"family-unsigned.apk": b"x"}, "shiyun-v1.2.3.apk"),
                                ({"shiyun-base-1.0.0.sypack": b"x"}, ""),
                                ({}, "shiyun-drinks-soups-1.0.0.sypack"),
                                ({"shiyun-western-2.0.1.sypack": b""}, ""),
                                ({"shiyun-western-1.0.1.sypack": b"x"}, "shiyun-drinks-soups-1.0.0.sypack"),
                                ({"shiyun-drinks-soups-1.0-rc.sypack": b"x"}, "shiyun-drinks-soups-1.0.0.sypack"),
                                ({"shiyun-extra-1.0.0.sypack": b"x"}, "shiyun-western-2.0.1.sypack"),
                                ({"shiyun-base-1.0-rc.sypack": b"x"}, "shiyun-base-0.9.2.sypack")]:
            with self.subTest(changed=changed, remove=remove), tempfile.TemporaryDirectory() as temp:
                for name, data in (self.inputs | changed).items():
                    if name != remove:
                        (Path(temp) / name).write_bytes(data)
                with self.assertRaises(ValueError):
                    local_publish.publish(TAG, COMMIT, Path(temp))
        self.run.assert_not_called()

    def test_wrong_or_unconfirmed_identity_never_creates(self):
        for endpoint, bad in [
            ("", {**self.api[""], "full_name": "else/where"}),
            ("", {**self.api[""], "permissions": {"push": False}}),
            (TAG_REF, ref("heads/" + TAG, COMMIT)), (TAG_REF, ref("tags/" + TAG, MAIN)),
            (TAG_REF, ref("tags/" + TAG, COMMIT, "tree")),
            (MAIN_REF, ref("tags/main", COMMIT)), (MAIN_REF, ref("heads/main", "../bad")),
            (COMPARE, {"status": "behind", "merge_base_commit": {"sha": MAIN}}),
            (COMPARE, {"status": "ahead", "merge_base_commit": {"sha": MAIN}}),
            (LIST, subprocess.CalledProcessError(1, "gh api", stderr="HTTP 404")),
            (LIST, "not JSON"), (LIST, []), (LIST, [{}]), (LIST, [[{}]]),
        ]:
            with self.subTest(endpoint=endpoint, bad=bad), patch.dict(self.api, {endpoint: bad}):
                with self.assertRaises(RuntimeError):
                    self.publish()
        self.assertNotIn("create", self.events)

    def test_late_duplicate_on_next_page_including_draft(self):
        local_publish.preflight(TAG, COMMIT)
        for draft, message in [(True, "草稿"), (False, "已发布")]:
            self.api[LIST][1:] = [[{"tag_name": TAG, "draft": draft}]]
            with self.subTest(draft=draft), self.assertRaisesRegex(RuntimeError, message):
                self.publish()
        self.assertNotIn("create", self.events)

    def test_published_version_must_have_been_checked_locally(self):
        # 漏掉 v0.9.0 时，check_tag 无从发现候选也用了旧版的 versionCode=10。
        self.api[MAIN_REF] = ref("heads/main", COMMIT)
        for merged in ({TAG: COMMIT}, {TAG: COMMIT, OLD_TAG: "f" * 40}):
            self.merged = merged
            with self.subTest(merged=merged), self.assertRaisesRegex(RuntimeError, "v0.9.0.*同步"):
                self.publish()
        self.assertNotIn("create", self.events)

    def test_newer_release_during_build_is_not_overridden(self):
        local_publish.preflight(TAG, COMMIT)
        for newer in ("v1.3.0", "v1.10.0"):
            self.api[LIST][1:] = [[{"tag_name": newer, "draft": False}]]
            with self.subTest(newer=newer), self.assertRaisesRegex(RuntimeError, "高于.*" + newer):
                self.publish()
        self.assertNotIn("create", self.events)

    def test_missing_remote_history_cannot_confirm_version_order(self):
        for refs in ([[]], [[ref("tags/" + OLD_TAG, MAIN)]], subprocess.CalledProcessError(1, "gh api")):
            self.api[REFS] = refs
            with self.subTest(refs=refs), self.assertRaises(RuntimeError):
                self.publish()
        self.assertNotIn("create", self.events)

    def test_uncertain_create_is_never_retried(self):
        for failure in (subprocess.CalledProcessError(1, "gh release create"), "", URL + "-wrong"):
            self.events.clear()
            self.create_result = failure
            with self.subTest(failure=failure), self.assertRaisesRegex(RuntimeError, "人工核对"):
                self.publish()
            self.assertEqual(1, self.events.count("create"))

    def test_moved_tag_or_lost_connection_after_create_requires_inspection(self):
        for changed in [{TAG_REF: ref("tags/" + TAG, MAIN)}, {DETAIL: subprocess.CalledProcessError(1, "gh api")}]:
            self.events.clear()
            self.after_create = changed
            with self.subTest(changed=changed), patch.dict(self.api):
                with self.assertRaisesRegex(RuntimeError, "人工核对"):
                    self.publish()
                self.assertEqual(1, self.events.count("create"))

    def test_incomplete_or_mismatched_remote_release_is_not_success(self):
        first, *others = self.assets
        for changes in [
            {"draft": True}, {"prerelease": True}, {"published_at": None}, {"published_at": True},
            {"tag_name": "v1.2.4"}, {"name": "wrong"}, {"html_url": URL + "-wrong"},
            {"body": NOTES + "改动"}, {"assets": others}, {"assets": self.assets + [first]},
            {"assets": [a for a in self.assets if not a["name"].startswith("shiyun-western-")]},
            {"assets": [{**first, "name": "wrong.apk"}, *others]},
            {"assets": [{**first, "size": 42}, *others]},
            {"assets": [{**first, "state": "starter"}, *others]},
        ]:
            self.events.clear()
            with self.subTest(changes=changes), patch.dict(self.api[DETAIL], changes):
                with self.assertRaisesRegex(RuntimeError, "人工核对"):
                    self.publish()
                self.assertEqual(1, self.events.count("create"))
