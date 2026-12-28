"""V26.7《早雀打滑》：仅剪辑开放授权的实录。出处及原带切点见 PAINT.md。"""
from pathlib import Path
import wave

import numpy as np

from cues import RATE
from lens import COUNT, FPS


ROOT = Path(__file__).resolve().parents[2] / 'art/audio'


def _read(path, channels=1):
    with wave.open(str(path), 'rb') as src:
        if src.getparams()[:3] != (channels, 2, RATE):
            raise ValueError(f'{path.name} 应为 {channels} 声道 48 kHz PCM16')
        data = np.frombuffer(src.readframes(src.getnframes()), '<i2').astype(float)
    return data if channels == 1 else data.reshape(-1, channels)


def effects():
    # 花园只在窗外可辨。帘幕掠过后仍隔窗有远景，不另铺蒸汽嘶声。
    garden = _read(ROOT/'gust/garden.wav', 2)
    count = COUNT*RATE//FPS
    if len(garden) != count:
        raise ValueError('庭院声要与镜头等长')
    time = np.arange(count)/RATE
    levels = np.interp(time, (0, .7, 1.5, 2.8, 4.25, 5.4, 6.6, 9.4, 10),
                       (-26, -29, -34, -34, -28, -34, -51, -51, -65))
    bus = garden / abs(garden).max() * np.power(10., levels/20)[:,None]

    def place(tape, segment, at, db, speed=1., pan=0., fade=(.005,.018)):
        # 三个切点：入、画面同步的瞬间、出。保留每一段原本的强弱，不循环扑翅。
        start, contact, stop = segment
        source = tape[round(start*RATE):round(stop*RATE)]
        pos = np.arange(0, len(source), speed)
        x = np.interp(pos, np.arange(len(source)), source)
        i = round((at-(contact-start)/speed)*RATE)
        j = i+len(x)
        if not (0 <= i < j <= count and start <= contact < stop <= len(tape)/RATE):
            raise ValueError(f'{at} 秒的选段越界')
        ramp = np.arange(len(x))/RATE
        x *= np.clip(np.minimum(ramp/fade[0], ramp[::-1]/fade[1]), 0, 1)
        x *= 10**(db/20) / np.max(abs(x))
        if isinstance(pan, tuple):
            pan = np.linspace(*pan, len(x))
        bus[i:j,0] += x*np.sqrt(1-pan)
        bus[i:j,1] += x*np.sqrt(1+pan)

    wings, beak, feet, drop, wood, wind = [
        _read(ROOT/'gust'/f'{name}.wav')
        for name in ('wings','beak','claws','drop','wood','pines')]
    cloth = _read(ROOT/'veil-pass.wav')
    # 枝间扑翅的录音带有高频碎响，做短窗平滑，保留翅膀的低中频。
    kernel = np.hanning(28)
    wings = np.convolve(wings, kernel/kernel.sum(), mode='same')
    # 入画、落脚、两啄。木头的空腔声与爪尖的轻响分开。
    place(wings, (.266,.6142,.982), .526, -11.8, 1.17, (-.58,-.10), (.12,.105))
    place(feet, (.074,.1487,.28), 24/FPS, -10, 1.27, -.12)
    place(beak, (.030,.0538,.148), 52/FPS, -5.3, 1.32, .18)
    place(beak, (.214,.2472,.335), 62/FPS, -6.7, 1.39, .16)

    # 潮湿的石沿：落脚点水，滑开，爪尖勾住；两次用力中间让出木管的空隙。
    place(feet, (1.268,1.2964,1.346), 76/FPS, -12, 1.35, .14)
    place(drop, (.112,.1822,.42), 2.63, -11.3, 1.20, .17)
    place(wood, (.461,.5856,.795), 83/FPS, -13.6, 1.52, .08, (.018,.028))
    place(feet, (2.453,2.4872,2.604), 93/FPS, -9.8, 1.35, -.08)
    place(wings, (1.948,2.155,2.34), 3.36, -12, 1.17, (.07,-.14), (.073,.063))
    place(wings, (2.352,2.4932,2.834), 3.945, -12.8, 1.16, (.02,-.17), (.06,.092))
    place(feet, (1.332,1.3628,1.458), 4.36, -17, 1.2, -.09)

    # 窗靠风推开，爪子只触石沿。开窗时的木响和打滑取自同一录音的不同摩擦。
    place(wind, (.12,1.2,2.15), 5.12, -21.5, 1.31, (.22,-.12), (.49,.62))
    place(wood, (1.803,1.8665,2.276), 5.28, -14, .68, .22, (.038,.21))
    place(wings, (3.655,3.7542,4.034), 5.72, -22, 1.55, -.22, (.038,.088))
    place(feet, (.124,.1487,.209), 181/FPS, -16, 1.57, -.26)
    place(feet, (2.516,2.5517,2.626), 184/FPS, -19.5, 1.72, -.21)
    place(cloth, (0,.30,.52), 206/FPS, -8.93, pan=(.56,-.58))

    bus[:2400] *= np.linspace(0,1,2400)[:,None]
    bus[-9600:] *= np.linspace(1,0,9600)[:,None]
    if not np.isfinite(bus).all() or abs(bus).max() >= 1:
        raise ValueError('拟音分轨异常或削波，请检查选段与电平')
    return np.rint(bus*32767).astype('<i2')
