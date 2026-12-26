"""用带 B 帧的小画面和首尾两次单声道脉冲，实测换声后声画是否移位。"""
from array import array
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import wave

import rescore


SCRIPT = Path(__file__).with_name("rescore.py")
FFMPEG = os.environ.get("FFMPEG", "ffmpeg")
FFPROBE = os.environ.get("FFPROBE", "ffprobe")


class Rescore(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.root = Path(folder.name)
        cls.source = cls.root / "原声.mp4"
        cls.track = cls.root / "新声.wav"
        subprocess.run([
            FFMPEG, "-v", "error", "-nostdin", "-n",
            "-f", "lavfi", "-i", "testsrc2=size=64x48:rate=60:duration=11.4",
            "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo:d=11.4",
            "-c:v", "libx264", "-video_track_timescale", "90000", "-c:a", "aac", cls.source
        ], check=True)
        samples = array("h", [0]) * (547200 * 2)
        samples[200 * 2] = samples[-200 * 2 + 1] = 28000
        with wave.open(str(cls.track), "wb") as output:
            output.setparams((2, 2, 48000, 0, "NONE", ""))
            output.writeframes(samples)

    def invoke(self, track, output):
        return subprocess.run([sys.executable, "-B", SCRIPT, self.source, track, output],
                              capture_output=True, text=True)

    def test_wrong_format_or_incomplete_wav_leaves_no_movie(self):
        track = self.root / "bad.wav"
        for case, channels, width, rate, frames in (
            ("mono", 1, 2, 48000, 547200), ("24bit", 2, 3, 48000, 547200),
            ("44k", 2, 2, 44100, 502740), ("short", 2, 2, 48000, 547199),
            ("long", 2, 2, 48000, 547201), ("truncated", 2, 2, 48000, 547200)
        ):
            with self.subTest(case=case):
                with wave.open(str(track), "wb") as out:
                    out.setparams((channels, width, rate, 0, "NONE", ""))
                    out.writeframes(bytes(channels * width * frames))
                if case == "truncated":
                    track.write_bytes(track.read_bytes()[:-4])
                output = self.root / f"{case}.mp4"
                result = self.invoke(track, output)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("WAV", result.stderr)
                self.assertFalse(output.exists())

    def test_never_overwrite(self):
        existing = self.root / "existing.mp4"
        existing.write_bytes(b"keep")
        for path in (existing, self.source, self.track):
            before = path.read_bytes()
            self.assertNotEqual(self.invoke(self.track, path).returncode, 0)
            self.assertEqual(path.read_bytes(), before)

    def test_no_preview_before_verification_or_overwrite_during_it(self):
        folder = self.root / "片库"
        folder.mkdir()
        target = folder / "finished.mp4"

        def concurrent_scan(*_):
            self.assertEqual(list(folder.rglob("*.mp4")), [])
            target.write_bytes(b"another version")

        with patch.object(rescore, "verify", concurrent_scan), self.assertRaises(FileExistsError):
            rescore.rescore(self.source, self.track, target)
        self.assertEqual(target.read_bytes(), b"another version")

    def test_refuse_short_picture_instead_of_publishing_an_invalid_movie(self):
        clip = self.root / "short-picture.mp4"
        output = self.root / "invalid.mp4"
        subprocess.run([FFMPEG, "-v", "error", "-i", self.source, "-t", "1", "-c", "copy", clip],
                       check=True)
        result = subprocess.run([sys.executable, "-B", SCRIPT, clip, self.track, output],
                                capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(output.exists())

    def test_detect_changed_payload_even_at_identical_packet_sizes(self):
        changed = self.root / "changed.mp4"
        pos = subprocess.check_output([
            FFPROBE, "-v", "error", "-select_streams", "v", "-show_entries", "packet=pos",
            "-of", "csv=p=0", self.source
        ]).splitlines()
        data = bytearray(self.source.read_bytes())
        data[int(pos[460]) + 8] ^= 1
        changed.write_bytes(data)
        with self.assertRaisesRegex(ValueError, "460"):
            rescore.verify(self.source, changed)

    def test_detect_retiming_and_extra_audio(self):
        for name, options in (
            ("pts", ["-bsf:v", "setts=pts='if(eq(N,460),PTS+1,PTS)'"]),
            ("retimed", ["-video_track_timescale", "60000"]),
            ("extra", ["-map", "0", "-map", "0:a"])
        ):
            with self.subTest(name=name):
                changed = self.root / f"{name}.mp4"
                subprocess.run([FFMPEG, "-v", "error", "-i", self.source, "-c", "copy",
                                *options, changed], check=True)
                with self.assertRaises(ValueError):
                    rescore.verify(self.source, changed)

    def test_replace_sound_without_retiming_or_reencoding_video(self):
        def video_packets(path):
            return json.loads(subprocess.check_output([
                FFPROBE, "-v", "error", "-select_streams", "v", "-show_data",
                "-show_entries", "packet=pts,dts,duration,data", "-of", "json", path
            ]))["packets"]

        output = self.root / "新 片.mp4"
        result = self.invoke(self.track, output)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(video_packets(self.source), video_packets(output))
        data = output.read_bytes()
        self.assertLess(data.index(b"moov"), data.index(b"mdat"))
        video, audio = json.loads(subprocess.check_output([
            FFPROBE, "-v", "error", "-show_streams", "-of", "json", output
        ]))["streams"]
        self.assertEqual((video["codec_name"], video["nb_frames"]), ("h264", "684"))
        self.assertEqual((audio["codec_name"], audio["sample_rate"], audio["channels"]),
                         ("aac", "48000", 2))
        for stream in (video, audio):
            self.assertEqual((stream["start_pts"], stream["duration"]), (0, "11.400000"))
        pcm = array("h", subprocess.check_output([
            FFMPEG, "-v", "error", "-i", output, "-map", "0:a", "-f", "s16le", "-"
        ]))
        for channel, expected in enumerate((200, 547000)):
            signal = pcm[channel::2]
            self.assertAlmostEqual(max(range(len(signal)), key=signal.__getitem__), expected, delta=1)


if __name__ == "__main__":
    unittest.main()
