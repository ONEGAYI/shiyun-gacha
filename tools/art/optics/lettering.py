"""将母版落款的真实网格边界和可见拍转成矢量路径；不栅格化字形与背景。"""
import os
from pathlib import Path
from collections import Counter, defaultdict
from struct import pack
import bpy
from bpy_extras.object_utils import world_to_camera_view

s = bpy.context.scene
BUILD = Path(__file__).resolve().parents[3] / 'app/build'
out = Path(os.environ.get('SHIYUN_STAGE', BUILD / 'generated/shiyun/assets/stage')) / 'lettering.bin'
out.parent.mkdir(parents=True, exist_ok=True)
assert s.name == '12 · 湖心留拍'
titles = [s.objects['星 '+str(i)] for i in range(1,6)] + [s.objects['茶叶蛋']]
marks = {}
for n in range(411,472):
    s.frame_set(n)
    for i,o in enumerate(titles):
        if not o.hide_render:
            marks.setdefault(i,n)
assert list(marks.values()) == [426,432,438,444,450,456]
buf = bytearray()
for i,o in enumerate(titles):
    mesh=o.data
    uses=Counter()
    pairs=[]
    for poly in mesh.polygons:
        v=list(poly.vertices)
        for a,b in zip(v,v[1:]+v[:1]):
            pairs.append((a,b))
            uses[min(a,b),max(a,b)]+=1
    edges=defaultdict(list)
    for a,b in pairs:
        if uses[min(a,b),max(a,b)]==1:
            edges[a].append(b)
    shapes=[]
    while edges:
        start=p=next(iter(edges))
        points=[]
        while True:
            v=world_to_camera_view(s,s.camera,o.matrix_world @ mesh.vertices[p].co)
            points.extend([720*v.x,1600*(1-v.y)])
            q=edges[p].pop()
            if not edges[p]:
                del edges[p]
            p=q
            if p==start:
                break
        assert len(points)>=6
        shapes.append(points)
    buf.extend(pack('<HH',marks[i],len(shapes)))
    for pts in shapes:
        buf.extend(pack('<H',len(pts)//2))
        buf.extend(pack('<%df'%len(pts),*pts))
    print(o.name,marks[i],len(shapes),'paths',sum(len(p)//2 for p in shapes),'vertices')
out.write_bytes(buf)
