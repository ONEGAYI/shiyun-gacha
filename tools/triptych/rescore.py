"""给 V16.1 原片换上完整的 11.4 秒混音，不重编码画面。"""
import argparse
from fractions import Fraction
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import wave


FFMPEG = os.environ.get("FFMPEG", "ffmpeg")
FFPROBE = os.environ.get("FFPROBE", "ffprobe")
SAMPLES = 547200  # 684 格 × 每格 800 个立体声采样


def check_wav(track):
    try:
        with wave.open(str(track), "rb") as sound:
            if (sound.getparams()[:4] != (2, 2, 48000, SAMPLES)
                    or len(sound.readframes(SAMPLES)) != SAMPLES * 4):
                raise ValueError(f"WAV 需为完整的 48 kHz PCM16 立体声，恰好 {SAMPLES} 帧")
    except (wave.Error, EOFError) as exc:
        raise ValueError(f"无法读取 PCM WAV：{track}") from exc


def probe(path):
    return json.loads(subprocess.check_output([
        FFPROBE, "-v", "error", "-show_streams", "-show_entries",
        "packet=stream_index,pts,dts,duration,size,pos,flags", "-of", "json", path
    ]))


def verify(source, output):
    before, after = probe(source), probe(output)
    if [s["codec_type"] for s in after["streams"]] != ["video", "audio"]:
        raise ValueError("成片应只有一条视频和一条音频")
    video, audio = after["streams"]
    if (audio["codec_name"] != "aac" or audio["sample_rate"] != "48000"
            or audio["channels"] != 2 or audio["start_pts"] != 0
            or audio["time_base"] != "1/48000" or audio["duration_ts"] != SAMPLES):
        raise ValueError("成片的 AAC 格式、起点或时长不符")

    original = next(s for s in before["streams"] if s["codec_type"] == "video")
    keys = ("width", "height", "codec_name", "time_base", "start_pts", "duration_ts")
    # B 帧允许负 DTS；起点以播放时间为准，原始包时间戳另行逐个比对。
    if (any(original[k] != video[k] for k in keys) or video["start_pts"] != 0
            or video["codec_name"] != "h264" or video["avg_frame_rate"] != "60/1"
            or video["duration_ts"] * Fraction(video["time_base"]) != Fraction(SAMPLES, 48000)):
        raise ValueError("画面应为原片的 H.264 流，60 fps，从零开始，长 11.4 秒")

    old = [p for p in before["packets"] if p["stream_index"] == original["index"]]
    new = [p for p in after["packets"] if p["stream_index"] == video["index"]]
    if len(old) != 684 or len(new) != 684:
        raise ValueError("原片和成片均应有 684 个视频包")
    with source.open("rb") as src, output.open("rb") as dst:
        for i, (a, b) in enumerate(zip(old, new)):
            if any(a[k] != b[k] for k in ("pts", "dts", "duration", "size", "flags")):
                raise ValueError(f"视频包 {i} 时间戳、大小或标志变化")
            src.seek(int(a["pos"]))
            dst.seek(int(b["pos"]))
            size = int(a["size"])
            data = src.read(size)
            if len(data) != size or data != dst.read(size):
                raise ValueError(f"视频包 {i} 字节变化")


def rescore(source, track, output):
    if output.exists():
        raise FileExistsError(f"不覆盖已有文件：{output}")
    check_wav(track)
    with TemporaryDirectory(dir=output.parent) as folder:
        candidate = Path(folder) / "mix.part"  # 样片室递归扫描时看不到未核验的片子
        subprocess.run([
            FFMPEG, "-nostdin", "-n", "-v", "error", "-i", source, "-i", track,
            "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k",
            "-metadata:s:a:0", "language=zho", "-movflags", "+faststart", "-f", "mp4", candidate
        ], check=True)
        verify(source, candidate)
        # 同卷硬链接只在目标不存在时创建，避免校验期间有其他人写入同名文件。
        output.hardlink_to(candidate)
    print(f"{output}：684 个视频包逐字节及时间戳一致，AAC 48 kHz 立体声，11.4 秒")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_mp4", type=Path)
    parser.add_argument("new_wav", type=Path)
    parser.add_argument("output_mp4", type=Path)
    args = parser.parse_args()
    try:
        rescore(args.input_mp4.absolute(), args.new_wav.absolute(), args.output_mp4.absolute())
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
