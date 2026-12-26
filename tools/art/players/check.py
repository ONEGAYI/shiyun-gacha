"""校验 StageMesh 二进制接口及 V12 关键帧的屏幕投影。"""
import io
import json
import os
from pathlib import Path
import struct
import sys

import numpy as np
from PIL import Image

BUILD = Path(__file__).resolve().parents[3] / 'app/build'
STAGE = Path(os.environ.get('SHIYUN_STAGE', BUILD / 'generated/shiyun/assets/stage'))
NAMES = ("shell", "lid", "plate", "egg", "token")


def mesh(path):
    b = path.read_bytes()
    magic, ver, size, length, kind = struct.unpack_from("<4sIII4s", b)
    assert (magic, ver, size, kind) == (b"glTF", 2, len(b), b"JSON")
    doc = json.loads(b[20:20 + length])
    binary = b[28 + length:]
    assert struct.unpack_from("<I4s", b, 20 + length) == (len(binary), b"BIN\0")
    item, = doc["meshes"]
    prim, = item["primitives"]
    assert prim["mode"] == 4 and prim["material"] == 0

    def chunk(i):
        v = doc["bufferViews"][i]
        k = v.get("byteOffset", 0)
        assert k % 4 == 0 and v["buffer"] == 0 and k + v["byteLength"] <= len(binary)
        return binary[k:k + v["byteLength"]]

    def read(i, typ, count):
        a = doc["accessors"][i]
        assert a["type"] == typ and not a.get("byteOffset", 0)
        fmt = ({5123: "<u2", 5125: "<u4"} if count == 1 else {5126: "<f4"})[a["componentType"]]
        x = np.frombuffer(chunk(a["bufferView"]), fmt).reshape(a["count"], count)
        assert np.isfinite(x).all()
        return x

    xyz = read(prim["attributes"]["POSITION"], "VEC3", 3)
    uv = read(prim["attributes"]["TEXCOORD_0"], "VEC2", 2)
    f = read(prim["indices"], "SCALAR", 1).reshape(-1, 3)
    assert len(xyz) == len(uv) and np.array_equal(np.unique(f), np.arange(len(xyz)))
    assert uv.min() >= 0 and uv.max() <= 1 and np.ptp(xyz, axis=0).min() > .05
    img, = doc["images"]
    tex = Image.open(io.BytesIO(chunk(img["bufferView"])))
    assert tex.format in ("JPEG", "PNG") and tex.mode == "RGB"
    tex.load()
    return xyz, uv, f, tex


def on_lid(row, local):
    lid = row[29:45].reshape(4, 4)
    world = np.asarray(local) @ lid[:3, :3] + lid[3, :3]
    view = (world - row[:3]) @ row[3:12].reshape(3, 3).T
    depth = -view[..., 2]
    return (360, 800) + view[..., :2] * (1, -1) * row[12] / depth[..., None], depth


def motion(frames, path, track):
    # 独立于导出算法：母版 track 的笼盖轴心在合盖网格的 (0, .931, 0)。
    lid = np.array([on_lid(row, (0, .931, 0))[0] for row in frames[:135]])
    if track:
        source = json.loads(track.read_text(encoding="utf8"))[84:]
        assert len(source) == len(frames)
        error = np.linalg.norm(lid - [p["lid"] for p in source[:135]], axis=1)
        for start, stop in ((240,245), (246,251), (252,329), (330,339), (345,353), (354,374)):
            print(f"盖心 F{start}–{stop} 峰值误差 {max(error[start-240:stop-239]):.4f} px")
        assert error.max() < .005, (240 + error.argmax(), error.max())
        for name, offset in (("egg", 61), ("plate", 45)):
            points = []
            for row in frames[138:]:
                camera = row[3:12].reshape(3, 3) @ (row[offset+12:offset+15] - row[:3])
                points.append((360, 800) + (-1, 1)*camera[:2]*row[12]/camera[2])
            delta = np.linalg.norm(points - np.array([p[name] for p in source[138:]]), axis=1)
            print(f"{name} 原点峰值误差 {delta.max():.4f} px")
            assert delta.max() < .005

    assert np.allclose(frames[6:12, :13], frames[6, :13], atol=.0001)
    assert np.linalg.norm(frames[11,:3] - frames[12,:3]) > 4.8
    assert np.allclose(lid[[0,6,11,12,48,94,108]], (
        (360,1188.482), (360,1280.059), (360,1280.059), (360,966.779),
        (351.871,792.721), (370.522,806.4), (390.324,940.458)), atol=.003)
    for start, end in ((300,316), (330,334), (345,347)):
        stop = frames[start-240:end-239, 29:45]
        assert np.allclose(stop, stop[0], atol=1.e-5), (start, end)
    lead = np.fromfile(path / "lead.bin", "<f4").reshape(153, 2, 4, 4)
    assert np.isfinite(lead).all() and np.allclose(np.linalg.det(lead), 1)
    assert np.allclose(lead[:, :, :, 3], (0, 0, 0, 1))
    assert np.allclose(lead[196-87, 1], np.eye(4), atol=.00001)
    assert np.allclose(lead[-1, 1, 3, :3], (.019165, .061197, 0), atol=1.e-5)
    assert np.max(abs(lead[-1].ravel()-frames[0, 13:45])) < .004
    assert np.allclose(lead[170-87, 1, 3, :3], (-.024400, .079309, 0), atol=1.e-5)


def check(stage, path, track, flight=None):
    assert (path / "acting.bin").is_file(), "缺少 F240–471 表演"
    frames = np.fromfile(path / "acting.bin", "<f4").reshape(232, 93)
    assert np.isfinite(frames).all()
    basis = frames[:, 3:12].reshape(-1, 3, 3)
    assert np.allclose(basis @ basis.transpose(0, 2, 1), np.eye(3), atol=1.e-5)
    assert np.allclose(np.linalg.det(basis), 1)
    mat = frames[:, 13:].reshape(-1, 5, 4, 4)
    assert np.allclose(mat[:, :, :, 3], (0, 0, 0, 1))
    assert np.linalg.det(mat).min() > .90
    assert np.max(abs(np.diff(mat, axis=0))) < .60
    motion(frames, path, track)
    # 两版合同都锚定 F240，完整版不能误取收起星尾后的 F249。
    if flight:
        reference = json.loads(flight.read_text(encoding="utf8"))
        assert len(reference) == 241 and reference[240]["source"] == 240
        f = reference[240]
        old = np.r_[f["camera"], np.asarray(f["axes"]).T.ravel(), f["lens"]/.0225]
    else:
        values = np.fromfile(stage / "rail.bin", "<f4")
        if values.size == 250 * 40:
            old = values.reshape(250, 40)[240]
        else:
            assert values.size == 127 * 32, "不支持的镜头轨道尺寸"
            old = values.reshape(127, 32)[-1]
    assert np.allclose(old[:13], frames[0, :13], atol=.0001), (old[:13], frames[0, :13])
    data = [mesh(stage / "acting" / (k + ".glb")) for k in NAMES]
    count = sum(len(m[2]) for m in data)
    size = sum(p.stat().st_size for p in (stage / "acting").glob("*.glb"))
    print(count, "triangles,", size, "bytes")
    assert count <= 120000 and size <= 12 * 1024**2
    shell, lid = data[0][0], data[1][0]
    original = mesh(stage / "assets.glb")[0]
    assert np.allclose(lid.max(0)[1], original.max(0)[1])
    assert np.allclose(shell.max(0)[2], original.max(0)[2])
    # 每根屉条两端都在外沿；以真实顶面覆盖面积而非中心顶点数核对屉面。
    strips = shell[data[0][2]]
    strips = strips[(strips[:, :, 1].min(1) > .825) & (strips[:, :, 1].max(1) < .84)]
    area = np.cross(strips[:, 1]-strips[:, 0], strips[:, 2]-strips[:, 0])[:, 1]
    assert 2.3 < .5 * np.abs(area).sum() < 2.75
    # 盖底为弧面。单独检查下半图集上的编篾，不能用水平朝上的盖顶冒充。
    under = lid[(data[1][1][:, 1] > .54) & (abs(lid[:, 0]) < .5) & (abs(lid[:, 2]) < .7)]
    assert len(under) > 6000 and np.ptp(under[:, 1]) > .10

    def project(frame, actor):
        j = frame - 240
        transform = mat[j, actor]
        xyz = data[actor][0] @ transform[:3, :3] + transform[3, :3]
        cam = (xyz - frames[j, :3]) @ basis[j].T
        assert np.min(-cam[:, 2]) > .025
        px = (360, 800) + cam[:, :2] * (-1, 1) * frames[j, 12] / cam[:, 2:]
        return np.r_[px.min(0), px.max(0)]

    assert np.linalg.norm(frames[48, :3] - frames[60, :3]) > .12
    assert project(288, 1)[2] - project(288, 1)[0] > 1350
    # 两个阶段的歪滑和卡顿不能被替换成匀速下移。
    assert mat[90, 1, 3, 0] < min(mat[76, 1, 3, 0], mat[105, 1, 3, 0])
    assert project(337, 1)[1] > project(314, 1)[1]
    assert project(353, 1)[1] > project(337, 1)[1]
    assert project(370, 1)[1] > 1100 and project(374, 1)[1] >= 1600
    assert mat[150, 3, 3, 1] > 1.9 and mat[162, 3, 3, 1] < 1.14
    assert project(471, 2)[2] - project(471, 2)[0] > 440
    near, far = np.inf, -np.inf
    for i, (start, end) in enumerate(((240,471), (240,374), (378,471), (378,471), (378,471))):
        for j in range(start - 240, end - 239):
            m = mat[j, i]
            depth = (data[i][0] @ m[:3, :3] + m[3, :3] - frames[j, :3]) @ -frames[j, 9:12]
            near, far = min(near, depth.min()), max(far, depth.max())
    print("visible depth", near, far)
    assert .025 < near < far < 10.
    for i in (3, 4):
        bounds = project(471, i)
        print(NAMES[i], bounds)
        assert np.all(bounds[:2] > (130, 500)) and np.all(bounds[2:] < (600, 1100))
        for j in range(378 - 240, len(frames)):
            m = mat[j, i]
            xyz = data[i][0] @ m[:3, :3] + m[3, :3]
            # 不仅验收碟心高度，还要避免在边缘抬高处穿帮。
            floor = np.interp(np.hypot(xyz[:, 0], xyz[:, 2]),
                              [0, .144, .204, .254, .30, .358, .404, .436, .45, .458],
                              [.894, .894, .896, .900, .907, .921, .938, .952, .960, .963])
            gap = (xyz[:, 1] - floor).min()
            assert gap >= -.00001, (j + 240, gap)
            if j + 240 in (378, 402) or j + 240 >= 411:
                assert gap < .004, (j + 240, gap)
    print("PASS · GLB / 153×32 / 232×93 / 触梁 / 撞镜 / 滑落 / 揭晓")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", nargs="?", type=Path, default=STAGE, help="静态网格和前段摄影轨道所在目录")
    parser.add_argument("--acting", type=Path, default=STAGE / "acting", help="待测的 acting.bin 与 lead.bin 所在目录")
    parser.add_argument("--track", type=Path, help="原片 source/track.json")
    parser.add_argument("--flight", type=Path, help="隔离构建时用原始 flight.json 校验 F240，默认检查成品 rail.bin")
    args = parser.parse_args()
    check(args.stage, args.acting, args.track, args.flight)
