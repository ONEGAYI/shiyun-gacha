"""《云上来客》：原速、整首配乐，只让出触梁、撞镜与落碟的位置。"""
import csv

import numpy as np

from morning import effects


def tracks(desk, timing):
    with timing.open(encoding="utf-8-sig") as stream:
        cue = {r["beat"]: int(r["frame"]) for r in csv.DictReader(stream)}
    music = desk.read("skyguest")
    step = desk.RATE // 60
    if music.shape != ((cue["end"] + 1) * step, 2):
        raise ValueError("《云上来客》必须与 V16.1 的完整放映表等长")
    frames = np.arange(len(music)) / step

    def curve(*points):
        at, values = zip(*[(cue[key] if isinstance(key, str) else key, gain)
                           for key, gain in points])
        return np.interp(frames, at, values)[:, None]

    # 弦乐第一次攀高时收一点亮度，让它仍在筷尖后方。保留木管回话的质感。
    sheen = curve((0, .15), ("pierce", .16), ("dive", .26), ("tuck", .28),
                  ("release", .09), ("glass", .09), ("slip", .12), ("stars", .2), ("peek", .1))
    music -= desk.band(music, 2010, 5250) * sheen
    # 第 335 格的低音与撞镜相隔一格。444 格原旋律回到桌边，589 格低音应和偷窥。
    level = curve((0, .83), ("grip", .84), ("click", .67), ("pierce", .80), ("island", .99),
                  ("dive", 1.03), ("brake", .93), ("tuck", .88), (260, .70),
                  ("handle", .44), (276, .56), ("release", .82), (327, .77), ("glass", .64), ("holdGlass", .88),
                  ("pull", 1), ("hook", .96), ("slip", 1.04), ("land", .82), ("touch", 1),
                  ("stars", .80), ("title", .90), ("hold", 1.12), ("peek", 1.03),
                  ("peekEdge", .84), ("lean", .79), ("hide", .91), ("end", .95))
    edges = curve((0, 0), (.45, 1), ("hide", 1), (672, .9), ("end", 0))
    # 与晨光版共用动作声和母线，配乐独立定标，避免音量左右选片。
    return .969 * music * level * edges, effects(desk, timing)


def master(desk, timing):
    music, action = tracks(desk, timing)
    mix = np.tanh(1.35 * (action + music))
    return mix * (.717 / np.max(abs(mix)))


def switches(desk, timing):
    """保持两个分轨在整段混音中的相对电平，不把纯环境声单独拉满。"""
    music, action = tracks(desk, timing)
    gain = .717 / np.max(abs(np.tanh(1.35 * (action + music))))
    return {key: np.tanh(1.35 * bus) * gain
            for key, bus in (('music', music), ('effects', action))}
