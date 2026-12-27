"""检查摄影表落到真实 Blender 摄影机后是否仍然对齐。"""
from pathlib import Path
import sys

if __name__=='__main__':
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector
    import bpy
    import lens
    import studio
    s=studio.scene(540,8)
    assert (s.render.resolution_x,s.render.resolution_y)==(540,960)
    assert s.frame_end==300 and s.cycles.device=='GPU'
    actor=studio.traces()
    for n in range(0,300,3):
        t=n/30
        studio.camera(s.camera,t)
        actor(t)
        bpy.context.view_layer.update()
        target=lens.lens(t)[1]
        for d in [(-4,2,-7),(6,-4,-5),(-2,1,5)]:
            p=Vector(target)+Vector(d)
            u,v,_=world_to_camera_view(s,s.camera,p)
            x,y=lens.project(t,p)
            assert abs(u-x)+abs(1-v-y)<.0001,(t,u,v,x,y)
    print('CAMERA OK: 100 poses, 300 control points')
