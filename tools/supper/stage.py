"""V27 · 四案共用晚餐食器与拟音台。"""
from pathlib import Path
import sys
import cv2 as cv
import numpy as np

BASE=Path(__file__).resolve().parent
sys.path.insert(0,str(BASE.parent/'lunch'))
from foley import _Mix, RATE

ROOT=Path('D:/CODE/Project/_Artifacts/shiyun-gacha/v27/art')
FPS=30
COUNT=270


def assets(root=ROOT):
    """图集两格按外沿左右极值及瓷器底足对位。返回两幅直通 alpha 的精灵。"""
    def load(name):
        return cv.imdecode(np.fromfile(root/name,np.uint8),cv.IMREAD_UNCHANGED)
    table=cv.resize(load('room.png')[:,:,:3],(720,1280),interpolation=cv.INTER_AREA)
    sheet=load('bowls.png')
    if sheet.shape!=(1402,1122,4):
        raise ValueError('需要带透明通道的原始上下双格碗图集')
    bowls=[]
    for patch,rect in zip(np.split(sheet,2),((34,108,1054,510),(32,61,1057,545))):
        x,y,w,h=rect
        # 下缘对齐。饭面略高于碗口，两个状态保持碗身高度一致。
        target=np.zeros((460,640,4),np.uint8)
        thumb=cv.resize(patch[y:y+h,x:x+w],(570,round(570*h/w)),interpolation=cv.INTER_AREA)
        target[421-len(thumb):421,35:605]=thumb
        bowls.append(target)
    for im in (table,*bowls):
        im.flags.writeable=False
    return table,*bowls


def sound(foley):
    m=_Mix(COUNT/FPS,27)
    foley(m)
    peak=np.abs(m.bus).max()
    if not np.isfinite(peak) or peak==0:
        raise ValueError('未产生有效拟音')
    m.bus[:720]*=np.linspace(0,1,720)[:,None]
    m.bus[-2880:]*=np.linspace(1,0,2880)[:,None]
    return m.bus*(.76/peak)
