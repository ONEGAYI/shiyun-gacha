"""只在临时 Git 仓库验证发行身份；Gradle、资产制作、暂存调用全部模拟。"""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import distribution as dist
import local_build


TAG = "v1.2.3"
OLD_OVERRIDES = ("SHIYUN_BASE_PACK", "SHIYUN_DRINKS_SOUPS_PACK", "SHIYUN_WESTERN_PACK")
PACK_INPUTS = (*OLD_OVERRIDES, "SHIYUN_PACK_DIR", "SHIYUN_OFFICIAL_LOCK")
LOG = """## Unreleased - 开发中

## 1.2.3 - 2026-12-28

本次更新。

### 改进

- 可以在本机预演。
"""


class LocalFixture(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())) / "独立 工作树"
        self.enterContext(patch.multiple(dist, ROOT=self.root, BUILD=self.root / "app/build"))
        (self.root / "app").mkdir(parents=True)
        (self.root / "app/version.properties").write_text("versionName=1.2.3\nversionCode=15\n")


class SourceTests(LocalFixture):
    def git(self, *args):
        env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                   XDG_CONFIG_HOME=str(self.root))
        return subprocess.check_output(["git", "-c", "user.name=Local test", "-c",
                                        "user.email=test@example.invalid", *args],
                                       cwd=self.root, env=env, encoding="utf-8", stderr=subprocess.STDOUT).strip()

    def checkout(self, changelog):
        (self.root / "CHANGELOG.md").write_text(changelog, encoding="utf-8-sig")
        self.git("init", "-b", "main")
        self.git("add", ".")
        self.git("commit", "-m", "fixture")
        self.git("tag", "-a", TAG, "-m", "fixture")
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.git("checkout", "--detach", TAG)

    def test_annotated_tag_returns_commit_and_requires_a_clean_checkout(self):
        self.checkout(LOG)
        self.assertEqual(self.git("rev-parse", "HEAD"), local_build.check_source(TAG))
        with self.assertRaises(ValueError):
            local_build.check_source("v1.2.4")
        self.git("config", "status.showUntrackedFiles", "no")
        (self.root / "untracked").touch()
        with self.assertRaisesRegex(ValueError, "工作树"):
            local_build.check_source(TAG)
        self.git("add", "untracked")
        with self.assertRaisesRegex(ValueError, "工作树"):
            local_build.check_source(TAG)
        self.git("commit", "-m", "ahead")
        with self.assertRaisesRegex(ValueError, "标签"):
            local_build.check_source(TAG)

    def test_clean_tag_with_unreleased_notes_is_rejected(self):
        self.checkout(LOG.replace("## 1.", "### 修复\n\n- 尚未结转。\n\n## 1."))
        with self.assertRaisesRegex(ValueError, "Unreleased"):
            local_build.check_source(TAG)


class BuildTests(LocalFixture):
    def setUp(self):
        super().setUp()
        self.output = self.root / "暂存"
        env = dict(ANDROID_HOME=str(self.root / "sdk"), GITHUB_REPOSITORY="wrong/fork")
        env.update(dict.fromkeys(PACK_INPUTS, "stale"))
        self.enterContext(patch.object(os, "environ", env))
        self.stage = self.enterContext(patch.object(dist, "stage"))
        self.run = self.enterContext(patch.object(subprocess, "run"))

    def test_market_release_needs_no_old_packs_or_full_offline_zip(self):
        os.environ["SHIYUN_MARKET_ASSETS"] = "stale"
        local_build.build(TAG, self.output, True)
        tasks = [arg for call in self.run.call_args_list for arg in call.args[0]
                 if str(arg).startswith(":app:")]
        self.assertEqual([":app:prepareMarketAssets", ":app:testProbeUnitTest",
                          ":app:lintProbe", ":app:assembleProbe"], tasks)
        for call in self.run.call_args_list:
            for name in (*PACK_INPUTS, "SHIYUN_MARKET_DIR"):
                self.assertNotIn(name, call.kwargs["env"])
            if ":app:testProbeUnitTest" in call.args[0]:
                self.assertEqual(dist.BUILD / "generated/market/assets/market",
                                 Path(call.kwargs["env"]["SHIYUN_MARKET_ASSETS"]))
        self.stage.assert_called_once_with("1.2.3", 15, TAG, output=self.output, repo="ONEGAYI/shiyun-gacha")

    def test_old_pack_acceptance_also_checks_the_market_and_only_forces_unit_tests(self):
        for offline, device in [(True, None), (False, "CPU")]:
            with self.subTest(offline=offline, device=device):
                self.run.reset_mock()
                self.stage.reset_mock()
                os.environ.pop("SHIYUN_RENDER_DEVICE", None)
                source = self.root / "食品仓 发布目录"
                if offline:
                    os.environ["SHIYUN_OFFICIAL"] = str(source)
                else:
                    os.environ.pop("SHIYUN_OFFICIAL", None)
                if device:
                    os.environ["SHIYUN_RENDER_DEVICE"] = device
                market = source / "market"
                os.environ["SHIYUN_MARKET_DIR"] = str(market)
                local_build.build(TAG, self.output, offline, check_legacy=True)
                self.stage.assert_called_once_with("1.2.3", 15, TAG, output=self.output,
                                                   repo="ONEGAYI/shiyun-gacha")
                calls = self.run.call_args_list
                commands = [list(map(str, call.args[0])) for call in calls]
                self.assertIn(":app:prepareBasePack", commands[0])
                self.assertIn(":app:prepareMarketAssets", commands[0])
                for key in PACK_INPUTS:
                    self.assertNotIn(key, calls[0].kwargs["env"])
                wrapper = dist.ROOT / ("gradlew.bat" if os.name == "nt" else "gradlew")
                tasks = []
                for call, argv in zip(calls, commands):
                    self.assertTrue(call.kwargs["check"])
                    self.assertEqual(dist.ROOT, call.kwargs["cwd"])
                    if argv[0] == str(wrapper):
                        self.assertEqual(offline, "--offline" in argv)
                        self.assertIn("-PshiyunDistribution=true", argv)
                        self.assertNotIn("--rerun-tasks", argv)
                        if ":app:testProbeUnitTest" in argv:
                            self.assertEqual("--rerun", argv[argv.index(":app:testProbeUnitTest") + 1])
                        self.assertEqual(device, call.kwargs["env"].get("SHIYUN_RENDER_DEVICE"))
                        self.assertEqual(str(source) if offline else None,
                                         call.kwargs["env"].get("SHIYUN_OFFICIAL"))
                        tasks.extend(arg for arg in argv if arg.startswith(":app:"))
                    else:
                        self.assertEqual(sys.executable, argv[0])
                self.assertEqual([":app:prepareMarketAssets", ":app:prepareBasePack", ":app:testProbeUnitTest",
                                  ":app:lintProbe", ":app:assembleProbe"], tasks)
                self.assertEqual([
                    ("tools/release", "test_*.py"), ("tools/breakfast", "test_compact.py"),
                    ("tools/breakfast", "test_kitchen.py"), ("tools/breakfast", "test_tray_core.py"),
                    ("tools/breakfast", "test_catalog_stills.py"),
                    ("tools/breakfast", "test_mobile_trays.py"), ("tools/breakfast", "test_tray_quality.py"),
                    ("tools/pack", "test_*.py"),
                ], [(a[a.index("-s") + 1], a[a.index("-p") + 1]) for a in commands if "discover" in a])
                self.assertFalse(any("tools/fold/test_rice_real.py" in a for a in commands))
                self.assertTrue(any("tools/test_family_build.py" in a for a in commands))
                patterns = next(Path(a[-1]) for a in commands if "tools/pack/egg_patterns.py" in a)
                self.assertFalse(patterns.exists())
                for marker in ["tools/pack", ":app:testProbeUnitTest"]:
                    env = next(call.kwargs["env"] for call in calls if marker in call.args[0])
                    self.assertEqual(market, Path(env["SHIYUN_MARKET_DIR"]))
                    self.assertEqual(dist.BUILD / "generated/market/assets/market", Path(env["SHIYUN_MARKET_ASSETS"]))
                    self.assertEqual(dist.BUILD / "packs", Path(env["SHIYUN_PACK_DIR"]))
                    self.assertEqual(dist.ROOT / "art/official.lock.json", Path(env["SHIYUN_OFFICIAL_LOCK"]))
                    for key in OLD_OVERRIDES:
                        self.assertNotIn(key, env)
                    self.assertNotIn("SHIYUN_BAKED", env)
                    self.assertEqual(patterns / "shiyun-red.sypack", Path(env["SHIYUN_EGG_PATTERN"]))

    def test_missing_market_or_requested_legacy_release_stops_before_other_work(self):
        for legacy, task in [(False, ":app:prepareMarketAssets"), (True, ":app:prepareBasePack")]:
            def fail(argv, **kwargs):
                if task in argv:
                    raise subprocess.CalledProcessError(1, argv)
            with self.subTest(task=task):
                self.run.reset_mock()
                self.run.side_effect = fail
                with self.assertRaises(subprocess.CalledProcessError):
                    local_build.build(TAG, self.output, True, check_legacy=legacy)
                self.assertEqual(1, self.run.call_count)
                self.stage.assert_not_called()

    def test_no_rebuild_over_a_previous_preview_or_without_sdk(self):
        self.output.mkdir()
        with self.assertRaises(FileExistsError):
            local_build.build(TAG, self.output, False)
        os.environ.pop("ANDROID_HOME")
        with self.assertRaisesRegex(ValueError, "ANDROID_HOME"):
            local_build.build(TAG, self.root / "new", False)
        self.run.assert_not_called()
        self.stage.assert_not_called()

    def test_failed_gate_stops_before_staging(self):
        def fail(argv, **kwargs):
            if "tools/pack" in argv:
                raise subprocess.CalledProcessError(1, argv)
        self.run.side_effect = fail
        with self.assertRaises(subprocess.CalledProcessError):
            local_build.build(TAG, self.output, True)
        self.assertIn("tools/pack", self.run.call_args.args[0])
        self.stage.assert_not_called()
