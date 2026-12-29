"""发布环境只有明确的正式证书才能产出 APK。全部输入为临时测试值。"""
import base64
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import sign_android


class SigningTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.work = Path(folder.name)
        self.source = self.work / "family-unsigned.apk"
        with zipfile.ZipFile(self.source, 'w') as apk:
            apk.writestr("AndroidManifest.xml", "unsigned")
        self.dest = self.work / "signed.apk"
        self.env = dict(ANDROID_KEYSTORE_BASE64=base64.b64encode(b"temporary").decode(),
                        ANDROID_KEY_ALIAS='demo', ANDROID_KEY_PASSWORD='temporary-key',
                        ANDROID_KEYSTORE_PASSWORD='temporary-store', ANDROID_CERT_SHA256='AC:' * 31 + 'AC')

    def run_sign(self, result):
        with patch.dict(os.environ, self.env, clear=True), patch.object(sign_android, "apksigner", side_effect=result):
            sign_android.sign(self.source, self.dest)

    def test_missing_key_and_malformed_material_never_sign(self):
        for name in self.env:
            with self.subTest(name=name), patch.dict(self.env, {name:''}):
                with self.assertRaisesRegex(ValueError, name):
                    self.run_sign(AssertionError("must stop before invoking SDK"))
        self.env['ANDROID_KEYSTORE_BASE64'] = 'not-a-keystore!!'
        with self.assertRaisesRegex(ValueError, 'ANDROID_KEYSTORE_BASE64'):
            self.run_sign(AssertionError())
        self.assertFalse(self.dest.exists())

    def simulate(self, *args):
        if args[0] == 'sign':
            self.assertIn('env:ANDROID_KEY_PASSWORD', args)
            self.assertIn('env:ANDROID_KEYSTORE_PASSWORD', args)
            self.assertNotIn('temporary-key', args)
            self.key_path = Path(args[args.index('--ks')+1])
            self.assertEqual(b'temporary', self.key_path.read_bytes())
            Path(args[args.index('--out')+1]).write_bytes(b'signed')
            return ''
        self.assertEqual('verify', args[0])
        self.assertIn('--print-certs', args)
        return self.cert

    def test_wrong_certificate_or_extra_signer_never_publishes(self):
        line = "Signer #1 certificate SHA-256 digest: " + "ac"*32
        for report in ("", line.replace("ac", "bb"), line+"\n"+line.replace("#1","#2")):
            self.cert = report
            with self.assertRaises(ValueError):
                self.run_sign(self.simulate)
            self.assertFalse(self.dest.exists())
            self.assertFalse(self.key_path.exists())

    def test_checked_file_only_and_no_secrets_left(self):
        self.cert = "Signer #1 certificate SHA-256 digest: " + "ac"*32
        self.run_sign(self.simulate)
        self.assertEqual(b'signed', self.dest.read_bytes())
        self.assertFalse(self.key_path.exists())
        self.assertEqual({self.dest, self.source}, set(self.work.iterdir()))
        with self.assertRaises(FileExistsError):
            self.run_sign(AssertionError())
