"""烘焙摄影、流星和材质数值；默认使用仓库内的运动公式和镜头校准表。"""
import argparse
import json
import os
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DEST = Path(os.environ.get('SHIYUN_STAGE', ROOT / 'app/build/generated/shiyun/assets/stage'))


def pose(n):
    c = shot(min(n, 240))
    return np.hstack([studio(c['eye']), c['r'], c['up'], -c['f'], c['pixels'], studio(c['star']),
                      geometry(n), c['travel'], c['eye'], c['star'], c['depth'], 0.])


def locked_track(scene):
    # 相机、星和光束参数全部采用同一条母版曲线。V12 在追拍时会把星心回提 542 px。
    poses = np.asarray([pose(n) for n in range(250)], dtype='<f4')
    flight = json.loads((scene / 'flight.json').read_text(encoding='utf8'))
    assert len(flight)==241 and poses.shape==(250,40) and np.isfinite(poses).all()
    for n, ref in enumerate(flight):
        expected = np.r_[ref['camera'],np.array(ref['axes']).T.ravel(),ref['lens']/.0225,
                         ref['star'],ref['x'],ref['y']]
        np.testing.assert_allclose(poses[n,:18],expected,rtol=0,atol=.0002,err_msg=f'F{n}')
        assert abs(poses[n,31]-ref['travel']) < .0001
    return poses


def streak_exposure(n):
    # 最早、最晚两道子曝光的星核投影；触梁时原片用单样本，不能把余光拉回来。
    if n == 0 or n >= 240:
        return np.tile(geometry(n)[:2], 2)
    times = exposure_samples(n)
    return np.r_[geometry(times[0])[:2], geometry(times[-1])[:2]]


def tile_axis(a):
    """将末轴周期插值至 512。沿用原 INTER_CUBIC 的像素中心与 a=-0.75 核。"""
    width = a.shape[-1]
    if width == 512:
        return a
    x = (np.arange(512, dtype=np.float32) + .5) * (width / 512) - .5
    base = np.floor(x)
    t = x - base
    u = 1 - t
    w0 = -.75 * t * u * u
    w1 = 1 + t * t * (1.25 * t - 2.25)
    w2 = 1 + u * u * (1.25 * u - 2.25)
    weights = (w0, w1, w2, 1 - w0 - w1 - w2)
    left = base.astype(int) - 1
    return sum(a[..., (left + i) % width] * w for i, w in enumerate(weights))


def grain():
    # 无缝的多尺度漆纹、细波和水珠噪点，着色器用世界坐标采样。
    rng=np.random.default_rng(1689)
    def noise(w,h):
        a=rng.standard_normal((h,w)).astype('f')
        return tile_axis(tile_axis(a).T).T
    tint=sum(noise(4<<i,4<<i)*.6**i for i in range(7))
    wave=sum(noise(8<<i,32<<i)*.71**i for i in range(5))
    rough=noise(96//3,128)*.75+noise(64,512)*.49+noise(512,512)*.46
    detail=noise(512,512)
    return .5+np.stack((tint,wave,rough,detail),axis=-1)*.156


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('v12', type=Path, nargs='?', help='可选：用原工程的 source 和 flight.json 复核')
    parser.add_argument('--rail-only', action='store_true', help='只导出三张数值表，不烘焙噪声')
    args = parser.parse_args()
    scene = args.v12 or ROOT / 'art/scene'
    source = scene / 'source' if args.v12 else ROOT / 'tools/art/motion'
    sys.path.insert(0, str(source))
    sys.dont_write_bytecode = True
    if args.v12:
        os.environ['STUDY_TMP'] = str(DEST)
    from sky import shot, studio
    from descent import geometry, exposure_samples, motes

    rail = locked_track(scene)
    endpoints = np.asarray([streak_exposure(n) for n in range(250)],dtype='<f4')
    assert endpoints.shape == (250,4) and np.isfinite(endpoints).all()
    DEST.mkdir(exist_ok=True, parents=True)
    rail.tofile(DEST/'rail.bin')
    endpoints.tofile(DEST/'shutter.bin')
    positions, sizes = motes()
    np.column_stack([studio(positions),sizes]).astype('<f4').tofile(DEST/'drift.bin')
    print('F0–240 positions, axes, focal length, light and screen projection agree with V12')
    if not args.rail_only:
        texture = grain()
        assert np.isfinite(texture).all()
        np.rint(np.clip(texture, 0, 1)*255).astype('u1').tofile(DEST/'grain.rgba')
