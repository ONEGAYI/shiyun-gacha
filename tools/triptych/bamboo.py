"""《第一筷，给你》晨光版：风、筷、竹盖与递盘，四路独立拟音。"""
import csv

import numpy as np


def soundstage(desk, timing):
    with timing.open(encoding="utf-8-sig") as f:
        at = {row["beat"]: int(row["frame"]) for row in csv.DictReader(f)}
    step = desk.RATE // 60
    size = (at["end"] + 1) * step
    wood = desk.read("foley")
    room, gesture, glass, serve = (np.zeros((size, 2)) for _ in range(4))
    rng = np.random.default_rng(16)

    def shape(track, *points):
        frames, levels = zip(*points)
        track *= np.interp(np.arange(size) / step, frames, levels)[:, None]

    # 把一整口蒸汽铺满画幅，补偿原录音的自然衰减。只在穿云和入室时改变远近。
    desk.cut(room, desk.read("air"), .25, 1.96, .25, 0, -24, .15,
             (80, 1250), (.22, .7))
    room *= np.exp(np.linspace(0, 3.9, size))[:, None]
    wind = desk.band(rng.standard_normal(room.shape), 90, 390)
    room += wind * (.065 / np.max(abs(wind)))
    shape(room, (0, 0), (12, .55), (at["pierce"], 1), (at["island"], .47),
          (at["handle"], .82), (at["glass"], .38), (at["land"], .51),
          (at["hide"], .36), (at["end"] + 1, 0))
    room *= .064 / np.max(abs(room))

    desk.cut(gesture, wood, .49, .72, .5173, at["click"], -16, .72, (130, 4800), pan=.1)
    desk.cut(gesture, wood, 0, .18, .0266, at["handle"], -22, .61, (120, 3200))

    # 只用木击的第一下。实录敲击与一段快速衰减的漫反射脉冲响应卷积。
    hit = at["glass"]
    desk.cut(glass, wood, 6.52, 6.59, 6.5447, hit, -4.5, .53, (55, 2700))
    start = (hit - 3) * step
    knock = glass[start:(hit + 6) * step]
    noise = rng.standard_normal((desk.RATE // 2, 2))
    decay = np.exp(-np.arange(len(noise)) / (.085 * desk.RATE))
    impulse = desk.band(noise, 95, 1800) * decay[:, None]
    tail = np.column_stack([np.convolve(x, h) for x, h in zip(knock.T, impulse.T)])
    offset = start + round(.014 * desk.RATE)
    glass[offset:offset + len(tail)] += tail * (.10 / np.max(abs(tail)))

    # 完整保留湿擦中的黏响，压低突出的那一瞬。第二次用力时已经滑到录音后半。
    rub = np.zeros_like(glass)
    pull, hook, slip = at["pull"], at["hook"], at["slip"]
    desk.cut(rub, wood, 3.16, 3.56, 3.29, pull, 0, .218,
             (115, 2600), (.25, .19))
    shape(rub, (hit + 10, 0), (pull - 11, .37), (pull - 4, .08), (pull + 5, .08),
          (pull + 9, .51), (hook, .64), (hook + 15, .33), (slip - 6, .51), (slip + 8, 0))
    glass += rub

    # 碟沿轻落，推盘声从桌面深处靠近，停下时随手卸力。星印和画底不另配音。
    desk.cut(serve, wood, 1.77, 1.93, 1.8303, at["land"], -15.5, .57,
             (140, 3200), (.01, .045))
    desk.cut(serve, wood, 5.366, 5.58, 5.366, at["stars"], -23, .26,
             (95, 460), (.11, .19))
    # 盘底蹭过木纹，压力有细小而无规律的起伏。
    push = serve[at["stars"] * step:at["hold"] * step]
    grain = desk.band(rng.standard_normal((len(push), 1)), 20, 75)
    push *= 1 + .52 * np.tanh(grain / grain.std())
    return {"room": room, "gesture": gesture, "glass": glass, "serve": serve}
