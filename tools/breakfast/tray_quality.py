"""同一份 TR01 食器压缩前后，在手机尺寸的揭晓和入格机位逐像素比较。"""
from functools import lru_cache
from math import log10, radians

import numpy as np

VIEWS = (((360, 285), radians(39)), ((168, 132), radians(26)))


def _tray(data):
    # 读取报告、判断退档时不需要加载 Numba。
    if __package__:
        from .catalog_stills import Tray
    else:
        from catalog_stills import Tray
    return Tray(data)


@lru_cache(maxsize=1)
def _reference(original):
    # 同一道菜连续试档时，原网格、图集与两张底片只处理一次。
    source = _tray(original)
    return source, tuple(np.asarray(source.photo(*view)) for view in VIEWS)


def _patch_mae(error):
    # 积分图遍历所有 8×8 窗口，破损跨过固定分块边界时也能被完整计入。
    side = 8
    s = np.pad(error, ((1, 0), (1, 0))).cumsum(axis=0, dtype=float).cumsum(axis=1)
    sums = s[side:, side:] - s[:-side, side:] - s[side:, :-side] + s[:-side, :-side]
    return float(sums.max()) / side**2


def _measure(before, after):
    a, b = before.astype(np.float32), after.astype(np.float32)
    alpha, beta = a[:, :, 3], b[:, :, 3]
    left, right = alpha >= 128, beta >= 128
    visible = left | right
    count = np.count_nonzero(visible)
    if not count:
        raise ValueError("静帧中没有可见食器")

    # 在同一中灰底上比较；透明区没有颜色贡献，半透明边的 RGB 差按覆盖度衰减。
    delta = ((a[:, :, :3]-127.5)*alpha[:, :, None] - (b[:, :, :3]-127.5)*beta[:, :, None])/255.
    mse = float(np.mean(delta[visible]**2, dtype=float))
    peak = np.abs(delta).max(axis=2)
    return {
        "psnr_db": min(99., 10.*log10(255.**2/mse)) if mse else 99.,
        "color_gt8": float(np.count_nonzero((peak > 8) & visible) / count),
        "silhouette": float(np.count_nonzero(left ^ right) / count),
        "patch_mae": _patch_mae(np.maximum(peak, np.abs(alpha-beta))),
    }


def assess(original: bytes, candidate: bytes) -> dict[str, float]:
    """每项独立取两机位的最差值。前景为任一图中覆盖度过半的像素。

    psnr_db 为前景 RGB 信噪比（封顶 99 dB，便于写入 JSON），color_gt8、silhouette
    分别为最大色差超过 8 和轮廓改变的前景占比。patch_mae 为最差 8×8 区域内
    逐像素最大通道差的均值（含透明度，0–255），捕捉小块掉色、破洞或断纹。
    """
    source, stills = _reference(original)
    tray = _tray(candidate)
    scores = [_measure(still, np.asarray(tray.photo(*view, reference=source)))
              for view, still in zip(VIEWS, stills)]
    return {key: (min if key == "psnr_db" else max)(score[key] for score in scores)
            for key in scores[0]}


def failures(metrics: dict[str, float]) -> list[str]:
    problems = []
    if not metrics["psnr_db"] >= 40.:
        problems.append("前景 PSNR 低于 40 dB")
    if not metrics["color_gt8"] <= .03:
        problems.append("单通道色差大于 8 的前景像素超过 3%")
    if not metrics["silhouette"] <= .002:
        problems.append("轮廓变化超过前景的 0.2%")
    if not metrics["patch_mae"] <= 12.:
        problems.append("局部 8×8 最大通道差的均值超过 12")
    return problems
