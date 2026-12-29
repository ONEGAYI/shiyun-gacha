"""水榭坐标：每机位独立预测，所有加减都按 16 位补码回绕。"""
import struct

import numpy as np


def write_header(dest, nx, ny, views):
    dest.write(struct.pack(f'<4s3i{len(views)}i', b'NRM1', nx, ny, len(views), *views))


def write_view(dest, positions):
    # [帧, 行, 列, xy]。首帧不跨机位预测，首行不借上一帧末行。
    diff = np.asarray(positions, dtype='<i2').copy()
    diff[1:] -= diff[:-1]
    diff[:, 1:] -= diff[:, :-1]
    dest.write(diff.tobytes())
