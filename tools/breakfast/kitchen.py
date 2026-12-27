"""厘米制、Z 朝上的早餐造型工具。只生成几何与材质，不绑定渲染器。"""
from contextlib import contextmanager
from dataclasses import dataclass
from math import cos, sin, tau, pi, copysign, sqrt, isfinite
from random import Random


def _color(c):
    if isinstance(c, str):
        c = bytes.fromhex(c.lstrip("#"))
    if len(c) != 3 or not all(isfinite(x) for x in c):
        raise ValueError(f"无效颜色：{c}")
    return tuple(max(0., min(255., float(x))) for x in c)


def _sub(a,b):
    return tuple(u-v for u,v in zip(a,b))


def _cross(a,b):
    x,y,z = a
    u,v,w = b
    return y*w-z*v, z*u-x*w, x*v-y*u


def _unit(v):
    d = sqrt(sum(x*x for x in v))
    if d < 1e-9:
        raise ValueError("曲线有重叠点或原路折返")
    return tuple(x/d for x in v)


def _transform(offset, rot, scale=(1,1,1)):
    a,b,c = map(cos,rot)
    u,v,w = map(sin,rot)
    if isinstance(scale,(int,float)):
        scale = (scale,)*3

    def place(p):
        x,y,z = [x*k for x,k in zip(p,scale)]
        y,z = y*a-z*u, y*u+z*a
        x,z = x*b+z*v, z*b-x*v
        return (x*c-y*w+offset[0], x*w+y*c+offset[1], z+offset[2])
    return place


@dataclass
class Part:
    name: str
    verts: list
    faces: list
    colors: list
    rough: float
    smooth: bool


class Kitchen:
    def __init__(self):
        self.parts = []
        self._stack = []
        self.rng = Random(182)

    @staticmethod
    def mix(a,b,t):
        t = max(0.,min(1.,t))
        return tuple(x+(y-x)*t for x,y in zip(_color(a),_color(b)))

    @contextmanager
    def place(self, offset=(0,0,0), rot=(0,0,0), scale=(1,1,1)):
        self._stack.append(_transform(offset,rot,scale))
        try:
            yield
        finally:
            self._stack.pop()

    def mesh(self, name, verts, faces, color, rough=.56, smooth=True):
        # 焊接极点与闭合缝，导出时只留下有面积的三角形。
        unique, points, colors, ids, tris = {}, [], [], [], []
        flat = None if callable(color) else _color(color)
        for p in verts:
            if len(p)!=3 or not all(isfinite(x) for x in p):
                raise ValueError(f"{name} 有无效坐标 {p}")
            key = tuple(round(x,7) for x in p)
            if key not in unique:
                unique[key] = len(points)
                colors.append(flat if flat is not None else _color(color(*p)))
                for fn in reversed(self._stack):
                    p = fn(p)
                points.append(tuple(p))
            ids.append(unique[key])
        for face in faces:
            loop = [ids[i] for i in face]
            for i in range(2,len(loop)):
                a,b,c = loop[0],loop[i-1],loop[i]
                if a==b or b==c or c==a:
                    continue
                normal = _cross(_sub(points[b],points[a]),_sub(points[c],points[a]))
                if sum(v*v for v in normal) > 1e-19:
                    tris.append((a,b,c))
        if not tris:
            raise ValueError(f"{name} 没有有效面")
        part = Part(name,points,tris,colors,rough,smooth)
        self.parts.append(part)
        return part

    def grid(self,name,nu,nv,fn,color,wrap_u=True,wrap_v=False,rough=.56,smooth=True):
        cols,rows = nu+int(not wrap_u), nv+int(not wrap_v)
        def idx(i,j):
            return (i%cols)+(j%rows)*cols
        vertices = (fn(i/nu,j/nv) for j in range(rows) for i in range(cols))
        faces = ((idx(i,j),idx(i+1,j),idx(i+1,j+1),idx(i,j+1))
                 for j in range(nv) for i in range(nu))
        return self.mesh(name,vertices,faces,color,rough,smooth)

    def ell(self,name,center,radii,color,seg=20,rings=10,rot=(0,0,0),rough=.56,power=1.):
        transform = _transform(center,rot,radii)
        def curve(x):
            return 0. if abs(x)<1e-12 else copysign(abs(x)**power,x)
        def point(u,v):
            a,b = tau*u, pi*(v-.5)
            r = curve(cos(b))
            return transform((curve(cos(a))*r,curve(sin(a))*r,curve(sin(b))))
        return self.grid(name,seg,rings,point,color,rough=rough)

    def box(self,name,center,size,color,rot=(0,0,0),rough=.56,bevel=0.):
        place = _transform(center,rot)
        half = [s*.5 for s in size]
        r = min(bevel,min(half)*.99)
        if r<=0:
            pts = [place(tuple(h*(1 if i & (1<<j) else -1) for j,h in enumerate(half))) for i in range(8)]
            faces = [(0,2,3,1),(4,5,7,6),(0,1,5,4),(1,3,7,5),(3,2,6,7),(2,0,4,6)]
            return self.mesh(name,pts,faces,color,rough,False)
        # 六面立方映射，角部投回半径 r 的圆弧。
        def coord(i,h):
            return (-h,-h+r,h-r,h)[i]
        vertices, faces = [], []
        for axis in range(3):
            for sign in (-1,1):
                start = len(vertices)
                for j in range(4):
                    for i in range(4):
                        q = [0.]*3
                        q[axis] = half[axis]*sign
                        q[(axis+1)%3] = coord(i,half[(axis+1)%3])
                        q[(axis+2)%3] = coord(j,half[(axis+2)%3])
                        anchor = [max(-h+r,min(h-r,x)) for x,h in zip(q,half)]
                        d = _unit(_sub(q,anchor))
                        vertices.append(place([x+r*v for x,v in zip(anchor,d)]))
                        if i and j:
                            n = start+j*4+i
                            faces.append((n-5,n-4,n,n-1)[::sign])
        return self.mesh(name,vertices,faces,color,rough)

    def tube(self,name,points,radius,color,sides=8,closed=False,rough=.56,caps=True):
        pts = list(points)
        count = len(pts)
        radii = [radius]*count if isinstance(radius,(int,float)) else list(radius)
        if count<2 or len(radii)!=count:
            raise ValueError(f"{name} 路径和半径数目不符")
        # 沿相邻切线平行移动截面，避免弯折处法线突然翻转。
        rings = []
        x_axis = None
        for i,p in enumerate(pts):
            nxt = pts[(i+1)%count] if closed or i<count-1 else p
            prev = pts[i-1] if closed or i else p
            tangent = _unit(_sub(nxt,prev))
            if x_axis is None or abs(sum(a*b for a,b in zip(tangent,x_axis)))>.9999:
                x_axis = (0,0,1) if abs(tangent[2])<.95 else (0,1,0)
            y_axis = _unit(_cross(tangent,x_axis))
            x_axis = _cross(y_axis,tangent)
            rings.append((x_axis,y_axis))
        vertices,faces = [],[]
        for i,(p,r,(ex,ey)) in enumerate(zip(pts,radii,rings)):
            for j in range(sides):
                angle = tau*j/sides
                vertices.append(tuple(x+r*(a*cos(angle)+b*sin(angle)) for x,a,b in zip(p,ex,ey)))
                if i<count-1 or closed:
                    a = i*sides
                    b = ((i+1)%count)*sides
                    q = (j+1)%sides
                    faces.append((a+j,a+q,b+q,b+j))
        if caps and not closed:
            faces.extend([range(sides-1,-1,-1),range((count-1)*sides,count*sides)])
        return self.mesh(name,vertices,faces,color,rough)

    def lathe(self,name,profile,color,seg=64,rough=.56,smooth=True):
        profile = list(profile)
        def point(u,v):
            r,z = profile[round(v*(len(profile)-1))]
            return (r*cos(tau*u),r*sin(tau*u),z)
        return self.grid(name,seg,len(profile)-1,point,color,rough=rough,smooth=smooth)

    def torus(self,name,center,major,minor,color,seg=48,sides=8,rot=(0,0,0),rough=.56):
        place = _transform(center,rot)
        def point(u,v):
            r = major+minor*cos(tau*v)
            return place((r*cos(tau*u),r*sin(tau*u),minor*sin(tau*v)))
        return self.grid(name,seg,sides,point,color,wrap_v=True,rough=rough)

    def _china(self,name,profile):
        def glaze(x,y,z):
            t = (x*x+y*y)**.5
            return self.mix('bfd5ce','fffaf0',.72+.16*cos(2*t)+.13*sin(.84*x+.55*y))
        return self.lathe(name,profile,glaze,seg=64,rough=.245)

    def _band(self,name,a,b,color):
        # 釉下彩是一条贴合剖面的窄色带，不是凸起的金属管。
        self.lathe(name,[a,b],color,seg=64,rough=.29)

    def plate(self,diameter=20):
        r = diameter*.5
        self._china("青釉 · 碟",[(s*r,z) for s,z in [
            (0,-.62),(.36,-.62),(.38,-.76),(.39,-1.15),(.405,-1.2),(.439,-1.2),
            (.45,-1.15),(.46,-.66),(.49,-.54),(.7,-.39),(.82,-.18),
            (.93,.42),(.988,.95),(1,1.14),(.996,1.25),(.982,1.3),(.965,1.24),
            (.93,.93),(.88,.475),(.824,.144),(.78,0),(.66,0),(.5,0),(.3,0),(0,0)]])
        self._band("描金口",(.989*r,1.293),(.977*r,1.315),"b78a51")
        self._band("靛青线",(.935*r,1.009),(.924*r,.896),"31586a")
        self._band("青弦纹",(.904*r,.713),(.9*r,.675),"386b77")

    def bowl(self,diameter=17,depth=6):
        r,d = diameter*.5,depth
        self._china("青釉 · 碗",[(0,-d+.35),(.32*r,-d+.35),(.34*r,-d),(.39*r,-d),
            (.412*r,-d+.37),(.53*r,-.88*d),(.71*r,-.705*d),(.84*r,-.516*d),
            (.94*r,-.278*d),(.985*r,-.071*d),(r,.56),(.994*r,.7),(.977*r,.72),
            (.949*r,.65),(.936*r,.48),(.922*r,0),(.858*r,-.34*d),
            (.719*r,-.573*d),(.53*r,-.74*d),(.36*r,-.824*d),(0,-.828*d)])
        self._band("描金口",(.988*r,.731),(.975*r,.739),"b98949")
        self._band("靛青线",(.937*r,.544),(.931*r,.443),"2d6277")
        self._band("青弦纹",(.93*r,.371),(.928*r,.331),"408393")

    def summary(self):
        axes=list(zip(*(v for part in self.parts for v in part.verts)))
        return dict(vertices=sum(len(p.verts) for p in self.parts),
                    triangles=sum(len(p.faces) for p in self.parts),parts=len(self.parts),
                    min=[min(a) for a in axes],max=[max(a) for a in axes])

    def validate(self):
        info = self.summary()
        if not 0<info["triangles"]<=75000:
            raise ValueError(f"三角形数量不在单份预算内：{info}")
        if max(map(abs,info["min"]+info["max"]))>50:
            raise ValueError(f"尺寸超界：{info}")
        for part in self.parts:
            if not 0<=part.rough<=1 or any(not all(map(isfinite,p)) for p in part.verts):
                raise ValueError(f"{part.name} 有无效值")
        return info
