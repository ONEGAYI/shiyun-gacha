"""Windows 桌面 GL。实测分镜轨道上筷尖、碗口的揭晓顺序及换岸遮挡。"""
import argparse
from pathlib import Path
import sys

import numpy as np


ROOT = Path(__file__).resolve().parents[2]


class Flight:
    """直接读导出轨道；不借用制片脚本再造另一套机位。"""
    def __init__(self, path, stride):
        self.rows = np.fromfile(path, '<f4').reshape(-1, stride)

    def shot(self, n):
        row = self.rows[n]
        self.eye = row[:3]
        return dict(r=row[3:6], up=row[6:9], f=-row[9:12], pixels=row[12],
                    x=row[16], y=row[17], travel=row[31], eye=row[32:35],
                    star=row[35:38], depth=row[38])

    def studio(self, eye):
        return self.eye

    def rim(self, n, fog):
        angle = np.arange(48) * (np.pi/24)
        world = np.stack([-.55*np.sin(angle)-1.55, np.full(48, .48),
                          .55*np.cos(angle)-1.07], axis=1)
        return self.opacity(n, world, fog)

    def opacity(self, n, world, fog):
        row = self.rows[n]
        camera = (world - row[:3]) @ row[3:12].reshape(3, 3).T
        pixels = [360, 800] + camera[:, :2] * [-1, 1] * row[12] / camera[:, 2:]
        x, y = (pixels/8).astype(int).T
        visible = (x>=0) & (x<fog.shape[1]) & (y>=0) & (y<fog.shape[0])
        assert visible.any(), f'n{n}: 采样点完全出画'
        return fog[y[visible], x[visible]].mean()


def setup(root, stage, materials, flight):
    sys.path.insert(0, str(root/'tools/art/heaven'))
    import probe
    probe.sky = flight
    probe.SHADER = materials/'heaven.glsl'
    original = probe.shader_source

    def source(shore, legacy):
        base, main = original(shore, legacy).split('void main(){')
        base = base.replace('#version 330', '#version 330\n#define ISLAND_BOARD 1.')
        estuary = (materials/'estuary.glsl').read_text(encoding='utf8').replace(
            '#include "dawn.glsl"', (root/'app/src/main/materials/dawn.glsl').read_text(encoding='utf8'))
        # 在两根筷子前端各取 0.16 个场景单位，沿筷缝法线扫过，用红蓝差辨别朱漆。
        return base + estuary + 'void main(){' + main.rsplit('}', 1)[0] + """
            if(clockTime.y==4.) {
                vec2 q=uv.x<.5 ? vec2(-.36,1.125) : vec2(-.215,1.185);
                vec2 axis=normalize(vec2(-1.035,1.98));
                q+=axis*(.16*uv.y)+vec2(axis.y,-axis.x)*.03*(fract(uv.x*2.)-.5);
                vec3 d=normalize(vec3(q.x,0.,q.y)-materialParams.eye);
                result=vec4(varnish13(q,d,clockTime,-1.),1.);
            }
            if(clockTime.y==5.) {
                vec2 p=(uv-.5)*vec2(720.,-1600.)/materialParams.airEye.w;
                vec3 d=normalize(materialParams.airFront+p.x*materialParams.airRight+p.y*materialParams.airUp);
                vec3 foot=materialParams.eye+d*materialParams.eye.y/max(.013,-d.y);
                vec2 a=abs(foot.xz-vec2(-.74,.14))-vec2(3.26,3.53)+.53;
                float edge=length(max(a,vec2(0.)))+min(max(a.x,a.y),0.)-.53;
                result.r=step(-.5,edge);
            }
        }
        """

    probe.shader_source = source
    return probe.setup_gl(stage, materials/'shore.glsl', False)


def check(draw, flight, quality):
    rim = [flight.rim(n, draw(n, quality)[:, :, 3]) for n in (164, 165, 177, 181, 186)]
    red = [draw(n, quality, 4)[:, :, [0, 2]].mean((0, 1)) for n in (140, 165, 174, 181)]
    contrast = np.subtract(*np.array(red).T)
    print('quality', quality, 'bowl fog', np.round(rim, 3), 'tips R-B', contrast.round(3))
    assert max(contrast[:3]) < 0 and contrast[-1] > .16, '湖心保持冷色，俯冲才露出红漆筷尖'
    assert min(rim[:3]) > .96 and rim[-1] < .60, '碗口须在入场及筷尖出雾时隐蔽，随后可辨'
    assert rim[3] > .72, '筷尖先于碗口露出'
    # 首剪在两个采样拍之间二次遮掉碗和提梁；逐拍看实际合成雾，不只看风卷消光。
    lid = np.array([[x, 1.21, z] for x in (-.19, 0., .19) for z in (-.09, .09)])
    cover, bowl = [], []
    for n in range(150, 198):
        fog = draw(n, quality)[:, :, 3]
        cover.append(flight.opacity(n, lid, fog))
        if n >= 185:
            bowl.append(flight.rim(n, fog))
    print('peak lid / bowl opacity', np.round([max(cover), max(bowl)], 3))
    assert max(cover) < .45, '提梁从湖心到入巷应一直读得清'
    assert max(bowl) < .55, '碗口不能被第二阵雾吞没'
    sweep = np.stack([draw(n, quality, 3) for n in range(165, 203)])
    street, outside, _, fog = sweep.transpose(3, 0, 1, 2)
    print('peak bank opacity', round(float(fog.mean((1, 2)).max()), 4))
    assert not street[0].any() and street[-1].all()
    assert not fog[-1].any() and fog.mean((1, 2)).max() < .74
    # 风卷给碗口、笼顶让路后，实际合成雾也必须挡住桌沿和街巷换边。
    final = np.stack([draw(n, quality, 5) for n in range(165, 203)])
    edge, air = final[:, :, :, 0], final[:, :, :, 3]
    for step, limit in ((1, .90), (2, .75)):
        change = ((street[step:] != street[:-step]) &
                  (outside[:-step] > .5) & (outside[step:] > .5))
        opacity = np.minimum(fog[step:], fog[:-step])[change]
        q = np.percentile(opacity, [1, 50])
        print('step', step, 'samples', opacity.size, 'coverage', q.round(4))
        assert q[0] > limit, '换岸边界漏出'
        seam = change & (np.maximum(edge[step:], edge[:-step]) > .5)
        cover = np.minimum(air[step:], air[:-step])[seam]
        print('table edge p01', round(float(np.percentile(cover, 1)), 4))
        assert np.percentile(cover, 1) > limit, '碗口热流露出了桌沿'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT, help='含探针和共用材质的工程根')
    parser.add_argument('--stage', type=Path, default=ROOT/'app/build/generated/shiyun/assets/stage')
    parser.add_argument('--rail', type=Path, help='分镜 285×47 轨道；默认用原版轨道校准')
    args = parser.parse_args()
    flight = Flight(args.rail or args.stage/'rail.bin', 47 if args.rail else 40)
    draw = setup(args.root, args.stage, ROOT/'app/src/main/materials', flight)
    for quality in (0., .5, 1.):
        check(draw, flight, quality)
    print('PASS')
