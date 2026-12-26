"""由 Blender 读取 V12 原动作及网格；场景只读，不执行内嵌脚本。"""
import os
from pathlib import Path
import bpy
import sys
import numpy as np

BUILD = Path(__file__).resolve().parents[3] / 'app/build'
work = Path(os.environ.get('SHIYUN_WORK', BUILD / 'tmp/shiyun/bamboo')) / 'players'
stage = Path(os.environ.get('SHIYUN_STAGE', BUILD / 'generated/shiyun/assets/stage')) / 'acting'
stage.mkdir(parents=True, exist_ok=True)
scene = bpy.context.scene
assert scene.name.startswith("12 ·") and scene.frame_end == 471
# 摄影机局部仍然是右、上、后；道具局部本来就是 Y 朝上。
C = np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0], [0, 0, 0, 1]], float)


def pose(obj):
    return C @ np.array(obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world)


def actor(name):
    return pose(scene.objects[name])


def sample(profile):
    scene.frame_set(196)
    rest = np.linalg.inv(actor("笼盖"))
    lead, seq = [], []
    # 隐藏时用邻近可见帧的姿势，避免显隐边界插值到零缩放。
    scene.frame_set(378)
    plate, egg = actor("白瓷碟"), actor("蛋")
    token = fortune(egg, profile)
    for n in range(87, 472):
        scene.frame_set(n)
        shell = actor("蒸笼")
        cover = actor("笼盖")
        assert (np.linalg.det(cover) > .5) == (n <= 374)
        if n <= 374:
            lid = cover @ rest
        if n < 240:
            lead.append(np.r_[shell.T.ravel(), lid.T.ravel()])
            continue
        cam = scene.camera
        view = pose(cam)
        assert cam.data.sensor_fit == "VERTICAL" and cam.data.shift_x == cam.data.shift_y == 0
        camera = np.r_[view[:3, 3], view[:3, :3].T.ravel(), cam.data.lens * 1600 / cam.data.sensor_height]
        assert (np.linalg.det(actor("蛋")) > .5) == (n >= 378)
        if n >= 378:
            plate, egg = actor("白瓷碟"), actor("蛋")
            token = fortune(egg, profile)
        seq.append(np.r_[camera, shell.T.ravel(), lid.T.ravel(), plate.T.ravel(), egg.T.ravel(), token.T.ravel()])
    for name, frames in (("lead", lead), ("acting", seq)):
        data = np.asarray(frames, dtype="<f4")
        data.tofile(stage / (name + ".bin"))
        print(name, data.shape, data.nbytes)


def fortune(egg, profile):
    # 同步蛋的起跳和回弹，绕签面的小摆幅随原演员的滚动变化。
    roll = np.arctan2(egg[1, 1], -egg[1, 0])
    a = -.17 + .30*(roll - .157)
    b = .23 - .12*(roll - .157)
    c = -.36
    x, y, z = np.cos((a, b, c))
    u, v, w = np.sin((a, b, c))
    m = np.eye(4)
    m[:3, :3] = (np.array([[y, 0, v], [0, 1, 0], [-v, 0, y]]) @
                  np.array([[1, 0, 0], [0, z, -w], [0, w, z]]) @
                  np.array([[x, -u, 0], [u, x, 0], [0, 0, 1]]))
    m[:3, 3] = egg[:3, 3]
    # 按各自轮廓计算支撑高度，将蛋底与瓷碟的间距移交给金签。
    floor = np.min(profile[:, 0] * egg[1, 1] - profile[:, 1] * np.hypot(egg[1, 0], egg[1, 2]))
    support = max(.26*x + .066*abs(u), .221*x + .105*abs(u))
    m[1, 3] += floor + support*z + .021*abs(w)
    return m


def geometry(profile):
    work.mkdir(parents=True, exist_ok=True)
    scene.frame_set(196)
    parts = {}
    for o in bpy.data.collections["01 · 竹笼与早餐"].objects:
        if o.type != "MESH":
            continue
        weave = o.name.startswith("交错竹篾")
        tray = o.name.startswith(("竹屉", "屉面竹条"))
        if not (tray or weave or o.name.startswith(("竹销", "盖底横撑"))):
            continue
        m = pose(o)
        xyz = np.asarray([v.co[:] for v in o.data.vertices]) @ m[:3, :3].T + m[:3, 3]
        f = np.asarray([t.vertices[:] for t in o.data.loop_triangles])
        if weave:
            normals = np.asarray([t.normal[:] for t in o.data.loop_triangles]) @ m[:3, :3].T
            f = f[normals[:, 1] < -.5]
        parts.setdefault("tray" if tray else "weave", []).append(xyz[f])
    np.savez(work / "local.npz", profile=profile, **{k: np.vstack(v) for k, v in parts.items()})
    print("meshes", [(k, np.vstack(v).shape) for k, v in parts.items()], "egg profile", len(profile))


def meridian():
    scene.frame_set(471)
    ob = scene.objects["蛋"].data
    egg = np.asarray([v.co[:] for v in ob.vertices])
    # 提取原旋转体经线，半径随高度不对称。
    profile = np.unique(np.round(np.c_[egg[:, 1], np.hypot(egg[:, 0], egg[:, 2])], 6), axis=0)
    profile = profile[np.unique(profile[:, 0], return_index=True)[1]]
    return profile


profile = meridian()
if "--geometry" in sys.argv:
    geometry(profile)
sample(profile)
