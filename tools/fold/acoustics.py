"""《折夜成席》纯拟音。保留灰模的纸页、触桌和落瓷，补上启封与回声。"""
import wave

import numpy as np

from tools.fold.foley28 import track as paper_track
from tools.fold.score import FPS, COUNT, SLAP
from tools.lunch.foley import _Mix, RATE, EDGE, RUB, TIP


def inscription(m):
    """月印破裂、金箔回流和星尖回嵌；不带河面、纸页或瓷碗。"""
    m.air(5.25,.31,-28,(250,750),peak=.93)
    # 先是一记脆而干的断口，旋开的碎蜡只有几声轻的余响。
    m.cut(EDGE,164/FPS+.006,-23,1.76,-.13)
    split = 168/FPS+.004
    m.cut(EDGE,split,-13,1.21)
    m.cut(RUB,split+.042,-22,1.83,.14)
    for dt, pan, db in ((0,0,-20),(.019,-.22,-24),(.044,.26,-23),(.13,-.37,-29)):
        t = np.arange(3100)/RATE
        snap = m.noise(len(t)/RATE, 1320, 11400)*np.exp(-t/.011)*np.minimum(t*1300,1)
        m.put(split+dt, snap, db, pan)
    # 碎箔先向两翼展开，再收至碗底。留出瓷器尾音，不铺乐句。
    for side in (-.82,.82):
        m.air(split+.03,.54,-29,(3300,9500),(0.,side),.24,102)
        m.air(SLAP/FPS,.65,-34,(2700,8000),(side,.04),.71,81)
    # F218 星尖扣入压痕：一声紧、轻的细碰，不盖过真正落碗。
    m.cut(TIP,218/FPS+.005,-17,1.46,.025)


def track(*, paper=None):
    m = _Mix(COUNT/FPS, 30)
    # 远处的夜河贯穿空隙，不用一刀切掉底噪。蜡封前刻意空半拍。
    for side in (-.72,.72):
        m.air(0,10,-44,(88,488),side,peak=None,flutter=3)
        m.air(0,10,-51,(600,3600),side,peak=None,flutter=6)
    inscription(m)
    bus = m.bus + paper_track(paper=paper).astype(float)/32768
    # 小房间内的极早反射，避免每次折纸都像耳边孤立细响。
    for ms, gain in ((19,.082),(34,.061),(52,.028),(71,.017)):
        dt = ms*RATE//1000
        bus[dt:] += gain*bus[:-dt,::-1]
    bus[:384] *= np.linspace(0,1,384)[:,None]
    bus[-2460:] *= np.linspace(1,0,2460)[:,None]
    return np.rint(bus*(25300/np.max(np.abs(bus)))).astype('<i2')


def write(path):
    with wave.open(str(path),'wb') as output:
        output.setparams((2,2,RATE,0,'NONE',''))
        output.writeframes(track().tobytes())
