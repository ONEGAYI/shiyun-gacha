"""手机只用一张放映表，两种版本的单轨均与各自历史混音完全相同。"""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


HERE = Path(__file__).resolve().parent


class CommonMix(unittest.TestCase):
    def test_only_first_timing(self):
        for edition in ("skyguest", "morning"):
            with self.subTest(edition=edition):
                self.check_mix(edition)

    def check_mix(self, edition):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            phone, archive = root / "phone", root / "archive"
            (root / "take1.csv").write_bytes((HERE / "take1.csv").read_bytes())
            mix = [sys.executable, "-B", HERE / "mix.py", "--"+edition]
            subprocess.run([*mix, "--first-only", "--timings", root, "--out", phone], check=True)
            self.assertEqual({p.name for p in phone.iterdir()}, {"t1.ogg"})

            subprocess.run([*mix, "--out", archive], check=True)
            self.assertEqual({p.name for p in archive.iterdir()}, {"t1.ogg", "t2.ogg", "t3.ogg"})
            first = (phone / "t1.ogg").read_bytes()
            self.assertIn(b"shiyun_mix="+edition.encode("ascii"), first)
            self.assertEqual(first, (archive / "t1.ogg").read_bytes())


if __name__ == "__main__":
    unittest.main()
