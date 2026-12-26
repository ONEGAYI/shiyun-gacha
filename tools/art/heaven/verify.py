"""高空积云快速复核。不需 CUDA，也可用 verify.py SOURCE GRAIN [RGBA] 指定对照输入。"""
import argparse
from pathlib import Path
import os
import sys
import numpy as np
import probe

ROOT,ATLAS = probe.ROOT,probe.ATLAS

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, nargs='?', default=ROOT / 'tools/art/motion')
    parser.add_argument('grain', type=Path, nargs='?', default=ATLAS.with_name('grain.rgba'))
    parser.add_argument('rgba', type=Path, nargs='?')
    args = parser.parse_args()
    assert ATLAS.stat().st_size == 1536*1344*4 < 8*1024**2
    field = np.fromfile(ATLAS,'u1').reshape(7,192,8,192,4).transpose(0,2,1,3,4).reshape(56,192,192,4)
    assert np.all(field.std(axis=(0,1,2)) > 10)
    assert np.all(field[...,2] <= field[...,0])   # 孔内只能挖空，不能平白增加云团
    assert field[20:35,...,0].mean() > field[-2:,...,0].mean() + 60
    sys.path.insert(0,str(args.source.resolve()))
    sys.dont_write_bytecode = True
    os.environ["STUDY_TMP"] = os.environ.get('SHIYUN_WORK', str(ROOT / 'app/build/tmp/shiyun/heaven'))
    import sky
    probe.sky = sky
    probe.WIDTH,probe.HEIGHT = 144,320
    draw = probe.setup_gl(ATLAS.parent,probe.SHADER.with_name('shore.glsl'),False,args.grain)
    frames = [4,19,50,71,80,89,92,93,100,102,108,114,120,132,145]
    images = {}

    def exposure(n, quality):
        pose = sky.shot(n)
        head = np.array([pose["x"],pose["y"]])
        axis = sky.project(pose,pose["star"]+sky.AXIS)-head
        x,y = (np.array([head,head+axis*263/np.linalg.norm(axis)])/5).astype(int).T
        return draw(n,quality,True)[y,x,0]

    print("frame   mean rgb       alpha mean/min   contrast   direct core/tail")
    for n in frames:
        px = images[n] = draw(n)
        direct = exposure(n,.5)
        print(n,px[:,:,:3].mean(axis=(0,1)).round(3),
              round(px[:,:,3].mean().item(),3),round(px[:,:,3].min().item(),3),
              round(px[:,:,:3].std().item(),3),direct.round(3))
    if args.rgba:
        (np.vstack([np.hstack([images[n] for n in row]) for row in
             ([4,19,50,71,80],[89,92,102,108,114])])*255).astype('u1').tofile(args.rgba)
    for n,px in images.items():
        assert np.all(px[:,:,:3] <= px[:,:,3:] + .005), n
        if n <= 89:
            assert px[:,:,3].min() >= .98
        if n <= 114:
            assert px[:,:,:3].std() > .075
    assert images[80][:,:,:3].mean() > images[4][:,:,:3].mean() + .23
    assert images[114][:,:,3].min() < .20 and images[114][:,:,3].max() > .85
    # F145 的高空积云退去，但 V13 仍有掠过岸边的残雾。它不能挡住星核。
    assert images[145][:,:18,3].mean() > .05
    assert draw(220).max() == 0
    for q in (0.,.5,1.):
        # V12 的一绺近云掠过头、再掠过尾，钻出后不再掩星。
        a,b = exposure(89,q), exposure(93,q)
        assert a[0]<.4 and a[1]>.75 and b[0]>.75 and b[1]<.4, (q,a,b)
        visibility = min(exposure(n,q)[0] for n in range(115,146))
        assert visibility > .65, (q, visibility)
        # 对照 V12 F114：平均遮光约 71%，上缘和左壁仍不透明，中右部露湖。
        alpha = draw(114,q)[:,:,3]
        print("quality",q,"entry",a,b,"exit visibility",visibility,"F114 alpha",alpha.mean())
        assert .62 < alpha.mean() < .78 and alpha[:64].mean()>.95
        assert alpha[120:260,:38].mean()>.88 and alpha[120:260,85:114].mean()<.32
        assert abs(draw(101.5,q)-draw(101.51,q)).mean() < .02
    print("PASS")
