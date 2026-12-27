"""食运降临 · 晚餐四支独立片与同步四联。"""
from pathlib import Path
import argparse
import importlib
from functools import lru_cache
import subprocess
import wave

import cv2 as cv
from PIL import Image, ImageDraw, ImageFont
import numpy as np

from stage import ROOT, FPS, COUNT, RATE, assets, sound

CUTS=('sun','paper','shadow','lights')
NAMES=('坠阳拉灯','折夜成席','影先开席','万灯择一')


def render_frames(frame):
    for number in range(COUNT):
        im=frame(number/FPS)
        if im.dtype!=np.uint8 or im.shape!=(1280,720,3):
            raise ValueError(f'F{number}: {im.shape}, {im.dtype}')
        yield im


@lru_cache(maxsize=1)
def labels():
    w,h=1728,132
    canvas=Image.new('RGB',(w,h),'#17171c')
    brush=ImageDraw.Draw(canvas)
    han=ImageFont.truetype('C:/Windows/Fonts/simkai.ttf',44)
    latin=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',23)
    for i,name in enumerate(NAMES):
        x=432*i
        brush.text((x+46,65),f'27.{i+1}',font=latin,anchor='lm',fill='#eda561')
        brush.line([(x+129,49),(x+129,81)],fill='#956549',width=2)
        brush.text((x+164,64),name,anchor='lm',font=han,fill='#fff1ce')
    return cv.cvtColor(np.asarray(canvas),cv.COLOR_RGB2BGR)


def panels(frames):
    if len(frames)!=4 or any(im is None for im in frames):
        raise ValueError('四案须按同一帧号合片')
    result=np.empty((900,1728,3),np.uint8)
    result[:132]=labels()
    for i,im in enumerate(frames):
        dst=result[132:,432*i:432*(i+1)]
        cv.resize(im,(432,768),dst=dst,interpolation=cv.INTER_AREA)
        if i:
            dst[:,:2]=(28,23,23)
    return result


def encode(target,frames,size,wav=None):
    # 逐帧直接交编码器，不落盘百万像素中间帧。
    command=['ffmpeg','-hide_banner','-loglevel','error','-nostdin','-y',
             '-f','rawvideo','-pix_fmt','bgr24','-s',size,'-r',str(FPS),'-i','pipe:0']
    if wav:
        command+=['-i',str(wav),'-c:a','aac','-b:a','192k']
    command+=['-c:v','libx264','-threads','4','-crf','15','-preset','medium',
              '-pix_fmt','yuv420p','-movflags','+faststart',str(target)]
    with subprocess.Popen(command,stdin=subprocess.PIPE) as p:
        try:
            for i,im in enumerate(frames):
                p.stdin.write(im.tobytes())
                if not i%45:
                    print(target.stem,i,flush=True)
        finally:
            p.stdin.close()
        if p.wait()!=0:
            raise RuntimeError(f'编码失败：{target}')


def single(folder,index,root):
    script=importlib.import_module(CUTS[index-1])
    frame=script.build(*assets(root))
    bus=sound(script.foley)
    wav=folder/f'V27.{index}.wav'
    with wave.open(str(wav),'wb') as w:
        w.setparams((2,2,RATE,0,'NONE',''))
        w.writeframes((32767*bus).astype('<i2').tobytes())
    encode(folder/f'V27.{index}.mp4',render_frames(frame),'720x1280',wav)


def together(folder):
    streams=[cv.VideoCapture(str(folder/f'V27.{i}.mp4')) for i in range(1,5)]
    try:
        for _ in range(COUNT):
            yield panels([stream.read()[1] for stream in streams])
    finally:
        for stream in streams:
            stream.release()


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('folder',type=Path)
    parser.add_argument('--root',type=Path,default=ROOT)
    parser.add_argument('--take',type=int,choices=range(1,5))
    parser.add_argument('--compare-only',action='store_true')
    args=parser.parse_args()
    args.folder.mkdir(parents=True,exist_ok=True)
    cv.setNumThreads(1)
    if args.take:
        single(args.folder,args.take,args.root)
        return
    if not args.compare_only:
        for i in range(1,5):
            single(args.folder,i,args.root)
    encode(args.folder/'V27.mp4',together(args.folder),'1728x900')


if __name__=='__main__':
    main()
