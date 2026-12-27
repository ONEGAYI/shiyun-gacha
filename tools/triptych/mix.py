"""天外一筷：按放映表生成三条声轨，可为第一条选择不同配乐。"""
import argparse
import importlib.util
import os
from pathlib import Path
import subprocess
import wave

import numpy as np


HERE = Path(__file__).resolve().parent

# 拟音母带上的入点、出点、同步点（秒）。不同尺度靠速度和频宽，不另加音源。
TIP = (0, .10, .0266)
STICK = (.486, .66, .5173)
EDGE = (.918, 1.026, .9424)
SNAP = (1.795, 1.96, 1.8303)
DRAG = (3.18, 3.35, 3.3025)
GRIP = (5.247, 5.38, 5.3256)
KNOCK = (6.52, 6.58, 6.5447)
THUD = (6.592, 6.716, 6.6006)
BOUNCE = (8.14, 8.48, 8.1923)
GUST = (4.54, 5.1, 4.696)
STEAM = (.18, .78, .25)


def arrange(desk, timing, take):
    frames, marks = np.loadtxt(timing, delimiter=",", skiprows=1, usecols=(0, 1), unpack=True)
    samples = desk.RATE // 60
    bus = np.zeros(((int(frames[-1]) + 1) * samples, 2))
    score, air, wood = map(desk.read, ("score", "air", "foley"))
    k = take - 1

    def put(clip, n, db, speed=1, pan=0, eq=None, fade=(.004, .025), source=wood):
        desk.cut(bus, source, *clip, np.interp(n, marks, frames), db, speed, eq, fade, pan)

    def shape(*points):
        # 只对截至此处已经铺好的声音做推子动作。
        n, gain = zip(*points)
        bus[:] *= np.interp(np.arange(len(bus)), np.interp(n, marks, frames) * samples,
                            gain)[:, None]

    def pair(n, db, pan):
        # 同一双筷子：两端先后墩齐，落桌时认得出开头的这两声。
        put(TIP, n - 1.4, db - 3, .76, pan - .09)
        put(STICK, n, db, .68, pan)
        put(KNOCK, n, db - 6, .42, pan, (90, 1600))

    def bead(n, db, pan):
        # 湿竹的黏响，只留下水珠破开的那一小截；薄瓷边作高频。
        put((5.304, 5.37, 5.3256), n, db, .87, pan)
        put(TIP, n + .14, db - 4, 1, pan, (1700, 8200))

    # 手上第一声：墩齐两端 / 干脆试夹 / 空筷轻合。
    if take == 1:
        pair(46, -9, .15)
        put((0, 1.62, 0), 50, -11, .53, eq=(70, 3400), fade=(.12, .54), source=score)
    elif take == 2:
        put(DRAG, 36, -22, -.86, .25, (480, 4200))
        put(SNAP, 46, -7, 1, .16)
        put((0, 1.85, 0), 59, -9, .68, fade=(.1, .28), source=score)
    else:
        put((3.65, 4.72, 3.65), 22, -14, .34, eq=(65, 1150), fade=(.52, .8), source=score)
        put(STICK, 46, -11, .92, .12)

    # 从掌风到云腹，横过声场。望见岛时把风和弦同时收远，追下去才开全频。
    put(STEAM, 34, -27, .41, .34, (310, 4000), (.18, .68), air)
    put(GUST, 80, -10, (-.51, -.72, -.38)[k], .28, (60, 2400), (.32, .2), air)
    put(GUST, 87, -10, (.32, .45, .26)[k], -.23, (54, 760), (.33, .42), air)
    put(STEAM, 99, -19, .37, -.38, (340, 5100), (.22, .69), air)
    put((0, 2.32, 1.4), 226, -6, (.91, 1, .79)[k], fade=(.28, .28), source=score)
    put(GUST, 194, -9, -.68, -.14, (110, 3200), (.32, .14), air)
    put(STEAM, 213, -13, -.81, .15, (240, 5300), (.32, .065), air)
    put((3.67, 4.73, 3.735), 251, -10, (.79, 1, .65)[k], fade=(.04, .1), source=score)
    shape((22, 0), (30, 1), (111, 1), (131, .13), (168, .085), (179, 1),
          (208, 1.34), (226, .19), (237, .035), (248, .035), (252, 1))

    # 提梁：轻挑、偷撬、反腕勾起。第二支在弹飞和撞镜两处各给一记重音。
    if take == 1:
        put(TIP, 240, -9, .86)
        put(GRIP, 246, -17, -.62, -.13)
        put(STICK, 252, -12, .66)
    elif take == 2:
        put(EDGE, 240, -12, .7)
        put(DRAG, 246, -14, .43, -.21)
        put(SNAP, 252, -6, .92)
        put(KNOCK, 252, -8, .52)
    else:
        put(STICK, 240, -10, .51)
        put(GRIP, 246, -13, .55, .19)
        put(EDGE, 252, -10, .64)
    put(STEAM, 254, -15, .91, .18, (650, 7400), (.04, .21), air)
    put(GUST, 285, -8, -.86, 0, (60, 2200), (.23, .05), air)
    shape((287, 1), (288, 0))

    # 贴镜即切断整个前景。硬边略迟于木心，留一口真空，随后只听两次湿滑回抓。
    put(KNOCK, 288, -4, (.37, .42, .31)[k], 0, (60, 1600))
    put(THUD, 288.5, -8, .84)
    put(EDGE, 288.2, -11, .76)
    put(DRAG, 317, -10, (.54, .78, .46)[k], -.32, (110, 4900), (.085, .035))
    put(GRIP, 338, -11, (.77, .94, .63)[k], .32, (140, 5300), (.065, .04))
    put(TIP, 338, -19, .66, .32)
    put((3.35, 3.54, 3.4983), 357, -25, -.61, .14, (110, 1300), (.06, .12))
    put(GUST, 374, -12, .83, -.09, (86, 2700), (.14, .25), air)
    put(STEAM, 378, -19, .73, 0, (620, 7200), (.04, .54), air)

    # 各自剪入尾奏。第一支从落盘开始铺开，第二支短而亮，第三支瓷碗亮相后留白。
    if take == 1:
        put((3.65, 6.55, 4.987), 456, -9, .78, fade=(.19, .5), source=score)
        put(BOUNCE, 402, -8)
        put(TIP, 420, -13, .86, .2)
        put((5.38, 5.64, 5.39), 426, -21, .33, 0, (160, 2450), (.075, .18))
        put(STICK, 461, -16, .49)
    elif take == 2:
        put((3.66, 6.2, 4.987), 456, -8, 1, fade=(.4, .45), source=score)
        for n, pan, db in ((397, -.24, -15), (400, .24, -14), (402, 0, -9)):
            put((8.16, 8.28, 8.1923), n, db, .74, pan, (90, 1800))
    else:
        put(BOUNCE, 402, -12, .68, 0, (92, 2300))
        # 蒸蛋是成品，只有落碗轻响。给窗光和蒸汽留出静场，不再补一声落料。
        put((4.40, 6.33, 4.987), 456, -8, .91, fade=(.15, .54), source=score)

    # 五星逐颗点亮，末颗收重；菜名由母带尾奏托起，不另配落印。
    for i in range(5):
        pan = .14 * (i - 2)
        n = 426 + i * 6
        db = -12 if i < 4 else -9
        if take == 1:
            put(TIP, n, db, .8, pan)
        elif take == 2:
            put(SNAP, n, db, .97, pan)
        else:
            bead(n, db, pan)
    shape((456, 1), (466, .68), (484, 0))

    # 画底独角戏：先把一切收净。第二支的两个停顿之间只有筷背擦过盖沿。
    put((3.35, 3.54, 3.4983), 501, -24, .58, .37, (300, 3100), (.12, .06))
    if take == 1:
        put(GRIP, 519, -23, .76, .31)
        pair(528, -11, .28)
        put(DRAG, 535, -20, -.89, .38)
    elif take == 2:
        put(DRAG, 519, -20, -.46, .38, (300, 3500), (.07, .12))
        put(TIP, 522, -22, .91, .31)
        put((6.534, 6.58, 6.5447), 528, -8, .54, .26)
        put(SNAP, 531, -7, 1, .16)
        put((.18, .39, .25), 535, -20, -.94, .42, (600, 4800), (.11, .065), air)
    else:
        put(STICK, 519, -24, .63, .34)
        put(STEAM, 531, -17, .79, .31, (420, 4200), (.12, .48), air)
    shape((542, 1), (553, 0))
    return bus


def write_ogg(path, bus, rate, gain="anull", tags=()):
    subprocess.run([
        os.environ.get("FFMPEG", "ffmpeg"), "-v", "error", "-nostdin", "-y",
        "-f", "f32le", "-ar", str(rate), "-ac", "2", "-i", "pipe:0",
        "-af", gain, *tags,
        "-c:a", "libvorbis", "-q:a", "5", "-fflags", "+bitexact", str(path),
    ], input=bus.astype("<f4").tobytes(), check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=HERE.parents[1])
    parser.add_argument("--timings", type=Path, default=HERE)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--first-only", action="store_true", help="只读 take1.csv，生成第一支 t1.ogg")
    edition = parser.add_mutually_exclusive_group()
    edition.add_argument("--morning", dest="edition", action="store_const", const="morning",
                         help="第一条使用晨光版")
    edition.add_argument("--skyguest", dest="edition", action="store_const", const="skyguest",
                         help="第一条使用专属新曲《云上来客》")
    parser.add_argument("--first-wav", type=Path, help="另存第一条的 48 kHz 混音，不放进 APK")
    parser.add_argument("--switches", action="store_true", help="额外生成《云上来客》单独音乐和动作轨")
    args = parser.parse_args()
    if args.switches and args.edition != "skyguest":
        parser.error("--switches 需要 --skyguest")
    if args.first_wav and not args.edition:
        parser.error("--first-wav 需要 --morning 或 --skyguest")
    # 与当前脚本同名，按绝对路径载入原版剪辑台，避免 import mix 指回自己。
    spec = importlib.util.spec_from_file_location("stage_sound", args.root / "tools/art/sound/mix.py")
    desk = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(desk)
    args.out.mkdir(parents=True, exist_ok=True)
    takes = (1,) if args.first_only else (1, 2, 3)
    for take in takes:
        timing = args.timings / f"take{take}.csv"
        gain = "highpass=f=38,volume=3dB,alimiter=limit=0.79:attack=3:release=65:level=0:latency=1"
        tags = []
        if take == 1 and args.edition:
            if args.edition == "skyguest":
                from skyguest import master
            else:
                from morning import master
            bus = master(desk, timing)
            # 在手机上都叫 t1.ogg；合片时按声轨标记区分片名。
            tags = ["-metadata:s:a:0", f"shiyun_mix={args.edition}"]
            gain = "anull"
            if args.first_wav:
                with args.first_wav.open("xb") as out, wave.open(out, "wb") as stream:
                    stream.setparams((2, 2, desk.RATE, len(bus), "NONE", "not compressed"))
                    stream.writeframes(np.rint(bus * 32767).astype("<i2").tobytes())
        else:
            bus = arrange(desk, timing, take)
        write_ogg(args.out / f"t{take}.ogg", bus, desk.RATE, gain, tags)
    if args.switches:
        from skyguest import switches
        for key, stem in switches(desk, args.timings / "take1.csv").items():
            write_ogg(args.out / f"{key}.ogg", stem, desk.RATE)


if __name__ == "__main__":
    main()
