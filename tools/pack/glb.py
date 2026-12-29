"""把一个静态 GLB 场景展平为一盘。只读内嵌 buffer，不解析外部 URL 或加载插件。"""
from io import BytesIO
import json
import math
import re
import struct

from sypack import MAX_BYTES, MAX_EDGE, SEG, require, unique, validate
from tray_model import MAX_INDICES, MAX_POINTS, MAX_SLOTS, Slot, check_png, encode
import numpy as np


def number(n, label, upper):
    require(type(n) is int and 0 <= n <= upper, f"{label} 越界（最大 {upper}）")
    return n


def vector(v, size):
    require(isinstance(v, list) and len(v) == size and
            all(type(a) in (int, float) and math.isfinite(a) for a in v), "变换或颜色应为有限数值")
    return np.array(v, dtype=float)


def transform(node):
    if "matrix" in node:
        require(not node.keys() & {"rotation", "scale", "translation"}, "节点不能同时使用 matrix 和分量变换")
        m = vector(node["matrix"], 16).reshape(4, 4).T
        require(np.array_equal(m[3], [0, 0, 0, 1]), "需要仿射变换矩阵")
        return m
    m = np.eye(4)
    x, y, z, w = vector(node.get("rotation", [0, 0, 0, 1]), 4)
    require(abs(x*x + y*y + z*z + w*w - 1) <= .0001, "节点旋转不是单位四元数")
    m[:3, :3] = [[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)],
                 [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)],
                 [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]]
    m[:3, :3] *= vector(node.get("scale", [1, 1, 1]), 3)
    m[:3, 3] = vector(node.get("translation", [0, 0, 0]), 3)
    return m


class Glb:
    def __init__(self, data):
        require(len(data) >= 28, "GLB 文件头不完整")
        tag, ver, size, n, kind = struct.unpack_from("<4sIII4s", data)
        require((tag, ver, size, kind) == (b"glTF", 2, len(data), b"JSON") and
                n % 4 == 0 and 28+n <= size and n <= 4*1024*1024, "请提供完整的 GLB 2.0，JSON 不超过 4 MiB")
        length, kind = struct.unpack_from("<I4s", data, 20+n)
        require(kind == b"BIN\0" and length % 4 == 0 and 28+n+length == size, "需要一个完整的 GLB 内嵌缓冲区")
        doc = self.doc = json.loads(data[20:20+n].decode(), object_pairs_hook=unique)
        require(doc["asset"]["version"] == "2.0" and not doc.get("extensionsRequired"),
                "请选择 glTF 2.0，无压缩、无必需扩展")
        require(not doc.get("animations") and not doc.get("skins"), "请导出已摆好的静态模型，不含动画和骨骼")
        buf, = doc["buffers"]
        used = number(buf["byteLength"], "内嵌缓冲区长度", length)
        require("uri" not in buf and length-used < 4 and all("uri" not in im for im in doc.get("images", [])),
                "请把所有网格和图片内嵌到 GLB")
        self.bin = memoryview(data)[28+n:28+n+used]

    def get(self, field, key):
        table = self.doc[field]
        require(isinstance(table, list), f"GLB {field} 需要数组")
        return table[number(key, field, len(table)-1)]

    def view(self, key):
        v = self.get("bufferViews", key)
        size = number(v["byteLength"], "bufferView 长度", len(self.bin))
        pos = number(v.get("byteOffset", 0), "bufferView 偏移", len(self.bin)-size)
        require(v["buffer"] == 0 and size > 0 and not v.get("extensions"), "请取消网格压缩并内嵌 buffer")
        return self.bin[pos:pos+size], v.get("byteStride")

    def values(self, key, semantic, count=None):
        a = self.get("accessors", key)
        index = semantic == "indices"
        n = number(a["count"], semantic, MAX_INDICES if index else MAX_POINTS)
        require(n > 0 and (count is None or n == count) and "sparse" not in a,
                f"{semantic} 数量错误或使用了稀疏存储")
        types = {"indices": ["SCALAR"], "POSITION": ["VEC3"], "NORMAL": ["VEC3"],
                 "COLOR_0": ["VEC3", "VEC4"], "TEXCOORD_0": ["VEC2"]}
        require(a["type"] in types[semantic], f"{semantic} 分量数量有误")
        cols = 1 if index else int(a["type"][-1])
        code = a["componentType"]
        norm = a.get("normalized", False)
        if index:
            valid = code in (5121, 5123, 5125) and norm is False
        else:
            valid = ((code == 5126 and norm is False) or (semantic in ("COLOR_0", "TEXCOORD_0")
                      and code in (5121, 5123) and norm is True))
        require(valid, f"{semantic} 数据类型或归一化设置有误")
        dtype = np.dtype({5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}[code])
        data, stride = self.view(a["bufferView"])
        offset = number(a.get("byteOffset", 0), "accessor 偏移", len(data))
        size = dtype.itemsize * cols
        require(stride is None or (not index and type(stride) is int and size <= stride <= 252 and stride % 4 == 0),
                f"{semantic} 的 byteStride 无效")
        stride = stride or size
        require(offset + (n-1)*stride + size <= len(data), f"{semantic} 访问越界")
        raw = np.ndarray((n, cols), dtype, data, offset, (stride, dtype.itemsize))
        if index:
            return raw.ravel()
        require(np.isfinite(raw).all(), f"{semantic} 含非有限值")
        return raw.astype(float) / (np.iinfo(dtype).max if norm else 1)

    def primitives(self):
        scene = self.get("scenes", self.doc.get("scene", 0))
        seen = set()

        def visit(i, parent, depth):
            require(depth <= 64 and i not in seen and len(seen) < 4096, "节点成环、重复、过深或超过 4096 个")
            seen.add(i)
            node = self.get("nodes", i)
            require("skin" not in node and "EXT_mesh_gpu_instancing" not in node.get("extensions", {}),
                    "请应用骨骼和实例后再导出")
            world = parent @ transform(node)
            if "mesh" in node:
                mesh = self.get("meshes", node["mesh"])
                for p in mesh["primitives"]:
                    require(p.get("mode", 4) == 4 and not p.get("targets") and not p.get("extensions"),
                            "只接受静态三角面，请关闭形态键和压缩")
                    yield p, world
            for child in node.get("children", []):
                yield from visit(child, world, depth+1)

        for root in scene["nodes"]:
            yield from visit(root, np.eye(4), 1)

    def texture(self, ref):
        from PIL import Image
        require(ref.get("texCoord", 0) == 0 and not ref.get("extensions"),
                "底色贴图请使用 TEXCOORD_0，先应用 UV 变换")
        tex = self.get("textures", ref["index"])
        image = self.get("images", tex["source"])
        fmt = {"image/png": "PNG", "image/jpeg": "JPEG"}.get(image["mimeType"])
        data, stride = self.view(image["bufferView"])
        require(fmt and stride is None, "贴图请内嵌静态 PNG 或 JPEG")
        if fmt == "PNG":
            check_png(data)
        out = BytesIO()
        try:
            with Image.open(BytesIO(data), formats=[fmt]) as im:
                require(max(im.size) <= MAX_EDGE and not im.is_animated, "底色贴图请用边长不超过 2048 的静态图片")
                im.convert("RGB").save(out, "PNG")
        except (OSError, Image.DecompressionBombError, SyntaxError, EOFError):
            raise ValueError("GLB 内嵌图片损坏，请重新导出")
        png = out.getvalue()
        require(len(png) <= 4*1024*1024, "单张贴图转 PNG 后不能超过 4 MiB，请减小尺寸")
        return png

    def part(self, primitive, world, material, moves):
        attrs = primitive["attributes"]
        pos = self.values(attrs["POSITION"], "POSITION")
        ids = self.values(primitive["indices"], "indices") if "indices" in primitive else np.arange(len(pos))
        require(len(ids) % 3 == 0 and ids.max() < len(pos), "三角面索引越界或数量有误")
        a = world[:3, :3]
        det = np.linalg.det(a)
        require(det != 0 and np.isfinite(det), "请消除零缩放或无效变换")
        if det < 0:
            ids = ids.reshape(-1, 3)[:, ::-1].ravel()
        # 不同材质可能共用同一个 POSITION accessor，分别保留各自实际引用的部分。
        if "NORMAL" in attrs:
            chosen, remap = np.unique(ids, return_inverse=True)
            normal = self.values(attrs["NORMAL"], "NORMAL", len(pos))[chosen] @ np.linalg.inv(a)
        else:
            require(len(ids) <= MAX_POINTS, "平面法线拆点后超过 65535 点，请导出法线")
            chosen, remap = ids, np.arange(len(ids))
            x, y, z = (pos[ids] @ a.T).reshape(-1, 3, 3).transpose(1, 0, 2)
            normal = np.repeat(np.cross(y-x, z-x), 3, axis=0)
        length = np.linalg.norm(normal, axis=1)
        require((length > 0).all(), "存在零法线或零面积三角形")
        v = np.ones((len(chosen), 14))
        v[:, :3] = pos[chosen] @ a.T + world[:3, 3]
        v[:, 3:6] = normal / length[:, None]
        base = vector(material.get("baseColorFactor", [1., 1., 1., 1.]), 4)
        require(((base >= 0) & (base <= 1)).all(), "底色乘子需在 0 和 1 之间")
        color = base[:3]
        if "COLOR_0" in attrs:
            tint = self.values(attrs["COLOR_0"], "COLOR_0", len(pos))
            require(((tint >= 0) & (tint <= 1)).all(), "顶点颜色越界")
            color = color * tint[chosen, :3]
        v[:, 6:9] = np.where(color <= .0031308, 12.92*color, 1.055*color**(1/2.4)-.055)
        roughness = material.get("roughnessFactor", 1.)
        require(type(roughness) in (int, float) and 0 <= roughness <= 1, "粗糙度应为 0 至 1 的数值")
        v[:, 9] = roughness
        v[:, 11] = moves
        v[:, 12:] = (self.values(attrs["TEXCOORD_0"], "TEXCOORD_0", len(pos))[chosen]
                      if "TEXCOORD_0" in attrs else -1.)
        if "TEXCOORD_0" in attrs:
            require(((v[:, 12:] >= 0) & (v[:, 12:] <= 1)).all(), "请将 UV 展开到 0 至 1，不支持平铺")
        return v, remap.ravel()


def compile_scene(scene, mobile, layouts):
    names = {}
    textures = {}
    vertices, groups = [], {}
    n = m = 0
    for primitive, world in scene.primitives():
        material_id = primitive.get("material")
        mat = scene.get("materials", material_id) if "material" in primitive else {}
        name = mat.get("name", "surface" if material_id is None else f"slot_{material_id}")
        require(isinstance(name, str) and re.fullmatch(SEG, name), f"材质槽 {name} 请用小写字母、数字、_ 或 -")
        require(mat.get("alphaMode", "OPAQUE") == "OPAQUE", f"槽 {name} 请使用不透明材质")
        paint = mat.get("pbrMetallicRoughness", {})
        mapped = "TEXCOORD_0" in primitive["attributes"]
        require(mapped or "baseColorTexture" not in paint, f"槽 {name} 缺少 TEXCOORD_0")
        if name not in names:
            require(len(names) < MAX_SLOTS, "每盘最多 16 个材质槽")
            names[name] = (material_id, mapped)
            groups[name] = []
            if "baseColorTexture" in paint:
                textures[name] = scene.texture(paint["baseColorTexture"])
        require(names[name] == (material_id, mapped), f"槽 {name} 重名或 UV 状态不一致")
        v, indices = scene.part(primitive, world, paint, name in mobile)
        vertices.append(v)
        groups[name].append(indices.astype(np.int64) + n)
        n += len(v)
        m += len(indices)
        require(n <= MAX_POINTS and m <= MAX_INDICES, "整盘最多 65535 点、75000 个三角面")
    require(vertices, "GLB 场景中没有网格")
    unknown = (mobile | layouts.keys()) - names.keys()
    require(not unknown, f"找不到材质槽：{', '.join(sorted(unknown))}")
    v = np.concatenate(vertices)
    low, high = v[:, :3].min(axis=0), v[:, :3].max(axis=0)
    diameter = max(high[0]-low[0], high[2]-low[2])
    require(diameter > 0, "模型没有水平占位")
    center = (low + high) * .5
    center[1] = low[1]
    v[:, :3] = (v[:, :3]-center) / diameter
    slots = [Slot(name, layouts.get(name), sum(map(len, faces)), names[name][1]) for name, faces in groups.items()]
    indices = np.concatenate([a for faces in groups.values() for a in faces])
    return encode(v, indices, slots), textures


def import_glb(path, source, food_id, mobile, specs):
    require(source.is_dir() and not source.is_symlink() and not source.is_junction(), "请指定资源包源目录")
    require(re.fullmatch(rf"{SEG}:food/{SEG}", food_id), "餐品 ID 请用 scope:food/name")
    require(path.stat().st_size <= MAX_BYTES, "GLB 不得超过 128 MiB")
    validate(source)
    layouts = {}
    for spec in specs:
        key, _, layout = spec.partition("=")
        require(key not in layouts and layout, "--layout 请使用不重复的 槽名=布局")
        layouts[key] = layout
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            data, textures = compile_scene(Glb(path.read_bytes()), set(mobile), layouts)
    except ImportError:
        raise ValueError("含图片时请先安装 Pillow（见 tools/art/requirements.txt）")
    except (TypeError, AttributeError, KeyError, IndexError, ArithmeticError, RecursionError, np.linalg.LinAlgError) as e:
        raise ValueError(f"GLB 数据或变换无效：{e}") from e
    folder = source / "assets" / food_id.replace(":food/", "/food/")
    files = {folder / "model.tray": data}
    files.update({folder / "textures" / (name + ".png"): png for name, png in textures.items()})
    for target in files:
        require(not target.exists(), f"{target} 已存在，请使用新的输出目录，不覆盖原件")
    written = []
    try:
        for target, content in files.items():
            target.parent.mkdir(exist_ok=True, parents=True)
            with target.open("xb") as out:
                written.append(target)
                out.write(content)
        return validate(source)
    except Exception:
        for target in written:
            target.unlink(missing_ok=True)
        raise
