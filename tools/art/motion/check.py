"""核对生成目录中的镜头、星体和云雾数据；只读，不需要 CUDA 或图形上下文。"""
import os
from pathlib import Path
import struct


ROOT = Path(__file__).resolve().parents[3]
STAGE = Path(os.environ.get('SHIYUN_STAGE', ROOT / 'app/build/generated/shiyun/assets/stage'))


def check():
    sizes = {
        'rail.bin': 250 * 40 * 4,
        'shutter.bin': 250 * 4 * 4,
        'drift.bin': 305 * 4 * 4,
        'grain.rgba': 512 * 512 * 4,
        'cloud.rgba': 1536 * 1344 * 4,
        'bankField.rgba': 1536 * 896 * 4,
    }
    for name, size in sizes.items():
        data = (STAGE / name).read_bytes()
        assert len(data) == size and any(data), name
    rail = list(struct.iter_unpack('<40f', (STAGE / 'rail.bin').read_bytes()))
    shutter = list(struct.iter_unpack('<4f', (STAGE / 'shutter.bin').read_bytes()))
    # 起拍及触梁后只曝光一次；其余帧首、末采样体现镜头追近。
    for n in (0, *range(240, 250)):
        assert shutter[n] == rail[n][16:18] * 2, n
    assert shutter[192][:2] != shutter[192][2:]
    assert rail[249][28] == 0 and rail[248][28] > 0
    print('PASS: rail, shutter, drift, grain, cloud, bankField')


if __name__ == '__main__':
    check()
