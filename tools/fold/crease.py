"""《折夜成席》V30.2。只重录四扇楮纸的合拢和扑开。"""
from pathlib import Path
import wave

import numpy as np

from tools.fold import acoustics
from tools.fold.score import CLOSE, FPS, SLAP
from tools.lunch.foley import RATE


TAPE = Path(__file__).resolve().parents[2] / 'art/audio/hand-fold.wav'


def _pages(mix):
    with wave.open(str(TAPE), 'rb') as src:
        if src.getparams()[:4] != (2, 2, RATE, 10*RATE):
            raise ValueError('hand-fold.wav 应为十秒的 48 kHz 双声道 PCM16')
        tape = np.frombuffer(src.readframes(10*RATE), '<i2').reshape(-1, 2).mean(1)

    def leaf(frame, cut, speed, db, pan, tip):
        # 入点、同步点、出点（母带秒数）。让折棱前的弯曲露出来，
        # 压下尖峰，贴合后收掉手指和下一张纸的动作。
        start, cue, end = cut
        clip = tape[round(start*RATE):round(end*RATE)]
        pos = np.arange(0, len(clip), speed)
        x = np.interp(pos, np.arange(len(clip)), clip)
        x *= np.interp(start + pos/RATE,
                       (start, start+.016, cue-.016, cue-.003, cue+.004, end),
                       (0, 1, 1, tip, tip, 0))
        mix.put(frame/FPS - (cue-start)/speed, x, db, pan)

    left, right, near, far = (end for _, _, _, end in CLOSE)
    # 内盖一问一答，近翼厚而慢，远尖收得短，给紧随其后的月印留白。
    leaf(left,  (.404,  .5640, .666),   .65, -16, (-.56, -.11), .19)
    leaf(left,  (1.88, 1.9521, 2.013),  .85, -26, -.14, .95)
    leaf(right, (8.280, 8.4105, 8.451), .90, -18, (.48, .12), .94)
    leaf(near,  (8.027, 8.2608, 8.315), .75, -14, -.08, .47)
    leaf(near,  (5.827, 5.8820, 5.932), .78, -29, -.08, .93)
    leaf(far,   (3.704, 3.8003, 3.871), .68, -18, .12, .18)

    # 外盖先松，内盖只取弯曲，不取第二声折响。四壁一起压平在原来的桌拍上。
    leaf(181, (8.273, 8.4105, 8.451), .53, -25, (.04, .31), .90)
    leaf(189, (.40, .512, .559), .37, -23, (.14, -.4), .85)
    # 桌身抵桌时纸面刚触底，折棱约 4 ms 后贴平，错开两个瞬态峰值。
    leaf(SLAP, (8.038, 8.2587, 8.318), .53, -13, 0, .37)


def effects():
    """返回从 F0 起的十秒双声道 PCM16，不叠《月归灯下》。"""
    return acoustics.track(paper=_pages)
