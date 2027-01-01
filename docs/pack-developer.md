# 食运降临 · 资源包开发指南

想让家人抽到一碗葱油拌面？先给它取个名字。两个 JSON 文件就能做成一份 `.sypack`，手机会为它竖起一张立体菜名签。以后加图、换模型，家人不用重选这道菜。

[第一次做包](#第一次做包) · [用代码做三色团子](../tools/pack/SDK.md) · [发布到餐品市场](../tools/pack/MARKET.md) · [核对基础包](#核对官方基础包) · [只换蛋纹](#只替换正式茶叶蛋的蛋纹) · [制作模型](#用碗盘模板做一道新菜) · [更新与恢复](#发布新版和恢复旧版) · [排查报错](#校验报错时)

## 先拿到工具

打开[食运降临的发布页](https://github.com/ONEGAYI/shiyun-gacha/releases)，选应用版本 `vX.Y.Z`，展开附件（Assets）。

| 文件 | 用在哪儿 |
| --- | --- |
| `shiyun-pack-kit-vX.Y.Z.zip` | 电脑上完整解压，根目录有 `README.md`、`shiyun-pack.cmd` 和 `SDK_VERSION`。 |
| `shiyun-vX.Y.Z.apk` | 在手机上安装，导入做好的资源包并查看菜品。 |

电脑准备 **Python 3.13**。不需要 Android SDK、Blender 或工程源码。若本地打不开发布页，可请可信的人转交原文件。准备好所需文件和依赖后，制作、安装、断网重开和抽取都不需要代理、账号或网络。

**版本看哪里**：工具包文件名沿用应用版本。制作套件单独计版，以解压后的 `SDK_VERSION` 为准。自己的包版本写在 `manifest.json` 里，三者不用相同。

## 第一次做包

在解压目录打开 PowerShell，逐行执行。其他平台把 `.\shiyun-pack.cmd` 换成 `python -B tools/pack/cli.py`。路径带空格时用双引号括起。

~~~powershell
.\shiyun-pack.cmd init build/noodles
.\shiyun-pack.cmd validate build/noodles
.\shiyun-pack.cmd build build/noodles -o build/noodles.sypack
.\shiyun-pack.cmd validate build/noodles.sypack
~~~

最后一行应显示 `@home/noodles 1.0.0` 和成品路径。`init` 只用一次，创建下面两份 UTF-8 文件。以后修改源目录里的文件，从第二行重新校验、打包、验成品。

**包的身份**：`build/noodles/manifest.json`

~~~json
{"format":1,"id":"@home/noodles","name":"家常面馆","version":"1.0.0","authors":["我家"]}
~~~

**菜的名字**：`build/noodles/assets/home/food/noodles/food.json`

~~~json
{"name":"葱油拌面"}
~~~

- 包 ID `@home/noodles` 用于安装和更新。对外发包前换成自己的 ID、包名和作者。餐品 ID `home:food/noodles` 则来自目录。两者用相同前缀是为了好认，改清单不会替你改目录。
- 想再加一道豆花，在同一个包的 `assets/home/food/tofu/food.json` 写 `{"name":"豆花"}`。发布新菜时把目录里的 `home` 换成自己的小写标识，避免覆盖别人用示例 ID 做的菜。日后改菜名不用改 ID。
- 有图片时在 `food.json` 旁放静态 `preview.webp`，无需模型。用 `"categories":["主食"]` 建议归类，不会替家人勾选菜或改变抽取份数。要加「菜系 → 粤菜」这类筛选项，见[早茶地图与肠粉示例](../tools/pack/LABELS.md)。

## 把菜送上手机

1. 只传 `build/noodles.sypack` 到手机的「下载」等本机目录，**不要解压**。菜单分享 ZIP 传的是选好的搭配，开发工具 ZIP 给电脑用，两者都不是资源包。
2. 首页点齿轮 →「资源包」→「从手机导入资源包」，选择该文件。核对来源、作者、依赖和将覆盖的文件。点「确认导入」；若选了「仅安装」，稍后需启用并点「应用更改」。
3. 在当前餐段的菜单勾选「葱油拌面」，点「保存并开抽」。想只看这道菜，可用一套只选它的菜单。点菜名下带「›」的一行能核对餐品 ID 和资源来源，只是同名不会自动套用这份模型。

应用保存自己的副本。安装后可以移走下载文件；断网重开仍能读取已存菜单并抽取。新增菜三餐都能选，装包本身不改菜单、待选餐或食记。

## 带图片或模型时再装依赖

只处理菜名、分类和标签无需安装第三方库。图片校验用 Pillow，模型校验还要 NumPy。生成蛋纹、碗盘以及校验官方基础包要两者。以下命令在**工具包解压目录**执行：

~~~powershell
python -m pip install -r tools/art/requirements.txt
~~~

想自己写配方、渲染预览并批量造包，改用 `tools/art/requirements-sdk.txt`，它会一起安装上述两个库和 Numba。按[三色团子示例](../tools/pack/SDK.md)在套件外建一个目录，制作自有模型、标签、题字和手机画质报告。套件不带官方餐品原件。

套件 1.2.0 支持[按目录分包](../tools/pack/SDK.md#按目录分包)：用 `catalog.json` 的 `packs` 数组列出包名和顺序，给每道菜填 `pack`。组包时单包解压总量达到 96 MiB 会提示拆包，不会中断；压缩前后各自的上限仍是 128 MiB。已有单包脚本无需新增字段。

**离线装依赖**：工具包不含 Python 解释器或依赖安装包。先在系统、架构和 Python 版本相同的联网电脑执行 `python -m pip download --only-binary=:all: -r tools/art/requirements.txt -d wheels`。把 `wheels` 文件夹拷到离线电脑的解压目录，在那里执行 `python -m pip install --no-index --find-links wheels -r tools/art/requirements.txt`。要跑三色团子示例，两条命令都把 `requirements.txt` 换成 `requirements-sdk.txt`。

## 核对官方基础包

新装应用内置 16 道精选，包括茶叶蛋。制作自己的包无需下载官方整包。要对照某道菜，可向[餐品仓](https://github.com/ONEGAYI/shiyun-food)的提供者索取对应的原始 `.sypack`，放到套件解压目录。当前整包按下表划分，可分别转发，不随 APK 安装。

| 包文件 | 内容 |
| --- | --- |
| `base.sypack` | 家常菜肴，含茶叶蛋 |
| `staples.sypack` | 米面主食，含红烧肉饭 |
| `breakfast.sypack` | 早餐与轻食 |
| `western.sypack` | 外食与聚餐 |
| `drinks-soups.sypack` | 汤饮与甜点，含咖啡 |

转发的文件也可能带包版本号。下文以旧版 `@shiyun/base` 的 `shiyun-base-1.0.0.sypack` 为例，实际使用时将命令中的文件名换成手头那一份。

~~~powershell
.\shiyun-pack.cmd validate shiyun-base-1.0.0.sypack
~~~

应看到包 ID、版本与路径，如 `@shiyun/base 1.0.0`。`validate` 会检查归档、清单、图片和模型，不证明作者身份。`.sypack` 不强制签名，包 ID 和作者都能自行填写，请从可信来源取包并核对版本。

只在电脑上做对照，不必动手机上的包。升级应用不会自动替换或拆分已装的整包。要在手机上换版，请在「资源包」里手动导入，先比对差异再点「确认替换」。同 ID 是整包替换：例如原来用基础包里的红烧肉饭，换新版基础包前可先装米面主食包，保留这道菜的外观。

## 只替换正式茶叶蛋的蛋纹

先用一个新的空目录生成示例，再用 `--against` 把贴图和下层模型放到一起检查：

~~~powershell
python -B tools/pack/egg_patterns.py build/patterns
.\shiyun-pack.cmd validate build/patterns/shiyun-red.sypack --against shiyun-base-1.0.0.sypack
.\shiyun-pack.cmd validate build/patterns/shiyun-mint.sypack --against shiyun-base-1.0.0.sypack
~~~

手机上选择 `shiyun:food/egg` 并保存。无论用内置精选还是官方基础包，都可按顺序试：

| 导入的包 | 新开一餐时看什么 |
| --- | --- |
| 启用 `shiyun-red.sypack`，装有基础包时排在它上方 | 蛋换成红曲云纹，盘子、题字和餐品 ID 不变。 |
| 再把 `shiyun-mint.sypack` 放到最上方 | 薄荷纹故意标成 `egg-v2`，模型需要 `egg-v1`。命令提示布局不匹配但校验仍通过；手机跳过这张图，继续用红曲。 |
| 导入 `shiyun-gold.sypack` 并确认替换 | 金桂与红曲同包 ID，升级后换成金桂蜜纹。回退上一版恢复红曲。 |

想画自己的图，改 `build/patterns/shiyun-red` 里的两个文件：在 `manifest.json` 填自己的包 ID、名字和作者，保留 `textureLayouts` 对完整路径的 `egg-v1` 声明；把 `assets/shiyun/food/egg/textures/egg.png` 换成自己的图。**不要添加餐品定义**，也不要把包 ID 改成 `@shiyun/base`。

~~~powershell
.\shiyun-pack.cmd validate build/patterns/shiyun-red --against shiyun-base-1.0.0.sypack
.\shiyun-pack.cmd build build/patterns/shiyun-red -o build/my-egg.sypack
~~~

生效时按完整路径逐文件从上往下找，JSON 整份替换，不合并字段。贴图还要匹配模型材质槽。想恢复原茶纹，停用换纹包，点「应用更改」。正在播放的那桌仍用开席时的版本。

## 用碗盘模板做一道新菜

没有下载基础包也能做。以下命令生成可编辑的青花碟 `plate.glb`、青釉碗 `bowl.glb` 和已摆好的 `tea-egg.glb`，把示例「茶香卤蛋」编译成独立的 `teahouse:food/egg`：

~~~powershell
python -B tools/pack/templates.py build/tea
.\shiyun-pack.cmd import build/tea/tea-egg.glb build/tea/tea-pack teahouse:food/egg --mobile egg --layout plate=plate-v1 --layout egg=egg-v1
.\shiyun-pack.cmd validate build/tea/tea-pack
.\shiyun-pack.cmd build build/tea/tea-pack -o build/tea.sypack
.\shiyun-pack.cmd validate build/tea.sypack
~~~

`import` 把一整盘静态 GLB 转为 `model.tray` 和各槽贴图。`--mobile egg` 让蛋随端盘惯性轻移；`--layout` 声明模型槽的 UV 布局。用自己的模型时，换成实际餐品 ID 和材质名。GLB 放在包源目录外，重新编译用新目录，避免覆盖原件。详见[模型尺寸、材质和导出](../tools/pack/MODEL.md)。

只想给已有餐品换整盘模型？在新目录只放一份有独立包 ID 的 `manifest.json`，把 `import` 的源目录改成它，餐品 ID 填目标菜的完整 ID。编译后打包，放在原包上方。这样沿用原菜定义，不会多出一道菜。

前面生成的 `teahouse-*` 蛋纹只对应这盘教学示例，不对应正式茶叶蛋。见[贴图画法与对照步骤](../tools/pack/TEXTURES.md)。已有 `build/patterns` 示例时，跳过重复生成的命令。

## 发布新版和恢复旧版

- **更新自己的包**：保留包 ID 和已有餐品路径，递增清单 `version`，如 `1.0.0` → `1.1.0`。重新打完整包；同 ID 是整包替换，不会补回本次遗漏的旧文件。若想与原包叠加，给覆盖包另取包 ID。
- **手机换版**：导入同 ID 的 `.sypack`，查看新旧版本与影响，点「确认替换」。同版、降版也要确认；原有启停状态和排序保留。要撤回，在包详情点「回退上一版」→「确认回退」。只留一版供回退，卸载会连它一起移除。回退不撤销自己的改名、分类和搭配。
- **更新市场餐品**：从[同一个仓库或目录发布新版](../tools/pack/MARKET.md)。改模型、标签、题字或介绍都要递增该菜版本。订阅者可以只更新这一道，不必替换整包；停用和卸载过的内容不会因为应用升级被恢复。
- **分发前核对许可**：[官方模板许可](../tools/pack/example/LICENSE)允许修改青花碟和青釉碗并随食运资源包分发，不覆盖其他素材或代码。只分发自己有权使用的内容；可在包根附 UTF-8 的 `LICENSE`，在清单的 `license` 字段说明许可。

## 校验报错时

| 现象 | 先检查这里 |
| --- | --- |
| 找不到 Python、NumPy 或 Pillow | `python --version` 应是准备好的解释器。Windows 启动器默认用 `python`，若设置过 `SHIYUN_PYTHON`，确保依赖也装在它指向的环境。 |
| 提示目录非空或文件已存在 | `init`、模板和蛋纹生成器要空目录。已有源文件只需改稿、`validate` 和 `build`；输出文件必须以 `.sypack` 结尾，放到源目录之外。 |
| 找不到清单、重复字段或未知路径 | `manifest.json` 直接放包根。不要套一层目录、混入脚本、链接、工程或菜单 ZIP。JSON 用 UTF-8，无注释、重复键或尾逗号。 |
| ID、格式或版本不对 | ID 每段用 1–60 个小写英文字母、数字、下划线或连字符。`format` 是整数 `1`，`version` 是三段数字字符串；`minEngineVersion` 指资源引擎（当前 `1.0.0`），不是 APK 版本。 |
| 文件太大 | 最多 1024 项，压缩前后各不超过 128 MiB。单个 JSON ≤ 64 KiB、合计 ≤ 4 MiB；静态图片每边 ≤ 2048 像素、单张 ≤ 4 MiB；单个模型 ≤ 9 MiB。 |
| 验包通过却看不到新菜或换纹 | 先看是否启用并应用、有没有 `food.json` 提供餐品、完整 ID 是否一致。缺少依赖时从本机补包；`--against` 没找到同路径模型时也可能没有提示。点包名看覆盖关系，在菜品图鉴核对实际来源。 |
