"""模拟器观测：朱砂题字背后要有晨光，不能用一整块深蓝或白雾充当街景。"""
from pathlib import Path
import argparse

import numpy as np
from PIL import Image


def read(root, f):
    with Image.open(root / f"{f:04}.png") as shot:
        if shot.size != (720, 1600):
            raise ValueError(f"F{f} 不是 720×1600 的实拍帧")
        return np.asarray(shot.convert("RGB"), dtype=float) / 255


def grade(root):
    # F500 围绕静止的第一支机位；朱笔和白字尚未落下，可以量到字背后的真实巷景。
    errors = []
    weights = np.array([.2126, .7152, .0722])
    for f in (439, 459, 470, 486, 500, 554, 588, 683):
        color = read(root, f)
        luma = 255 * (color[:630] @ weights)
        path = luma[275:438, 88:630]
        road = np.median(path)
        sky = np.percentile(luma[:110], 85)
        print(f"F{f} 侧巷及远天 P85={sky:.1f}  题签区中位={road:.1f}  "
              f"街景中位={np.median(luma):.1f}")
        if f >= 470 and not (90 <= road <= 145):
            errors.append(f"F{f} 片尾退回暗场或过亮")
        if f >= 500 and sky-road < 28:
            errors.append(f"F{f} 远天没有比街面更亮")
        if f == 500:
            upper = color[:154]
            warm = (upper[:, :, 0]-upper[:, :, 2] > .05) & (luma[:154] > 152)
            print(f"远处暖光占比 {warm.mean():.2%}")
            if warm.mean() < .025:
                errors.append("街口缺少明亮暖光")
        if f == 588:
            # 最终米白色笔画与周围半径 5–10 像素的负空间，不用亮云当作笔画。
            letters = color[252:453, 72:646]
            ink = (letters[:, :, 0] > .88) & (letters[:, :, 1] > .85) & (letters[:, :, 2] > .68)
            if ink.sum() < 4800:
                errors.append("题字不完整")
                continue
            near = np.zeros_like(ink)
            for axis in (0, 1):
                for offset in (-10, -5, 5, 10):
                    near |= np.roll(ink, offset, axis)
            near &= ~ink
            linear = np.where(letters <= .04045, letters/12.92, ((letters+.055)/1.055)**2.4) @ weights
            contrast = (np.median(linear[ink])+.05)/(np.median(linear[near])+.05)
            print(f"落定字面与近邻的中位对比 {contrast:.2f}:1")
            if contrast < 3.5:
                errors.append("米白笔画淹没在街景里")
    # 定机后没有推进、摇镜或文字经过这两块路面。用跨帧起伏检查两缕余汽，避免反光把它们吞掉。
    steam = np.array([read(root, f)[450:637] @ weights for f in (612, 625, 645, 663, 683)])
    for side, region in (("左", slice(22, 253)), ("右", slice(475, 705))):
        span = 255 * np.percentile(np.ptp(steam[:, :, region], axis=0), 90)
        print(f"{side}侧余汽的亮度起伏 P90={span:.1f}")
        if span < 23:
            errors.append(f"{side}侧余汽被路面反光淹没")
    if errors:
        raise ValueError("；".join(errors))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frames", type=Path, help="第一支完整回读目录")
    grade(parser.parse_args().frames)
