"""仅供 Windows 上离屏验证开场；不改系统桌面，不需要安装额外 OpenGL 包。"""
import ctypes as c

from PIL import Image


class Stage:
    def __init__(self, root):
        shader = (root / "app/src/main/materials/celestial.glsl").read_text(encoding="utf8")
        hand = Image.open(root / "art/celestial/hand.png").convert("RGBa")
        self.window, self.dc, self.rc = self.context()
        program = gl('CreateProgram')
        self.program = program
        for kind, source in [
            (0x8B31, """#version 410
            void main(){
                gl_Position=vec4(gl_VertexID==1?3.:-1.,gl_VertexID==2?3.:-1.,0.,1.);
            }"""),
            (0x8B30, """#version 410
            uniform sampler2D materialParams_hand, materialParams_grain;
            uniform float cut, n;
            out vec4 color;
            """ + shader + """
            void main(){
                vec2 px=gl_FragCoord.xy;
                vec4 clock=vec4(n,1.,n,1.);
                float visibility=1.;
                vec4 air=vec4(vec3(64.,92.,124.)/255.,1.);
                color=vec4(celestial16(air.rgb,px,clock,air,visibility,cut),1.);
            }""")
        ]:
            obj = gl('CreateShader', kind)
            gl('ShaderSource', obj, 1, c.byref(c.c_char_p(source.encode())), None)
            gl('CompileShader', obj)
            check('Shader', obj, 0x8B81)
            gl('AttachShader', program, obj)
        gl('LinkProgram', program)
        check('Program', program, 0x8B82)
        gl('UseProgram', program)
        gl('Viewport', 0, 0, 720, 1600)
        self.texture(0, 'hand', hand.width, hand.height, hand.tobytes())
        self.texture(1, 'grain', 1, 1, bytes([111, 130, 129, 128]))

    @staticmethod
    def context():
        # 隐藏的独立窗口，片元坐标原点直接对应 Android 画面左上角。
        user, gdi = c.windll.user32, c.windll.gdi32
        user.CreateWindowExW.restype = c.c_void_p
        user.GetDC.restype = c.c_void_p
        GL.wglCreateContext.restype = c.c_void_p
        window = c.c_void_p(user.CreateWindowExW(0, 'STATIC', '', 0x80000000, 0, 0,
                                                720, 1600, None, None, None, None))
        dc = c.c_void_p(user.GetDC(window))
        # PIXELFORMATDESCRIPTOR: PFD_SUPPORT_OPENGL | PFD_DRAW_TO_WINDOW
        desc = c.create_string_buffer(bytes([40, 0, 1, 0, 36, 0, 0, 0, 0, 32]), 40)
        fmt = gdi.ChoosePixelFormat(dc, desc)
        if not window or not fmt or not gdi.SetPixelFormat(dc, fmt, desc):
            raise RuntimeError("无法创建 OpenGL 窗口")
        rc = c.c_void_p(GL.wglCreateContext(dc))
        if not rc or not GL.wglMakeCurrent(dc, rc):
            raise RuntimeError("无法创建 OpenGL 上下文")
        return window, dc, rc

    def close(self):
        GL.wglMakeCurrent(None, None)
        GL.wglDeleteContext(self.rc)
        c.windll.user32.ReleaseDC(self.window, self.dc)
        c.windll.user32.DestroyWindow(self.window)

    def location(self, name):
        return gl("GetUniformLocation", self.program, name.encode())

    def texture(self, unit, name, w, h, data):
        gl("ActiveTexture", 0x84C0+unit)
        gl("BindTexture", 0x0DE1, unit+1)
        for wrap in (0x2802, 0x2803):
            gl("TexParameteri", 0x0DE1, wrap, 0x2901 if name == 'grain' else 0x812F)
        gl("TexImage2D", 0x0DE1, 0, 0x8058, w, h, 0, 0x1908, 0x1401, data)
        gl("GenerateMipmap", 0x0DE1)
        gl("Uniform1i", self.location('materialParams_'+name), unit)

    def frame(self, cut, n):
        gl("Uniform1f", self.location('cut'), c.c_float(cut))
        gl("Uniform1f", self.location('n'), c.c_float(n))
        gl("DrawArrays", 4, 0, 3)
        data = c.create_string_buffer(720*1600*3)
        gl("ReadPixels", 0, 0, 720, 1600, 0x1907, 0x1401, data)
        error = gl('GetError')
        if error:
            raise RuntimeError(f"OpenGL: {error:#x}")
        return Image.frombytes('RGB', (720, 1600), data.raw)


GL = c.windll.opengl32
GL.wglGetProcAddress.restype = c.c_void_p


def gl(name, *args):
    func = getattr(GL, 'gl'+name, None)
    if not func:
        address = GL.wglGetProcAddress(('gl'+name).encode())
        if not address:
            raise RuntimeError(name)
        func = c.CFUNCTYPE(c.c_int)(address)
    return func(*args)


def check(kind, obj, status):
    ok = c.c_int()
    gl("Get"+kind+"iv", obj, status, c.byref(ok))
    if not ok.value:
        log = c.create_string_buffer(4096)
        gl("Get"+kind+"InfoLog", obj, len(log), None, log)
        raise RuntimeError(log.value.decode())
