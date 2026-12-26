"""读实录而不是轨道。参数：9:20 竖屏视频、第一帧高空在视频里的秒数。"""
import sys
import numpy as np
import cv2 as cv

def measure(filename, start):
    read = cv.VideoCapture(filename)
    assert read.isOpened(), filename
    fps = read.get(cv.CAP_PROP_FPS)
    assert fps > 0
    read.set(cv.CAP_PROP_POS_MSEC, (start + 1.96)*1000)
    prev = None
    rows = []
    while True:
        ok, frame = read.read()
        if not ok:
            break
        t = read.get(cv.CAP_PROP_POS_MSEC)/1000
        f = (t-start)*60
        if f > 236:
            break
        if f < 120:
            continue
        h, w = frame.shape[:2]
        assert abs(w / h - .45) < .015, (w, h)
        if h != 1600:
            frame = cv.resize(frame,(720,1600),interpolation=cv.INTER_AREA)
        # 核是尾丝之下最宽的白热点。裁掉系统栏、跳过按钮和下方竹编。
        blue = frame[235:1060,64:672,0]
        white = cv.inRange(blue,202,255)
        radius = cv.distanceTransform(white, cv.DIST_L2,5)
        _, size, _, (x,y) = cv.minMaxLoc(radius)
        x += 64
        y += 235
        # 侧翼的背景变动，排除中线星光、下方主体和系统栏。
        sides = np.concatenate([frame[165:785,5:181],frame[165:785,630:715]],axis=1)
        sides = cv.resize(sides,(40,90),interpolation=cv.INTER_AREA).astype('f')
        motion = 0. if prev is None else np.mean(abs(sides-prev))
        prev = sides
        rows.append([t,f,x,y,size,motion])
    read.release()
    return np.asarray(rows)

def track(rows):
    if rows.ndim != 2 or len(rows) == 0:
        raise AssertionError('未录到俯冲。请核对高空首帧的起点秒数')
    window = rows[(rows[:,1] >= 165) & (rows[:,1] <= 227)]
    assert len(window) >= 24 and window[:,4].min() > 9, '俯冲实录太短或星核失踪'
    y = window[:,3]
    return window, (np.maximum.accumulate(y)-y).max()


def check_original(rows, master):
    """V13 直读原片白热星核。只比时间戳，不给实录逐帧寻找最佳匹配。"""
    run, rise = track(rows)
    ref, expected = track(master)
    assert 510 < expected < 555, '参照片不是有 1 秒湖心停留的 V12 原片'
    frame = run[:,1]
    assert frame[0] < 168 and frame[-1] > 224, '没有完整覆盖追星窗'
    dt = np.diff(frame)
    assert np.all((dt > 0) & (dt < 3.5)), '俯冲采样缺口过大，请检查实录或应用停顿'
    xyz = np.column_stack([np.interp(frame, master[:,1], master[:,i]) for i in (2,3,4)])
    delta = np.linalg.norm(xyz[:,:2] - run[:,2:4], axis=1)
    width = np.median(abs(run[:,4]/xyz[:,2]-1))
    # 原片 F186→187 约 19.6/255。实录可能 30Hz 或跳过一拍，同时报告未归一的峰值。
    peak = (run[1:,5]/np.maximum(dt,1)).max()
    print('V12/实录回提 %.1f/%.1f px；同时间星心偏差中位/P95 %.1f/%.1f px；半径相对偏差中位 %.1f%%' %
          (expected,rise,np.median(delta),np.percentile(delta,95),width*100))
    print('侧景峰值（每设计帧） %.2f / 255，最大采样间隔 %.2f 帧' % (peak, dt.max()))
    assert abs(rise-expected)<24, '丢失原片的追星回提或星核发生跳变'
    assert np.median(delta)<12 and np.percentile(delta,95)<40, '星核不在原片节拍内'
    assert width<.15, '白热核尺寸偏离原片'
    assert peak<20, '侧景每拍变化过大，请检查遮挡和采集掉帧'


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('capture')
    p.add_argument('start',type=float,help='演出在录屏中的统一起点（秒）')
    p.add_argument('csv',nargs='?',help='可选：逐样本数据')
    p.add_argument('--v12',metavar='MASTER',help='V13 使用原片 breakfast-plunge.mp4 对照；省略则沿用 V12.5 追拍约束')
    args=p.parse_args()
    rows = measure(args.capture,args.start)
    window,rebound=track(rows)
    print('t,frame,x,y,white radius,side change')
    for row in rows[::5]:
        print(' '.join('%.1f'%t for t in row))
    print('largest changes')
    for row in rows[np.argsort(-rows[:,5])[:6]]:
        print(' '.join('%.1f'%t for t in row))
    print('peak overshoot: %.1f px; peak side change: %.2f / 255' % (rebound,window[:,5].max()))
    if args.csv:
        np.savetxt(args.csv,rows,delimiter=',',fmt='%.3f',header='seconds,frame,x,y,radius,sideDelta')
    if args.v12:
        check_original(rows,measure(args.v12,0.))
    else:
        assert rebound < 144, '星核提前回弹超过屏高的 9%'
        assert window[:,5].max() < 20, '侧景单帧发生大面积闪变，请检查遮挡和采集掉帧'
