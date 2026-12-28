"""V26.7 早雀：把开帘空景、首盘摄影表和实录配乐分轨导出给家庭包。"""
import argparse
from pathlib import Path
import sys

import numpy as np

import lens

sys.path.insert(1, str(Path(__file__).resolve().parents[2]))  # 兼容直接执行脚本


def rail():
    """每行依次为归一化盘心、盘宽和帘下摆的中点、斜率、弯度。"""
    import painted
    from paint_veil import EDGE

    rows = np.empty((lens.COUNT, 6), dtype='<f4')
    reveal = 214
    for f in range(lens.COUNT):
        cx, cy, w = painted.framing(max(f, reveal) / lens.FPS)
        if f < reveal:
            hem = (2, 0, 0)
        elif f < EDGE[-1][0]:
            hem = lens.dolly(f, EDGE)
        else:
            hem = (-1, 0, 0)
        rows[f] = cx / lens.W, cy / lens.H, w / lens.W, *hem
    return rows


def frames(folder, indices=range(lens.COUNT)):
    """沿用原片 720×1280 的逐层投影和遮挡，合成后再缩到手机画幅。"""
    import cv2 as cv
    import painted

    folder.mkdir(parents=True, exist_ok=True)
    frame = painted.sequence(painted.ROOT, with_plate=False)
    params = [cv.IMWRITE_JPEG_QUALITY, 93, cv.IMWRITE_JPEG_OPTIMIZE, 1]
    for f in indices:
        im = cv.resize(frame(f), (540, 960), interpolation=cv.INTER_AREA)
        ok, data = cv.imencode('.jpg', im, params)
        if not ok:
            raise RuntimeError(f'无法编码早雀 F{f}')
        data.tofile(folder / f'{f:03d}.jpg')
        if f % lens.FPS == 0:
            print(f'F{f:03d}/{lens.COUNT}', flush=True)


def record(out):
    import dawn
    from tools.meal_audio import encode

    _, fx = dawn.select_effects(recorded=True)
    music = dawn.music()
    encode(out, {'music': music, 'effects': fx, 'mix': dawn.mixdown(fx, music)})


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parts = parser.add_mutually_exclusive_group()
    parts.add_argument('--rail-only', action='store_true', help='只生成 rail.bin')
    parts.add_argument('--scene-only', action='store_true', help='只生成空景和摄影表')
    parts.add_argument('--sound-only', action='store_true', help='只生成三条音轨')
    args = parser.parse_args(argv)
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    if not (args.rail_only or args.scene_only):
        record(out)
    if args.sound_only:
        return
    rail().tofile(out / 'rail.bin')
    if not args.rail_only:
        frames(out / 'frames')


if __name__ == '__main__':
    main()
