"""灰模用料与浅浮雕。每片纸的剪纸层合成一个网格，背面、切口和正面真有高度差。"""
from math import cos, hypot, sin, tau
import bpy

from tools.sparrow.kitchen import _turn as turn, _block as block


def material(name, color, rough=.63, glow=0.):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1.)
    node = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    node.inputs['Base Color'].default_value = m.diffuse_color
    node.inputs['Roughness'].default_value = rough
    if glow:
        node.inputs['Emission Color'].default_value = m.diffuse_color
        node.inputs['Emission Strength'].default_value = glow
        # 只拍见这些微小的亮面；柔光由灯具给，不让数百扇窗口抢走路径采样。
        m.cycles.emission_sampling = 'NONE'
    return m


def empty(name, parent=None):
    o = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(o)
    o.empty_display_size = .65
    o.parent = parent
    return o


def mesh(name, parent, pts, faces, mats):
    data = bpy.data.meshes.new(name)
    data.from_pydata(pts, [], faces)
    for m in mats:
        data.materials.append(m)
    o = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(o)
    o.parent = parent
    return o


def ellipse(x, y, a, b, n=32):
    return [(x+a*cos(i*tau/n), y+b*sin(i*tau/n)) for i in range(n)]


def star(x, y, r):
    return [(x+r*u, y+r*v) for u, v in ((1,0), (.2,.2), (0,1.3), (-.2,.2),
                                        (-1,0), (-.2,-.2), (0,-1.3), (.2,-.2))]


class Carving:
    def __init__(self):
        self.points = []
        self.faces = []
        self.ids = []
        self.materials = []

    def add(self, mat, points, faces):
        if mat not in self.materials:
            self.materials.append(mat)
        start = len(self.points)
        self.points.extend(points)
        self.faces.extend(tuple(start + i for i in face) for face in faces)
        self.ids.extend([self.materials.index(mat)] * len(faces))

    def stamp(self, m, xy, z, depth):
        """从 z 往纸外压，负 depth 刻在纸背。"""
        n = len(xy)
        area = sum(xy[i-1][0]*y - xy[i-1][1]*x for i, (x,y) in enumerate(xy))
        if area < 0:
            xy = xy[::-1]
        pts = [(x,y,h) for h in sorted((z, z+depth)) for x,y in xy]
        faces = [tuple(reversed(range(n))), tuple(range(n, n*2))]
        faces.extend((i-1, i, i+n, i+n-1) for i in range(1, n))
        faces.append((n-1, 0, n, 2*n-1))
        self.add(m, pts, faces)

    def box(self, m, x, y, w, h, z, depth):
        self.stamp(m, [(x,y), (x+w,y), (x+w,y+h), (x,y+h)], z, depth)

    def line(self, m, xy, width, z, depth):
        # 一根连续的压线，无逐段相交的端帽。
        left, right = [], []
        for i, (x, y) in enumerate(xy):
            a, b = xy[max(0, i-1)], xy[min(len(xy)-1, i+1)]
            dx, dy = b[0]-a[0], b[1]-a[1]
            k = width/(2*hypot(dx,dy))
            left.append((x-k*dy, y+k*dx))
            right.append((x+k*dy, y-k*dx))
        self.stamp(m, left + right[::-1], z, depth)

    def build(self, name, parent=None, bevel=0.):
        o = mesh(name, parent, self.points, self.faces, self.materials)
        o.data.polygons.foreach_set('material_index', self.ids)
        if bevel:
            b = o.modifiers.new('纸边', 'BEVEL')
            b.width = bevel
            b.segments = 2
            b.limit_method = 'ANGLE'
        return o
