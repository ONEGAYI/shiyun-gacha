"""把灰模和少量现场拟音合在一起，不叠音乐、不依赖原片。"""
from pathlib import Path
import subprocess
import sys
import wave
import numpy as np
from motion import COUNT, FPS, PECK

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'lunch'))
from foley import _Mix, RATE, TIP, BODY, KNOCK, EDGE, RUB, SLIP


def foley():
    m=_Mix(COUNT/FPS,24)
    m.air(0,9,-33,(140,630),(-.25,.21),.28,3)
    for t in (.28,.49,.68,3.39,3.58,3.93,4.12,6.44,6.64):
        m.air(t,.19,-20,(132,1380),(-.2,.15),.28,25)
    m.cut(BODY,.82,-14,.92)
    for t,level in zip(PECK,(-12,-14,-9)):
        m.cut(TIP,t,level,1.35,.15)
    m.cut(RUB,2.79,-19,.75,-.23)
    m.cut(KNOCK,2.86,-10,1.26,-.29)
    m.cut(SLIP,3.32,-15,1.02)
    m.cut(EDGE,3.54,-13,1.22)
    m.cut(SLIP,4.31,-17,.73)
    m.air(4.31,.48,-19,(106,1436),(.18,-.15),.38)
    m.air(4.73,2.62,-15,(84,770),(.16,-.3),.43,5)
    m.cut(RUB,5.54,-22,.49,.39)
    m.air(5.72,.78,-12,(190,1750),(-.71,.38),.51,21)
    m.air(5.89,.49,-19,(1500,7200),(-.45,.72),.46,27)
    m.cut(BODY,6.80,-17,1.2,-.34)
    m.air(6.58,2.42,-32,(370,2400),.2,.42,9)
    return m.bus*(.78/np.abs(m.bus).max())


def check_frames(path):
    for n in range(COUNT):
        image=path/f'{n:04d}.png'
        if not image.is_file():
            raise FileNotFoundError(image)


def encode(path):
    check_frames(path)
    with wave.open(str(path/'wind.wav'),'wb') as stream:
        stream.setparams((2,2,RATE,0,'NONE',''))
        stream.writeframes((foley()*32767).astype('<i2').tobytes())
    subprocess.run(['ffmpeg','-nostdin','-v','warning','-y','-framerate',str(FPS),
                    '-i','%04d.png','-i','wind.wav','-t',str(COUNT/FPS),
                    '-c:v','libx264','-pix_fmt','yuv420p','-preset','slow','-crf','15',
                    '-c:a','aac','-b:a','192k','-movflags','+faststart','V24.mp4'],
                   cwd=path,check=True)


if __name__=='__main__':
    encode(Path(sys.argv[1]))
