"""用小画幅和完整的 684 格时基验证共用镜头。不读取片库或手机。"""
import io
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image

import finish
import one_show
import rescore


SIZE = (32, 48)
DISHES = ("茶叶蛋", "鲜肉包", "水蒸蛋")


def png(color, size=SIZE, compression=6):
    data = io.BytesIO()
    Image.new("RGB", size, color).save(data, "PNG", compress_level=compression)
    return data.getvalue()


class OneShow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        root = Path(temp.name)
        cls.prefix = root / "取帧 早市"
        cls.rolls = [Path(f"{cls.prefix}-{n}") for n in (1, 2, 3)]
        for folder, color in zip(cls.rolls, ("red", "lime", "blue")):
            folder.mkdir()
            head, tail = png("white"), png(color)
            for n in range(684):
                (folder / f"{n:04}.png").write_bytes(head if n < 443 else tail)
        # 编码字节不同，但内容相同；最后一格共用画面有独立的边界标记。
        (cls.rolls[2] / "0011.png").write_bytes(png("white", compression=0))
        for folder in cls.rolls:
            (folder / "0442.png").write_bytes(png("black"))
        cls.master = root / "V18.2-skyguest.mp4"
        subprocess.run([
            finish.FFMPEG, "-v", "error", "-nostdin", "-n",
            "-f", "lavfi", "-i", "testsrc2=s=32x48:r=60:d=11.4",
            "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo:d=11.4",
            "-c:v", "libx264", "-c:a", "aac", cls.master,
        ], check=True)

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.out = Path(folder.name)
        self.enterContext(patch.object(one_show, "SIZE", SIZE))

    def test_preflight_refuses_bad_raw_frames_before_encoding(self):
        for name, content in (
            ("0011", png("#fffffe")), ("0442", png("#010000")),
            ("0443", png("red", compression=0)), ("0683", png("lime")),
            ("0500", png("cyan", (64, 48))), ("0682", None),
        ):
            with self.subTest(name=name), patch.object(finish, "encode") as encode:
                path = self.rolls[2] / f"{name}.png"
                original = path.read_bytes()
                try:
                    if content is None:
                        path.unlink()
                    else:
                        path.write_bytes(content)
                    with self.assertRaisesRegex(ValueError, name):
                        one_show.make(self.prefix, self.master, self.out)
                    encode.assert_not_called()
                    self.assertEqual(list(self.out.iterdir()), [])
                finally:
                    path.write_bytes(original)

    def test_refuse_nonempty_output_or_other_edition(self):
        other = self.out / "V18.2-morning.mp4"
        other.touch()
        with self.assertRaises(FileExistsError):
            one_show.make(self.prefix, self.master, self.out)
        with self.assertRaises(ValueError):
            one_show.make(self.prefix, other, self.out / "new")

    def test_detect_audio_packet_change_and_pts_change(self):
        source = rescore.probe(self.master)
        packet = next(p for p in source["packets"] if p["stream_index"] == 1 and p["pts"] > 0)
        candidate = self.out / "changed.mp4"
        data = bytearray(self.master.read_bytes())
        data[int(packet["pos"]) + 1] ^= 1
        candidate.write_bytes(data)
        with self.assertRaisesRegex(ValueError, "音频"):
            one_show.verify_audio(self.master, source, candidate, rescore.probe(candidate))
        packet["pts"] += 1
        with self.assertRaisesRegex(ValueError, "音频"):
            one_show.verify_audio(self.master, source, self.master, rescore.probe(self.master))

    def test_real_splice_with_exact_boundary_and_unmodified_audio(self):
        with patch.object(finish, "encode", wraps=finish.encode) as encode:
            one_show.make(self.prefix, self.master, self.out)
            self.assertEqual(encode.call_count, 4)
        films = [self.out / f"V18.3-晨光-{dish}.mp4" for dish in DISHES]
        panel = self.out / "V18.3-三菜同屏.mp4"
        self.assertCountEqual(self.out.iterdir(), [*films, panel])
        for path in [*films, panel]:
            title = subprocess.check_output([
                finish.FFPROBE, "-v", "error", "-show_entries", "format_tags=title",
                "-of", "default=nw=1:nk=1", path,
            ]).decode("utf-8")
            self.assertIn("云上来客", title)
            self.assertNotIn("晨光", title)

        def audio(path):
            return subprocess.check_output([
                finish.FFPROBE, "-v", "error", "-select_streams", "a",
                "-show_entries", "packet=pts,dts,duration,data", "-show_data", "-of", "json", path,
            ])

        expected = audio(self.master)
        self.assertEqual(audio(panel), expected)
        finish.inspect(panel, 684, (96, 36))
        last = subprocess.check_output([
            finish.FFMPEG, "-v", "error", "-ss", "11", "-i", panel, "-frames:v", "1",
            "-pix_fmt", "rgb24", "-f", "rawvideo", "-",
        ])
        for i in range(3):
            start = (18 * 96 + i * 32 + 16) * 3
            self.assertGreater(last[start + i], 248)
            self.assertLess(sum(last[start:start + 3]) - last[start + i], 12)
        frame_size = SIZE[0] * SIZE[1] * 3
        for i, film in enumerate(films):
            self.assertEqual(audio(film), expected)
            rgb = subprocess.check_output([
                finish.FFMPEG, "-v", "error", "-i", film, "-map", "0:v", "-fps_mode", "passthrough",
                "-pix_fmt", "rgb24", "-f", "rawvideo", "-",
            ])
            self.assertEqual(len(rgb), 684 * frame_size)
            self.assertGreater(min(rgb[:442 * frame_size]), 248)
            self.assertLess(max(rgb[442 * frame_size:443 * frame_size]), 6)
            self.assertGreater(min(rgb[443 * frame_size + i::3]), 248)


if __name__ == "__main__":
    unittest.main()
