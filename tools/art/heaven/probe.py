"""在 Windows 桌面 OpenGL 上执行同一段 GLSL，不需要 Android 或设备。"""
from pathlib import Path
import ctypes as c
import os
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ATLAS = Path(os.environ.get('SHIYUN_STAGE', ROOT / 'app/build/generated/shiyun/assets/stage')) / 'cloud.rgba'
SHADER = ROOT / 'app/src/main/materials/heaven.glsl'
WIDTH, HEIGHT = 90, 200


def shader_source(shore, legacy):
    prefix = """
#version 330
uniform sampler2D materialParams_cloud, materialParams_grain, materialParams_bankField;
struct Params {
    vec4 airEye, airStar, star;
    vec3 eye, airFront, airRight, airUp;
};
uniform Params materialParams;
uniform vec4 clockTime;
out vec4 result;
"""
    probe = "" if legacy else """
    if(clockTime.y == 2. || clockTime.y == 3.) {
        vec2 p=(uv-.5)*vec2(720.,-1600.)/materialParams.airEye.w;
        vec3 d=normalize(materialParams.airFront+p.x*materialParams.airRight+p.y*materialParams.airUp);
        float dist=materialParams.eye.y/max(.013,-d.y);
        result=stratusBank(materialParams.eye,d,clockTime,dist);
        if(clockTime.y == 3.) {
            result.r = street13(materialParams.eye,d,clockTime) ? 1. : 0.;
            result.g = step(1.36,length((materialParams.eye + d*dist).xz));
        }
    }
"""
    return prefix + shore.read_text(encoding="utf8") + "\n" + SHADER.read_text(encoding="utf8") + """
void main(){
    vec2 uv = gl_FragCoord.xy / vec2(""" + str(WIDTH) + "., " + str(HEIGHT) + """.);
    float direct;
    vec4 cloud = heaven(uv, clockTime, direct);
    result = clockTime.y == 1. ? vec4(direct) : cloud;
""" + probe + """
}
"""


def setup_gl(stage, shore, legacy, grain=None):
    # 隐藏窗口只用于取得上下文，按左上 UV 读取，避免二次翻转。
    P, I, U, F, B, S = c.c_void_p, c.c_int, c.c_uint, c.c_float, c.c_ubyte, c.c_char_p
    user, gdi, lib = c.windll.user32, c.windll.gdi32, c.windll.opengl32
    user.CreateWindowExW.restype = user.GetDC.restype = P
    hwnd = user.CreateWindowExW(0, 'STATIC', '', 0x80000000, 0, 0, WIDTH, HEIGHT,
                                None, None, None, None)
    dc = P(user.GetDC(P(hwnd)))
    pfd = (B * 40)(40,0,1,0,36,0,0,0,0,32,0,0,0,0,0,0,8,24)
    assert gdi.SetPixelFormat(dc, gdi.ChoosePixelFormat(dc, pfd), pfd)
    lib.wglCreateContext.restype = lib.wglGetProcAddress.restype = P
    assert lib.wglMakeCurrent(dc, P(lib.wglCreateContext(dc)))
    lib.glGetString.restype = S
    print("GL", lib.glGetString(0x1f01), lib.glGetString(0x1f02))

    def gl(name, ret=None, *types):
        return c.WINFUNCTYPE(ret, *types)(lib.wglGetProcAddress(('gl'+name).encode()))

    program = gl('CreateProgram', U)()
    for kind, code in ((0x8b30, shader_source(shore, legacy)), (0x8b31, """
#version 330
void main() {
    gl_Position = vec4(gl_VertexID == 1 ? 3. : -1., gl_VertexID == 2 ? 3. : -1., 0., 1.);
}
""")):
        obj = gl('CreateShader', U, U)(kind)
        gl('ShaderSource', None, U, I, P, P)(obj, 1, c.byref(S(code.encode())), None)
        gl('CompileShader', None, U)(obj)
        buf = c.create_string_buffer(4096)
        gl('GetShaderInfoLog', None, U, I, P, P)(obj, len(buf), None, buf)
        if buf.value:
            print(buf.value.decode())
        gl('AttachShader', None, U, U)(program, obj)
    gl('LinkProgram', None, U)(program)
    ok = I()
    gl('GetProgramiv', None, U, U, P)(program, 0x8b82, c.byref(ok))
    assert ok.value, "GLSL link"
    gl('UseProgram', None, U)(program)

    def loc(name):
        return gl('GetUniformLocation', I, U, S)(program, name.encode())

    atlases = [(stage/'cloud.rgba','cloud',1536,1344),(grain or stage/'grain.rgba','grain',512,512)]
    if not legacy:
        atlases.append((stage/'bankField.rgba','bankField',1536,896))
    for unit, (data, name, w, h) in enumerate(atlases):
        assert data.stat().st_size==w*h*4
        gl('ActiveTexture', None, U)(0x84c0 + unit)
        lib.glBindTexture(0xde1, unit+1)
        lib.glTexImage2D(0xde1, 0, 0x8058, w, h, 0, 0x1908, 0x1401, data.read_bytes())
        for key in (0x2800,0x2801):
            lib.glTexParameteri(0xde1, key, 0x2601)
        gl('Uniform1i', None, I, I)(loc('materialParams_'+name),unit)
    lib.glViewport(0,0,WIDTH,HEIGHT)
    assert lib.glGetError() == 0

    def draw(n, quality=.5, mode=0, benchmark=False):
        pose = sky.shot(n)
        for key, value in (("airEye", [*pose["eye"],pose["pixels"]]),
                           ("airStar", [*pose["star"],pose["depth"]]),
                           ("star", [pose["x"],pose["y"],0,0]),
                           ("eye", sky.studio(pose["eye"])),
                           ("airFront", pose["f"]), ("airUp",pose["up"]), ("airRight",pose["r"])):
            gl('Uniform%df' % len(value), None, I, *([F]*len(value)))(loc('materialParams.'+key), *value)
        gl('Uniform4f', None, I, F, F, F, F)(loc("clockTime"), n, float(mode), pose["travel"], quality)
        lib.glDrawArrays(4,0,3)
        if benchmark:
            import time
            lib.glFinish()
            start = time.perf_counter()
            for _ in range(12):
                lib.glDrawArrays(4,0,3)
            lib.glFinish()
            print("GL draw ms",n,round((time.perf_counter()-start)*1000/12,3))
        pixels = np.empty((HEIGHT, WIDTH, 4), np.uint8)
        lib.glReadPixels(0,0,WIDTH,HEIGHT,0x1908,0x1401,P(pixels.ctypes.data))
        assert lib.glGetError() == 0
        return pixels.astype("f")/255
    return draw



def reference(n):
    p = sky.shot(n)
    param=np.hstack([sky.studio(p['eye']),p['f'],p['r'],p['up'],sky.studio(p['star']),
                     p['pixels'],p['travel']]).astype('f')
    return sky.gpu().run('bank_probe',WIDTH,HEIGHT,WIDTH,HEIGHT,float(n),param)


def check_bank(draw):
    pick, expected, tint, radius=np.stack([reference(n) for n in range(169,195)]).transpose(3,0,1,2)
    changed=(pick[1:] != pick[:-1]) & (np.minimum(radius[1:],radius[:-1]) > 1.36)

    def report(fog):
        cover=np.minimum(fog[1:],fog[:-1])[changed]
        quantiles=np.percentile(cover,[1,50])
        wisp=np.array([fog[13,144:149,30:36].mean(),fog[13,165:170,29:32].mean(),
                       fog[13,162:172,42:55].mean()])
        error=np.abs(expected[5:22]-fog[5:22]).mean()
        print("cut n/p01/p50",cover.size,quantiles.round(4),"F182 rear/left/front",wisp.round(3),
              "opacity MAE",round(float(error),5))
        return quantiles,wisp,error

    report(expected)
    for q in (0.5,0.,1.):
        samples=np.stack([draw(n,q,2) for n in range(169,195)])
        fog=samples[:,:,:,3]
        quantiles,wisp,error=report(fog)
        assert quantiles[0]>.9 and quantiles[1]>.98
        assert wisp[0]>.80 and wisp[1]>.55 and wisp[2]<.12
        assert error<.025 and fog[radius<.82].max()<.17
        assert fog[15,136:141,78:88].mean()<.35 and fog[18,151:157,20:26].mean()<.45
        assert fog[[0,-1]].max()==0 and fog.mean((1,2)).max()<.68
        # 线性预乘，不含星核附加相位光。
        light=(samples[:,:,:,:3].mean(3)/np.maximum(.01,fog))[fog>.6]
        print("dense light mean/std",light.mean(),light.std(),"reference",tint[expected>.6].mean())
        assert .08<light.mean()<.25 and light.std()>.014


def tone(rgb):
    s=rgb*.82
    return np.clip(s*(2.51*s+.03)/(s*(2.43*s+.59)+.14),0,1)**(1/2.2)


def check_cloud(draw, legacy):
    tests=(0,19,50,71,80,86,89,93,98,102,108,114,120,132,145,158,170,182,190,206)
    errors=[]
    print("n ref RGB / test RGB / MAE / transmittance MAE / opacity")
    for n in tests:
        air=draw(n)
        direct=draw(n,.5,1)[:,:,0]
        if n<=114:
            raw=sky.clouds(n,WIDTH,HEIGHT)
            target=tone(raw[:,:,:3])
            output=air[:,:,:3]
            err=np.abs(target-output).mean()
            errors.append(err)
            print(n, target.mean((0,1)).round(3),output.mean((0,1)).round(3),round(float(err),4),
                  round(float(np.abs(raw[:,:,3]-direct).mean()),4),air[:,:,3].mean())

        else:
            print(n,"edge/center opacity",air[:,:12,3].mean(),air[:,39:51,3].mean(),"visibility",direct.mean())
        assert np.all(air[:,:,:3]<=air[:,:,3:]+.005)
    print("cloud MAE", np.mean(errors))
    if not legacy:
        assert np.mean(errors)<.075, "云体平均误差越界"
        assert abs(draw(114)[:,:,3].mean()-.71)<.08
        assert np.abs(draw(101.5)-draw(101.51)).mean()<.02


def phone(draw,path):
    """原生像素取样；仅保留一张缩略联图，不落帧序列。"""
    from PIL import Image
    sheet=Image.new('RGB',(6*132,4*293))
    def paste(x,y,rgb):
        frame=Image.fromarray((255*np.clip(rgb,0,1)).astype('u1'))
        sheet.paste(frame.resize((132,293),Image.Resampling.LANCZOS),(132*x,293*y))
    for j,n in enumerate((0,71,86,93,108,114)):
        actual=draw(n,benchmark=True)
        expected=tone(sky.clouds(n,WIDTH,HEIGHT)[:,:,:3])
        print("cloud",n,"MAE",np.abs(actual[:,:,:3]-expected).mean())
        paste(j,0,expected)
        paste(j,1,actual[:,:,:3])
    for j,n in enumerate((178,180,182,184,187,190)):
        actual=draw(n,mode=2)
        expected=reference(n)[:,:,1]
        print("bank",n,"A MAE",np.abs(actual[:,:,3]-expected).mean())
        paste(j,2,np.repeat(expected[:,:,None],3,axis=2))
        paste(j,3,draw(n,benchmark=True)[:,:,:3])
    sheet.save(path,quality=83)
    for n in (89,93):
        p=sky.shot(n)
        head=np.array([p['x'],p['y']])
        axis=sky.project(p,p['star']+sky.AXIS)-head
        x,y=np.int32([head,head+axis*263/np.linalg.norm(axis)]).T
        for q in (0.,.5,1.):
            a,b=draw(n,q,1)[y,x,0]
            print("phone sweep",n,q,a,b)
            assert (a<.4 and b>.75) if n==89 else (b<.4 and a>.75)


def check_sweep(draw):
    for q in (.5,0.,1.):
        for n in (89,93):
            p=sky.shot(n)
            head=np.array([p['x'],p['y']])
            axis=sky.project(p,p['star']+sky.AXIS)-head
            x,y=np.int32(np.array([head,head+axis*263/np.linalg.norm(axis)])/8).T
            a,b=draw(n,q,1)[y,x,0]
            print("sweep",n,q,a,b)
            assert (a<.4 and b>.75) if n==89 else (b<.4 and a>.75)
        for n in range(115,197):
            p=sky.shot(n)
            vis=draw(n,q,1)[:,:,0]
            assert vis[int(p['y']/8),int(p['x']/8)]>.65, (n,q)
            if n>=145: assert vis.mean()>.95
        assert draw(158,q)[:,:12,3].mean()>.10
        assert draw(220,q).max()==0


def check_focus(draw):
    """与审片同尺寸，隔离星光，用 CUDA 单帧作为云层自身的参照。"""
    def measure(rgb):
        y = (rgb[:,:,:3] @ np.array([.299,.587,.114], 'f')) * 255
        near = y[614:997,160:387]
        return np.array([np.abs(near[:,4:]-near[:,:-4]).mean(),
                         np.abs(near[4:]-near[:-4]).mean(),
                         y[144:550,:177].mean(), near.mean(), y.std()])
    errors=[]
    for n in (88,92,95,98,102,108):
        ref=measure(tone(sky.clouds(n,WIDTH,HEIGHT)[:,:,:3]))
        stats=measure(draw(n))
        print("frame, CUDA / GL, near dx/dy, upper-left Y, near Y, contrast",
              n,ref.round(2),stats.round(2))
        if n in (95,98):
            errors.append(stats[:2]/ref[:2])
    assert np.max(errors)<1.7


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('source',type=Path)
    parser.add_argument('--stage',type=Path,default=ATLAS.parent)
    parser.add_argument('--shore',type=Path,default=SHADER.with_name('shore.glsl'))
    parser.add_argument('--old',type=Path)
    parser.add_argument('--preview')
    parser.add_argument('--focus',action='store_true')
    args=parser.parse_args()
    if args.old and args.preview:
        parser.error("--old 只用于旧稿契约检查，不生成预览")
    if args.old: SHADER=args.old
    sys.path.insert(0,str(args.source))
    sys.dont_write_bytecode=True
    os.environ["STUDY_TMP"]=os.environ.get('SHIYUN_WORK', str(ROOT / 'app/build/tmp/shiyun/heaven'))
    import sky
    if args.focus:
        WIDTH, HEIGHT = 468, 1040
        check_focus(setup_gl(args.stage,args.shore,False))
    elif args.preview:
        WIDTH, HEIGHT = 720, 1600
        phone(setup_gl(args.stage,args.shore,False),args.preview)
    else:
        draw=setup_gl(args.stage,args.shore,args.old is not None)
        check_cloud(draw, args.old is not None)
        check_bank(draw)
        check_sweep(draw)
    print("PASS")
