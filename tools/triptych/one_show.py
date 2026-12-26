"""早市晴光三菜：核对三卷安卓底片，共用一次编码的 F0000–0442 和 V18.2《云上来客》原声。"""
import argparse
from contextlib import ExitStack
import io
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image

import finish
import rescore


SIZE = (720, 1600)
COUNT = 684
SPLIT = 443
DISHES = ("茶叶蛋", "鲜肉包", "水蒸蛋")


def check_frame(n, frames):
    if n < SPLIT:
        if not frames[0] == frames[1] == frames[2]:
            raise ValueError(f"F{n:04} 共用镜头已分叉")
    elif frames[0] == frames[1] or frames[1] == frames[2] or frames[0] == frames[2]:
        raise ValueError(f"F{n:04} 三菜画面未两两区分")


def check_rolls(rolls):
    for folder in rolls:
        finish.verify_roll(folder, COUNT)
    for n in range(COUNT):
        paths = [folder / f"{n:04}.png" for folder in rolls]
        raw = [path.read_bytes() for path in paths]
        same = raw[0] == raw[1] == raw[2]
        pixels = []
        for path, data in zip(paths, raw[:1] if same else raw):
            with Image.open(io.BytesIO(data), formats=["PNG"]) as image:
                if image.size != SIZE or image.n_frames != 1:
                    raise ValueError(f"底片应为 {SIZE} 单帧 PNG：{path}")
                if same:
                    image.verify()
                else:
                    pixels.append(image.convert("RGBA").tobytes())
        check_frame(n, raw if same else pixels)
    print(f"三卷底片逐格核对完成：F0000–{SPLIT-1:04} 一致，F{SPLIT:04} 起两两不同。", flush=True)


def verify_audio(master, before, film, after):
    def packets(probe):
        track = probe["streams"][1]
        if (track["time_base"], track["start_pts"], track["duration_ts"]) != (
                "1/48000", 0, COUNT * 800):
            raise ValueError("音频时基、起点或采样数不符")
        return [p for p in probe["packets"] if p["stream_index"] == track["index"]]

    old, new = packets(before), packets(after)
    if not old or len(old) != len(new):
        raise ValueError(f"{film.name} 音频包数不符")
    with master.open("rb") as src, film.open("rb") as dst:
        for i, (a, b) in enumerate(zip(old, new)):
            if any(a.get(k) != b.get(k) for k in
                   ("pts", "dts", "duration", "size", "flags", "side_data_list")):
                raise ValueError(f"{film.name} 音频包 {i} 时间戳、大小或标志变化")
            src.seek(int(a["pos"]))
            dst.seek(int(b["pos"]))
            size = int(a["size"])
            data = src.read(size)
            if len(data) != size or data != dst.read(size):
                raise ValueError(f"{film.name} 音频包 {i} 字节变化")
    print(f"{film.name}：{len(old)} 个音频包与母版逐字节、逐时间戳一致。", flush=True)


def verify_video(probe):
    video = probe["streams"][0]
    frames = sorted((p for p in probe["packets"] if p["stream_index"] == video["index"]),
                    key=lambda p: p["pts"])
    if (video["time_base"] != "1/90000" or video["pix_fmt"] != "yuv420p"
            or len(frames) != COUNT or "K" not in frames[SPLIT]["flags"]
            or any(p["pts"] != n * 1500 or p["duration"] != 1500 for n, p in enumerate(frames))):
        raise ValueError("成片应为 60 fps 连续画面，F0443 独立起帧")


def check_decoded(films):
    # 保留解码器原始输出顺序，不通过补帧或丢帧对齐时间轴。
    size = SIZE[0] * SIZE[1] * 3 // 2
    with ExitStack() as stack:
        decoders = [stack.enter_context(subprocess.Popen([
            finish.FFMPEG, "-nostdin", "-v", "error", "-xerror", "-i", film,
            "-map", "0:v:0", "-fps_mode", "passthrough", "-pix_fmt", "yuv420p",
            "-f", "rawvideo", "pipe:1",
        ], stdout=subprocess.PIPE)) for film in films]
        for n in range(COUNT):
            frames = [proc.stdout.read(size) for proc in decoders]
            if any(len(frame) != size for frame in frames):
                raise ValueError(f"解码缺帧 F{n:04}")
            check_frame(n, frames)
        for proc in decoders:
            if proc.stdout.read(1) or proc.wait():
                raise ValueError("成片多帧或解码失败")


def encode_part(folder, start, count, master, path):
    finish.encode([
        "-xerror", "-framerate", "60", "-start_number", str(start), "-i", folder / "%04d.png",
        "-i", master, "-frames:v", str(count),
    ], path, "云上来客", copy_audio=True)


def compare(films, work):
    # 横向并排，不垫帧、不平移时间轴；只取一条已核过的《云上来客》原声。
    panel = work / "V18.3-三菜同屏.mp4"
    filters = [f"[{i}:v]scale=iw*3/4:ih*3/4:flags=lanczos,"
               f"pad=iw+8:ih:4:0:color=0x10191d[d{i}]" for i in range(3)]
    filters.append("[d0][d1][d2]hstack=inputs=3[view]")
    subprocess.run([
        finish.FFMPEG, "-xerror", "-nostdin", "-n", "-v", "error",
        *[arg for film in films for arg in ("-i", film)],
        "-filter_complex", ";".join(filters), "-map", "[view]", "-map", "0:a:0",
        "-c:v", "libx264", "-crf", "15", "-threads", "6", "-preset", "fast",
        "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_trc", "bt709",
        "-color_primaries", "bt709", "-c:a", "copy", "-video_track_timescale", "90000",
        "-metadata", "title=食运降临 · 云上来客 · 三菜同屏", "-movflags", "+faststart", panel,
    ], check=True)
    finish.inspect(panel, COUNT, (3 * (SIZE[0] * 3 // 4 + 8), SIZE[1] * 3 // 4))
    return panel


def make(prefix, master, out):
    if out.exists() and any(out.iterdir()):
        raise FileExistsError(f"请使用空输出目录：{out}")
    if master.name != "V18.2-skyguest.mp4":
        raise ValueError("母版应为 V18.2-skyguest.mp4")
    rolls = [Path(f"{prefix}-{i}") for i in (1, 2, 3)]
    check_rolls(rolls)
    finish.inspect(master, COUNT, SIZE)
    before = rescore.probe(master)
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out) as temp:
        work = Path(temp)
        encode_part(rolls[0], 0, SPLIT, master, work / "head.mp4")
        films = []
        for i, (folder, dish) in enumerate(zip(rolls, DISHES), 1):
            tail = work / f"tail{i}.mp4"
            encode_part(folder, SPLIT, COUNT - SPLIT, master, tail)
            # 用视频格数指定拼点，避免 MP4 毫秒取整或临时音轨尾包影响下一段的 PTS。
            cuts = work / "cuts.ffconcat"
            cuts.write_text(f"file head.mp4\nduration {SPLIT/60:.6f}\nfile {tail.name}\n",
                            encoding="ascii")
            # 文件名是已发布的样片室链接键，换轨保留旧名；显示名称采用实际音轨。
            film = work / f"V18.3-晨光-{dish}.mp4"
            subprocess.run([
                finish.FFMPEG, "-nostdin", "-n", "-v", "error", "-xerror",
                # AAC 的预卷包为负时间戳，不能以它为起点整体平移视频。
                "-copyts", "-f", "concat", "-i", cuts, "-i", master, "-map", "0:v:0", "-map", "1:a:0",
                "-c", "copy", "-video_track_timescale", "90000", "-movflags", "+faststart",
                "-metadata", f"title=食运降临 · 云上来客 · {dish}", film,
            ], check=True)
            finish.inspect(film, COUNT, SIZE)
            after = rescore.probe(film)
            verify_video(after)
            verify_audio(master, before, film, after)
            films.append(film)
        check_decoded(films)
        panel = compare(films, work)
        verify_audio(master, before, panel, rescore.probe(panel))
        for film in [*films, panel]:
            (out / film.name).hardlink_to(film)
    print("三片解码逐帧核对完成：F0000–0442 完全相同，F0443–0683 两两不同。")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prefix", type=Path, help="底片目录前缀，依次加 -1、-2、-3")
    parser.add_argument("--master", type=Path, required=True, help="V18.2-skyguest.mp4")
    parser.add_argument("--out", type=Path, required=True, help="空输出目录")
    args = parser.parse_args()
    try:
        make(args.prefix, args.master, args.out)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))
