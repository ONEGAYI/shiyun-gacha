"""《早雀打滑》衬纱和迎风宽带。同一片布从窗缝鼓出、擦过镜头、掀到右上。"""
from math import pi, sin, cos

import lens
from lens import step


# 宽带下摆中心 Y（厘米）。帘腹先吃风，风尾过去时下摆向室内回荡；
# 过窗一段同摄影机同向，布仍在镜头前，镜头不从网格中穿过。
HEM = (
    (4.65, 7.6), (5.21, 4.3), (5.53, 2.2), (5.82, -6.3),
    (6.12, -15.7), (6.33, -19), (6.49, -15.8), (6.67, -10.6),
    (6.87, -2.4), (7.03, 5.8), (7.16, 9.6), (7.36, 13.1),
    (7.76, 16), (8.35, 16.5),
)

# 近景下摆 Z。向下俯拍时，等距上提会在画面上加速；后半程收住上提速度。
LIFT = (
    (6.86, 1.8), (7.13, 2.), (7.32, 8.6), (7.5, 15.1),
    (7.65, 18.1), (7.8, 20.9), (7.95, 23.9), (8.35, 31),
)

# 最下数行单独布线，双道细滚边和宽带共用顶点，不叠面。
ROWS = (*[i/50 for i in range(48)], .944, .948, .956, .960, .976, .99, 1.)
COLS = 88


def silk(t):
    """行由帘头至下摆，列由左至右。左侧的高弧先让出雀头，再随气浪滑出画面。"""
    y_hem, = lens.dolly(t, HEM)
    z_hem, = lens.dolly(t, LIFT)
    wind = step(t, 4.65, 5.42)
    arch = step(t, 5.29, 6.35)
    crest = lens.pulse(t, 5.43, 6.32, 6.98)
    sweep = step(t, 6.52, 6.82)
    tilt = step(t, 7.12, 7.5)
    peel = step(t, 7.1, 8.35)
    drift = 8*(t-4.65)*wind
    for u in ROWS:
        sway = drift*step(u, 0, .24)
        for i in range(COLS+1):
            a = 66*(i/COLS-.5)
            x = a + 16*peel*u*u
            edge = 2.3 + arch*(11*step(-x-17*sweep, -9, 14) + .71*sin(.23*x-drift))
            # 过镜后左边先起、右边收尾。掀帘从下往上传，帘头留在窗后。
            edge += sweep*(max(.9, z_hem-.74*tilt*(x-3)) - edge)
            z = 74 + (edge-74)*u
            belly = step(u, .04, .60) * (1-step(abs(x), 12, 30))
            # 一道宽阔横浪滚上帘腹；两组斜向细褶收束到右上角。
            reach = 1 + .43*step(x, 4, 29)
            phase = (.45*x + .036*(74-z) + .85*sin(.11*z+.45*sway))*reach
            hanging = 1.3*sin(phase) + .30*sin(1.9*phase+1.8)
            wave = .38*z - .2*x + 1.3*sin(.085*x) + drift
            roll = 2.1*sin(wave) + .30*cos(1.9*wave-.7)
            y = 7.6 + hanging
            y += belly*(y_hem-7.6 - 6.5*crest*sin(pi*u))
            y += belly*wind*(roll*(1-.72*sweep) - hanging*(.5+.30*sweep))
            yield x, y, z


def lining(t):
    """室内深一层的衬纱。前幅遮住桌面之后才扬起，不和滚边争最后一次揭晓。"""
    for j in range(25):
        u = j/24
        swell = step(t, 4.65+.07*u, 5.34)
        lift = step(t, 6.62, 7.24)*u
        for i in range(53):
            x = 80*(i/52-.5) + 14*lift
            fold = sin(.42*x + 1.2*sin(5*u-4*(t-4.65)*swell*step(u, 0, .25)))
            y = 12.7 + 1.25*fold - 1.3*swell*sin(pi*u) + 10*lift*step(lift, .22, .58)
            z = 75 - 86*u + lift*(50 + 2*fold)
            yield x, y, z


def _linen(name, rgb):
    import bpy
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*rgb, 1)
    bs = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    bs.inputs['Base Color'].default_value = mat.diffuse_color
    bs.inputs['Roughness'].default_value = .79
    bs.inputs['Sheen Weight'].default_value = .27
    return mat


def _bake(name, cols, sample, materials):
    import bpy
    rest = list(sample(0))
    stride = cols+1
    faces = [(a, a+stride, a+stride+1, a+1)
             for a in range(len(rest)-stride) if a % stride != cols]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(rest, [], faces)
    for mat in materials:
        mesh.materials.append(mat)
    for poly in mesh.polygons:
        poly.use_smooth = True
        if len(materials) > 1 and ROWS[poly.index//cols] in (.944, .956):
            poly.material_index = 1
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    if sample is silk:
        smooth = obj.modifiers.new('绢面柔化', 'SUBSURF')
        smooth.levels = smooth.render_levels = 1
    obj.shape_key_add(name='风前').interpolation = 'KEY_LINEAR'
    keys = mesh.shape_keys
    keys.use_relative = False
    keys.keyframe_insert('eval_time', frame=140)  # F139，4.65 秒前最后一格。
    for f in range(140, 252):
        block = obj.shape_key_add(name=f'风 F{f:03}', from_mix=False)
        block.interpolation = 'KEY_LINEAR'
        block.data.foreach_set('co', [c for p in sample(f/lens.FPS) for c in p])
        keys.eval_time = block.frame
        keys.keyframe_insert('eval_time', frame=f+1)


def build():
    _bake('Veil.衬纱', 52, lining, [_linen('深褶', (.46, .438, .40))])
    _bake('Veil.迎风绢', COLS, silk, [_linen('绢', (.74, .71, .66)),
                                   _linen('双滚边', (.31, .275, .238))])
