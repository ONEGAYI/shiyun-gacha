"""发版结构约束：普通提交不拿密钥，发布只消费本次已验证的附件。"""
from pathlib import Path
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[2]


def workflow(name):
    return yaml.load((ROOT/".github/workflows"/name).read_text(encoding="utf-8"), Loader=yaml.BaseLoader)


def steps(job):
    return "\n".join(s.get("run","") for s in job["steps"])


class WorkflowTests(unittest.TestCase):
    def test_checks_are_shared_and_read_only(self):
        ci = workflow("ci.yml")
        self.assertTrue({"push","pull_request","workflow_dispatch","workflow_call"} <= set(ci["on"]))
        self.assertNotIn("pull_request_target",ci["on"])
        self.assertEqual({"contents":"read"},ci["permissions"])
        self.assertNotIn("secrets.",str(ci))
        commands = steps(ci["jobs"]["build"])
        for part in (":app:prepareBasePack",":app:testProbeUnitTest",":app:assembleProbe",
                     ":app:lintProbe","-PshiyunDistribution=true","tools/release/distribution.py check",
                     "tools/release/distribution.py stage"):
            self.assertIn(part,commands)
        self.assertLess(commands.index(":app:prepareBasePack"),commands.index(":app:testProbeUnitTest"))
        self.assertEqual("CPU",ci["jobs"]["build"]["env"]["SHIYUN_RENDER_DEVICE"])

    def test_android_sdk_uses_installed_components_without_path(self):
        build = workflow("ci.yml")["jobs"]["build"]
        commands = steps(build)
        self.assertNotRegex(commands, r"(?m)^\s*sdkmanager\s")
        for name in ("platforms/android-36/android.jar", "build-tools/35.0.0/aapt2",
                     "build-tools/36.0.0/lib/apksigner.jar"):
            self.assertIn(name, commands)
        self.assertIn('"$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager"', commands)

    def test_secrets_are_isolated_and_release_has_no_default_branch_trigger(self):
        release = workflow("release.yml")
        self.assertEqual({"push"}, set(release["on"]))
        self.assertEqual({"tags"}, set(release["on"]["push"]))
        self.assertEqual("android-release",release["concurrency"]["group"])
        self.assertEqual("false",release["concurrency"]["cancel-in-progress"])
        jobs = release["jobs"]
        self.assertEqual("./.github/workflows/ci.yml",jobs["check"]["uses"])
        self.assertNotIn("secrets",jobs["check"])
        self.assertEqual("check",jobs["sign"]["needs"])
        self.assertEqual("android-release",jobs["sign"]["environment"])
        self.assertEqual({"contents":"read"},jobs["sign"]["permissions"])
        self.assertNotIn("gradle",steps(jobs["sign"]))
        secret_steps = [s for s in jobs["sign"]["steps"] if "secrets." in str(s)]
        self.assertEqual(1,len(secret_steps))
        self.assertIn("sign_android.py",secret_steps[0]["run"])
        publish = jobs["publish"]
        self.assertEqual("sign",publish["needs"])
        self.assertEqual({"contents":"write"},publish["permissions"])
        self.assertNotIn("secrets.",str(publish))
        command = steps(publish)
        for option in ("gh release create", "--verify-tag","--notes-file", ".sypack", ".apk", ".zip"):
            self.assertIn(option,command)
        self.assertNotIn("--clobber",command)
        self.assertNotIn("gradle",command)

    def test_external_actions_pinned_to_commits(self):
        for name in ("release.yml", "ci.yml"):
            for job in workflow(name)["jobs"].values():
                for step in job.get("steps",[]):
                    if "uses" in step and not step["uses"].startswith("./"):
                        self.assertRegex(step["uses"],r"^actions/[\w-]+@[0-9a-f]{40}$")
