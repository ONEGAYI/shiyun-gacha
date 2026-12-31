"""导出可编辑的青花碟、青釉碗和茶香卤蛋范例。不重建舞台，也不改作者原稿。"""
import argparse
from io import BytesIO
import json
from pathlib import Path
import shutil
import struct
import sys

import numpy as np
from PIL import Image

import template_shapes

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS / "breakfast"))
from kitchen import Kitchen
from tray_core import _normals


class Template:
    """一个部件一个可独立选择的网格和材质，导出时不焊接 UV 缝。"""

    def __init__(self):
        self.data = bytearray()
        self.doc = dict(asset=dict(version="2.0", generator="Shiyun"), scene=0, scenes=[dict(nodes=[])],
                        nodes=[], meshes=[], materials=[], accessors=[], bufferViews=[])

    def view(self, data):
        views = self.doc["bufferViews"]
        views.append(dict(buffer=0, byteOffset=len(self.data), byteLength=len(data)))
        self.data.extend(data)
        self.data.extend(bytes(-len(self.data) % 4))
        return len(views)-1

    def accessor(self, values, indices=False, bounds=False):
        a = np.asarray(values, dtype="<u2" if indices else "<f4")
        accessor = dict(bufferView=self.view(a.tobytes()), count=len(a), componentType=5123 if indices else 5126,
                        type="SCALAR" if indices else "VEC" + str(a.shape[1]))
        if bounds:
            accessor.update(min=a.min(axis=0).tolist(), max=a.max(axis=0).tolist())
        self.doc["accessors"].append(accessor)
        return len(self.doc["accessors"])-1

    def part(self, name, points, faces, rough, texture=None, tint=None, color=(1., 1., 1.)):
        doc = self.doc
        k = len(doc["meshes"])
        # 法线跨过旋转体接缝，UV 仍保留两侧各自的值。
        _, ids, weld = np.unique(points.round(7), axis=0, return_index=True, return_inverse=True)
        normals = _normals(points[ids], weld[faces])[weld]
        attrs = dict(POSITION=self.accessor(points, bounds=True), NORMAL=self.accessor(normals))
        pbr = dict(metallicFactor=0., roughnessFactor=rough, baseColorFactor=[*color, 1.])
        if tint is not None:
            attrs["COLOR_0"] = self.accessor(tint)
        if texture is not None:
            uv, image = texture
            attrs["TEXCOORD_0"] = self.accessor(uv)
            out = BytesIO()
            image.save(out, format="PNG")
            j = len(doc.setdefault("textures", []))
            doc.setdefault("images", []).append(dict(name=name, mimeType="image/png",
                                                      bufferView=self.view(out.getvalue())))
            doc["textures"].append(dict(source=j))
            pbr["baseColorTexture"] = dict(index=j)
        doc["materials"].append(dict(name=name, pbrMetallicRoughness=pbr))
        primitive = dict(attributes=attrs, material=k, indices=self.accessor(faces.ravel(), indices=True))
        doc["meshes"].append(dict(name=name, primitives=[primitive]))
        doc["nodes"].append(dict(name=name, mesh=k))
        doc["scenes"][0]["nodes"].append(k)

    def save(self, file):
        self.doc["buffers"] = [dict(byteLength=len(self.data))]
        header = json.dumps(self.doc, separators=(",", ":")).encode()
        header += b" " * (-len(header) % 4)
        with file.open("xb") as f:
            f.write(struct.pack("<4sIII4s", b"glTF", 2, 28 + len(header) + len(self.data), len(header), b"JSON"))
            f.write(header)
            f.write(struct.pack("<I4s", len(self.data), b"BIN\0"))
            f.write(self.data)


def textured_mesh(image, *parts):
    xyz, uv, indices = template_shapes.indexed(image, *parts)
    assert np.isfinite(xyz).all() and np.ptp(xyz, axis=0).min() > .05
    assert len(xyz) == len(uv) and np.array_equal(np.unique(indices), np.arange(len(xyz)))
    assert uv.min() >= 0 and uv.max() <= 1
    # 原模板的底色取自 JPEG。保留同样的压缩与解码，但无需写入临时 GLB。
    with BytesIO() as data:
        image.save(data, format="JPEG", quality=95, subsampling=0)
        with Image.open(data) as texture:
            assert texture.format == "JPEG" and texture.mode == "RGB"
            return xyz, uv, indices.reshape(-1, 3), texture.copy()


def plates(out):
    p, uv, f, glaze = textured_mesh(*template_shapes.plate())
    scale = .2 / .944  # 青花盘直径 20 cm；GLB 以米为单位
    plate = (p.astype(float) + (0., .064, 0.)) * scale
    blank = Template()
    blank.part("plate", plate, f, .24, (uv, glaze))
    blank.save(out / "plate.glb")

    lat = np.linspace(-np.pi/2, np.pi/2, 49)
    profile = np.column_stack((.196*np.sin(lat), .15*np.cos(lat)*(1.-.11*np.sin(lat))))
    e, st, faces, tea = textured_mesh(*template_shapes.egg(profile))
    a, b = -.51, -1.39
    turn = np.array([[np.cos(a), 0., np.sin(a)], [0., 1., 0.], [-np.sin(a), 0., np.cos(a)]])
    tilt = np.array([[np.cos(b), -np.sin(b), 0.], [np.sin(b), np.cos(b), 0.], [0., 0., 1.]])
    egg = e @ (turn @ tilt).T
    egg[:, 1] -= egg[:, 1].min()
    # 示例的接触暗部存在顶点色，不污染可复用的盘纹，也不烘入桌面或相机方向。
    shade = np.exp(-((p[:, 0]/.164)**2 + (p[:, 2]/.14)**2))
    glaze_tint = 1. - .67 * shade * (p[:, 1] >= 0.)
    tea_tint = 1. - .55 * np.exp(-egg[:, 1]/.07)
    served = Template()
    served.part("plate", plate, f, .24, (uv, glaze), np.repeat(glaze_tint[:, None], 3, axis=1))
    served.part("egg", (egg+(0., .064, 0.))*scale, faces, .39, (st, tea),
                np.repeat(tea_tint[:, None], 3, axis=1), (1., .79, .56))
    served.save(out / "tea-egg.glb")


def bowl(out):
    k = Kitchen()
    k.bowl()
    obj = Template()
    for piece, name in zip(k.parts, ("bowl", "gold", "indigo", "jade"), strict=True):
        x, y, z = np.asarray(piece.verts).T
        p = np.column_stack((x, z + 6., -y)) / 100
        srgb = np.asarray(piece.colors) / 255.
        linear = np.where(srgb <= .04045, srgb/12.92, ((srgb+.055)/1.055)**2.4)
        obj.part(name, p, np.asarray(piece.faces), piece.rough, tint=linear)
    obj.save(out / "bowl.glb")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="新的空目录")
    out = parser.parse_args().out
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        parser.error(f"{out} 非空，请另选目录以保护已有作品")
    plates(out)
    bowl(out)
    shutil.copytree(TOOLS / "pack/example", out / "tea-pack")
    print(f"模板与示例：{out}")


if __name__ == "__main__":
    main()
