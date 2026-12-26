"""用同一个 Windows GL 上下文量测两稿。只输入原轨迹和纯色背景，原片仅供读数。"""
import argparse
import ctypes as c
import os
from pathlib import Path
import sys
import types
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
APP = ROOT / 'app/src/main'
STAGE = Path(os.environ.get('SHIYUN_STAGE', ROOT / 'app/build/generated/shiyun/assets/stage'))
W, H = 720, 1600

def source(legacy):
    prefix = """#version 330
struct Params {
    vec4 clock, star, shutterStar, streak, optics, birth;
    float fold;
};
uniform Params materialParams;
uniform sampler2D materialParams_grain;
uniform float visibility;
out vec4 result;
uniform vec3 background;
"""
    if legacy:
        text = legacy.read_text(encoding='utf8')
        body = text[text.index('float gauss'):text.index('void material(')]
        body += """void main(){
            vec3 scatter=vec3(0.);
            float alpha=0.;
            float visible=visibility;
            vec4 c=materialParams.clock;
            vec2 pixel=gl_FragCoord.xy;
            vec2 gap=pixel-materialParams.star.xy;
        """
        body += text[text.index('highp vec2 squeeze'):text.index('m.baseColor=')]
        return prefix + body + 'result=vec4(color+(1.-mask)*background,1.);}'
    body = (APP/'materials/meteor.glsl').read_text(encoding='utf8')
    return prefix + body + """
void main(){
    vec2 screen=gl_FragCoord.xy/vec2(720.,1600.);
    result=vec4(burn13(screen,materialParams.clock,background,vec4(0.),visibility),1.);
}
"""

def renderer(shader, grain):
    # 和 heaven/verify.py 共用 WGL 隐藏窗方案；FBO 不受桌面高度限制。
    P,I,U,F,B,S = c.c_void_p,c.c_int,c.c_uint,c.c_float,c.c_ubyte,c.c_char_p
    user,gdi,gl = c.windll.user32,c.windll.gdi32,c.windll.opengl32
    user.CreateWindowExW.restype = user.GetDC.restype = P
    hwnd = user.CreateWindowExW(0,'STATIC','',0x80000000,0,0,16,16,None,None,None,None)
    dc = P(user.GetDC(P(hwnd)))
    pfd = (B*40)(40,0,1,0,36,0,0,0,0,32,0,0,0,0,0,0,8,24)
    assert gdi.SetPixelFormat(dc,gdi.ChoosePixelFormat(dc,pfd),pfd)
    gl.wglCreateContext.restype = gl.wglGetProcAddress.restype = P
    assert gl.wglMakeCurrent(dc,P(gl.wglCreateContext(dc)))
    gl.glGetString.restype = S
    print('GL',gl.glGetString(0x1f01),gl.glGetString(0x1f02))

    def api(name, ret=None, *params):
        return c.WINFUNCTYPE(ret,*params)(gl.wglGetProcAddress(('gl'+name).encode()))

    prog = api('CreateProgram',U)()
    vertex = """#version 330
    void main(){gl_Position=vec4(gl_VertexID==1?3.:-1.,gl_VertexID==2?3.:-1.,0.,1.);}"""
    for kind,code in ((0x8b30,shader),(0x8b31,vertex)):
        obj = api('CreateShader',U,U)(kind)
        api('ShaderSource',None,U,I,P,P)(obj,1,c.byref(S(code.encode())),None)
        api('CompileShader',None,U)(obj)
        buf = c.create_string_buffer(4096)
        api('GetShaderInfoLog',None,U,I,P,P)(obj,len(buf),None,buf)
        if buf.value:
            print(buf.value.decode())
        api('AttachShader',None,U,U)(prog,obj)
    api('LinkProgram',None,U)(prog)
    ok = I()
    api('GetProgramiv',None,U,U,P)(prog,0x8b82,c.byref(ok))
    assert ok.value, 'GLSL link'
    api('UseProgram',None,U)(prog)
    fbo = U()
    api('GenFramebuffers',None,I,P)(1,c.byref(fbo))
    api('BindFramebuffer',None,U,U)(0x8d40,fbo)
    gl.glBindTexture(0xde1,1)
    gl.glTexImage2D(0xde1,0,0x8058,W,H,0,0x1908,0x1401,None)
    api('FramebufferTexture2D',None,U,U,U,U,I)(0x8d40,0x8ce0,0xde1,1,0)
    assert api('CheckFramebufferStatus',U,U)(0x8d40)==0x8cd5
    gl.glBindTexture(0xde1,2)
    gl.glTexImage2D(0xde1,0,0x8058,512,512,0,0x1908,0x1401,grain.read_bytes())
    api('GenerateMipmap',None,U)(0xde1)
    gl.glTexParameteri(0xde1,0x2801,0x2703)
    gl.glViewport(0,0,W,H)
    assert gl.glGetError()==0
    def draw(n,quality=.5,visible=1.,base=(.14,.19,.27)):
        u = geometry(n)
        ts = exposure_samples(n)
        early,late = (u,u) if n>=240 else (geometry(ts[0]),geometry(ts[-1]))
        values = dict(clock=(n,1.,0.,quality),star=u[:4],streak=u[[4,5,9,12]],
                      shutterStar=(*early[:2],*late[:2]),birth=u[[6,7,13,14]],
                      optics=(*u[[8,10,11]],0.),fold=(np.exp(-((n-245.6)/2.8)**2),))
        for key,data in values.items():
            pos = api('GetUniformLocation',I,U,S)(prog,('materialParams.'+key).encode())
            api('Uniform%df'%len(data),None,I,*([F]*len(data)))(pos,*data)
        api('Uniform1f',None,I,F)(api('GetUniformLocation',I,U,S)(prog,b'visibility'),visible)
        api('Uniform3f',None,I,F,F,F)(api('GetUniformLocation',I,U,S)(prog,b'background'),*base)
        gl.glDrawArrays(4,0,3)
        pixels = np.empty((H,W,3),np.uint8)
        gl.glReadPixels(0,0,W,H,0x1907,0x1401,P(pixels.ctypes.data))
        assert gl.glGetError()==0
        return pixels
    return draw

def measure(n,im):
    x,y,a,b,r = geometry(n)[:5]
    Y,X = np.ogrid[:H,:W]
    d2 = ((X+.5-x)**2+(Y+.5-y)**2)/r**2
    white = np.count_nonzero((d2<9)&(im.min(2)>235))
    def patch(z,s,w):
        i,j = int(x+a*z+b*s),int(y+b*z-a*s)
        return im[j-w:j+w,i-w:i+w].mean((0,1))
    return white,patch(0,3*r,7),patch(160,0,12)

def rush(draw,frames):
    # 与同屏审片相同的 468×1040 窗口、局部框及 3px 高通。无编码压缩，读数不与视频等同。
    from PIL import ImageFilter
    def flecks(im):
        y=im.convert("L").resize((468,1040)).crop((45,108,324,340))
        return np.asarray(y,dtype=np.int16)-np.asarray(y.filter(ImageFilter.GaussianBlur(3)))>=47
    results=[]
    for n in range(169,201):
        ref=flecks(Image.open(frames/f'{n:04}.png'))
        # 雾岸与街道两档模拟底色，不读入原片像素。
        test=flecks(Image.fromarray(draw(n,base=((.45,)*3 if n<186 else (.31,)*3))))
        near=np.array(Image.fromarray(test.astype("uint8")).filter(ImageFilter.MaxFilter(5)))
        match=np.count_nonzero(ref&near.astype(bool))
        print(n,ref.sum(),test.sum(),match)
        results.append((ref.sum(),test.sum(),match))
    before,actual=np.median(results[:17],axis=0),np.median(results[17:],axis=0)
    print("median (ref/test) F169..185",before,"F186..200",actual)
    overlap=sum(row[2] for row in results[17:])/sum(row[0] for row in results[17:])
    print("reference streak coverage within 2px",overlap)
    assert before[1]<22 and .56*actual[0]<actual[1]<1.4*actual[0] and overlap>.48

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('v12',type=Path,nargs='?',help='可选：使用原工程的 source 作为参照')
    p.add_argument('frames',type=Path)
    p.add_argument('grain',type=Path,nargs='?',default=STAGE/'grain.rgba')
    p.add_argument('--legacy',type=Path,help='V12.5 flare.mat')
    p.add_argument('--jpg',type=Path,help='可选：关键帧联图')
    p.add_argument('--rush',action='store_true',help='单测 F169–200 入街亮丝')
    args=p.parse_args()
    sys.path.insert(0,str(args.v12/'source' if args.v12 else HERE.parent/'motion'))
    if args.v12:
        os.environ.setdefault('STUDY_TMP',os.environ.get('SHIYUN_WORK',str(ROOT/'app/build/tmp/shiyun/comet')))
        # 旧版 descent 初始化时设置线程数，但量测只用纯几何。
        sys.modules['cv2']=types.SimpleNamespace(setNumThreads=lambda _:None)
    from descent import geometry, exposure_samples
    draw=renderer(source(args.legacy),args.grain)
    if args.rush:
        rush(draw,args.frames)
        sys.exit(0)
    errors=[]
    rows=[]
    print('F   white(ref/test)  3R RGB(ref/test)  tail RGB(ref/test)')
    for n in (8,19,26,48,65,72,80,89,114,130,151,165,177,187,192,204,212,221,226,233,239,*range(240,250)):
        ref=np.array(Image.open(args.frames/f'{n:04}.png').convert('RGB'))
        test=draw(n,visible=.25 if n==89 else 1.)
        aw,ar,at=measure(n,ref)
        bw,br,bt=measure(n,test)
        def rgb(v):
            return list(map(int,np.rint(v)))
        print(n,aw,bw,rgb(ar),rgb(br),rgb(at),rgb(bt))
        if n in (19,65,80,165,192,239,243,247) and args.jpg:
            x,y=geometry(n)[:2].astype(int)
            box=(x-180,y-344,x+180,y+96)
            rows.append(np.hstack([np.array(Image.fromarray(v).crop(box).resize((180,220))) for v in (ref,test)]))
        if n in (19,26,48,65,72,114,130,151,165,177,187,192,204,212,221,226,233,239,240,241,242,243,244,245,246,247):
            errors.append((abs(bw/aw-1),abs(br-ar).mean(),abs(bt-at).mean()))
    if rows:
        Image.fromarray(np.vstack([np.hstack(rows[i:i+2]) for i in range(0,len(rows),2)])).save(args.jpg,quality=84)
    area,ring,tail=np.median(errors,axis=0)
    print('median white area relative error, 3R RGB MAE, tail RGB MAE:',area,ring,tail)
    assert area<.21 and ring<26 and tail<24
    for q in (0.,.5,1.):
        assert measure(165,draw(165,q))[0]>950
        # 原片介质内亮度下限 .30*exp(-d²/14792)，160px 还有余焰，410px 已遮尽。
        fog=draw(89,q,0.)
        clear=draw(89,q,1.)
        head,_,near=measure(89,fog)
        assert head>500 and 95<near.max()<measure(89,clear)[2].max()-10
        x,y,a,b=geometry(89)[:4]
        i,j=int(x+a*410),int(y+b*410)
        assert fog[j-12:j+12,i-12:i+12].max()<95
        assert clear[j-12:j+12,i-12:i+12].mean()>205
        # F246 机位收止，星光按原轨自然退尽。
        whites=[measure(n,draw(n,q))[0] for n in range(243,249)]
        print('detail',q,'F243–248 white:',whites)
        assert all(a>b>0 for a,b in zip(whites,whites[1:]))
        assert measure(249,draw(249,q))[0]==0
    print('PASS')
