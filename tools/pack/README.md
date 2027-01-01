# 在源码树里制作资源包

第一次做包，跟着[两个 JSON 文件的示例](../../docs/pack-developer.md#第一次做包)制作葱油拌面。示例里的「解压目录」换成仓库根目录即可。只写菜名和标签时，有 Python 3.13 就够了，不用安装 Android SDK 或烘焙场景。

Windows 用 `.\shiyun-pack.cmd`，其他平台用 `python -B tools/pack/cli.py`。Windows 启动器默认用 `python`，可用 `SHIYUN_PYTHON` 指定。已有源目录时不要再运行 `init`，改完直接校验、打包并核对成品：

~~~powershell
.\shiyun-pack.cmd validate build/noodles
.\shiyun-pack.cmd build build/noodles -o build/noodles.sypack
.\shiyun-pack.cmd validate build/noodles.sypack
~~~

## 给已有包加内容

- **加菜**：在 `assets/home/food/tofu/food.json` 写 `{"name":"豆花"}`，餐品 ID 就是 `home:food/tofu`。可在旁边加静态 `preview.webp`。单放素材不会注册新菜。
- **安排顺序**：在包源目录外另存 UTF-8 的 `build/foods.txt`，每行一个完整餐品 ID，列全且不重复。在 `build` 命令末尾加 `--food-order build/foods.txt`。这只改变浏览顺序。[官方餐品](../../docs/base-pack.md)也用同一命令打包。
- **加模型或标签**：[碗盘模板与 GLB](MODEL.md) · [只换蛋纹](TEXTURES.md) · [独立标签与图鉴](LABELS.md)。图片需要 Pillow，模型还需要 NumPy，[依赖版本](../art/requirements.txt)与制作套件一致。
- **交给家人**：[手机离线导入](../../docs/pack-developer.md#把菜送上手机) · [同包更新与分类同步](../../docs/resource-pack-updates.md) · [分享菜单与补包](../../docs/menu-sharing.md)。只传 `.sypack`，不用带上工程。

## 校验报错时

先看[常见报错和全包配额](../../docs/pack-developer.md#校验报错时)。源目录和成品都可单独 `validate`，通过时返回 0。成品放在源目录外，全部校验通过才替换旧包。

清单和餐品的可选字段、单文件限额与 ZIP 检查见[格式校验器](sypack.py)。例如在清单用 `dependencies` 声明包 ID 和最低版本，用 `homepage` 提供补包网页。应用不会自动访问或下载。
