"""Windows OpenGL 独立试光。用演出原机位绘制显示域材质，与 V12 成片取同一区域统计。
python -B tools/art/shore/check.py [原工程目录] <clay-frames> [--stage 资产目录] [--preview xxx.jpg]
不执行流星、蒸汽、体积雾、镜头景深和拖影。不作手机性能或完整画面验收。
"""
from ctypes import windll, WINFUNCTYPE, c_int, c_char_p, c_void_p, c_uint, c_size_t, c_float, pointer, create_string_buffer
from pathlib import Path
from PIL import Image, ImageStat, ImageChops
import json,struct,re,io,argparse,os

ROOT = Path(__file__).resolve().parents[3]

def context():
    u,g,w=windll.user32,windll.gdi32,windll.opengl32
    u.CreateWindowExW.restype=u.GetDC.restype=w.wglCreateContext.restype=w.wglGetProcAddress.restype=c_void_p
    win=c_void_p(u.CreateWindowExW(0,'STATIC','shore',0,0,0,1,1,None,None,None,None))
    dc=c_void_p(u.GetDC(win))
    pfd=struct.pack('<HHIBB13xB16x',40,1,36,0,32,24)
    pixel=g.ChoosePixelFormat(dc,pfd)
    assert g.SetPixelFormat(dc,pixel,pfd)
    rc=c_void_p(w.wglCreateContext(dc))
    assert w.wglMakeCurrent(dc,rc)
    w.glGetString.restype=c_char_p
    print(w.glGetString(0x1F01),w.glGetString(0x1F02))
    def call(name,*args,ret=c_int):
        addr=w.wglGetProcAddress(('gl'+name).encode())
        fn=WINFUNCTYPE(ret,*[c_int if type(a)==int else c_char_p if type(a)==bytes else type(a) for a in args])(addr) if addr else getattr(w,'gl'+name)
        return fn(*args)
    return call
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("original",type=Path,nargs='?',default=ROOT/'art/scene')
parser.add_argument("frames",type=Path)
parser.add_argument("--preview",type=Path)
parser.add_argument("--app",type=Path,default=ROOT/"app/src/main")
parser.add_argument("--stage",type=Path,default=os.environ.get('SHIYUN_STAGE',ROOT/'app/build/generated/shiyun/assets/stage'))
parser.add_argument("--materials",type=Path)
parser.add_argument("--shore",type=Path)
parser.add_argument("--motion",type=Path)
args=parser.parse_args()
gl=context()
materials=args.materials or args.app/"materials"
stage=args.stage
# 旧稿的双层几何和 clock.z 高度接口仅作诊断基线，两个版本均使用同一份 V12 动作。
new="street13(" in (materials/"water.mat").read_text("utf8")
W,H=720,1600
def gen(kind):
    n=c_uint()
    gl('Gen'+kind+'s',1,pointer(n))
    return n.value
def texture(unit,w,h,data,mips,repeat=False):
    t=gen('Texture')
    gl('ActiveTexture',33984+unit)
    gl('BindTexture',3553,t)
    gl('TexImage2D',3553,0,32856,w,h,0,6408,5121,data)
    for axis in [10242,10243]:
        gl('TexParameteri',3553,axis,10497 if repeat else 33071)
    gl('TexParameteri',3553,10241,9987 if mips else 9729)
    if mips:gl('GenerateMipmap',3553)
    return t
f=gen('Framebuffer')
gl('BindFramebuffer',36160,f)
gl('FramebufferTexture2D',36160,36064,3553,texture(0,W,H,c_void_p(0),False),0)
d=gen('Renderbuffer')
gl('BindRenderbuffer',36161,d)
gl('RenderbufferStorage',36161,33190,W,H)
gl('FramebufferRenderbuffer',36160,36096,36161,d)
assert gl('CheckFramebufferStatus',36160)==36053
gl('Viewport',0,0,W,H)
gl('Enable',2929)
texture(1,512,512,(stage/'grain.rgba').read_bytes(),True,True)

def expand(path):
    if path.name=='shore.glsl' and args.shore: path=args.shore
    return re.sub(r'#include "(.+?)"',lambda m:expand(materials/m[1]),path.read_text('utf8'))
params="""
struct Params {vec3 eye,meteor,spark;vec4 clock,dishPose;float scenery,board;};
uniform Params materialParams;
"""
vert="""#version 450
""" + params + """
layout(location=0) in vec3 xyz;
layout(location=1) in vec2 data;
uniform vec3 eye,X,Y,Z;
uniform mat4 model;
uniform float background;
uniform float focal;
out vec3 p0;
out vec2 uv0;
out vec4 variable_curve;
struct MaterialVertexInputs {vec4 curve;};
#define getPosition() vec4(xyz,1.)
#define getWorldFromModelMatrix() model
// VERTEX_BODY
void main(){
    // VERTEX_CALL
    p0=(model*vec4(xyz,1.)).xyz;
    vec3 rel=p0-eye;
    float z=-dot(Z,rel);
    gl_Position=vec4(dot(X,rel)*focal/360.,dot(Y,rel)*focal/800.,1.00018*z-.05,z);
    if(background>0.)gl_Position=vec4(gl_VertexID==1?3.:-1.,gl_VertexID==2?3.:-1.,.9999999,1.);
    uv0=data;
}
"""
frag="""#version 450
""" + params + """
in vec4 variable_curve;
in vec3 p0;
in vec2 uv0;
out vec4 color;
struct MaterialInputs{vec4 baseColor;};
uniform sampler2D materialParams_grain, materialParams_atlas;
uniform float focal;
uniform vec3 X,Y,Z;
#define getUserWorldPosition() p0
#define getWorldCameraPosition() materialParams.eye
#define getUV0() uv0
#define getNormalizedViewportCoord() (gl_FragCoord.xy / vec2(720.,1600.))
#define getWorldFromViewMatrix() mat4(mat3(X,Y,Z))
#define getViewFromClipMatrix() mat4(vec4(360./focal,0,0,0), vec4(0,800./focal,0,0), vec4(0.),vec4(0,0,-1,1))
#define prepareMaterial(m)
"""
def program(name):
    header,fragment=expand(materials/(name+'.mat')).split('fragment {',1)
    body=fragment.rsplit('}',1)[0]
    # 直接运行原材质的顶点程序，盖沿局部坐标与蛋面法线都从实际顶点来。
    vertex=vert
    if 'void materialVertex(' in header:
        function=header.split('vertex {',1)[1].rsplit('}',1)[0]
        vertex=vert.replace('// VERTEX_BODY',function).replace('// VERTEX_CALL',
            'MaterialVertexInputs v=MaterialVertexInputs(vec4(0.)); materialVertex(v); variable_curve=v.curve;')
    shader=frag+body+"""
void main(){MaterialInputs inp;inp.baseColor=vec4(0.);material(inp);color=inp.baseColor;}
"""
    p=gl('CreateProgram')
    for kind,source in ((35633,vertex),(35632,shader)):
        sid=gl('CreateShader',kind)
        gl('ShaderSource',sid,1,pointer(c_char_p(source.encode())),c_void_p())
        gl('CompileShader',sid)
        log=create_string_buffer(3000)
        gl('GetShaderInfoLog',sid,3000,c_void_p(),log)
        if log.value:print(log.value.decode())
        gl('AttachShader',p,sid)
    gl('LinkProgram',p)
    gl('GetProgramInfoLog',p,3000,c_void_p(),log)
    if log.value:print(log.value.decode())
    assert gl('GetError')==0
    linked=c_int()
    gl('GetProgramiv',p,35714,pointer(linked))
    assert linked.value
    return p

def mesh(path):
    if path:
        raw=(stage/(path+'.glb')).read_bytes()
        length=struct.unpack_from('<I',raw,12)[0]
        doc=json.loads(raw[20:20+length])
        xyz,uv,idx,tex=[raw[28+length+b['byteOffset']:28+length+b['byteOffset']+b['byteLength']] for b in doc['bufferViews']]
        im=Image.open(io.BytesIO(tex)).convert('RGBA')
        t=texture(0,*im.size,im.tobytes(),path!='lane')
        size=2 if doc['accessors'][2]['componentType']==5123 else 4
    else:
        xy=[-160,0,3.67, 160,0,3.67, 160,0,-195, -160,0,-195] if new else [-4,0,3.67,2.52,0,3.67,2.52,0,-3.39,-4,0,-3.39,-160,-4.8,6,160,-4.8,6,160,-4.8,-212,-160,-4.8,-212]
        xyz=struct.pack('<%df'%len(xy),*xy)
        uv=bytes(len(xy)//3*8)
        idx=struct.pack('<12H',0,1,2,0,2,3,4,5,6,4,6,7)[:12 if new else 24]
        t=0
        size=2
    vao=gen('VertexArray')
    gl('BindVertexArray',vao)
    for i,b in enumerate([xyz,uv,idx]):
        target=34963 if i==2 else 34962
        gl('BindBuffer',target,gen('Buffer'))
        gl('BufferData',target,c_size_t(len(b)),b,35044)
        if i<2:
            gl('VertexAttribPointer',i,3-i,5126,0,0,c_void_p())
            gl('EnableVertexAttribArray',i)
    return vao,t,len(idx)//size,5123 if size==2 else 5125
poses=json.loads((args.original/'flight.json').read_bytes())
water=program('water')
models=program('models')
world=program('world')
acting=args.motion or stage/'acting'
actors=(acting/'acting.bin').read_bytes()
lead=acting/'lead.bin'
motion=lead.read_bytes() if lead.exists() else None
objects=[(world,mesh(None),-2),(water,mesh(None),-1),(models,mesh('lane'),1)]
objects+=[(models,mesh('acting/'+k),i+2) for i,k in enumerate(('shell','lid','plate','egg'))]
identity=tuple(float(i%5==0) for i in range(16))

def draw(n,detail=.5):
    a=poses[min(240,n)]
    eye,axes,focal=a['camera'],list(zip(*a['axes'])),a['lens']/.0225
    matrices=identity*2
    if n>=240:
        row=struct.unpack_from('<93f',actors,(n-240)*372)
        eye,axes,focal=row[:3],[row[k:k+3] for k in (3,6,9)],row[12]
        matrices=row[13:]
    elif motion:
        matrices=struct.unpack_from('<32f',motion,(n-87)*128)
    gl('Clear',16640)
    for p,(vao,t,count,index),role in objects:
        if role==3 and n>=375 or role>=4 and n<378: continue
        gl('UseProgram',p)
        def loc(name):return gl('GetUniformLocation',p,name.encode())
        def param(name,*values):gl('Uniform%df'%len(values),loc(name),*map(c_float,values))
        for key,axis in zip('XYZ',axes):param(key,*axis)
        param('eye',*eye)
        param('materialParams.eye',*eye)
        param('materialParams.meteor',*a['star'])
        param('materialParams.spark',*a['star'])
        if n>=378:
            param('materialParams.dishPose',*matrices[60:63],1.)
        param('materialParams.scenery',role)
        param('background',float(role==-2))
        param('focal',focal)
        param('materialParams.clock',n,1,a['travel'] if new else a['camera'][1],detail)
        mat=matrices[16*(role-2):16*(role-1)] if role>=2 else identity
        gl('UniformMatrix4fv',loc('model'),1,0,(c_float*16)(*mat))
        gl('Uniform1i',loc('materialParams_grain'),1)
        gl('Uniform1i',loc('materialParams_atlas'),0)
        gl('BindTexture',3553,t)
        gl('BindVertexArray',vao)
        gl('DrawElements',4,3 if role==-2 else count,index,c_void_p())
        assert gl('GetError')==0
    raw=create_string_buffer(W*H*3)
    gl('ReadPixels',0,0,W,H,6407,5121,raw)
    return Image.frombytes("RGB",(W,H),raw.raw).transpose(Image.Transpose.FLIP_TOP_BOTTOM)

# 取离星核较远的稳定区域；边缘余雾引起的亮度差留给独立空气层。
samples={
    138:("far",0,200,180,600),
    162:("near",0,1000,180,1200),
    184:("weave",360,1200,510,1340),
    190:("stall",0,200,180,400),
    197:("street",0,0,180,200),
    205:("shell",0,1000,720,1400),
    217:("lid",0,820,720,990),
    235:("front",0,1200,720,1600),
    260:("flare",180,400,540,1200),
    302:("inside",180,400,540,1200),
    374:("tray",180,400,540,1200),
    471:("dish",180,400,540,1200),
}
if args.preview:sheet=Image.new('RGB',(1080,1600))
errors={}
def stats(img):return tuple(round(x) for x in ImageStat.Stat(img).mean)
for i,(n,(area,*box)) in enumerate(samples.items()):
    out=draw(n)
    ref=Image.open(args.frames/f'{n:04d}.png').convert('RGB')
    assert out.size==ref.size==(W,H)
    target,actual=ref.crop(box),out.crop(box)
    errors[area]=round(sum(ImageStat.Stat(ImageChops.difference(target,actual)).mean)/3,2)
    print(n,area,stats(target),stats(actual),errors[area])
    if n==471:
        # 尾镜整碟处；检查高光截白像素数。
        r,g,b=out.crop((0,700,W,1220)).split()
        clipped=sum(ImageChops.darker(ImageChops.darker(r,g),b).histogram()[217:])
        print("clipped",clipped)
    if args.preview:
        for j,img in enumerate((ref,out)):
            sheet.paste(img.resize((180,400)),((2*(i%3)+j)*180,(i//3)*400))
if args.preview:sheet.save(args.preview,quality=78)
# 远水两档细纹，近桌用三档露珠强度；各档不改变场景轮廓。
for n in (162,197):
    delta=ImageChops.difference(draw(n,0.),draw(n,1.))
    difference=sum(ImageStat.Stat(delta).mean)/3
    print(n,'detail 0-1 MAE',round(difference,4))
    assert 0<difference<4.,(n,difference)
for key,limit in dict(far=20,near=50,street=26,shell=18,lid=30,front=32,inside=5).items():
    assert errors[key]<limit,(key,errors[key],limit)
assert clipped<64,clipped

# A/B 同屏以 468×1040 呈现。用 4 像素相邻差比较波峰横向破碎程度。
def ripple(im):
    p=im.resize((468,1040)).crop((151,354,331,570)).convert('L')
    def delta(x,y):
        a=p.crop((0,0,p.width-x,p.height-y))
        b=p.crop((x,y,p.width,p.height))
        return ImageStat.Stat(ImageChops.difference(a,b)).mean[0]
    return delta(4,0),delta(0,4),ImageStat.Stat(p).mean[0]

for n in (135,144,151):
    ref=ripple(Image.open(args.frames/f'{n:04d}.png').convert('RGB'))
    dx,dy,mean=ripple(draw(n))
    print(f'F{n} ripple (dx,dy,Y) ref {ref[0]:.2f} {ref[1]:.2f} {ref[2]:.2f} raw {dx:.2f} {dy:.2f} {mean:.2f}')
    assert .49<dx/dy<.73 and dx>9.5 and mean<95.,(n,dx,dy,mean)
