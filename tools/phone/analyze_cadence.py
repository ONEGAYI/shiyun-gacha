"""分析晨光版的私有帧号和指定图层的时标。保留时钟边界，不把漏采当丢帧。"""
import argparse
import csv
from io import StringIO
from itertools import pairwise
import json
from math import ceil
from pathlib import Path
from measure import presentation, complete


def inspect_layer(samples, start, end, direct):
    # 每次重播之间有 1.6 秒空挡。直出只有视频帧；留 100 ms 覆盖首帧预载与末帧在途。
    # 窗口还包含进出控制条，不为它扩展起止边界。within 始终按原时钟统计。
    margin=100_000_000 if direct else 0
    seen, joins=set(),set()
    for raw in samples:
        pts=presentation(raw)
        seen.update(t for t in pts if start-margin <= t < end+margin)
        joins.update(pairwise(pts))
    ordered=sorted(seen)
    gaps=[(b-a)/1e6 for a,b in pairwise(ordered)]
    return dict(within=sum(start<=t<end for t in ordered),presents=len(ordered),
                intervals=gaps, times=ordered, breaks=sum(p not in joins for p in pairwise(ordered)))


def source_ids(draws):
    # 冷启动的 F0 准备完成后才启用计时。重播放映的 F0 则能直接看到提交记录。
    ids=[frame for _,frame,_,_,sent in draws if sent]
    return ([0] if ids and ids[0]!=0 else [])+ids


def repeated(body,start,end):
    # 只认有独立窗口序号、且 preDraw 在放映内的读回；相同窗口重复读到不计换帧。
    pairs=holds=inside=valid=0
    examples=[]
    distinct=set()
    prev=None
    for row in csv.DictReader(StringIO(body)):
        f,u,stamp,status=(int(row[k]) for k in ('frame','ui','preDrawNs','status'))
        if status or f<0 or u<1 or not start<=stamp<end:
            prev=None
            continue
        valid+=1
        distinct.add(f)
        if prev and u==prev[1]+1 and stamp>prev[2] and f>=prev[0]:
            pairs+=1
            if f==prev[0]:
                holds+=1
                if 0<f<683:
                    inside+=1
                    if len(examples)<3:
                        examples.append([prev[1],u,f,round((stamp-prev[2])/1e6,3)])
        prev=(f,u,stamp)
    return dict(pairs=pairs,holds=holds,heldInside=inside,valid=valid,unique=len(distinct),examples=examples)


def dist(values):
    if not values:return None
    seq=sorted(values)
    return {name:round(seq[ceil(len(seq)*n)-1],3)
            for name,n in [('p50',.50),('p95',.95),('p99',.99),('max',1)]}


def report(folder):
    read=lambda p:p.read_text(encoding='utf8')
    samples=[read(p) for p in sorted(folder.glob('sf*.txt'))]
    layer=folder/'layer.txt'
    if samples and not layer.exists():raise ValueError('缺少图层标识')
    direct=bool(samples) and 'SurfaceView[' in read(layer)
    for path in sorted(folder.glob('r[1-5].csv')):
        n=int(path.stem[1:])
        body=read(path)
        if not complete(body,n):raise ValueError(path)
        stream=list(csv.reader(StringIO(body)))
        start,end=map(int,stream[0][2:4])
        last=stream[-1]
        def events(tag):
            return [tuple(map(int,r[1:])) for r in stream if r[0]==tag]
        draws=events('draw')
        accepted=source_ids(draws)
        missed=sorted(set(range(684))-set(accepted))
        seconds=(end-start)/1e9
        summary=dict(group=folder.name,run=n,seconds=seconds,sources=len(set(accepted)),
                     missed=missed,ordered=accepted==sorted(set(accepted)),
                     rejected=sum(r[4]!=1 for r in draws),updates=int(last[4]),
                     pssMiB=round(int(last[5])/1024,1),thermal=int(last[6]))
        witness=folder/f'witness-{n}.csv'
        if witness.is_file():
            summary['witness']=repeated(read(witness),start,end)
        if samples:
            l=inspect_layer(samples,start,end,direct)
            gaps=l.pop('intervals')
            times=l.pop('times')
            l.update(type='surface' if direct else 'window',rate=round(l['within']/seconds,4),
                     allMs=dist(gaps),gt25=sum(x>25 for x in gaps))
            if direct and times:
                # 只在数量相等、顺序严格、图层快照连续的轮次关联。检查渲染开始与呈现的延迟。
                lag=[(t-r[3])/1e6 for t,r in zip(times[-len(draws):],draws)]
                aligned=(len(accepted)==len(times) and not l['breaks'] and summary['ordered']
                         and not summary['rejected'] and lag and min(lag)>=0 and max(lag)<100)
                l.update(alignable=bool(aligned),firstGapMs=round(gaps[0],3) if gaps else None,
                         firstMs=round((times[0]-start)/1e6,3),lastMs=round((times[-1]-end)/1e6,3),
                         motionMs=dist(gaps[1:]),motionGt25=sum(x>25 for x in gaps[1:]),
                         longAfter=[i for i,x in enumerate(gaps) if x>25],submitToPresentMs=dist(lag))
            summary['layer']=l
        yield summary


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('batch',nargs='+',type=Path)
    groups=p.parse_args().batch
    for batch in groups:
        if not (batch/'r1.csv').is_file():p.error(f'缺少首轮：{batch}')
    print(json.dumps([s for folder in groups for s in report(folder)],indent=2))
