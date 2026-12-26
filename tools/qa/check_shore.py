"""在同一段着色器中检查湖面换岸。Windows 下在已生成舞台的项目根运行。"""
from pathlib import Path
import sys

import numpy as np

ART = Path(__file__).resolve().parents[1] / 'art'
sys.path[:0] = [str(ART / 'heaven'), str(ART / 'motion')]
import probe
import sky


def bowl(draw, n, quality):
    # 在真实碗口的左半沿、右半沿和中心采样。F164 前不是摆着两件漂浮器皿。
    camera = sky.shot(n)
    ring = np.linspace(0, 2*np.pi, 25, endpoint=False)
    xyz = np.stack([-1.55+.48*np.sin(ring), np.full_like(ring,.47), -1.07+.48*np.cos(ring)],1)
    x,y = np.floor(sky.project(camera,sky.world(xyz))/8).astype(int).T
    return draw(n,quality)[y,x,3].mean()


def check(draw, quality):
    rim = [bowl(draw,n,quality) for n in (148,164,165,177,181)]
    print("quality",quality,"bowl steam",np.round(rim,3))
    # 换边位置不能只在精致档、刚好采到某一格时才被遮住。
    sweep = np.stack([draw(n,quality,3) for n in range(165,203)])
    street, outside, _, fog = sweep.transpose(3,0,1,2)
    assert not street[0].any() and street[-1].all()
    assert not fog[-1].any() and fog.mean((1,2)).max()<.74
    cover=[]
    for step in (1,2):
        changed = (street[step:] != street[:-step]) & (outside[:-step]>.5) & (outside[step:]>.5)
        opaque = np.minimum(fog[step:],fog[:-step])[changed]
        q = np.percentile(opaque,[1,50])
        print('step',step,'samples',len(opaque),'coverage',q.round(4))
        coverage = float(q[0])
        cover.append(coverage)
    assert min(rim[:3])>.96, "青花碗应在实雾遮住时入场"
    assert rim[-1]<.60, "桌沿换边前应透出一部分青花碗"
    assert cover[0]>.90 and cover[1]>.75, cover


if __name__ == '__main__':
    probe.sky = sky
    draw = probe.setup_gl(probe.ATLAS.parent,probe.SHADER.with_name('shore.glsl'),False)
    for quality in (0., .5, 1.):
        check(draw,quality)
    print('PASS')
