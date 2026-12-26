"""V16.1《第一筷，给你》晨光版。用一条完整乐句和一个连续的声场托住推盘。"""
import csv
import os
import subprocess

import numpy as np

from bamboo import soundstage


def score_take(desk, cue, size):
    # 原曲的末次重音在 4.987 秒，整曲共用一个速度，让它自然落在题字。
    # 先按较低的采样率回放，再用 atempo 补足时长，兼顾笛音的音高与气息。
    tape_rate = 32036
    speed = 4.987 / (cue["title"] / 60)
    rate = desk.RATE
    filters = f"asetrate={tape_rate},aresample={rate},atempo={speed * rate / tape_rate:.7f}"
    raw = subprocess.check_output([
        os.environ.get("FFMPEG", "ffmpeg"), "-v", "error", "-nostdin", "-f", "f32le",
        "-ar", str(rate), "-ac", "2", "-i", "pipe:0", "-af", filters, "-f", "f32le", "pipe:1",
    ], input=desk.read("score").astype("<f4").tobytes())
    music = np.frombuffer(raw, "<f4").reshape(-1, 2)[:size].astype(float)
    if len(music) != size:
        raise ValueError("配乐比放映表短")
    return music


def air_tail(desk, sound):
    # 同一个院落：最先到达的是左右檐下的反射，其后才是四道渐弱的回声。
    x = desk.band(sound, 160, 4200)
    tail = np.zeros_like(x)
    for sec, gain, pan in ((.031, .19, -.32), (.055, .14, .4), (.078, .10, -.2)):
        k = round(desk.RATE * sec)
        tail[k:] += x[:-k] * gain * np.array([1-pan, 1+pan])
    for sec in (.047, .063, .083, .097):
        k = round(desk.RATE * sec)
        field = x.copy()
        for i in range(k, len(field), k):
            end = min(i+k, len(field))
            field[i:end] += field[i-k:end-k] * .81
        tail += (field - x) * .114
    return tail


def _morning_music(desk, cue, size, arc):
    music = score_take(desk, cue, size)
    hit, slip = cue["glass"], cue["slip"]
    # 出云时让笛声由近及远。竹盖贴上时高音隔在玻璃后，滑开才渐渐回来。
    music *= arc((0, 1.36), (cue["island"], 1.48), (177, .60), (202, .57), (217, .42),
                 (243, 1.53), (hit, 1.63), (391, 1.27), (414, .61), (456, .55),
                 (cue["stars"], .405), (cue["title"], .47), (600, 1.27))
    haze = air_tail(desk, music)
    muffled = arc((hit-8, 0), (hit+5, .88), (slip-14, .80), (slip+21, 0))
    music += (desk.band(music, 95, 975) - music) * muffled
    music += haze * arc((0, .72), (cue["dive"], .82), (217, 1.63), (245, 2.35),
                        (cue["release"], .86), (hit, .52), (slip, .72))
    return music


def _mix(desk, timing, *, with_music):
    with timing.open(encoding="utf-8-sig") as f:
        cue = {r["beat"]: int(r["frame"]) for r in csv.DictReader(f)}
    step = desk.RATE // 60
    size = (cue["end"] + 1) * step
    frames = np.arange(size) / step

    def arc(*keys):
        at, values = zip(*keys)
        return np.interp(frames, at, values)[:, None]

    stems = soundstage(desk, timing)
    hit, slip = cue["glass"], cue["slip"]
    room = stems["room"] * arc((0, .27), (cue["pierce"], .79), (cue["island"], .43),
                               (cue["dive"], .58), (cue["brake"], 1.03), (cue["handle"], .68),
                               (cue["release"], 1.24), (hit-2, 2.31), (hit+8, .37),
                               (slip, .72), (cue["stars"], .35), (cue["peekEdge"], .45))

    # 木击留重心，沾着玻璃的是一次拖擦。只抬起向前送出的盘底，不抬高瓷边轻响。
    glass = stems["glass"]
    weight = arc((hit-1, .74), (hit+3, .92), (hit+10, .91), (hit+14, .71), (slip, .76))
    lid = .91 * glass * weight + .26 * desk.band(glass, 87, 370)
    serve = stems["serve"] * arc((cue["land"], .94), (cue["stars"], 2.30),
                                  (cue["title"], 2.55), (cue["hold"], 1.0))
    objects = stems["gesture"] * .89 + lid + serve
    # 晨光版先加音乐和环境，再叠动作和尾响，保留原来的浮点加法顺序。
    base = _morning_music(desk, cue, size, arc) + room if with_music else room
    mix = base + objects + .32 * air_tail(desk, objects)
    mix *= arc((0, 0), (9, 1), (cue["peekEdge"], 1), (cue["hide"], .62), (cue["end"]-2, 0))
    return mix


def effects(desk, timing):
    """返回已淡入淡出的立体声动作声床，不读配乐，不做总线处理。"""
    return _mix(desk, timing, with_music=False)


def master(desk, timing):
    mix = _mix(desk, timing, with_music=True)
    # 压住撞镜瞬间的尖峰，不抹平前后景。
    mix = np.tanh(mix * 1.35)
    return mix * (.717 / np.max(np.abs(mix)))
