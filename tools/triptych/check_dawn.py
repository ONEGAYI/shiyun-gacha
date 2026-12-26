"""用第一支分镜的真实回读帧测笼盖亮度。采样随摄影机走，不把湖水或筷尖混进来。"""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image


CUES = Path(__file__).with_name("take1.csv")
BUILD = CUES.parents[2] / "app/build/generated"
LUMA = np.array([.2126, .7152, .0722])


def meter(frames):
    # FilmSample.travel 和 BoardTiming.source：美术时间不等于放映帧。
    clock = np.loadtxt(CUES, delimiter=",", skiprows=1, usecols=(0, 1))
    rail = np.fromfile(BUILD / "animatic/assets/animatic/board.bin", "<f4").reshape(285, 47)
    lead = np.fromfile(BUILD / "shiyun/assets/stage/acting/lead.bin", "<f4").reshape(153, 32)
    z, x = np.mgrid[-.8:.81:.016, -.8:.81:.016]
    r2 = x*x + z*z
    # 在笼盖自身坐标取样，避开提梁、盖沿。俯冲前笼盖会微微抬起。
    weave = np.stack((x, np.full_like(x, 1.047), z), axis=-1)[(r2 < .8**2) & (r2 > .33**2)]
    angle, y = np.mgrid[-.62:.62:.018, .32:.68:.012]
    result = {}
    for f in range(150, 241):
        n = np.interp(f, *clock.T)
        i = int(n)
        p = rail[i] + (rail[i+1] - rail[i]) * (n-i)
        with Image.open(frames / f"{f:04}.png") as im:
            if im.size != (720, 1600):
                raise ValueError(f"F{f} 不是 720×1600 的手机底片")
            rgb = np.asarray(im.convert("RGB"))

        def sample(xyz):
            v = (xyz-p[:3]) @ p[3:12].reshape(3, 3).T
            uv = [360, 800] + v[:, :2] * [-1, 1] * p[12] / v[:, 2, None]
            u, v = np.rint(uv).astype(int).T
            seen = (u >= 0) & (u < 720) & (v >= 0) & (v < 1600)
            if not seen.any():
                raise ValueError(f"F{f} 取样区已出画，请核对机位")
            return rgb[v[seen], u[seen]].astype(float)

        j = i-87
        actor = lead[j] + (lead[j+1]-lead[j]) * (n-i)
        lid_pose = actor[16:].reshape(4, 4)
        lid = sample(weave @ lid_pose[:3, :3] + lid_pose[3, :3])
        wall = None
        if f <= 208:  # 再近，正面的壁板就退出画底了。
            a = angle + np.arctan2(p[0], p[2])
            side = np.stack((np.sin(a), y, np.cos(a)), axis=-1).reshape(-1, 3)
            wall = np.median(sample(side) @ LUMA)
        result[f] = (np.median(lid @ LUMA), np.median(lid[:, 0]-lid[:, 2]), wall)
    return result


def check(readings):
    # 8 位显示信号。亮度上限和暖色下限一起约束，避免把湖心岛洗白。
    for f in (150, 170, 194, 204, 208, 214, 225, 240):
        value, warm, wall = readings[f]
        side = "-" if wall is None else f"{wall:.1f}"
        print(f"F{f} {f/60:.2f}s  盖 Y′={value:.1f}  R-B={warm:.1f}  屉壁 Y′={side}")
    levels = np.array([row[0] for row in readings.values()])
    steps = np.abs(np.diff(levels))
    peak = int(np.argmax(steps)) + 150
    print(f"微抬时笼盖峰谷差 {np.ptp(levels[182-150:195-150]):.1f}/255")
    print(f"相邻帧最大变化 {steps.max():.1f}/255（F{peak}→{peak+1}），"
          f"3.23–4.00 s 峰谷差 {np.ptp(levels[194-150:]):.1f}/255")
    errors = []
    if any(not (118 <= v <= 175 and warm >= 32 and wall >= 63)
           for f, (v, warm, wall) in readings.items() if f <= 194):
        errors.append("湖心停留时竹色太暗、太灰或过曝")
    if np.ptp(levels[182-150:195-150]) > 6:
        errors.append("提梁微抬时盖面跟着闪亮")
    if steps.max() > 4 or np.ptp(levels[194-150:]) > 30:
        errors.append("俯冲前后出现亮跳")
    if errors:
        raise ValueError("；".join(errors))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frames", type=Path, help="含 0150.png 至 0240.png 的第一支回读目录")
    args = parser.parse_args()
    check(meter(args.frames))
