"""晚餐纯拟音：河水远去，纸的四次收拢只换一次扑响，瓷尾音过渡到热气。"""
from copy import copy
import wave

import numpy as np

from tools.lunch.foley import _Mix, RATE, STICK, RUB, BODY
from tools.fold.score import FPS, COUNT, CLOSE, PRESS, SLAP, CHINA


def track(*, paper=None):
    """paper(mix) 可另录纸翼的合拢和展开，不传则沿用 V28。"""
    m = _Mix(COUNT / FPS, 28)
    m.water(0, 2.06, -32, 1.8, (.44, -.54), .19, 235, foam=.14)
    m.air(0, 3.09, -31, (100, 770), (-.2, .2), .32, 3)
    # 换纸时把原纸送到独立轨道，仍共用随机数流，保持落印、桌身和瓷尾的取样。
    pages = m
    if paper is not None:
        pages = copy(m)
        pages.bus = np.zeros_like(m.bus)
    for (_, _, curl, end), pan in zip(CLOSE, (-.69, .68, -.11, .12)):
        at, roll = end / FPS, (end-curl) / FPS
        pages.air(at-roll, roll, -23, (295, 2600), (pan, 0), .42, 21)
        pages.air(at-.47, .46, -22, (1300, 8600), (pan*.5, .05), .67, 66)
        pages.cut(RUB, at-.077, -21, 1.36 + .21*pan, pan*.55)
    hit, slap, foot = PRESS / FPS, SLAP / FPS, CHINA / FPS
    m.cut(BODY, hit, -12, .65)
    m.cut(STICK, hit+.003, -16, .85)
    m.air(hit-.025, .38, -18, (83, 710), peak=.12)
    # 弹开之前留半拍真空，先听见纸角撕开空气，再听见桌板。
    m.air(5.32, .53, -25, (330, 2600), peak=.84, flutter=27)
    pages.air(5.71, 1.18, -17, (120, 1280), peak=.73)
    for side in (-.77, .77):
        pages.air(slap-.62, .71, -23, (1420, 7900), (0., side), .63, 57)
        pages.air(slap, .89, -29, (2700, 8300), side, .18, 19)
    m.cut(BODY, slap, -11, .47)
    m.air(slap-.044, .35, -15, (71, 610), peak=.16)
    m.air(foot-.49, .54, -26, (131, 750), peak=.74)
    m.cut(BODY, foot, -15, .54)
    m.china(foot, -11, size=1.39, ring=.15)
    m.cut(BODY, foot+7/FPS, -27, .74)
    for pan in (-.55, .55):
        m.air(7.38, 2.62, -37, (160, 770), pan, .52, 5)
        m.air(8.07, 1.93, -39, (980, 4100), pan, .23, 9)
    m.bus[:960] *= np.linspace(0, 1, 960)[:, None]
    reference = m.bus if paper is None else m.bus + pages.bus
    peak = np.max(np.abs(reference))
    if paper is not None:
        paper(m)
        if np.max(np.abs(m.bus)) > peak:
            raise ValueError('请降低纸声电平，纸与桌拍叠加后不能超过原落瓷峰值')
    return (m.bus * (24500 / peak)).astype('<i2')


def write(path):
    with wave.open(str(path), 'wb') as w:
        w.setparams((2, 2, RATE, 0, 'NONE', ''))
        w.writeframes(track().tobytes())
