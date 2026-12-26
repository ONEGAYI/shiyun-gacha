"""《偷看一眼》剪辑台。沿用《一笼山河》的三份录音与剪辑工具，不改原版混音。"""
import argparse
import os
from pathlib import Path
import subprocess
import sys

import numpy as np


HERE = Path(__file__).resolve().parent


def arrange(mix, timing):
    frames, marks = np.loadtxt(timing, delimiter=",", skiprows=1, usecols=(0, 1), unpack=True)
    # 每个声音的锚点都写成美术坐标 n，插值后才是放映帧 f。末帧也占一格。
    clock = np.arange(int(frames[-1] + 1) * (mix.RATE // 60)) * 60 / mix.RATE
    bus = np.zeros((len(clock), 2))
    score, air, wood = map(mix.read, ("score", "air", "foley"))

    def put(source, start, end, cue, n, *args, **kwargs):
        mix.cut(bus, source, start, end, cue, np.interp(n, marks, frames), *args, **kwargs)

    def envelope(*points):
        n, gain = zip(*points)
        return np.interp(clock, np.interp(n, marks, frames), gain)[:, None]

    # 铺底。孤岛先留低八度和远风；临近俯冲再把原速拨弦推近。
    put(score, 0, 1.55, 0, 0, -15, .5, (55, 1100), (.25, .58))
    put(score, 0, 3.6, 1.4, 240, -8, fade=(.36, .52))
    bus *= envelope((142, 1), (165, .48), (183, 1.8), (229, 1.9), (237, .32),
                    (240, .3), (246, 1), (283, .74))
    # 原尾奏的重音落在题名。撞镜时音乐闷到盖后，失手后才敞开频宽。
    put(score, 3.63, 6.6, 4.987, 456, -9, .5, (48, 5200))
    put(score, 4.1, 5.62, 4.987, 456, -16, .25, (52, 540), (.85, .4))
    put(score, 4.965, 6.6, 4.987, 456, -11, 1, (65, 7300), (.022, .4))
    cover = envelope((286, 0), (288, 1), (365, 1), (374, 0))
    bus = bus * (1 - cover) + mix.band(bus, 45, 510) * cover * .78
    # 第二次撑住时原录音的低音正好抬起，先让给竹盖，等失手再放开。
    bus *= envelope((334, 1), (339, .46), (348, .46), (365, 1),
                    (462, 1), (471, .66), (483, .17), (494, .025), (510, 0))

    # 笼沿轻颤，短吸气后冲天；厚云腹内低频先来，风自左边穿出。
    put(wood, .495, .7, .5173, 3, -15, .52)
    put(air, .18, .61, .22, 5, -21, .72, (500, 7400), (.025, .31), .25)
    put(air, 4.53, 5.22, 4.696, 22, -15, .64, (85, 1700))
    put(wood, 1.8, 2.04, 1.8303, 22, -22, .87)
    put(air, 4.55, 5.13, 4.696, 80, -11, -.46, (65, 1850), (.3, .24), .35)
    put(air, 4.54, 5.04, 4.696, 82, -9, .25, (42, 620), (.5, .76))
    put(air, .18, .82, .26, 79, -15, .55, (440, 6300), (.19, .48), -.32)
    put(air, .31, .99, .32, 104, -21, .34, (105, 1200), (.45, .78))
    put(wood, 0, .2, .0266, 188, -17, .625, pan=-.26)
    put(wood, .47, .69, .5173, 207, -18, .715)
    put(air, .32, .9, .37, 227, -16, -.61, (350, 3850), (.49, .09), -.18)

    # 提梁清脆，撞镜靠木心低响和稍迟的短硬边；汽声也要在撞上时断开。
    put(wood, 1.79, 2.03, 1.8303, 240, -9)
    put(wood, .47, .69, .5173, 240, -10, .44)
    put(air, .18, .67, .22, 251, -18, .91, (520, 7800), (.025, .26))
    put(air, 4.59, 5.12, 4.696, 279, -10, -.82, (65, 1550), (.19, .09))
    put(wood, 6.51, 6.59, 6.5447, 288.5, -5, .32, (60, 1500))
    put(wood, 6.592, 6.83, 6.6006, 288.8, -10, .62, (85, 3500))
    put(wood, .92, 1.05, .9424, 288.2, -12, .81)

    # 左侧拖长，右侧急刹。截去两段黏响的第二截，给回钩后撑住的动作留空。
    put(air, .24, 1.08, .25, 293, -28, .67, (800, 3800), (.065, .47))
    put(wood, 3.18, 3.356, 3.3025, 317, -11, .52, (110, 4200), (.076, .064), -.32)
    put(wood, 5.2, 5.39, 5.3256, 338, -10, .8, (115, 4200), (.05, .048), .34)
    put(wood, 3.35, 3.54, 3.46, 358, -24, -.56, (120, 1150), (.11, .08))
    put(air, 4.56, 5.1, 4.696, 374, -13, .74, (80, 2600), (.15, .24))
    put(air, .18, .76, .22, 375, -16, .82, (450, 8400), (.04, .45))

    # 轻弹落盘，五颗星逐枚落印，题名。
    put(wood, 8.14, 8.5, 8.1923, 402.3, -8)
    put(wood, .47, .69, .5173, 402, -13, .47)
    for i, speed in enumerate((.71, .76, .73, .78, .68)):
        n = 426 + 6 * i
        pan = .13 * (i - 2)
        put(wood, 0, .095, .0266, n + .2, -13, speed, pan=pan)
        put(wood, 6.522, 6.585, 6.5447, n + .45, -13 - (i % 2), .53, pan=pan)
    put(wood, 6.51, 6.59, 6.5447, 457, -10, .27, (60, 620))

    # 右下探头复用起手的竹响。犹豫时留空，歪头微擦，缩回轻叩。
    put(air, .32, 1.14, .37, 465, -43, .53, (350, 3200), (.35, .62))
    put(wood, .49, .6, .5173, 510, -25, .57, (155, 3600), pan=.37)
    put(wood, 3.4, 3.54, 3.46, 524, -33, .61, (240, 2350), (.06, .08), .35)
    put(wood, 1.8, 1.94, 1.8303, 532, -26, .81, (180, 4000), pan=.39)
    return bus * envelope((0, 0), (1, 1), (542, 1), (555, 0))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--root", type=Path, default=HERE.parents[1])
    parser.add_argument("--timing", type=Path, default=HERE / "timing.csv")
    args = parser.parse_args()
    sys.path.insert(0, str(args.root / "tools/art/sound"))
    import mix

    bus = arrange(mix, args.timing)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([
        os.environ.get("FFMPEG", "ffmpeg"), "-v", "error", "-nostdin", "-y",
        "-f", "f32le", "-ar", str(mix.RATE), "-ac", "2", "-i", "pipe:0",
        "-af", "highpass=f=38,volume=3dB,alimiter=limit=0.79:attack=3:release=65:level=0:latency=1",
        "-c:a", "libvorbis", "-q:a", "5", "-fflags", "+bitexact", str(args.out),
    ], input=bus.astype("<f4").tobytes(), check=True)


if __name__ == "__main__":
    main()
