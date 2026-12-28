"""原画的三种用法：01 裁桥塔、02 取素纸、03 裁山带。只给实际剪片铺 UV。"""
from pathlib import Path

import bpy
import numpy as np

from tools.fold.clay import Carving, material


ART = Path(__file__).resolve().parents[2] / 'art' / 'fold'


def original(name):
    image = bpy.data.images.load(str(ART / name))
    image.pack()
    return image


def fibre(source):
    """用 02 近翼的空白处取纤维。滤掉画中原有的照度，保留纸丝偏暖的颜色。"""
    w, h = source.size
    data = np.empty(w*h*4, np.float32)
    source.pixels.foreach_get(data)
    swatch = data.reshape(h, w, 4)[h-1400:h-1200, 210:810, :3]
    # 41 像素宽的局部平均；原画中既有细短的纸毛，也有通长亮丝。
    sums = np.pad(swatch, ((21, 20), (21, 20), (0, 0)), 'reflect').cumsum(0).cumsum(1)
    mean = (sums[41:,41:] + sums[:-41,:-41] - sums[41:,:-41] - sums[:-41,41:]) / 41**2
    relief = swatch - mean
    # 两张交叉错开的湿纸。每隔一行镜像接缝，错开接缝以免形成规律的对花。
    tile = np.concatenate((relief, relief[:, ::-1]), axis=1)
    tile = np.tile(np.concatenate((tile, tile[::-1])), (3,1,1))
    rows = np.arange(len(tile))
    shift = np.rint(46*np.sin(rows*np.pi/300)).astype(int)
    cross = tile[(rows[:,None]+134)%1200, (rows[None,:]+shift[:,None]+381)%1200]
    tile += .61 * cross.transpose(1,0,2)
    pixels = np.ones((1200,1200,4), np.float32)
    pixels[:,:,:3] = np.clip(.5 + 4.1*tile, .13, 1)
    image = bpy.data.images.new('楮纤·02', 1200, 1200, alpha=False)
    image.colorspace_settings.name = 'Non-Color'
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    return image


def paper(name, grain, rgb, *, art=None, glow=0., metal=0., rough=.82):
    """纤维附在局部纸面，明暗由摄影棚重打；金粉和透光层仍有明暗、粗糙和起伏。"""
    m = material(name, rgb, rough)
    nodes = m.node_tree.nodes
    link = m.node_tree.links.new
    bs = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
    bs.inputs['Metallic'].default_value = metal
    bs.inputs['Specular IOR Level'].default_value = .075 + .38*metal

    def node(kind, x, y):
        n = nodes.new('ShaderNode'+kind)
        n.location = (x,y)
        return n

    scale = node('VectorMath', -1040, -140)
    scale.operation = 'SCALE'
    scale.inputs['Scale'].default_value = 1/18.
    link(node('TexCoord', -1260, -140).outputs['Object'], scale.inputs[0])
    texture = node('TexImage', -830, -140)
    texture.image = grain
    link(scale.outputs[0], texture.inputs[0])
    pile = node('Bump', -400, -340)
    pile.inputs['Distance'].default_value = .049
    pile.inputs['Strength'].default_value = .62
    link(texture.outputs[0], pile.inputs['Height'])
    link(pile.outputs['Normal'], bs.inputs['Normal'])

    ink = node('VectorMath', -400, 180)
    ink.operation = 'MULTIPLY'
    if art is None:
        link(texture.outputs[0], ink.inputs[0])
        ink.inputs[1].default_value = [2*v for v in rgb]
    else:
        local = node('TexImage', -830, 180)
        local.image = art
        local.extension = 'EXTEND'
        link(local.outputs[0], ink.inputs[0])
        ink.inputs[1].default_value = rgb
    link(ink.outputs[0], bs.inputs['Base Color'])
    if glow:
        link(ink.outputs[0], bs.inputs['Emission Color'])
        bs.inputs['Emission Strength'].default_value = glow
        m.cycles.emission_sampling = 'NONE'
    return m


class Inks:
    def __init__(self):
        village, blank, peaks = original('01.png'), original('02.png'), original('03.png')
        grain = fibre(blank)

        def sheet(name, rgb, **opts):
            return paper(name, grain, rgb, **opts)

        self.river = sheet('楮纸·夜河', (.022,.014,.051))
        self.sky = sheet('楮纸·长空', (.028,.014,.048))
        self.indigo = sheet('楮纸·靛背', (.033,.019,.059))
        self.wall = sheet('楮纸·沿壁', (.045,.024,.065), glow=.22)
        self.front = sheet('素笺·02', (.80,.65,.84), art=blank)
        self.lining = sheet('楮纸·裱绫', (.043,.032,.082))
        self.cut = sheet('切口·绛', (.034,.014,.027))
        self.soot = sheet('瓦影', (.009,.004,.013))
        self.smoke = sheet('暮霭', (.087,.036,.084))
        self.bank = sheet('黛墙', (.019,.007,.020))
        self.hills = (sheet('岚紫', (.255,.109,.235)), sheet('绀霞', (.116,.046,.110)),
                      sheet('暮峦', (.069,.026,.069)))
        self.blush = sheet('山口', (.57,.283,.33))
        self.ochre = sheet('纸骨', (.34,.186,.131), metal=.12, rough=.60)
        self.husk = sheet('金丝', (.135,.062,.054), metal=.39, rough=.49)
        self.wire = sheet('描金', (.64,.344,.170), metal=.45, rough=.45, glow=.19)
        self.silver = sheet('碎银', (.63,.47,.46), metal=.42, rough=.41, glow=.15)
        self.cloud = sheet('云母', (.39,.290,.370), metal=.29, rough=.54)
        self.lights = sheet('灯芯', (1.,.38,.058), glow=1.82, rough=.65)
        self.gold = (
            sheet('水纹·砂金', (.78,.317,.067), metal=.45, rough=.32, glow=.45),
            sheet('水纹·流金', (1.,.422,.086), metal=.42, rough=.34, glow=.96),
            sheet('水纹·沉金', (.48,.166,.035), metal=.63, rough=.36, glow=.22),
        )
        self.arch = sheet('拱桥·01', (.73,.64,.73), art=village)
        self.window = sheet('绢灯·01', (1.,.60,.26), art=village, glow=2.03)
        self.band = sheet('披霞·03', (.64,.61,.76), art=peaks)
        self.flank = sheet('笺山·03', (1.18,.92,1.12), art=peaks, glow=.56)


class Cut(Carving):
    """一片一刀；彩印只在纸面，两侧保留厚度和切口本色。"""
    def __init__(self):
        super().__init__()
        self.uv = {}

    def stamp(self, m, xy, z, depth, *, edge=None, print_xy=None):
        start = len(self.points)
        super().stamp(m, xy, z, depth)
        if edge is not None:
            if edge not in self.materials:
                self.materials.append(edge)
            self.ids[-len(xy):] = [self.materials.index(edge)] * len(xy)
        if print_xy is not None:
            if self.points[start][:2] != tuple(xy[0]):
                print_xy = print_xy[::-1]
            for j, (u,v) in enumerate(print_xy):
                self.uv[start+j] = self.uv[start+j+len(xy)] = (u/941, 1-v/1672)

    def build(self, name, parent=None, bevel=0.):
        o = super().build(name, parent, bevel)
        if self.uv:
            mesh = o.data
            ids = np.empty(len(mesh.loops), np.int32)
            mesh.loops.foreach_get('vertex_index', ids)
            coords = np.zeros((len(self.points), 2), np.float32)
            coords[list(self.uv)] = list(self.uv.values())
            mesh.uv_layers.new(name='局部套印').data.foreach_set('uv', coords[ids].ravel())
        return o
