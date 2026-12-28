"""V30 夜窗。纸灯是透光的，木纹与桌面固定；光源不随摄影机绕桌。"""
from math import pi

import bpy

from tools.fold.clay import material
from tools.fold.room import lamp, table, window
from tools.fold.score import bed, moon, pulse, ramp, PRESS, SLAP


def close_focus(f, target, stop):
    """月痕出现时先扩展清晰范围；落瓷后焦面才从画心移向前排。"""
    open_view = ramp(f, 193, 221)
    stop = stop + (.13-stop)*open_view + .05*ramp(f, 224, 270)
    return target-ramp(f, 231, 270), stop


def light(s):
    s.name = '折夜成席 · 纸雕夜宴'
    s.world.color = (.048, .029, .083)
    s.view_settings.exposure = .27
    s.view_settings.gamma = 1.145
    s.render.motion_blur_shutter = .33
    s.render.dither_intensity = .72
    s.cycles.max_bounces = 5
    s.cycles.transparent_max_bounces = 10
    diffusion(s)


def diffusion(scene):
    """先扩散高亮再显色，保留纸上哑纹和金边的高频反差。"""
    nodes = bpy.data.node_groups.new('烛光', 'CompositorNodeTree')
    scene.compositing_node_group = nodes
    scene.render.use_compositing = True
    nodes.interface.new_socket(name='Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    rendered = nodes.nodes.new('CompositorNodeRLayers')
    rendered.scene = scene
    rendered.location = (-520, 0)
    halo = nodes.nodes.new('CompositorNodeGlare')
    halo.location = (-260, 0)
    halo.inputs['Type'].default_value = 'Fog Glow'
    halo.inputs['Quality'].default_value = 'High'
    halo.inputs['Threshold'].default_value = .84
    halo.inputs['Smoothness'].default_value = .36
    halo.inputs['Size'].default_value = .48
    halo.inputs['Strength'].default_value = .205
    sat = nodes.nodes.new('CompositorNodeHueSat')
    sat.inputs['Saturation'].default_value = 1.007
    sat.location = (30, 0)
    out = nodes.nodes.new('NodeGroupOutput')
    out.location = (310, 0)
    nodes.links.new(rendered.outputs['Image'], halo.inputs['Image'])
    nodes.links.new(halo.outputs['Image'], sat.inputs['Image'])
    nodes.links.new(sat.outputs['Image'], out.inputs['Image'])


# 线性反射率、粗糙度、透光量。小窗是剪纸里的孔，窗框不自发光。
_PALETTE = {
    '桌牙': ((.041, .009, .017), .34, 0),
    '桌心': ((.028, .009, .017), .56, 0),
    '侧条': ((.345, .130, .047), .39, 0),
    '茶白': ((.29, .168, .105), .24, 0),
    '棂':   ((.041, .012, .021), .36, 0),
    '棂口': ((.105, .031, .042), .39, 0),
    '余晖': ((.041, .019, .076), .98, .55),
    '远山': ((.039, .018, .068), .98, .46),
    '近山': ((.033, .012, .060), .98, .39),
    '人家': ((.78, .220, .047), .5, 1.75),
    '绢灯': ((.96, .233, .025), .65, 2.4),
}


def timber(m, base, plank):
    # 实木纤维沿长边跑。只在粗纹上起伏，不把高频木刺带进焦外。
    tree = m.node_tree
    bs = next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    bs.inputs['Specular IOR Level'].default_value = .083 if plank else .23
    p = tree.nodes.new('ShaderNodeTexCoord')
    scale = tree.nodes.new('ShaderNodeVectorMath')
    scale.operation = 'MULTIPLY'
    scale.inputs[1].default_value = (.18, 6., 4.) if plank else (3., 4., .2)
    tree.links.new(p.outputs['Object'], scale.inputs[0])
    grain = tree.nodes.new('ShaderNodeTexNoise')
    grain.inputs['Scale'].default_value = 1.2
    grain.inputs['Detail'].default_value = 4.6
    grain.inputs['Distortion'].default_value = .27
    tree.links.new(scale.outputs['Vector'], grain.inputs['Vector'])
    dye = tree.nodes.new('ShaderNodeValToRGB')
    a, b = dye.color_ramp.elements
    a.position, b.position = .26, .74
    a.color = (*(x*.54 for x in base), 1)
    b.color = (1.53*base[0],1.48*base[1],1.38*base[2],1)
    tree.links.new(grain.outputs['Fac'],dye.inputs[0])
    albedo = dye.outputs['Color']
    if plank:
        # 多只柔光箱会冲淡悬匣离桌的距离。以桌面世界坐标补一层软遮光，
        # 不随构图移动；扑桌时它回到纸席正下方，近场交给真实投影。
        center = tree.nodes.new('ShaderNodeVectorMath')
        center.name = '匣影中心'
        center.operation = 'DISTANCE'
        geom = tree.nodes.new('ShaderNodeNewGeometry')
        tree.links.new(geom.outputs['Position'], center.inputs[0])
        edge = tree.nodes.new('ShaderNodeMapRange')
        edge.interpolation_type = 'SMOOTHSTEP'
        edge.inputs[1].default_value = 3.6
        edge.inputs[2].default_value = 16.3
        edge.inputs[3].default_value = .36
        tree.links.new(center.outputs['Value'],edge.inputs['Value'])
        mul = tree.nodes.new('ShaderNodeVectorMath')
        mul.operation = 'SCALE'
        tree.links.new(albedo,mul.inputs[0])
        tree.links.new(edge.outputs['Result'],mul.inputs['Scale'])
        albedo = mul.outputs['Vector']
    tree.links.new(albedo,bs.inputs['Base Color'])
    bump = tree.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = .17
    bump.inputs['Distance'].default_value = .025
    tree.links.new(grain.outputs['Fac'], bump.inputs['Height'])
    tree.links.new(bump.outputs['Normal'], bs.inputs['Normal'])


def lantern(m):
    tree, bs = m.node_tree, next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    coord = tree.nodes.new('ShaderNodeTexCoord')
    xyz = tree.nodes.new('ShaderNodeSeparateXYZ')
    tree.links.new(coord.outputs['Generated'], xyz.inputs[0])

    def math(op, x, k=0):
        node = tree.nodes.new('ShaderNodeMath')
        node.operation = op
        tree.links.new(x, node.inputs[0])
        if isinstance(k, (float, int)):
            node.inputs[1].default_value = k
        else:
            tree.links.new(k, node.inputs[1])
        return node.outputs[0]

    z = xyz.outputs['Z']
    ribs = math('SINE', math('MULTIPLY', z, 32*pi))
    glow = math('SUBTRACT', math('MULTIPLY',z,pi),.36)
    lamp = math('ADD', math('MULTIPLY', math('SINE',glow), 1.35), .42)
    tree.links.new(math('ADD',lamp,math('MULTIPLY',ribs,.28)),bs.inputs['Emission Strength'])


def stock(name, color, rough=.63, glow=0.):
    rgb, finish, power = _PALETTE[name]
    m = material(name, rgb, finish, power)
    bs = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    if name in ('桌心','棂'):
        timber(m, rgb, name=='桌心')
    elif name == '绢灯':
        lantern(m)
    elif name in ('远山','近山','余晖'):
        bs.inputs['Specular IOR Level'].default_value = 0
    return m


def bind():
    table(stock)
    window(stock)
    lamp('月下',(-27,-23,63),18800,22,(.80,.74,1.),(0,0,12))
    lamp('窗沿',(19,33,38),14900,16,(.66,.61,1.),(0,0,11))
    lamp('沿河',(0,63,46),3400,43,(.76,.52,1.),(0,67,0))
    lamp('勾边',(-37,15,26),7400,10,(1.,.60,.365),(0,0,13))
    # 桌右的暖灯从斜后方擦过纸边。小窗格的反光只落在后半张桌上。
    lamp('返照',(36,17,29),7000,19,(1.,.45,.19),(6,6,8))
    # 桌外灯笼的反照蹭过右侧木纹，给蜡印下的暗影留一圈亮边。
    lamp('桌畔',(24,-10,14),2530,14,(1.,.57,.37),(18,-11,0))
    # 从高处擦亮折痕，同时给悬匣留下一枚脱开的软影。开席时把主光交还右侧家灯。
    top = lamp('纸心',(-6,15,54),0,14,(1.,.85,.75),(0,0,10))
    lamp('反光纸',(-4,-30,24),2800,29,(.84,.72,1.),(0,0,12))
    glow = lamp('印心',(0,0,0),0,2.45,(1.,.52,.165))
    reveal = lamp('开匣',(0,-1,0),0,5.2,(1.,.67,.37),(0,0,-5))
    fill = lamp('家灯',(26,-32,42),0,25,(1.,.754,.585),(0,0,6))

    shadow = bpy.data.materials['桌心'].node_tree.nodes['匣影中心'].inputs[1]

    def animate(f):
        z = bed(f)
        shadow.default_value = (.235*z,-.54*z,0)
        shadow.keyframe_insert('default_value',frame=f+1)
        top.data.energy = 9600 - 5900*ramp(f,175,205)
        top.data.keyframe_insert('energy',frame=f+1)
        x,y,z = moon(f).xyz
        glow.location = (x, y-.83, z+1.93)
        glow.data.energy = 39*(1-ramp(f,165,173)) + 156*pulse(f,132,PRESS+1,150) + 87*pulse(f,162,167,173)
        glow.keyframe_insert('location',frame=f+1)
        glow.data.keyframe_insert('energy',frame=f+1)
        reveal.location.z = bed(f)+16.1
        reveal.data.energy = 630*pulse(f,180,189,202)
        reveal.keyframe_insert('location',index=2,frame=f+1)
        reveal.data.keyframe_insert('energy',frame=f+1)
        fill.data.energy = 3900 + 15100*ramp(f,173,206) + 6700*pulse(f,197,SLAP+1,214)
        fill.data.keyframe_insert('energy',frame=f+1)
    return animate
