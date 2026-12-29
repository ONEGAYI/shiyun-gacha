"""TR01 的旧图集和 TR02 的逐槽索引表。限制与 Android TrayGLMesh 一致。"""
from dataclasses import dataclass
import re
import struct

from sypack import SEG, check_image, require

try:
    import numpy as np
except ImportError:
    raise ValueError("处理模型请先安装 NumPy（见 tools/art/requirements.txt）")


MAX_POINTS = 65535
MAX_INDICES = 75000 * 3
MAX_SLOTS = 16


def check_png(data):
    # 图像解码器读完像素后可能不再检查 IEND。
    require(data[:8] == b"\x89PNG\r\n\x1a\n" and data[-12:] == b"\0\0\0\0IEND\xaeB\x60\x82",
            "内嵌 PNG 不完整，请重新导出")


@dataclass(frozen=True)
class Slot:
    name: str
    layout: str | None
    count: int
    mapped: bool


def encode(vertices, indices, slots):
    data = bytearray(struct.pack("<4sIII", b"TR02", len(vertices), indices.size, len(slots)))
    data.extend(vertices.astype("<f4").tobytes())
    data.extend(indices.astype("<u4").tobytes())
    for slot in slots:
        name = slot.name.encode()
        layout = (slot.layout or "").encode()
        require(len(name) <= 60 and len(layout) <= 255, f"{slot.name}：槽名或布局过长")
        data.extend(struct.pack("<IBBB", slot.count, len(name), len(layout), slot.mapped))
        data.extend(name + layout)
    validate(data)
    return bytes(data)


def read_slots(data, pos, count, total):
    require(1 <= count <= MAX_SLOTS, "材质槽须为 1 至 16 个")
    slots = []
    names = set()
    for _ in range(count):
        require(pos + 7 <= len(data), "材质槽记录不完整")
        size, a, b, uv = struct.unpack_from("<IBBB", data, pos)
        pos += 7
        require(3 <= size <= total and size % 3 == 0 and pos + a + b <= len(data) and uv <= 1,
                "材质槽范围或长度错误")
        name = data[pos:pos+a].decode()
        layout = data[pos+a:pos+a+b].decode() or None
        require(re.fullmatch(SEG, name) and name not in names, "材质槽名无效或重复")
        if layout is not None:
            require(uv and layout == layout.strip() and
                    not re.search(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]", layout), f"材质槽 {name} 布局错误")
        slots.append(Slot(name, layout, size, bool(uv)))
        names.add(name)
        total -= size
        pos += a+b
    require(pos == len(data) and total == 0, "材质槽须覆盖全部面且无多余数据")
    return slots


def validate(data):
    require(len(data) >= 16, "模型文件头不完整")
    version, n, m, tail = struct.unpack_from("<4sIII", data)
    require(version in (b"TR01", b"TR02"), "请使用 TR01 或 TR02 模型")
    require(3 <= n <= MAX_POINTS and 3 <= m <= MAX_INDICES and m % 3 == 0,
            "最多 65535 点、75000 个三角面")
    end = 16 + n*56 + m*4
    require(end <= len(data), "模型长度错误")
    slots = []
    if version == b"TR01":
        require(tail <= 4*1024*1024 and end + tail == len(data), "TR01 图集长度错误或超过 4 MiB")
        if tail:
            check_png(memoryview(data)[end:])
            check_image("atlas.png", data[end:])
    else:
        slots = read_slots(data, end, tail, m)
    v = np.frombuffer(data, "<f4", n*14, 16).reshape(-1, 14)
    indices = np.frombuffer(data, "<u4", m, 16 + n*56)
    require(indices.max() < n, "模型索引越界")
    require(len(np.unique(indices)) == n, "请删除未使用的顶点")
    require(np.isfinite(v).all(), "模型含非有限值")
    x, y, z = v[:, :3].T
    require(abs(y.min()) <= .00001 and max(abs(x.min()+x.max()), abs(z.min()+z.max())) <= .0001
            and abs(max(np.ptp(x), np.ptp(z))-1.) <= .0001, "模型应居中、底足落在 Y=0、直径为 1")
    require(y.max() <= .65001 and (v[y <= .00001, 11] == 0).all(), "高度越界或底足可移动")
    lengths = (v[:, 3:6].astype(float)**2).sum(axis=1)
    require(((lengths >= .99) & (lengths <= 1.01)).all(), "模型法线未归一化")
    require(((v[:, 6:12] >= 0) & (v[:, 6:12] <= 1)).all(), "模型材质或活动权重越界")
    u, t = v[:, 12:].T
    require(((u >= -1) & (u <= 1) & (t >= np.where(u < 0, -1, 0)) & (t <= 1)).all(), "模型 UV 越界")
    faces = indices.reshape(-1, 3)
    require((np.ptp(v[faces, 11], axis=1) == 0).all(), "同一面不能混用活动权重")
    mapped = u[faces] >= 0
    require((mapped == mapped[:, :1]).all(), "同一面不能混用 UV 与无纹理顶点")
    offset = 0
    for slot in slots:
        require((mapped[offset:offset+slot.count//3] == slot.mapped).all(), f"材质槽 {slot.name} 与面 UV 不符")
        offset += slot.count//3
    a, b, c = v[faces, :3].astype(float).transpose(1, 0, 2)
    require((np.cross(b-a, c-a) != 0).any(axis=1).all(), "存在零面积三角形")
    return slots
