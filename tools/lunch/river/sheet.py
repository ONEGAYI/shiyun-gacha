"""将同一比例的三视图、母型截面与制片特写排成器物图录。"""
import argparse
import os
from pathlib import Path
import sys
from functools import lru_cache

import numpy as np
from PIL import Image,ImageDraw,ImageFont
sys.path.insert(1,str(Path(__file__).resolve().parents[2]/'art/porcelain'))
import rice_spoon


PAPER='#f4f1e7'
INK='#153e58'
QUIET='#506b75'
LIGHT='#a3b5b4'
RED='#ad3923'
PPMM=7
SCALE=PPMM/10
FONTS=Path(os.getenv('SHIYUN_FONT_DIR','C:/Windows/Fonts'))


@lru_cache(None)
def font(s,kind):
    file={'song':'STZHONGS.TTF','type':'BASKVILL.TTF','kai':'STKAITI.TTF',
          'sans':'msyh.ttc','regular':'STSONG.TTF'}[kind]
    return ImageFont.truetype(str(FONTS/file),s)


def board(folder):
    length,width,height=np.loadtxt(folder/'size-mm.txt')
    out=Image.new('RGB',(2320,1640),PAPER)
    d=ImageDraw.Draw(out)

    def art(view,x,y):
        with Image.open(folder/(view+'.png')) as im:
            expected={'front':(600,600),'lacquer':(960,1640)}.get(view,(1500,600))
            if im.size!=expected:
                raise ValueError(f'{view} 不是原始正交或制片尺寸：{im.size}')
            if view=='lacquer':
                out.paste(im,(x,y))
                return
            size=tuple(round(l*SCALE) for l in im.size)
            obj=im.convert('RGBA').resize(size,Image.Resampling.LANCZOS)
            out.paste(obj,(round(x-size[0]/2),round(y-size[1]/2)),obj)

    def label(x,y,s,size=30,kind='song',color=INK,anchor='lm'):
        d.text((x,y),s,fill=color,font=font(size,kind),anchor=anchor)

    def line(a,b,c=LIGHT,w=2):
        d.line((a,b),fill=c,width=w)

    def name(n,y,word,x=70):
        label(x,y-27,n,32,'type',RED)
        label(x,y+21,word,32)

    def dim(a,b,span,location,value,vertical=False):
        def point(u,v):
            return (v,u) if vertical else (u,v)
        for p in (a,b):
            line(point(p,span),point(p,location+(10 if vertical else -10)))
            line(point(p-6,location+6),point(p+6,location-6),QUIET,2)
        half=31 if vertical else 40
        mid=(a+b)*.5
        line(point(a,location),point(mid-half,location),QUIET)
        line(point(mid+half,location),point(b,location),QUIET)
        label(*point(mid,location),value,33,'type',INK,'mm')

    # 物件图与标题错开，双线比例尺适合缩小到手机查看。
    label(66,94,'青花瓷汤匙',68)
    label(1292,103,'食运降临   /   午餐器物志',28,'song',QUIET,'rm')
    line((70,168),(1290,168),INK,3)
    for y in (675,1106):
        line((70,y),(1290,y),LIGHT,1)
    art('top',670,440)
    art('profile',670,883)
    art('front',373,1327)
    name('01',440,'俯视')
    name('02',883,'侧视')
    name('03',1327,'端视')
    name('04',1327,'剖面',615)
    dx,dy,dz=np.array([length,width,height])*PPMM/2
    dim(670-dx,670+dx,426,224,f'{length:.0f}')
    dim(440-dy,440+dy,454,1212,f'{width:.1f}',True)
    dim(883-dz,883+dz,1123,1212,f'{height:.1f}',True)
    line((185,883+dz),(1126,883+dz),QUIET,2)
    line((193,1327+dz),(551,1327+dz),QUIET,2)
    line((568,1150),(568,1489),LIGHT,1)

    # 截面直接用建模控制环。截面和三个视图同尺，不能为了排齐单独放大窄柄。
    p=rice_spoon.surface(True)
    centre=(p[:,0,1].min()+p[:,0,1].max())*.5
    for axis,tag,cx,caption in ((0.,'A',891,'匙腹'),(8.,'B',1175,'柄槽')):
        section=p[np.argmin(abs(p[:,0,1]-axis))]
        sx=670+(section[0,1]-centre)*PPMM*10
        rad=section[:,0].max()*PPMM*10
        for sign in (-1,1):
            line((sx,440+sign*(rad+6)),(sx,440+sign*(rad+21)),RED,2)
        label(sx,440+rad+40,tag,23,'type',RED,'mm')
        points=section[:,[0,2]]*(PPMM*10)
        points[:,0]+=cx
        points[:,1]=1320-points[:,1]+(points[:,1].max()+points[:,1].min())/2
        d.polygon(list(map(tuple,points)),fill=INK)
        label(cx-36,1443,tag,27,'type',RED,'mm')
        label(cx+16,1443,caption,26,'song',INK,'mm')
    line((70,1537),(1290,1537),INK,2)
    label(70,1584,'等比正交投影    /    模型尺寸，单位 mm',25,'sans',QUIET)
    for i,ln in enumerate(('0','10','20','30')):
        x=1000+PPMM*10*i
        if i<3:
            d.rectangle((x,1564,x+PPMM*10,1576),fill=INK if i!=1 else PAPER,
                        outline=INK,width=2)
        label(x,1598,ln,23,'type',QUIET,'mm')
    art('lacquer',1360,0)
    for i,ch in enumerate('一匙载舟'):
        label(1460,115+i*62,ch,52,'kai','#fff0cc','mm')
    d.rounded_rectangle((1436,360,1484,409),radius=5,fill=RED)
    label(1460,384,'午',37,'kai','#fff4d6','mm')
    return out


def publish(folder):
    im=board(folder)
    im.save(folder/'V22-青花瓷汤匙三视图.png')
    im.thumbnail((1160,820),Image.Resampling.LANCZOS)
    im.save(folder/'V22-青花瓷汤匙三视图.jpg',quality=91,subsampling=0)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('folder',type=Path)
    publish(ap.parse_args().folder)
