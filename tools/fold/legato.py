"""《折夜成席》V30.4：用《月归灯下》前后两弓的原声接过月印。"""
import numpy as np

from tools.field_audio import RATE, publish
from tools.fold import field
from tools.fold.score import COUNT, FPS


def carry(original):
    # 在没有钢琴起音的两段弦乐之间换弓。位移取自 48 kHz 原轨中波形吻合的点，
    # 左右声道完全同步，不移动开场、落瓷和回句，也不拉伸整条录音。
    out = original.copy()
    frames = np.arange(round(3.66*RATE), round(6.92*RATE))
    t = frames / RATE

    def swell(times, db):
        return 10**(np.interp(t, times, db)[:,None]/20)

    def blend(a, b, start, end):
        u = np.clip((t-start)/(end-start), 0, 1)
        return a + (b-a) * (.5-.5*np.cos(np.pi*u))[:,None]

    # 3.80 秒处接前一弓的 2.431 秒，5.28 秒处交给后一弓的 6.683 秒。
    # 对齐到波形相近的采样点，避开两端钢琴的起音；压印时略收，碎裂后再抬起。
    tail = original[frames-65695] * swell(
        (3.66, 3.97, 4.47, 4.74, 5.04, 5.28, 5.39),
        (-6, -6.3, -7.2, -7.2, -3.7, 1.0, 3.0))
    rise = original[frames+67332] * swell(
        (5.18, 5.28, 5.49, 5.65, 5.95, 6.31, 6.57, 6.83),
        (8.5, 5.5, -.6, -2.7, -1.5, -3.8, -2.3, -1.8))

    base = original[frames].astype(float)
    bow = blend(base, tail, 3.68, 3.92)
    bow = blend(bow, rise, 5.20, 5.36)
    out[frames] = np.rint(blend(bow, base, 6.74, 6.92)).astype('<i2')
    return out


def stems():
    music, effects = field.stems()
    return carry(music), effects


if __name__ == '__main__':
    publish('V30.4', 1080, 1920, FPS, COUNT, stems)
