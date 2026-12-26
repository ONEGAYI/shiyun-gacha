"""离线图录的共同验收：看真正的 GLB、渲染和网格数据，而不是占位图。"""
import json
from pathlib import Path
import struct
import sys

import numpy as np
from PIL import Image

from recipes import MENU, dish


def unpack(file):
    data = file.read_bytes()
    magic, version, size, chunk, kind = struct.unpack_from("<4sIII4s",data)
    assert (magic,version,size,kind) == (b"glTF",2,len(data),b"JSON")
    meta = json.loads(data[20:20+chunk])
    block = data[28+chunk:]
    assert struct.unpack_from("<I4s",data,20+chunk)==(len(block),b"BIN\0")
    assert "uri" not in meta["buffers"][0] and not meta.get("images")
    def read(k):
        a = meta["accessors"][k]
        view = meta["bufferViews"][a["bufferView"]]
        p = view.get("byteOffset",0) + a.get("byteOffset",0)
        assert p % 4 == 0
        fmt = {5121:"u1",5123:"<u2",5125:"<u4",5126:"<f4"}[a["componentType"]]
        count = {"VEC3":3,"VEC4":4,"SCALAR":1}[a["type"]]
        arr = np.frombuffer(block,fmt,a["count"]*count,offset=p).reshape(-1,count)
        assert np.isfinite(arr).all()
        return arr
    return meta, read


def verify(out, native):
    for index,r in enumerate(MENU,1):
        file = out/"models"/(r.slug+".glb")
        recipe = dish(r,native).summary()
        meta,data=unpack(file)
        total=0
        colors=[]
        boxes=[]
        for mesh in meta["meshes"]:
            for part in mesh["primitives"]:
                pts, normals, tint = (data(part["attributes"][a]) for a in ("POSITION","NORMAL","COLOR_0"))
                faces = data(part["indices"]).ravel().reshape(-1,3)
                assert len(pts)==len(normals)==len(tint)
                assert faces.min()>=0 and faces.max()<len(pts)
                assert np.allclose(np.linalg.norm(normals,axis=1),1,atol=.002)
                boxes.append(pts)
                colors.append(tint)
                total+=len(faces)
        bounds=np.concatenate(boxes)
        assert total==recipe["triangles"] and total<=75000
        assert -.0001 <= bounds[:,1].min() <= .0001
        assert .09 < np.ptp(bounds[:,0]) < .46
        assert 1<=len(meta["materials"])<=12
        assert len(np.unique(np.concatenate(colors),axis=0))>10
        with Image.open(out/"stills"/(r.slug+".jpg")) as im:
            assert im.width>=600 and im.height>=480 and np.asarray(im).std()>15
        print(f"{index:02} {r.name} {total} 三角 {len(meta['materials'])} 材质 {file.stat().st_size} bytes")
    assert (out/"Shiyun-Breakfast.blend").stat().st_size>1500000
    assert len(list((out/"models").glob("*.glb")))==len(MENU)
    print("全部通过：18 份独立 GLB、同源网格、图录渲染和场景")


if __name__ == "__main__":
    verify(Path(sys.argv[1]), Path(sys.argv[2]))
