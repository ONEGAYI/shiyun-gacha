"""本地发版的外部边界；不访问真实凭据，不执行网络请求。"""
from contextlib import redirect_stderr
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import local
import local_sign


class LocalTests(unittest.TestCase):
    tag = "v1.2.3"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "项目"
        self.root.mkdir()
        self.key = self.root.parent / "仅测试.p12"
        self.key.touch()
        self.args = [self.tag, "--publish", "--keystore", str(self.key)]
        self.events = []
        self.calls = {}
        for name in ("check_source", "build", "preflight", "sign_local", "publish"):
            mock = patch.object(local, name, side_effect=getattr(self, name)).start()
            self.calls[name] = mock
        self.addCleanup(patch.stopall)
        patch.object(local, "ROOT", self.root).start()

    def check_source(self, tag):
        self.events.append("source")
        return "a" * 40

    def preflight(self, tag, commit):
        self.events.append("preflight")

    def build(self, tag, output, offline, *, check_legacy=False):
        self.events.append("build")
        self.assertFalse(output.exists())
        output.mkdir(parents=True)
        self.staged = {}
        for name in ("family-unsigned.apk", "notes.md", f"shiyun-pack-kit-{tag}.zip"):
            (output/name).write_bytes(b"fixture")
            self.staged[name] = (output/name).stat().st_ino

    def sign_local(self, unsigned, signed, keystore, credential):
        self.events.append("sign")
        self.assertEqual((keystore, credential), (self.key, None))
        self.assertTrue(unsigned.is_file())
        signed.write_bytes(b"verified")

    def publish(self, tag, commit, output):
        self.events.append("publish")
        self.assertEqual(commit, "a" * 40)
        self.assertEqual(sorted(p.name for p in output.iterdir()), sorted([
            "shiyun-v1.2.3.apk", "notes.md", "shiyun-pack-kit-v1.2.3.zip"]))
        self.assertEqual((output/"shiyun-v1.2.3.apk").read_bytes(), b"verified")
        return "https://example.invalid/release"

    def test_preview_never_signs_or_publishes(self):
        local.run([self.tag, "--offline"])
        self.assertEqual(self.events, ["source", "build", "source"])
        output = self.root / "build/distribution"
        tag, staging, offline = self.calls["build"].call_args.args
        self.assertEqual((tag, offline), (self.tag, True))
        self.assertNotEqual(staging, output)
        self.assertFalse(staging.exists())
        self.assertCountEqual(self.staged, [path.name for path in output.iterdir()])
        for name, inode in self.staged.items():
            self.assertEqual(b"fixture", (output / name).read_bytes())
            # 旧实现整体搬走受限临时目录，成品沿用了暂存区的权限。
            self.assertNotEqual(inode, (output / name).stat().st_ino)
        with self.assertRaises(FileExistsError):
            local.run([self.tag])

    def test_explicit_legacy_verification_does_not_add_any_public_pack(self):
        local.run([self.tag, "--check-legacy"])
        self.assertEqual(self.events, ["source", "build", "source"])
        self.assertTrue(self.calls["build"].call_args.kwargs["check_legacy"])
        self.assertCountEqual(["family-unsigned.apk", "notes.md", "shiyun-pack-kit-v1.2.3.zip"],
                              [p.name for p in (self.root / "build/distribution").iterdir()])

    def test_failed_preview_copy_leaves_no_directory_or_partial_apk(self):
        def damaged(*args, **kwargs):
            self.build(*args, **kwargs)
            notes = args[1] / "notes.md"
            notes.unlink()
            notes.mkdir()
        self.calls["build"].side_effect = damaged
        with self.assertRaises(OSError):
            local.run([self.tag])
        self.assertFalse((self.root / "build/distribution").exists())
        self.assertEqual([], list(self.root.rglob("*.apk")))

    def test_preview_failure_does_not_leave_stale_apks_or_prevent_retry(self):
        def incomplete(*args, **kwargs):
            self.build(*args, **kwargs)
            raise RuntimeError("说明提取失败")

        output = self.root / "build/distribution"
        self.calls["build"].side_effect = incomplete
        with self.assertRaises(RuntimeError):
            local.run([self.tag])
        self.assertFalse(output.exists())
        self.calls["build"].side_effect = self.build
        self.calls["check_source"].side_effect = ["a"*40, "b"*40]
        with self.assertRaises(RuntimeError):
            local.run([self.tag])
        self.assertFalse(output.exists())
        self.calls["check_source"].side_effect = self.check_source
        local.run([self.tag])
        self.assertTrue((output/"notes.md").is_file())

    def test_signing_and_verification_use_the_selected_jdk(self):
        import sign_android
        env = {"JAVA_HOME": str(self.root), "ANDROID_HOME": str(self.root), "PATH": ""}
        with patch.object(os, "environ", env), patch.object(sign_android.subprocess, "check_output") as tool:
            sign_android.apksigner("verify", "demo.apk")
            java = self.root / "bin" / ("java.exe" if os.name == "nt" else "java")
            self.assertEqual(java, Path(tool.call_args.args[0][0]))

    def test_publication_requires_explicit_consent_and_external_store(self):
        for args in (self.args[:2], self.args[:1]+self.args[2:], [self.tag, "--pub", *self.args[2:]]):
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                local.run(args)
        inside = self.root / "test.p12"
        inside.touch()
        with self.assertRaises(ValueError):
            local.run(self.args[:-1]+[str(inside)])
        self.assertEqual(self.events, [])

    def test_fresh_signed_files_only(self):
        local.run(self.args)
        self.assertEqual(self.events, ["source", "preflight", "build", "source", "sign", "publish"])
        self.assertEqual(list(self.root.rglob("*.apk")), [])

    def test_cancel_before_sign_or_upload(self):
        self.calls["preflight"].side_effect = RuntimeError
        with self.assertRaises(RuntimeError):
            local.run(self.args)
        self.calls["build"].assert_not_called()
        self.calls["preflight"].side_effect = self.preflight
        self.calls["check_source"].side_effect = ["a"*40, "b"*40]
        with self.assertRaises(RuntimeError):
            local.run(self.args)
        self.calls["sign_local"].assert_not_called()
        self.calls["check_source"].side_effect = self.check_source
        self.calls["sign_local"].side_effect = ValueError("测试证书")
        with self.assertRaises(ValueError):
            local.run(self.args)
        self.calls["publish"].assert_not_called()
        self.assertEqual(list(self.root.rglob("*.apk")), [])

    def test_independent_sdk_verification_before_upload(self):
        with patch.object(local_sign, "run_signer") as tool, patch.object(local_sign, "verify_signed") as verify:
            unsigned = self.root / "unsigned.apk"
            signed = self.root / "signed.apk"
            verify.side_effect = ValueError("签名错误")
            with self.assertRaises(ValueError):
                local_sign.sign_local(unsigned, signed, self.key, None)
            tool.assert_called_once_with(unsigned, signed, self.key, None)
            verify.assert_called_once_with(signed, local_sign.RELEASE_CERT_SHA256)
