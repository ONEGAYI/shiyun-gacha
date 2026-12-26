"""模拟器回读检查：星印下的实拍题字、开笼和三支片食物区别。"""
import argparse
import csv
from pathlib import Path
import os

import numpy as np
from PIL import Image, ImageFont


HERE = Path(__file__).resolve().parent


def frame(cut,n):
    with (HERE / f"take{cut}.csv").open() as f:
        rows=[(int(r["source"]),int(r["frame"])) for r in csv.DictReader(f)]
    for (t,x),(u,y) in zip(rows, rows[1:]):
        if t <= n <= u:
            return round(x+(y-x)*(n-t)/(u-t))
    raise ValueError(n)


def camera(folder, cut, n):
    path = Path(f"{folder}-{cut}") / ("%04d.png" % frame(cut,n))
    with Image.open(path) as img:
        assert img.size == (720,1600)
        return np.array(img.convert('RGB'),dtype=np.float32)


def compare_ink(rgb, font, word):
    # 只取字心，排除投影、星、雾和盘沿；比较实际落款与同一楷书的字形。
    from PIL import ImageDraw
    ink = Image.new("L",(1450,550))
    ImageDraw.Draw(ink).text((5,5),word,fill=255,font=font)
    ink = ink.crop(ink.getbbox())
    band=rgb[260:456,86:634]
    mask=((band[:,:,0]>182)&(band[:,:,1]>147)&(band[:,:,2]<216)).astype(np.uint8)
    ys,xs=np.nonzero(mask)
    assert xs.size > 800, word
    crop=mask[ys.min():ys.max()+1,xs.min():xs.max()+1]
    reference=ink.resize(crop.shape[::-1],Image.Resampling.LANCZOS)
    return np.corrcoef(np.asarray(reference).ravel(),crop.ravel())[0,1]


def check(folder, font):
    checks=[]
    for cut,word in enumerate(("茶叶蛋","鲜肉包","水蒸蛋"),1):
        # 这一刻盖沿已过画心，能看见中心屉面；竹篦露出会留下高频平行直线。
        strip = camera(folder,cut,254)[1035:1071,154:570] @ np.array([.299,.587,.114])
        edges=np.percentile(abs(np.diff(strip,axis=1)),95)
        score=compare_ink(camera(folder,cut,548),font,word)
        print(f"V16.{cut} open slats p95={edges:.2f} / title {word} r={score:.3f}")
        checks.append((cut,edges,score))
    assert all(edges < 5 and score > .75 for _,edges,score in checks),checks


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("take_prefix",type=Path,help="取帧目录共有前缀，如 qa/pass；逐片使用 pass-1 至 pass-3")
    args=parser.parse_args()
    face=ImageFont.truetype(os.environ.get("SHIYUN_CALLIGRAPHY","simkai.ttf"),400)
    check(args.take_prefix,face)
