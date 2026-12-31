# 把三色团子放进餐品市场

有了[校园甜品台的三色团子](SDK.md)，可以让家人先看图片、再决定要不要装。以后只改团子，手机就只下载这一道。下面仍在 `campus` 目录运行，旁边是解压后的制作套件 `kit`。发布工具只生成本地文件，不会上传。

## 先做一份离线样包

用 Python 3.13 安装套件里的市场依赖。把下面的 JSON 按 UTF-8 保存成 `market.json`，与制作配方的 `catalog.json` 分开。

~~~powershell
python -m pip install -r "../kit/tools/art/requirements-market.txt"
~~~

~~~json
{
  "namespace": "campus",
  "name": "校园食堂",
  "author": "校园甜品台",
  "description": "每周三的午后点心",
  "license": "仅供家庭试用",
  "homepage": "",
  "revision": 1,
  "themes": {"甜点": ["dango"]},
  "featured": ["dango"],
  "versions": {"dango": "1.0.0"}
}
~~~

~~~powershell
python -B "../kit/tools/pack/market_publish.py" --demo --metadata market.json --out build/demo build/snacks.sypack
~~~

成功后，`build/demo` 中有四个文件：

| 文件 | 用途 |
| --- | --- |
| `shiyun-offline.zip` | 给家人转发这一个就够了，不用解压。含下列三项。 |
| `shiyun-index.json` | 签名目录。包含来源、餐品说明、版本、体积、地址和校验值。 |
| `dish-dango-1.0.0.sypack` | 单菜完整包。保留团子模型、图片签、题字和「档口 → 甜品台」；有独立贴图时也包含贴图和对应布局。 |
| `thumb-dango.webp` | 市场列表的小图，不用下载模型就能查看。 |

手机打开「设置 → 资源包 → 餐品市场 → 来源 → 导入离线目录 ZIP」。核对来源、公钥指纹和许可后再确认，选择三色团子安装。**勾选并保存到菜单**后才会抽到。国内无代理、完全断网也能导入；断网重开能继续从已存菜单抽取。下次收到新版，重新导入同一来源的 ZIP，再选要更新的菜。

**试做只用临时密钥**。`--demo` 每次生成新身份，不保存私钥。请用新的空目录试做；不要把试做来源当成可持续更新的订阅。准备长期分享时，用自己的命名空间和密钥从第一版开始。

## 发布第一版，再只更新团子

把清单中的示例作者、许可和来源换成自己的。准备自己的 P-256 私钥 PEM，放在仓库和公开交付目录之外，保留备份。下例的本地密钥路径和 HTTPS 目录请换成实际值。使用加密 PEM 时在交互终端输入口令。

~~~powershell
python -B "../kit/tools/pack/market_publish.py" --key "../private/campus.pem" --metadata market.json --out build/v1 --base-url https://example.org/campus/v1/ build/snacks.sypack
~~~

把单菜包和小图放到指定的固定地址，再把 `shiyun-index.json` 放到家人订阅的 HTTPS 地址。也可以用 GitHub 公开仓库：在每次发布的附件中放完整索引，`--base-url` 指向该批附件的固定目录，例如 `https://github.com/owner/repo/releases/download/v1/`。用仓库地址订阅时手机会查找最新发布里的索引。只做本地转发可省略 `--base-url`，索引会使用同目录文件名。

例如团子换了题字，先重新生成 `build/snacks.sypack`，再把 `market.json` 的 `revision` 改为 `2`、`versions.dango` 改为 `"1.0.1"`。用同一把私钥，传入上次的签名目录：

~~~powershell
python -B "../kit/tools/pack/market_publish.py" --key "../private/campus.pem" --metadata market.json --out build/v2 --base-url https://example.org/campus/v2/ --previous build/v1/shiyun-index.json build/snacks.sypack
~~~

新版只需上传 `dish-dango-1.0.1.sypack` 和新索引。没变的小图继续引用 `v1` 下的地址；其他未改的菜也沿用原附件，**请保留这些旧文件**。每次生成的离线 ZIP 都是完整目录。只改主题、顺序或精选时只升 `revision`，不升单菜版本。若提示同版内容有变，核对原件与对应版本，不要省略 `--previous` 规避检查。

## 已有多道菜或多个包

- 在命令最后依次列出本次上架的所有包，例如 `build/snacks.sypack build/drinks.sypack`。包 ID、餐品、分栏和标签须属于同一命名空间；不接受依赖包、覆盖别家素材或外部关联 `bindings`。同一分栏或标签只能有一份一致的定义。
- 每道菜至少有 `food.json` 和静态 `preview.webp`，短 ID 只用小写英文字母、数字、下划线或连字符，最多 55 位。工具按[资源包规则](sypack.py)校验原包和拆出的每个单菜包。整包自己的版本不会变成单菜版本。
- `themes` 按浏览顺序列出每道菜一次，`versions` 也要列全。用三段非负整数，不带前导零。精选可写 `[]`，不会替订阅者安装或勾选。目录最多 1024 道、签名后最多 2 MiB；离线 ZIP 最多 512 MiB。
- 每次更新都带上最近一次发布的索引，使用新的交付目录。原位重建会自动比对已有的 `shiyun-index.json`。已下架的菜重新上架时，按它最后发布的版本接着升，最近的索引里可能已经没有它。发布失败以终端错误为准，目标目录中的成品可能仍是上一版。

## 接入自己的 Python 构建

在配方脚本已经把套件的 `tools/pack` 加入 `sys.path` 后，可以直接传入自己的 P-256 私钥对象 `key`，省去写临时密钥文件。返回值是本次签名的目录内容。

~~~python
import json
from pathlib import Path
import market_publish

metadata = json.loads(Path("market.json").read_text(encoding="utf-8-sig"))
payload = market_publish.publish(
    [Path("build/snacks.sypack")], metadata, Path("build/v2"), key,
    base_url="https://example.org/campus/v2/",
    previous=Path("build/v1/shiyun-index.json"),
)
~~~

首次发布省略 `previous`。读取别人提供的索引时，`payload, fingerprint = market_publish.read_index(path)` 先验签，再用 `market_publish.validate_payload(payload)` 核对目录格式。要确认是你信任的作者，还要对照从作者处独立取得的公钥指纹。文件本身按目录里的 `bytes`、`sha256` 和 `previewSha256` 核对。
