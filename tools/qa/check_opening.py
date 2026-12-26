"""从“早餐页停留 → 今天吃什么”的模拟器原始录屏检查预热画面是否串帧。

仅量测。起始为停稳后的早餐，不含滑动，录制至少 1 秒，首个天幕之后至少再有 3 帧。
使用：python -B tools/qa/check_opening.py capture.mp4
"""
import sys
import cv2
import numpy as np

def check(path):
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        raise ValueError("无法打开录屏")
    reference = None
    series = []
    try:
        while len(series) < 4:
            ok, image = cap.read()
            if not ok:
                break
            h, w = image.shape[:2]
            central = image[h//4: 2*h//3:4, w//10: 9*w//10:4]
            if reference is None:
                reference = central.copy()
            diff = cv2.absdiff(central, reference).mean()
            if series or diff > 23:
                series.append((cap.get(cv2.CAP_PROP_POS_MSEC), central.copy()))
    finally:
        cap.release()
    assert len(series) == 4, "没录到从早餐页进入天幕的切点"
    dt = np.diff([t for t, _ in series])
    jumps = [float(cv2.absdiff(a[1], b[1]).mean()) for a, b in zip(series, series[1:])]
    print("首个天幕 %.1f ms, 相邻间隔 ms" % series[0][0], dt.round(1), "画面均差", np.round(jumps, 1))
    assert max(dt) < 110, "采样过稀，无法验收开场"
    assert all(25 < im.mean() < 225 for _, im in series), "开场出现黑帧或白帧"
    assert jumps[0] < 25, "第一张与后续天幕不连续，检查材质提交时机"

if __name__ == "__main__":
    check(sys.argv[1])
