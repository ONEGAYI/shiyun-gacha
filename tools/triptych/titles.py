"""用本机楷书为两个固定菜名制版。只输出整枚金字印，不分发字体文件。"""
import argparse
import os
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def print_title(name, font):
    # 每个设计像素取四个源像素。描边、压印和高光位置与 PrizeLettering.strike 对齐。
    scale=4
    x0,y0,x1,y1=font.getbbox(name)
    pad=5*scale
    w,h=x1-x0+2*pad,y1-y0+2*pad
    xy=(pad-x0,pad-y0)
    sheet=Image.new("RGBA",(w,h))
    pen=ImageDraw.Draw(sheet)
    edge="#29150f"
    for offset,color,stroke in [(2,"#85400d",True),(0,edge,True),(-1,"#fff4be",False)]:
        pen.text((xy[0],xy[1]+offset*scale), name, fill=color, font=font,
                 stroke_width=6 if stroke else 0,stroke_fill=edge)
    mask=Image.new("L",sheet.size)
    ImageDraw.Draw(mask).text(xy,name,font=font,fill=255)
    stops=[0,.32,.49,.56,.84,1]
    tones=[(255,244,190),(255,221,131),(255,249,236),
           (228,162,74),(255,204,105),(255,244,190)]
    colors=np.stack([np.interp((np.arange(h)-pad)/(h-2*pad),stops,channel)
                     for channel in zip(*tones)],axis=1).astype("uint8")
    gradient=Image.fromarray(colors[:,None,:]).resize((w,h))
    sheet.paste(gradient,(0,0),mask)
    return sheet


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",required=True,type=Path)
    parser.add_argument("--font",default=os.environ.get("SHIYUN_CALLIGRAPHY","simkai.ttf"))
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    font=ImageFont.truetype(args.font,410)
    for take,name in [(2,"鲜肉包"),(3,"水蒸蛋")]:
        ink=print_title(name,font)
        ink.save(args.out/f"title{take}.png")


if __name__=="__main__":
    main()
