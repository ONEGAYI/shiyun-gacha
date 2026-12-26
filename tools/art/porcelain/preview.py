"""从导出的 GLB 做正面和两侧的离线试拍，不作为运行时素材。"""
import os
from pathlib import Path
import sys

import numpy as np
from PIL import Image

from check import OUT, unpack
from kiln import UP, raster, turn, unit, xyz


def frame(names, angle, size):
    w, h = size
    target = np.array([0, .567, 0])
    eye = np.array([0, 2.1, 4.5]) @ turn(angle)
    back = unit(eye-target)
    right = unit(np.cross(UP, back))
    up = np.cross(back, right)
    cam = np.array([right, up, back]).T
    depth = np.zeros((h, w))
    surface = np.zeros((h, w, 3), dtype=np.uint8) + [54, 67, 71]
    for name in names:
        p, uv, tri, tex = unpack(OUT/(name+'.glb'))
        x, y, z = ((p-eye) @ cam).T
        scale = w*np.linalg.norm(eye-target)/2.70
        pts = xyz(w*.5-scale*x/z, h*.45+scale*y/z, -1/z)
        raster(pts, tri, depth, uv, surface, np.asarray(tex))
    return Image.fromarray(surface.astype('uint8')).resize((w//2, h//2), Image.Resampling.LANCZOS)


if __name__ == '__main__':
    sheet = Image.new('RGB', (1344, 1104))
    for i, (hero, props) in enumerate((('noon', 'atlunch'), ('night', 'atdinner'))):
        sheet.paste(frame([hero, props], 0., (1344, 1104)), (i*672, 0))
        for j, angle in enumerate((-.91, .91)):
            sheet.paste(frame([hero, props], angle, (672, 552)), (i*672+j*336, 552))
    sheet.paste(frame(['atbreakfast'], 0., (672, 552)), (0, 828))
    for i, pair in enumerate((('noon', 'atlunch'), ('night', 'atdinner'), ('atdinner',))):
        sheet.paste(frame(pair, .36, (672, 552)), (336+336*i, 828))
    work = Path(os.environ.get('SHIYUN_WORK', Path(__file__).resolve().parents[3] / 'app/build/tmp/shiyun/porcelain'))
    output = Path(sys.argv[1]) if len(sys.argv) > 1 else work / 'contact.jpg'
    output.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output, quality=83)
