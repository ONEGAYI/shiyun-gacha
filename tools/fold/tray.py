"""把 V30.4 红烧肉饭做成单独可选的手机食器，不包含摄影、纸匣或蒸汽。

blender -b --factory-startup --disable-autoexec -noaudio -t 8 --python-exit-code 1 \
    -P tools/fold/tray.py -- <输出目录>
"""
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Color

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.breakfast import tray_mesh
from tools.fold import braise


UV = '手机'
WIDTH, HEIGHT = 1280, 640
PAD = 18  # 最后一级 mip 用到 16px，另留 2px 给减面时的 UV 插值偏移


def solids():
    root = braise.empty('食器')
    braise.porcelain(root)
    cuts = braise.pork(root)
    braise.rice(root, [piece.location[:2] for piece in cuts])
    braise.bok_choy(root)
    braise.scallions(root, cuts)
    bowl = next(o for o in root.children if o.name == 'Kitchen.双弦饭碗')
    return root.children, bowl, cuts


def array(items, field, width, dtype=np.float32):
    values = np.empty((len(items), width), dtype)
    items.foreach_get(field, values.ravel())
    return values


def unwrap(mesh, x, y, w, h):
    # braise 的碗和肉都是 turn 车出的：从底心向上走一圈圈的剖面。
    # 经线放在每圈最后一面与第一面之间。两极按面单独取 u，杜绝跨图块插值。
    i = array(mesh.loops, 'vertex_index', 1, np.int32).ravel()
    n = np.count_nonzero(i == 0)
    rings = len(mesh.polygons) // n
    counts = array(mesh.polygons, 'loop_total', 1, np.int32).ravel()
    sector = np.repeat(np.arange(len(counts)) % n, counts)
    row, col = np.divmod(i-1, n)
    col[(sector == n-1) & (col == 0)] = n
    u = np.where((i == 0) | (i == len(mesh.vertices)-1), sector+.5, col) / n
    v = (row+1) / rings
    pixels = np.column_stack([x+PAD + u*(w-2*PAD), y+PAD + v*(h-2*PAD)])
    layer = mesh.uv_layers.new(name=UV)
    layer.uv.foreach_set('vector', (pixels / [WIDTH, HEIGHT]).astype(np.float32).ravel())


def atlas(bowl, cuts):
    # 底色和自发光共用同一节点。只取该节点，保留釉下梅梢、收汁和肉皮搭肩。
    # 手机没有夜宴的家灯和自发光，在线性域补偿糖色和釉色，不烘入高光。
    unwrap(bowl.data, 0, 384, WIDTH, HEIGHT-384)
    for k, obj in enumerate(cuts):
        unwrap(obj.data, (k % 4)*320, (k // 4)*192, 320, 192)
    image = bpy.data.images.new('釉下与糖色', WIDTH, HEIGHT, alpha=False)
    gain = {}
    for obj in [bowl, *cuts]:
        obj.select_set(True)
        for m in obj.data.materials:
            gain[m] = 1.30 if obj == bowl else 2.25
    for m, strength in gain.items():
        braise.surface(m).inputs['Emission Strength'].default_value = strength
        nodes = m.node_tree.nodes
        target = nodes.new('ShaderNodeTexImage')
        target.image = image
        nodes.active = target
    bpy.context.view_layer.objects.active = bowl
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 1
    result = bpy.ops.object.bake(type='EMIT', uv_layer=UV, margin=PAD, margin_type='EXTEND')
    if 'FINISHED' not in result:
        raise RuntimeError('食器原色烘焙失败')
    image.pack()
    return image.packed_file.data


def mesh_part(obj):
    mesh = obj.data
    f = array(mesh.loop_triangles, 'vertices', 3, np.int32)
    xyz = array(mesh.vertices, 'co', 3)
    normals = array(mesh.vertices, 'normal', 3)
    # 夜宴摄影表已经包含转碗角度，不再叠加早市镜头的偏航。
    matrix = np.array(obj.matrix_local)
    axes = matrix[[0, 2, 1]] * np.array([1., 1., -1.])[:, None]
    p = (xyz @ axes[:, :3].T + axes[:, 3]) / 18.66
    m = mesh.materials[0]
    rough = braise.surface(m).inputs['Roughness'].default_value
    tint = mesh.color_attributes.get('染色')
    color = (array(tint.data, 'color_srgb', 4)[:, :3] if tint
             else Color(m.diffuse_color[:3]).from_scene_linear_to_srgb())
    # 盛满至碗口的米饭和赤酱不宜随惯性穿过碗壁。五花与上面的葱圈同动。
    moves = obj.name.startswith(('红烧五花', '葱圈', '菜心'))
    v = tray_mesh._rows(p, np.clip(color, 0., 1.), rough, moves)
    v[:, 3:6] = normals @ axes[:, :3].T
    if obj.name == '粒粒':
        # 米粒间的乳色散射削弱硬边，不冲淡浸在酱汁里的糖色。
        milk = np.clip((v[:, 8]-.21)*1.7, 0., 1.)
        v[:, 4] += .52*milk
        v[:, 3:6] /= np.linalg.norm(v[:, 3:6], axis=1, keepdims=True)
    elif obj.name.startswith(('葱圈', '菜心', 'Kitchen.酱汁')):
        v[:, 6:9] = np.minimum(1., v[:, 6:9] * 1.25)
    if obj.name.startswith('红烧五花'):
        # 原材质 Specular IOR 只有 .074。手机用粗糙度压住竖直切面上的窗条反射。
        v[:, 9] = np.where(v[:, 4] < .55, .39, rough)
    if UV in mesh.uv_layers:
        # Blender 按面角存 UV，TR01 按顶点存。拆开接缝，沿用同一个平滑法线。
        ids = array(mesh.loops, 'vertex_index', 1, np.int32)
        uv = array(mesh.uv_layers[UV].uv, 'vector', 2)
        corners, inverse = np.unique(np.column_stack((ids, uv)), axis=0, return_inverse=True)
        f = inverse.ravel()[array(mesh.loop_triangles, 'loops', 3, np.int32)]
        v = v[corners[:, 0].astype(int)]
        v[:, 6:9] = (1., .93, .95) if moves else 1.
        v[:, 12] = corners[:, 1]
        v[:, 13] = 1. - corners[:, 2]  # PNG 顶行在手机上是 v=0
    return v, f


def export(folder):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    objects, bowl, cuts = solids()
    png = atlas(bowl, cuts)
    # 保留足圈、双弦口沿和葱圈的原始剖面；饭团和表层米粒按各自预算建模。
    limits = {'粒粒': 30000, '菜心': 6600, 'Kitchen.米山': 1050, 'Kitchen.酱汁': 2600}
    for obj in objects:
        limit = 1800 if obj.name.startswith('红烧五花') else limits.get(obj.name)
        if limit:
            decimate = obj.modifiers.new('手机网格', 'DECIMATE')
            decimate.ratio = min(1., limit / len(obj.data.loop_triangles))
    graph = bpy.context.evaluated_depsgraph_get()
    vertices, faces = [], []
    offset = 0
    for obj in objects:
        v, f = mesh_part(obj.evaluated_get(graph))
        vertices.append(v)
        faces.append(f + offset)
        offset += len(v)
    v, f = np.concatenate(vertices), np.concatenate(faces)
    if len(v) >= 65536 or len(f) > 75000:
        raise ValueError(f'超出手机食器预算：{len(v)} 点、{len(f)} 面')
    tray_mesh.bake(v, f)
    # 密集白米间有强漫反射，单次近场遮挡会把白饭压成灰；酱汁和菜保留接触影。
    bounce = {'粒粒': .85, 'Kitchen.米山': .83, 'Kitchen.酱汁': .55, '菜心': .35}
    fill = [bounce.get(o.name, .4 if o in cuts else 0.) for o in objects]
    v[:, 10] += (1.-v[:, 10]) * np.repeat(fill, [len(part) for part in vertices])
    data = tray_mesh.pack(v, f, png)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'braise.tray').write_bytes(data)
    print('TRAY braise', len(v), 'vertices', len(f), 'triangles', len(data), 'bytes', flush=True)


if __name__ == '__main__':
    export(Path(sys.argv[sys.argv.index('--') + 1]))
