"""签墙的青漆早餐桌和通用器皿接触声。放映不依赖桌面截图或录屏。"""
from pathlib import Path
import sys
import wave

import numpy as np
from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'art'/'sound'))
import mix as studio


def lacquer(width,height):
    """斜窗金光、手擦木理和细小的漆面起伏；所有坐标按一张桌而非每格计算。"""
    rng=np.random.default_rng(1901)

    def noise(w,h):
        field=rng.uniform(-1,1,(h,w)).astype('f')
        return np.array(Image.fromarray(field).resize((width,height),Image.Resampling.BICUBIC))

    v,u=np.mgrid[0:height,0:width].astype('f')
    x,y=u/width,v/height
    drift=noise(5,9)
    grain=noise(4,470)
    fine=noise(97,1030)
    dust=noise(width,height)
    mottling=sum(noise(i,2*i)*k for i,k in [(6,6),(21,4),(50,3),(111,2)])
    stripes=2.4*np.sin(1830*y+4*noise(3,30)+2*drift+grain)
    stripe=24*y+1.2*np.sin(x*3.8+y*9)+.8*noise(4,6)
    bands=np.sin(stripe+2.8*np.cos(stripe*.3))
    edge=(x-.5)**2*2+(y-.46)**2*2.9
    z=9+7*y-17*edge+mottling+bands*1.8+stripes+grain*4+fine*2.5+dust*3.7
    # 曲面漆层中的窗格反光，中心留给菜名。
    light=x+.72*y+drift*.012+grain*.008
    window=sum(np.exp(-((light-p)/s)**2)*k for p,s,k in
               [(.49,.031,3),(.72,.088,6),(1.08,.17,9),(1.25,.042,13),(1.38,.063,21)])
    streaks=np.maximum(0,grain+noise(15,210)+fine*.8+dust*.6-1.48)**2*19
    reflection=(window+streaks)*(.4+.95*x)*(.9-.36*y)
    rgb=np.stack([13+z*.85+reflection,47+z+reflection*.78,49+z*.92+reflection*.45],axis=-1)
    return Image.fromarray(np.clip(rgb,0,255).astype('uint8'))


def cues():
    """来自项目原有木击和推盘拟音，不含乐音。首个触点靠近开头，拖尾只衬出余重。"""
    source=studio.read('foley')
    rate=studio.RATE
    set_down=np.zeros((round(rate*.44),2))
    lift=np.zeros((round(rate*.27),2))
    studio.cut(set_down,source,1.777,1.924,1.8303,6,-16.9,.58,(87,4300),(.008,.052))
    studio.cut(set_down,source,6.521,6.586,6.5447,6,-23,.43,(69,1100),(.007,.063))
    studio.cut(set_down,source,5.366,5.487,5.366,7,-28,.43,(105,700),(.032,.13))
    studio.cut(lift,source,5.383,5.484,5.383,0,-23,.395,(125,1390),(.036,.102))
    return {'set': set_down[int(.092*rate):], 'lift': lift}


def main(out):
    dest=out/'feast'
    dest.mkdir(parents=True,exist_ok=True)
    lacquer(900,2000).save(dest/'lacquer.jpg',quality=91,subsampling=0)
    for name,a in cues().items():
        with wave.open(str(dest/(name+'.wav')),'wb') as w:
            w.setparams((2,2,studio.RATE,0,'NONE',''))
            w.writeframes(np.rint(32767*a).astype('<i2').tobytes())


if __name__=='__main__':
    main(Path(sys.argv[1]))
