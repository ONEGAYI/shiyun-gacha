"""制作用单材质食器导出，坐标与原始贴图接缝一起去重。"""
import io
import json
import struct

from template_shapes import indexed


def write_shape(path, image, *parts):
    """把 RGB 图集和 (三角形坐标, 像素 UV) 组写成独立的单材质 GLB。"""
    xyz, uv, indices = indexed(image, *parts)
    jpg = io.BytesIO()
    image.save(jpg, format="JPEG", quality=95, subsampling=0)
    binary = bytearray()
    views = []
    for item in (xyz.tobytes(), uv.tobytes(), indices.tobytes(), jpg.getvalue()):
        views.append(dict(buffer=0, byteOffset=len(binary), byteLength=len(item)))
        binary.extend(item)
        binary.extend(bytes(-len(binary) % 4))
    doc = dict(
        asset=dict(version="2.0"), scene=0, scenes=[dict(nodes=[0])], nodes=[dict(mesh=0)],
        meshes=[dict(primitives=[dict(attributes=dict(POSITION=0, TEXCOORD_0=1),
                                      indices=2, material=0, mode=4)])],
        extensionsUsed=["KHR_materials_unlit"],
        materials=[dict(doubleSided=True, extensions=dict(KHR_materials_unlit={}),
                        pbrMetallicRoughness=dict(baseColorTexture=dict(index=0)))],
        textures=[dict(source=0)], images=[dict(bufferView=3, mimeType="image/jpeg")],
        accessors=[
            dict(bufferView=0, componentType=5126, type="VEC3", count=len(xyz),
                 min=xyz.min(0).tolist(), max=xyz.max(0).tolist()),
            dict(bufferView=1, componentType=5126, type="VEC2", count=len(xyz)),
            dict(bufferView=2, componentType=5123, type="SCALAR", count=indices.size)
        ],
        bufferViews=views, buffers=[dict(byteLength=len(binary))])
    header = json.dumps(doc, separators=(",", ":")).encode()
    header += b" " * (-len(header) % 4)
    with path.open("wb") as f:
        f.write(struct.pack("<4sIII4s", b"glTF", 2, 28+len(header)+len(binary), len(header), b"JSON"))
        f.write(header)
        f.write(struct.pack("<I4s", len(binary), b"BIN\0"))
        f.write(binary)
