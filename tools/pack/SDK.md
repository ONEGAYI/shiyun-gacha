# 用代码做一串三色团子

这次做校园甜品台的 `campus:food/dango`。你写一份配方，套件画题字、生成模型预览、检查压缩画质，再把菜和「档口 → 甜品台」一起装进 `snacks.sypack`。只用解压后的套件，不需要应用源码、官方餐品仓、Blender 或手机。

已经有静态 GLB？直接用[模型导入命令](MODEL.md)，不必重写配方。只做筛选项看[标签示例](LABELS.md)。

## 准备工具和自己的目录

1. 完整解压开发套件，下面把解压目录叫作 `kit`。在它旁边新建 `campus`，**在 campus 里**打开 PowerShell。两处都可以有空格。
2. 用 Python 3.13 安装高级依赖。这份清单包含基础的 NumPy、Pillow，另加渲染预览和比较画质用的 Numba。离线时按[离线装依赖](../../docs/pack-developer.md#带图片或模型时再装依赖)准备对应的安装包。
3. 中文题字默认用 Windows 楷体 `simkai.ttf`。没有这款字体时，在运行脚本前用 `SHIYUN_CALLIGRAPHY` 指定包含所需汉字的本地字体文件绝对路径。套件不分发字体。

~~~powershell
python -m pip install -r "../kit/tools/art/requirements-sdk.txt"
~~~

## 保存三个文件

把以下文件按 UTF-8 存在 `campus` 里。用自己的名字发包时，要同时改清单的包 ID、脚本的命名空间和相应包键。

### 包名和作者

`manifest.json`

~~~json
{
  "format": 1,
  "id": "@campus/snacks",
  "name": "校园点心",
  "version": "1.0.0",
  "authors": ["校园甜品台"]
}
~~~

### 餐品和标签

餐品 ID 用 `dango`，制作文件用 `skewer`。这样重做模型可以换文件名，不必让家人重选这道菜。标签在目录里写短名，装包时自动补齐为 `campus:tag/sweets`。

`catalog.json`

~~~json
{
  "facets": {
    "counter": {"name": "档口", "tags": {"sweets": "甜品台"}}
  },
  "foods": [
    {
      "id": "dango",
      "model": "skewer",
      "name": "三色团子",
      "categories": ["点心"],
      "tags": ["sweets"]
    }
  ]
}
~~~

### 配方和制包脚本

`Kitchen` 用厘米，Z 轴向上。碟心承托面是 Z=0，团子的中心高度等于竖向半径。每次从配方重新生成，压缩只改 `build/mesh` 里的工作副本。

`make.py`

~~~python
import json
from pathlib import Path
import sys

kit = Path(sys.argv[1]).resolve()
if (kit / "SDK_VERSION").read_text(encoding="utf-8").strip() != "1.2.0":
    raise SystemExit("这份配方使用食运制作套件 1.2.0")
sys.path[:0] = [str(kit / "tools/pack"), str(kit / "tools/breakfast")]

import collection
from kitchen import Kitchen
from lettering import render_labels
import mobile_trays
from tray_core import from_kitchen, pack, refine_tops

catalog = Path("catalog.json")
rows = json.loads(catalog.read_text(encoding="utf-8"))["foods"]
out = Path("build")
mesh = out / "mesh"
mesh.mkdir(parents=True, exist_ok=True)

plate = Kitchen()
plate.plate()
with plate.place(rot=(0, 0, -0.32)):
    plate.tube("竹签", [(-5.8, 0, 1.8), (9.1, 0, 1.8)], 0.14, "ba8044")
    for x, color in [(-4, "f598ad"), (0, "fff3da"), (4, "87bb64")]:
        plate.ell("团子", (x, 0, 1.8), (2.05, 2, 1.8), color, seg=32, rings=16)
plate.validate()
vertices, faces = refine_tops(*from_kitchen(plate))
(mesh / "skewer.tray").write_bytes(pack(vertices, faces))

mobile_trays.run(mesh, out / "quality.json")
render_labels(out, {row["model"]: row["name"] for row in rows})
collection.build(
    catalog,
    namespace="campus",
    manifests={"snacks": Path("manifest.json")},
    meshes=mesh,
    lettering=out / "feast/ink",
    outputs={"snacks": out / "snacks.sypack"},
    report=out / "catalog.csv",
)
~~~

## 做一份并检查

仍在 `campus` 里运行。首次绘制预览时，Numba 编译需要一点时间。

~~~powershell
python -B make.py "../kit"
python -B "../kit/tools/pack/cli.py" validate build/snacks.sypack
~~~

应看到 `@campus/snacks 1.0.0`。把 **snacks.sypack** 传到手机，在「设置 → 资源包 → 从手机导入资源包」确认导入并启用。在菜单用「档口 → 甜品台」找到三色团子，勾选并保存后才能抽到。断网重开仍可用，不必带上脚本、套件或报告。

| 留在电脑上的文件 | 检查什么 |
| --- | --- |
| `build/quality.json` | [压缩器](../breakfast/mobile_trays.py)试压 TR01，以揭晓和入格两种尺寸与原模型对照。每项取最差值；[任一项不达标](../breakfast/tray_quality.py)就降低压缩档位，全部失败则停止。 |
| `build/catalog.csv` | [组包器](collection.py)按餐品列出模型键、完整 ID、顶点、面数、图片字节数和压缩后体积。[预算](food_cost.py)按单菜和整包分别检查。 |
| `build/mesh/skewer.tray`、`build/feast/ink/skewer.png` | [网格](../breakfast/tray_core.py)和[题字](lettering.py)按模型键配对。成品中分别叫 `model.tray`、`lettering.png`，另有从实模绘制的 `preview.webp`。 |

**再加一道**：在 `foods` 数组追加餐品，用[造型工具](../breakfast/kitchen.py)制作同名模型键的另一份 `.tray`，放进 `mesh` 后再调用 `mobile_trays.run`。目录需要列全本批次的模型，删菜或改模型键时换用干净的工作目录，避免混入旧件。

如果脚本或校验报错，先处理错误再发包；磁盘上原来的成品可能还是上一次成功的版本。

## 按目录分包

想把三色团子和新做的饮品分别发给家人？套件 1.2.0 可以从同一份目录生成多个独立包。上面的单包示例不用改；准备拆包时再做以下调整。

1. 在 `catalog.json` 顶层加 `"packs": ["snacks", "drinks"]`。这是制包和合并报表的顺序，包内仍按 `foods` 排列。至少声明一个包，短 ID 不重复，只用 1–60 个小写英文字母、数字、下划线或连字符，避开 `con`、`aux` 等 Windows 保留名。
2. 给团子加 `"pack": "snacks"`，给饮品加 `"pack": "drinks"`。每道菜必须指定一个已声明的包，每个包至少有一道菜。移动餐品时保留原餐品 ID。
3. 把原清单改名为 `snacks.json`，再建 `drinks.json`，两份清单的 `id` 分别为 `@campus/snacks` 和 `@campus/drinks`。用下面的代码替换脚本末尾的 `collection.build(...)`，先校验短 ID 再拼文件名。

~~~python
from pack_list import pack_keys
from sypack import unique

keys = pack_keys(json.loads(catalog.read_text(encoding="utf-8"), object_pairs_hook=unique))
collection.build(
    catalog,
    namespace="campus",
    manifests={k: Path(f"{k}.json") for k in keys},
    meshes=mesh,
    lettering=out / "feast/ink",
    outputs={k: out / f"{k}.sypack" for k in keys},
    report=out / "catalog.csv",
)
~~~

`pack_keys(catalog)` 只检查包名数组，返回有序元组。核对交接锁时，`pack_list.locked_pack_keys(lock)` 还要求 `format` 为整数 `1`、锁内 `packs` 的键与 `catalog.packs` 一一对应。两者只用标准库，校验失败抛出 `ValueError`。清单内容和成品仍须另验。

未声明 `packs` 的旧脚本仍按 `manifests` 顺序制包，可用 `default_pack` 接收未指定归属的餐品。声明后，`default_pack` 只决定哪个包收齐全部标签，不能代填餐品归属。

**容量预警**：按每包所有文件的解压总量计算，含共享标签等文件。达到 96 MiB 时会提示包名和实际体积，仍可出包，建议在继续加菜前拆分。压缩前后任一大小超过 128 MiB 都会停止，单菜和整包的压缩预算仍须分别满足。
