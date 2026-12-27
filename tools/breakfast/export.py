"""将统一造型打包成独立 glTF 2.0；不需要贴图、插件、网络或外部缓冲区。"""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import struct

import numpy as np

from recipes import MENU, dish


def normalize(vectors):
    length = np.linalg.norm(vectors, axis=1, keepdims=True)
    return np.divide(vectors, length, out=np.zeros_like(vectors), where=length>1e-14)


def geometry(part):
    points = np.array(part.verts, dtype=np.float64)
    faces = np.array(part.faces, dtype=np.int32)
    colors = np.array(part.colors, dtype=np.float64)/255
    a,b,c = points[faces].transpose(1,0,2)
    axes = normalize(np.cross(b-a, c-a))
    if part.smooth:
        # 按角度累积法向，薄皮切口与掌心般的大面相接时不被大三角形带偏。
        normals = np.zeros_like(points)
        for i in range(3):
            p,q,r = [points[faces[:,(i+k)%3]] for k in range(3)]
            cos = np.sum(normalize(q-p)*normalize(r-p), axis=1)
            np.add.at(normals,faces[:,i],axes*np.arccos(cos.clip(-1,1))[:,None])
        normals=normalize(normals)
        orphan=np.linalg.norm(normals,axis=1)<.5
        if orphan.any():
            # 无厚度装饰面在折角两侧可能相消，使用相邻有效面的朝向。
            adjacent=np.zeros_like(points)
            for i in range(3):
                adjacent[faces[:,i]]=axes
            normals[orphan]=adjacent[orphan]
        used, mapping = np.unique(faces.ravel(), return_inverse=True)
        points, normals, colors = points[used], normals[used], colors[used]
        faces=mapping.reshape(-1,3)
    else:
        points=points[faces.ravel()]
        normals=axes.repeat(3,axis=0)
        colors=colors[faces.ravel()]
        faces=np.arange(len(points)).reshape(-1,3)
    # 将 sRGB 顶点色还原成 glTF 的线性颜色；不把阴影、背景或灯光烘进材质。
    rgb=np.where(colors<=.04045,colors/12.92,((colors+.055)/1.055)**2.4)
    rgba=np.full((len(points),4),255,dtype=np.uint8)
    rgba[:,:3]=np.rint(255*rgb).astype(np.uint8)
    return points,normals,rgba,faces


class Binary:
    def __init__(self):
        self.views, self.accessors = [], []
        self.body=bytearray()

    def add(self,data,*,is_index=False,position=False):
        dim=data.shape[1]
        component={"<f4":5126,"<u4":5125,"<u2":5123,"|u1":5121}[data.dtype.str]
        self.body.extend(bytes(-len(self.body)%4))
        self.views.append(dict(buffer=0,byteOffset=len(self.body),byteLength=data.nbytes,
                               target=34963 if is_index else 34962))
        self.body.extend(data.tobytes())
        item=dict(bufferView=len(self.views)-1,componentType=component,count=len(data),
                  type={1:"SCALAR",3:"VEC3",4:"VEC4"}[dim])
        if position:
            item.update(min=data.min(axis=0).tolist(),max=data.max(axis=0).tolist())
        if component==5121:
            item["normalized"]=True
        self.accessors.append(item)
        return len(self.accessors)-1

    def write(self,doc,dest):
        self.body.extend(bytes(-len(self.body)%4))
        doc.update(buffers=[dict(byteLength=len(self.body))],accessors=self.accessors,
                   bufferViews=self.views,asset={"generator":"Shiyun · Breakfast","version":"2.0"})
        data=json.dumps(doc,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode()
        data+=b" "*(-len(data)%4)
        with dest.open("wb") as f:
            f.write(struct.pack("<4sIIII",b"glTF",2,28+len(data)+len(self.body),len(data),0x4e4f534a))
            f.write(data)
            f.write(struct.pack("<I4s",len(self.body),b"BIN\0"))
            f.write(self.body)


def pack(r,k,dest):
    # 按粗糙度合并绘制批次。编辑用的具名部件仍在 Blender 集合中。
    groups=defaultdict(list)
    for part in k.parts:
        groups[round(part.rough*10)].append(part)
    base=k.summary()["min"][2]
    binary=Binary()
    materials=[]
    shapes=[]
    for gloss,parts in sorted(groups.items()):
        vertices,normals,colors,faces=[],[],[],[]
        count=0
        for part in parts:
            p,n,c,f=geometry(part)
            vertices.append(p)
            normals.append(n)
            colors.append(c)
            faces.append(f+count)
            count+=len(p)
        p=np.concatenate(vertices)
        p[:,2]-=base
        p=(p[:,[0,2,1]]*[.01,.01,-.01]).astype("<f4")
        n=(np.concatenate(normals)[:,[0,2,1]]*[1,1,-1]).astype("<f4")
        indices=np.concatenate(faces).reshape(-1,1).astype("<u2" if count<65535 else "<u4")
        shape=dict(mode=4,material=len(materials),
                   attributes=dict(POSITION=binary.add(p,position=True),
                                   NORMAL=binary.add(n),COLOR_0=binary.add(np.concatenate(colors))),
                   indices=binary.add(indices,is_index=True))
        materials.append(dict(name=f"表面 {gloss:02}",doubleSided=True,
                              pbrMetallicRoughness=dict(metallicFactor=0,roughnessFactor=max(.1,gloss/10))))
        shapes.append(shape)
    binary.write(dict(scene=0,scenes=[dict(nodes=[0])],nodes=[dict(mesh=0,name=r.name)],
                      materials=materials,meshes=[dict(primitives=shapes,name=r.slug)]),dest)


def export(out,native):
    models=out/"models"
    models.mkdir(parents=True,exist_ok=True)
    records=[]
    for r in MENU:
        k=dish(r,native)
        path=models/(r.slug+".glb")
        pack(r,k,path)
        info=k.summary()
        record={field:getattr(r,field) for field in ("name","slug","detail","section")}
        record.update(file=f"models/{path.name}",triangles=info["triangles"],bytes=path.stat().st_size,
                      sizeCm=[round(b-a,2) for a,b in zip(info["min"],info["max"])])
        records.append(record)
        print(path.name,record["triangles"],record["bytes"],flush=True)
    (out/"catalog.json").write_text(json.dumps(records,ensure_ascii=False,indent=2)+"\n",encoding="utf8")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out",type=Path)
    parser.add_argument("native",type=Path)
    args=parser.parse_args()
    export(args.out,args.native)
