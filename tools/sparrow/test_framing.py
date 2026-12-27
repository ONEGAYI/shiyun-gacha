"""背景模式：对已烘焙场景的受力段做实际投影，不以腹部中心代替整个轮廓。"""
import numpy as np


def bounds(scene,frame):
    import bpy
    scene.frame_set(frame+1)
    camera=scene.camera
    projection=camera.calc_matrix_camera(bpy.context.evaluated_depsgraph_get(),
                                         x=scene.render.resolution_x,y=scene.render.resolution_y)
    view=projection @ camera.matrix_world.inverted()
    for obj in scene.objects:
        if obj.type!='MESH' or not obj.name.startswith('Bird.'):
            continue
        pts=np.empty(3*len(obj.data.vertices),dtype=np.float32)
        obj.data.vertices.foreach_get('co',pts)
        mat=np.asarray(view @ obj.matrix_world)
        clip=pts.reshape(-1,3) @ mat[:,:3].T+mat[:,3]
        u=.5+.5*clip[:,0]/clip[:,3]
        yield float(u.min()),float(u.max()),obj.name


def check():
    import bpy
    scene=bpy.context.scene
    assert scene.frame_end==270
    samples=[(lo,hi,name,f) for f in range(94,131) for lo,hi,name in bounds(scene,f)]
    worst=max(samples,key=lambda p:p[1])
    left=min(samples,key=lambda p:p[0])
    print('extremes',left,worst)
    assert worst[1]<.975 and left[0]>.025, '滑落、倒挂到脱手前不可截断翅尖或喙'


if __name__=='__main__':
    check()
