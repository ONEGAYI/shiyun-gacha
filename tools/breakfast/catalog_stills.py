"""从手机食器静止时的 TR01 实模拍摄透明菜品照。python -B catalog_stills.py <mesh> <catalog>"""
from io import BytesIO
from math import ceil, cos, floor, radians, sin
from pathlib import Path
import struct
import sys

from numba import njit
import numpy as np
from PIL import Image


SIZE = (192, 152)
TILT = radians(39)


@njit
def _raster(points, vertices, faces, width, height):
    """正交投影，深度越大越近；保留最前一层的法线、材质和图集坐标。"""
    depth = np.full((height, width), -np.inf)
    pixels = np.empty((height, width, 11), np.float32)
    for a, b, c in faces:
        x0, y0, z0 = points[a]
        x1, y1, z1 = points[b]
        x2, y2, z2 = points[c]
        det = (x1-x0)*(y2-y0) - (x2-x0)*(y1-y0)
        if det == 0:
            continue
        # 使用原件的固定机位后，候选网格有可能超出画幅。
        left = max(0, ceil(min(x0, x1, x2)))
        right = min(width, floor(max(x0, x1, x2))+1)
        for y in range(max(0, ceil(min(y0, y1, y2))), min(height, floor(max(y0, y1, y2))+1)):
            for x in range(left, right):
                u = ((x-x0)*(y2-y0) - (y-y0)*(x2-x0))/det
                v = ((y-y0)*(x1-x0) - (x-x0)*(y1-y0))/det
                w = 1.-u-v
                if min(u, v, w) < -1e-8:
                    continue
                z = w*z0 + u*z1 + v*z2
                if z <= depth[y, x]:
                    continue
                depth[y, x] = z
                for i in range(3, 14):
                    value = w*vertices[a, i] + u*vertices[b, i] + v*vertices[c, i]
                    # 屏幕 Y 向下，det > 0 为背面；与手机一致地翻转薄片背面的法线。
                    pixels[y, x, i-3] = -value if det > 0 and i < 6 else value
    return np.isfinite(depth), pixels


def _light(samples, texture, tilt):
    # 沿用 TrayGLShaders 的 sRGB 乘色、面皮柔光和环境遮蔽。无贴图时 V 不是 UV。
    normals = samples[:, :3]
    normals /= np.maximum(1e-8, np.linalg.norm(normals, axis=1, keepdims=True))
    nx, ny, nz = normals.T
    base = samples[:, 3:6]
    rough, ao, _, u, v = samples[:, 6:].T
    if texture is not None:
        height, width = texture.shape[:2]
        mask = u >= 0
        x = np.clip(u[mask]*width, 0, width-1).astype(int)
        y = np.clip(v[mask]*height, 0, height-1).astype(int)
        base[mask] *= texture[y, x]/255.
    flour = np.where(u < 0, np.maximum(0., v), 0.)
    base += flour[:, None] * .43 * (np.array([1., .97, .93]) - base)

    # 左后方暖窗光勾勒褶皱，前方青色反光照亮碗足，保留食物贴盘的暗边。
    sky = (.5 + .5*ny)[:, None]
    fill = [.24, .29, .29] + sky*[.30, .27, .28]
    key = -.57*nx + .76*ny - .31*nz
    diffuse = np.maximum(0., .12 + .88*key)
    diffuse += flour * (.5 + .5*key - diffuse)
    rgb = base*base * (fill + diffuse[:, None]*[.82, .68, .52])
    shine = ((1.-rough)*(1.-.38*flour))**2
    eye = ny*sin(tilt) + nz*cos(tilt)
    half = np.maximum(0., (key+eye)/(2.+2.*(.76*sin(tilt)-.31*cos(tilt)))**.5)
    sun = half**(14.+240.*shine) * (.025+.57*shine)
    # 在近乎竖直的釉面映出一道窄窗，避免瓷杯、碗壁看起来像一条灰带。
    pane = np.maximum(0., 1.-((2.*eye*nx+.64)/.22)**2)**2
    sun += .45*shine**2*pane*np.clip(4.*eye, 0., 1.)*np.clip(1.-2.*ny, 0., 1.)
    rim = (1.-np.clip(eye, 0., 1.))**3 * (.032+.17*shine)
    rgb += sun[:, None]*[1., .91, .72] + rim[:, None]*sky*[.85, .95, 1.]
    rgb *= (ao*(.27+.73*ao) + flour*.5*ao*(1.-ao))[:, None]
    peak = np.maximum(rgb-.79, 0.)
    return np.rint(255.*np.sqrt(rgb - peak*peak/(.21+peak))).astype(np.uint8)


class Tray:
    """同一份 TR01 多次取景时只解码一次图集。"""

    def __init__(self, data):
        magic, count, size, png = struct.unpack_from("<4siii", data)
        end = 16 + count*56 + size*4
        if magic != b"TR01" or len(data) != end+png:
            raise ValueError("食器格式须与 tray_core.pack 一致")
        self.vertices = np.frombuffer(data, "<f4", count*14, 16).reshape(-1, 14)
        self.faces = np.frombuffer(data, "<u4", size, 16+count*56).reshape(-1, 3)
        if self.faces.max() >= count:
            raise ValueError("食器顶点索引越界")
        self.texture = None
        if png:
            with Image.open(BytesIO(data[end:])) as image:
                self.texture = np.asarray(image.convert("RGB"))

    def _project(self, tilt):
        # TR01 的 +Y 朝上、+Z 朝镜头。
        x, y, z = self.vertices[:, :3].astype(float).T
        return np.column_stack((x, z*sin(tilt)-y*cos(tilt), y*sin(tilt)+z*cos(tilt)))

    def photo(self, size, tilt, *, reference=None):
        """按指定画幅和俯角（弧度）拍摄。对照时锁定原件的中心和缩放，不把形变重新拉满。"""
        points = self._project(tilt)
        frame = points[:, :2]
        bounds = frame if reference is None else reference._project(tilt)[:, :2]
        extent = np.array(size)*3
        center = .5*(bounds.min(axis=0)+bounds.max(axis=0))
        scale = .92/np.max(np.ptp(bounds-center, axis=0)/extent)
        frame -= center
        frame *= scale
        frame += (extent-1)*.5
        visible, pixels = _raster(points, self.vertices, self.faces, *extent)
        rgba = np.zeros((*visible.shape, 4), np.uint8)
        rgba[visible, :3] = _light(pixels[visible], self.texture, tilt)
        rgba[visible, 3] = 255
        return Image.fromarray(rgba).resize(size, Image.Resampling.LANCZOS)


def thumbnail(data):
    still = Tray(data).photo(SIZE, TILT)
    # 压掉缩图后相邻的色阶噪声；RGB 最大误差为 1，透明边保留 8 位。
    return still.point([round(i/3)*3 for i in range(256)]*3 + list(range(256)))


def render(mesh, out):
    paths = sorted(mesh.glob("*.tray"))
    if not paths:
        raise ValueError(f"{mesh} 未找到 .tray 食器")
    out.mkdir(parents=True, exist_ok=True)
    for path in paths:
        dest = out / (path.stem+".png")
        thumbnail(path.read_bytes()).save(dest)
        print("CATALOG", path.stem, dest.stat().st_size, "bytes", flush=True)


if __name__ == "__main__":
    render(Path(sys.argv[1]), Path(sys.argv[2]))
