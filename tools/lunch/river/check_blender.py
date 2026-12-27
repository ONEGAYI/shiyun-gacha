"""在 Blender 内检查镜头、托盘、交接和三视图。只搭景，不渲片。"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bmesh
import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import film
import inkboat
import study
import tableau
from motion import SPOON, DISH, FPS, rig, mount, frame_point, delivery


def check_film():
    s, cam = film.configure('CPU', 4, 270, False)
    assert (s.render.resolution_x,s.render.resolution_y)==(270,600)
    assert s.render.fps==60 and cam is s.camera
    for shot, time in [('A',4.3),('B',5.50),('B',6.3),('A',7.6)]:
        view=rig(shot,time)
        film.point(cam, view, time)
        bpy.context.view_layer.update()
        for p in (mount(time,DISH),mount(time,SPOON),view.aim):
            co=world_to_camera_view(s, cam, Vector(p))
            if co.z > .7:
                pixel=np.array([co.x*540,(1-co.y)*1200])
                np.testing.assert_allclose(pixel,frame_point(view,p),atol=.18)
    film.camera_frame(cam,'B',4.31)
    # 近叶在前、远岸在后，焦外弥散圈不能盖掉叶脉。
    eye=rig('B',4.31)
    d=-(eye.basis()[2]@(inkboat.pose(4.31,'B')[0]-eye.eye))
    f=cam.data.lens/1000
    dist=cam.data.dof.focus_distance
    coc=540*(f*f*(dist-d))/(cam.data.dof.aperture_fstop*d*(dist-f)*.036)
    assert coc<2.2,coc
    print('Blender 光轴与摄影表一致')


def check_tableau():
    tableau.clear()
    pan = tableau.table()
    assert len(pan.children)>8, "缺少托盘的实物构件"
    bottom = min((v.co.z for obj in pan.children if obj.type=='MESH'
                  for v in obj.data.vertices if obj.name=='Tray' and obj.location.z==0), default=None)
    assert bottom is not None and abs(bottom)<1e-5, bottom
    assert bpy.data.objects['TeaTable'].location.z < 0.
    for name in ('Vessel', 'Boat'):
        x = bpy.data.objects[name]
        assert x.parent == pan
    for t in (5.2, 5.6, 6.21, 6.85, 7.12, 8.5):
        tableau.set_tray(pan,t)
        bpy.context.view_layer.update()
        for k,p in (('Vessel',DISH),('Boat',SPOON)):
            obj = bpy.data.objects[k]
            np.testing.assert_allclose(tuple(obj.matrix_world.translation),mount(t,p),atol=.0001)
    # 最终展台上要能读全主物和餐具。用真实拼接后的筷尾与金线计算右界。
    for f in range(411,576,3):
        t=f/60
        tableau.set_tray(pan,t)
        bpy.context.view_layer.update()
        camera=rig('A',t)
        left=frame_point(camera,mount(t,SPOON+[-2.25,0,1.7]))[0]
        right=max(frame_point(camera,obj.matrix_world@v.co)[0]
                  for obj in pan.children if obj.name.startswith('Cap') for v in obj.data.vertices)
        if f%30==0:
            print('双侧余量',f,round(left,1),round(540-right,1))
        if f>=510:
            assert left>14 and 540-right>12,(f,left,right)
    print('接触与局部坐标一致')


def check_inkboat(atlas):
    tableau.clear()
    tray=tableau.table()
    boat=inkboat.build(bpy.data.objects['Boat'], atlas)
    # 交接到实拍的快门会读取前一帧。载体只能隐藏，不能从零比例膨胀成叶片。
    boat.animate(257,'B')
    assert boat.leaf.hide_render and boat.leaf.scale[0]>.8
    previous=boat.leaf.location.copy()
    boat.animate(258,'B')
    assert not boat.leaf.hide_render and (boat.leaf.location-previous).length<9
    # 微距不能突然放大叶片，或在落稳时像飞离水面。以叶脉和铺开的叶面实算投影。
    poses=[]
    xyz=np.array([tuple(v.co) for v in boat.leaf.data.vertices])
    for f in range(258,325):
        boat.animate(f,'A')
        v=boat.leaf
        cam=rig('A',f/FPS)
        pos=(xyz*np.array(v.scale)) @ np.array(v.rotation_quaternion.to_matrix()).T
        pos+=np.asarray(v.location)-cam.eye
        eye=pos @ cam.basis().T
        proj=eye[:,:2]*(cam.lens*15/-eye[:,2])[:,None]
        axis=proj[-9]-proj[8]
        size=np.linalg.norm(axis)
        tall=np.ptp(proj @ np.array([-axis[1],axis[0]])/size)
        poses.append((size,tall))
    lengths,heights=np.array(poses).T
    print('A 匙心投影长宽，隔 5 帧',np.round(poses[::5],1))
    assert 80<lengths[0]<87 and lengths.max()<87
    assert heights[:25].max()<30 and np.diff(heights).max()<1.1
    assert lengths[-1]<70 and heights[0]>17
    # 真实空间里叶片不应越过镜头后忽大忽小，也不能盖住观众在窗外已看见的饭碗。
    lengths=[]
    separations=[]
    for i in range(258,384):
        t=i/FPS
        leaf,rot,length=inkboat.pose(t,'B')
        lengths.append(length)
        if 309<=i<=352:
            cam=rig('B',t)
            # 从上方绕向左侧：只要完全让开了左缘，便可以低于碗口。
            rim=np.array([frame_point(cam,mount(t,DISH+[8.7*np.cos(a),8.7*np.sin(a),6.68]))
                          for a in np.arange(0,6.29,.15)])
            centre=frame_point(cam,leaf)
            d=-(cam.basis()[2]@(leaf-cam.eye))
            h=length*cam.lens*540/36/d
            gap=max(rim.min(0)-centre)-.54*h
            separations.append((gap,i))
    print('B 实物叶长区间 cm',min(lengths),max(lengths),'离汤面余量',min(separations))
    assert min(separations)[0]>4
    assert np.ptp(lengths)<.003
    sp=boat.spoon
    bm=bmesh.new()
    bm.from_mesh(sp.data)
    assert all(e.is_manifold for e in bm.edges)
    assert bm.calc_volume(signed=True)>0.
    assert len(bm.faces)>40000
    print('坯体体积 cm3',bm.calc_volume())
    bvh=BVHTree.FromBMesh(bm)
    bm.free()
    # 用真实内壁求交，追踪叶舟入匙过程中所有叶尖。允许 0.05 mm 的数值误差。
    for branch in ('A','B'):
        low=1e4
        for f in range(258 if branch=='A' else 345,440):
            t=f/FPS
            loc,rot,size=inkboat.pose(t,branch)
            inv=Matrix.Rotation(-delivery(t)[1],3,'Z')
            centre=inv @ Vector(loc-mount(t,SPOON))
            turn=inv @ rot.to_matrix() @ Matrix.Diagonal(inkboat.dimensions(branch,t,size))
            min_gap=1e3
            for v in boat.leaf.data.vertices:
                point=centre + turn @ v.co
                hit=bvh.ray_cast((point.x,point.y,10.),(0,0,-1.))[0]
                if hit:
                    min_gap=min(min_gap,point.z-hit.z-.0055*size)
            if min_gap < low:
                low=min_gap
                at=f
        print(branch,'nearest clearance mm',round(low*10,3), at)
        assert low>-.005, (branch,at,low)
    # 光沿釉面展开，采不到画的外缘必须回归真瓷，不可拿最外一行铺向柄端。
    coords=np.array([tuple(item.uv) for item in sp.data.uv_layers['Landscape'].data])
    strength=np.array([item.value for item in sp.data.attributes['InkBorder'].data])
    assert strength[np.logical_or(coords[:,1]<=0,coords[:,1]>=1)].max()<.001
    assert (strength>.5).sum()>800
    # 检查底足、轴向和落叶点
    xyz=np.array([tuple(v.co) for v in sp.data.vertices])
    np.testing.assert_allclose(np.ptp(xyz,axis=0)[:2],(4.5,13.),atol=.02)
    assert abs(xyz[:,2].min())<.0001
    for branch in ('A','B'):
        for t in [4.3,4.9,5.24,5.47,5.62,6.03,6.45,6.90,8.55]:
            i=round(t*FPS)
            t=i/FPS
            tableau.set_tray(tray,t)
            boat.animate(i,branch)
            bpy.context.view_layer.update()
            tip=np.array(boat.leaf.matrix_world.translation)
            x,y=frame_point(rig(branch,t),tip)
            assert -20 < x < 560 and 70 < y < 1198
            if t>6.67:
                assert np.linalg.norm(tip-mount(t,SPOON))<1.2
            if branch=='B' and abs(tip[1]+78)<18:
                assert abs(tip[0])<61 and 4<tip[2]<116


def check_study(atlas):
    scene,cam=film.configure('CPU',4,270,False)
    spoon=study.model(atlas)
    assert all(im.packed_file for im in bpy.data.images if im.type=='IMAGE' and im.source=='FILE')
    p=np.array([tuple(v.co) for v in spoon.data.vertices])
    size=np.ptp(p,axis=0)
    centre=(p.max(0)+p.min(0))/2
    for view,right,up in [('top',1,0),('profile',1,2),('front',0,2)]:
        study.camera(scene,cam,view,centre)
        bpy.context.view_layer.update()
        assert cam.data.type=='ORTHO'
        dims=np.array((scene.render.resolution_x,scene.render.resolution_y))
        def screen(v):
            return np.array(world_to_camera_view(scene,cam,Vector(v))[:2])*dims
        for primary,axis in enumerate((right,up)):
            extent=np.eye(3)[axis]*size[axis]/2
            a,b=screen(centre-extent),screen(centre+extent)
            assert (a>0).all() and (b<dims).all()
            assert abs(a[1-primary]-b[1-primary])<.01
            assert abs(abs(a[primary]-b[primary])-size[axis]*study.PPCM)<.01
            if not primary:
                assert a[0]<b[0]
    study.camera(scene,cam,'lacquer',centre)
    bpy.context.view_layer.update()
    pts=np.array([tuple(world_to_camera_view(scene,cam,Vector(v)))[:2] for v in p[::4]])
    print('实景视图边界',pts.min(0),pts.max(0))
    assert np.all(pts.min(0)>.052) and np.all(pts.max(0)<.948)
    print("正交视图比例一致，纹理已内嵌，长宽高 mm",size[[1,0,2]]*10)


if __name__=='__main__':
    folder=Path(sys.argv[sys.argv.index('--')+1])
    check_film()
    check_tableau()
    check_inkboat(folder)
    check_study(folder)
