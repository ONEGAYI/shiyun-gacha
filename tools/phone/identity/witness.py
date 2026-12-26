"""逐轮统计当前 Activity 的窗口缓冲区见证；不是物理屏幕呈现帧率。

python -B witness.py witness-1.csv [witness-2.csv ...]
same_frame / adjacent_pairs 仅计连续有效读回中 UI 标号恰好 +1 的窗口对。
UI 若快于 60Hz，同格跨窗口可能是正常持帧；请结合 preDraw 间隔与目标时钟。
未采到的格不计作掉帧；没有观测到重复也不能排除未采区间内的重复。
"""
import argparse
import csv
import json
from math import ceil
from pathlib import Path


def _ms(values, percentile):
    return round(sorted(values)[ceil(percentile * len(values)) - 1] / 1e6, 3) if values else None


def summarize(stream):
    stats = dict(samples=0, copy_errors=0, invalid_frame=0, invalid_ui=0, valid=0,
                 read_again=0, conflicts=0, adjacent_pairs=0, same_frame=0,
                 frame_jump_pairs=0, gap_pairs=0, same_across_gap=0)
    frames, ids = set(), set()
    latency, intervals, holds = [], [], []
    previous = None
    for row in csv.DictReader(stream):
        stats["samples"] += 1
        request, done, status, frame, ui, stamp = (
            int(row[key]) for key in ("requestNs", "doneNs", "status", "frame", "ui", "preDrawNs"))
        if status != 0:
            stats["copy_errors"] += 1
            previous = None
            continue
        latency.append(done - request)
        bad_frame = not 0 <= frame <= 683
        bad_ui = not (1 <= ui <= 2047 and 0 < stamp <= done)
        stats["invalid_frame"] += bad_frame
        stats["invalid_ui"] += bad_ui
        if bad_frame or bad_ui:
            previous = None
            continue

        stats["valid"] += 1
        frames.add(frame)
        ids.add(ui)
        current = (ui, frame, stamp)
        if previous is not None:
            old_ui, old_frame, old_stamp = previous
            if current == previous:
                stats["read_again"] += 1
            elif ui <= old_ui or stamp <= old_stamp or frame < old_frame:
                # 同一窗口标对应不同源格、标号倒退等，不能当作可靠窗口对。
                stats["conflicts"] += 1
                previous = None
                continue
            elif ui > old_ui + 1:
                stats["gap_pairs"] += 1
                stats["same_across_gap"] += frame == old_frame
            else:
                stats["adjacent_pairs"] += 1
                intervals.append(stamp - old_stamp)
                stats["frame_jump_pairs"] += frame > old_frame + 1
                if frame == old_frame:
                    stats["same_frame"] += 1
                    holds.append(stamp - old_stamp)
        previous = current
    return dict(stats, distinct_frames=len(frames), distinct_ui=len(ids),
                copy_p95_ms=_ms(latency, .95), adjacent_preDraw_p50_ms=_ms(intervals, .5),
                same_frame_preDraw_p50_ms=_ms(holds, .5))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", nargs="+", type=Path)
    for path in parser.parse_args().csv:
        with path.open(encoding="utf-8", newline="") as stream:
            print(json.dumps({"file": str(path), **summarize(stream)}, ensure_ascii=False))
