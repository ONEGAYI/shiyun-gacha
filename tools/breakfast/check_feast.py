"""验收签墙的两端构图及中间俯角。可选输出手机用于对齐投影的外接框。"""
import argparse
import csv
from pathlib import Path

import numpy as np

# V19 的旧签墙按当年的键取景，不跟随手机基础包扩充。
SHEET = (
    "tea_egg", "soy_milk", "shaomai", "huajuan", "har_gow", "lava_bun",
    "soy_cruller", "scallion_pie", "jianbing", "roujiamo", "hot_noodles", "wontons",
    "congee", "hulatang", "rice_roll", "sandwich", "corn_yam", "yogurt", "buns", "custard",
)


def sweep():
    """相邻视角只差两度；省去双角度直接溶接造成的重影。"""
    return ((i,25+2*i) for i in range(1,6))


def check_file(path):
    from PIL import Image
    with Image.open(path) as image:
        if image.mode != 'RGBA' or image.size != (640,512):
            raise ValueError(f'{path} 需要 640×512 RGBA')
        alpha=image.getchannel('A')
        bounds=alpha.getbbox()
        if not bounds:
            raise ValueError(f'{path} 不可为空')
        x,y,r,b=bounds
        if min(x,y,640-r,512-b)<8:
            raise ValueError(f'{path} 器皿不能切边：{bounds}')
        if abs((r+x)-640)>14 or abs((b+y)-512)>14:
            raise ValueError(f'{path} 画面偏心：{bounds}')
        if max((r-x)/640,(b-y)/512)<.84:
            raise ValueError(f'{path} 主体太小：{bounds}')
        rgba=np.array(image)
        inner=rgba[rgba[:,:,3]>245,:3]
        if len(inner)<50000 or np.std(inner)<13:
            raise ValueError(f'{path} 缺少有效造型')
        return bounds,inner.mean()


def write_bounds(path,normal,low):
    # 两个相机独立取图，不能假设文件系统返回的排序一致。右边界和下边界均不计入。
    if not normal or normal.keys()!=low.keys():
        raise ValueError('两个视角的单品列表不一致')
    with path.open('x',encoding='utf-8',newline='') as f:
        rows=csv.writer(f,lineterminator='\n')
        rows.writerow(('slug','left','top','right','bottom','lowLeft','lowTop','lowRight','lowBottom'))
        for slug in sorted(normal):
            rows.writerow((slug,*normal[slug],*low[slug]))


def check(out):
    from PIL import Image
    expected=set(SHEET)
    if len(expected)!=20:
        raise ValueError('V19 签墙需要 20 个独立食器键')
    normal,low={},{}
    for folder,bounds in ((out,normal),(out/'low',low)):
        actual={p.stem for p in folder.glob('*.png')}
        if actual!=expected:
            raise ValueError(f'{folder} 逐盘核对未通过：{sorted(actual^expected)}')
        for slug in sorted(expected):
            box,bright=check_file(folder/f'{slug}.png')
            bounds[slug]=box
            print(slug,box,round(bright,1))
            if folder!=out:
                with Image.open(folder/f'{slug}.png') as a, Image.open(out/f'{slug}.png') as b:
                    if np.array_equal(np.array(a.getchannel('A')),np.array(b.getchannel('A'))):
                        raise ValueError(f'{slug} 低视角没有改变轮廓')

    for index,angle in sweep():
        inside=out/f'tilt{index}'
        if {f.stem for f in inside.glob('*.png')}!=expected:
            raise ValueError(f'{angle} 度清单不完整')
        for slug in expected:
            check_file(inside/f'{slug}.png')
    return normal,low


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    parser.add_argument('--write-bounds',action='store_true')
    args=parser.parse_args()
    boxes=check(args.out)
    if args.write_bounds:
        write_bounds(args.out/'bounds.csv',*boxes)
