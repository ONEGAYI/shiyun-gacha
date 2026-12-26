"""《一笼山河》剪辑台：仅使用项目原有 Sound 录音，拍点与 60 fps 画面共用时钟。"""
import os
from pathlib import Path
import subprocess
import wave

import numpy as np


RATE = 48000
TIME = np.arange(561 * (RATE // 60)) / RATE
SOURCE = Path(__file__).resolve().parents[3] / "art/audio"


def read(name):
    with wave.open(str(SOURCE / f"{name}.wav")) as f:
        if f.getparams()[:3] != (2, 2, RATE):
            raise ValueError(f"{name}: 需要 48 kHz 双声道 16-bit PCM")
        return np.frombuffer(f.readframes(f.getnframes()), "<i2").reshape(-1, 2) / 32768


def band(x, lo, hi):
    """离线零相位滤波，不移动接触点。两端补静音，防止尾响绕到开头。"""
    n = len(x) + RATE // 4
    hz = np.fft.rfftfreq(n, 1 / RATE)
    gain = 1 / np.sqrt((1 + (lo / np.maximum(hz, .01)) ** 6) * (1 + (hz / hi) ** 6))
    spectrum = np.fft.rfft(x, n=n, axis=0)
    return np.fft.irfft(spectrum * gain[:, None], n=n, axis=0)[:len(x)]


def curve(points):
    return np.interp(TIME, *zip(*points))[:, None]


def cut(bus, source, start, end, cue, frame, peak, speed=1, eq=None,
        fade=(.004, .025), pan=0):
    """把原录音 cue 秒对齐到成片 frame。负速为倒放，所有片段都用原速或慢放。"""
    first, last = round(start * RATE), round(end * RATE)
    step = abs(speed)
    tape = source[first:last]
    if speed < 0:
        tape = tape[::-1]
    pos = np.arange(0, len(tape), step)
    index = np.arange(len(tape))
    x = np.column_stack([np.interp(pos, index, ch) for ch in tape.T])
    if eq:
        x = band(x, *eq)
    head, tail = (round(t * RATE) for t in fade)
    x[:head] *= np.linspace(0, 1, head)[:, None]
    x[-tail:] *= np.linspace(1, 0, tail)[:, None]
    x *= 10 ** (peak / 20) / np.max(abs(x))
    x[:, 0 if pan > 0 else 1] *= 1 - abs(pan)
    marker = cue - start if speed > 0 else end - cue
    i = round(RATE * (frame / 60 - marker / step))
    n = min(len(x), len(bus) - i)
    if i < 0 or n <= 0:
        raise ValueError(f"剪辑越界：F{frame}")
    bus[i:i+n] += x[:n]


def score_bed(score):
    bed = np.zeros((len(TIME), 2))
    # 湖心留拍时已可听见低八度的拨弦。俯冲接回原速原调，触梁前为竹响让位。
    cut(bed, score, 0, 1.55, 0, 0, -16, .5, (55, 1100), (.25, .65))
    cut(bed, score, 0, 3.6, 1.4, 240, -8, fade=(.025, .45))
    bed *= curve([(2.55, 1), (2.94, 2), (3.72, 1.9), (3.99, .8), (4.17, 1), (4.68, .8)])

    # 原尾奏降速，终止重音移至 F456。下一层只留中低频，贯穿撞镜与两次回抓。
    cut(bed, score, 3.63, 6.6, 4.987, 456, -9, .5, (48, 5200))
    cut(bed, score, 3.63, 5.62, 4.987, 456, -16, .25, (52, 540), (.85, .4))
    cut(bed, score, 4.965, 6.6, 4.987, 456, -11, 1, (65, 7300), (.022, .4))
    cover = curve([(4.785, 0), (4.81, 1), (6.115, 1), (6.24, 0)])
    return bed * (1 - cover) + band(bed, 45, 510) * cover * .79


def flight(bus, air, wood):
    # 从桌边那一下竹响吸进云里。云腹的低频先到，出云时风声退远。
    cut(bus, wood, .495, .7, .5173, 3, -15, .52)
    cut(bus, air, .18, 1.2, .22, 5, -20, .61, (500, 7400), (.025, .75), .25)
    cut(bus, air, 4.53, 5.22, 4.696, 21, -15, .64, (85, 1700))
    cut(bus, wood, 1.8, 2.04, 1.8303, 21, -22, .87)
    cut(bus, air, 4.55, 5.13, 4.696, 80, -11, -.46, (65, 1850), (.3, .24), .35)
    cut(bus, air, 4.54, 5.16, 4.696, 82, -9, .25, (42, 620), (.5, .7))
    cut(bus, air, .18, 1.19, .26, 79, -15, .55, (440, 6300), (.19, .45), -.32)
    cut(bus, air, .31, 1.17, .32, 104, -20, .34, (105, 1200), (.45, .48))
    cut(bus, wood, 0, .2, .0266, 159, -15, .625)
    cut(bus, wood, .47, .69, .5173, 175, -15, .715)
    cut(bus, air, .32, 1.14, .37, 227, -16, -.54, (350, 3850), (.49, .09), -.18)


def contact(bus, air, wood):
    # 提梁先响，蒸汽随后；撞镜用同一录音的厚木心和薄硬边，错开几毫秒。
    cut(bus, wood, 1.79, 2.03, 1.8303, 240, -9)
    cut(bus, wood, .47, .69, .5173, 240, -10, .44)
    cut(bus, air, .18, 1.02, .22, 251, -18, .91, (520, 7800), (.025, .39))
    cut(bus, air, 4.59, 5.16, 4.696, 281, -10, -.82, (65, 1550), (.19, .09))
    cut(bus, wood, 6.51, 6.59, 6.5447, 288.5, -5, .32, (60, 1500))
    cut(bus, wood, 6.592, 6.83, 6.6006, 288.8, -10, .62, (85, 3500))
    cut(bus, wood, .92, 1.05, .9424, 288.2, -12, .81)

    # 贴镜：保留气孔漏汽声，湿擦末端的黏响对应回抓，在滑脱时反向拉长。
    cut(bus, air, .24, 1.36, .25, 293, -26, .67, (800, 4450), (.065, .55))
    cut(bus, wood, 3.16, 3.54, 3.3025, 331, -12, .41, (95, 3900), (.08, .32), -.21)
    cut(bus, wood, 5.18, 5.59, 5.3256, 346, -13, .58, (105, 3900), (.11, .21), .19)
    cut(bus, wood, 3.35, 3.54, 3.46, 358, -24, -.46, (120, 1150), (.11, .08))
    cut(bus, air, 4.56, 5.1, 4.696, 374, -13, .74, (80, 2600), (.1, .24))
    cut(bus, air, .18, .76, .22, 375, -16, .82, (450, 8400), (.04, .45))


def reveal(bus, wood):
    cut(bus, wood, 8.14, 8.5, 8.1923, 402.3, -8)
    cut(bus, wood, .47, .69, .5173, 402, -13, .47)
    # 五次落印的硬边、印座分开剪。落款加一声更低的闷响。
    for i, speed in enumerate((.71, .76, .73, .78, .68)):
        frame = 426 + 6 * i
        pan = .13 * (i - 2)
        cut(bus, wood, 0, .095, .0266, frame + .2, -13, speed, pan=pan)
        cut(bus, wood, 6.522, 6.585, 6.5447, frame + .45, -13 - (i % 2), .53, pan=pan)
    cut(bus, wood, 6.51, 6.59, 6.5447, 457, -10, .27, (60, 620))


def main():
    bus = score_bed(read("score"))
    air, wood = read("air"), read("foley")
    flight(bus, air, wood)
    contact(bus, air, wood)
    reveal(bus, wood)
    bus *= curve([(0, 0), (.016, 1), (8.28, 1), (9.27, 0)])

    work = Path(os.environ["SHIYUN_WORK"]).resolve()
    output = Path(os.environ["SHIYUN_RES"]).resolve() / "raw/plunge.ogg"
    output.parent.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)
    subprocess.run([
        os.environ.get("FFMPEG", "ffmpeg"), "-v", "error", "-nostdin", "-y",
        "-f", "f32le", "-ar", str(RATE), "-ac", "2", "-i", "pipe:0",
        "-af", "highpass=f=38,volume=3dB,alimiter=limit=0.79:attack=3:release=65:level=0:latency=1",
        "-c:a", "libvorbis", "-q:a", "5", "-fflags", "+bitexact", str(output),
    ], input=bus.astype("<f4").tobytes(), cwd=work, check=True)


if __name__ == "__main__":
    main()
