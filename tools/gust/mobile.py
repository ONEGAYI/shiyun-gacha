"""V26.4 早雀：把开帘空景、首盘摄影表和纯拟音导出给家庭包。"""
import argparse
import os
from pathlib import Path
import subprocess

import cv2 as cv
import numpy as np

import cues
import lens
import painted
from paint_veil import EDGE


def rail():
    """每行依次为归一化盘心、盘宽和帘下摆的中点、斜率、弯度。"""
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


def record(path):
    """直接使用原片的双声道拟音总线，不混配乐。"""
    subprocess.run([
        os.environ.get('FFMPEG', 'ffmpeg'), '-v', 'error', '-nostdin', '-y',
        '-f', 'f32le', '-ar', str(cues.RATE), '-ac', '2', '-i', 'pipe:0',
        '-c:a', 'libvorbis', '-q:a', '6', '-fflags', '+bitexact', str(path),
    ], input=cues.sound().astype('<f4').tobytes(), check=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--rail-only', action='store_true', help='只生成 rail.bin')
    args = parser.parse_args(argv)
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    rail().tofile(out / 'rail.bin')
    if not args.rail_only:
        record(out / 'effects.ogg')
        frames(out / 'frames')


if __name__ == '__main__':
    main()
