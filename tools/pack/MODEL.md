# 把自己的菜摆进青花碟

在工程根目录打开 PowerShell。制作和校验模型用 Python 3.13、NumPy 和 Pillow，版本可参考[美术依赖](../art/requirements.txt)。下面的命令不要求安装 Blender 或 Android SDK。手机只接收一个 `.sypack`，无需代理、账号或联网。

## 先做一盘茶香卤蛋

~~~powershell
python -B tools/pack/templates.py build/tea
.\shiyun-pack.cmd import build/tea/tea-egg.glb build/tea/tea-pack teahouse:food/egg --mobile egg --layout plate=plate-v1 --layout egg=egg-v1
.\shiyun-pack.cmd validate build/tea/tea-pack
.\shiyun-pack.cmd build build/tea/tea-pack -o build/tea.sypack
.\shiyun-pack.cmd validate build/tea.sypack
~~~

第一行在新的空目录中生成两件可单独编辑的食器 `plate.glb`、`bowl.glb`，以及摆好卤蛋的 `tea-egg.glb`。同时复制[示例清单](example/manifest.json)、[菜名](example/assets/teahouse/food/egg/food.json)和[模板许可](example/LICENSE)到 `tea-pack`。示例餐品 ID 是 `teahouse:food/egg`，与预置茶叶蛋不同。

第二行从静态 GLB 编译**一整盘**，在 `tea-pack/assets/teahouse/food/egg/` 生成 `model.tray`、`textures/plate.png` 和 `textures/egg.png`。不覆盖已有同路径文件。重新制作时保留自己的建模原件，在新目录复制清单和餐品定义再编译。不要把 GLB、Blender 工程或预览缓存放进待打包的目录，也不要手改二进制文件。

只传 `build/tea.sypack` 到手机。在「设置 → 资源包」导入，然后在任意餐段勾选「茶香卤蛋」并保存。移走下载文件、断网重开，菜单和整盘仍在。如果先前只有菜名，另做一个包 ID 不同、餐品 ID 相同的模型包即可；没写 `food.json` 的模型包不会单独注册新菜。自己添加的同名菜保留原外观，想换模型可在编辑菜品时选择。

## 换成自己的作品

1. 在 Blender 导入一件食器，把自己的食物放好。GLB 用米、右手系、+Y 向上、+Z 朝观众；导入 Blender 后用 +Z 向上、−Y 朝观众。青花碟直径 20 cm，碟心承托面离桌约 1.356 cm。青釉碗直径 17 cm，内底中心离桌约 1.032 cm。碗底向外抬升，摆菜时看侧面，别让食物穿过碗壁。
2. 足圈落在桌面，整盘居中。工具按**整盘水平包围盒长边**等比缩放到 1，水平居中，最低点落到 Y=0，整盘高度最多 0.65。超高请改造型，不强行压扁。伸出盘外的装饰也算占位；不要留下地面、标尺或孤立小物件。桌面影子和入格轨迹由手机按同一盘计算。
3. 给要分开的表面分别命名材质，例如 `plate` 和 `egg`。名称用 1 至 60 个小写英文字母、数字、下划线或连字符。多件物体共用一份材质即可共用一槽；两份不同材质不能同名。想换图时先把第一组 UV 展到 0 至 1。贴图用内嵌静态 PNG 或 JPEG，底色建议留出高光，别把桌面影子画在瓷面上。
4. 只导出这道菜和食器，格式选 **glTF Binary**（`.glb`），保留法线、UV、顶点色和材质，启用 +Y 向上。先应用形态、实例和 UV 变换，关闭动画、骨骼和网格压缩。用不透明材质，程序纹理先烘成底色。手机读取底色乘子、顶点色、底色图和粗糙度标量，不运行材质节点。缺法线时按面拆点；没有 UV 也能用顶点色。
5. 用[最小餐品包](README.md)建立自己的清单和定义，把第二行的 GLB、包源目录、餐品 ID 和槽名换成自己的，再运行后三行。食物和食器只注册一个餐品 ID，没有独立食器包。

`--mobile egg` 让蛋随端盘惯性轻移。不写则整盘刚性同行。只对与碗壁有余量的食物使用；底足、盘沿、杯把、汤面和贴合碗壁的配料应固定。多个活动槽分别写 `--mobile`。不用把相机、音乐或声音装进模型。

`--layout egg=egg-v1` 可选，表示模型的 `egg` 槽期望这套 UV 布局，改了展开方式就更换标识。布局用无首尾空白的单行文字，最多 255 个 UTF-8 字节。没有此参数仍有具名槽；没有 UV 的槽不能声明布局。贴图缺失时使用模型的底色和顶点色。

只想换蛋纹、保留盘子？不需要再导出模型。按[只替换蛋纹](TEXTURES.md)打一个只含清单和 PNG 的包，用 `validate --against` 对照原盘检查。模型的 `--layout` 和贴图的 `textureLayouts` 分别声明，不互相代填。

## 校验不通过时

- 报索引、零面积或法线错误：清理重叠面、重复点和松散顶点，重算法线，重新导出。按接缝、硬边和材质拆点后，每盘最多 65,535 点、75,000 个三角面、16 个材质槽。GLB 最多 128 MiB，其中 JSON 最多 4 MiB。请用单个内嵌缓冲区、普通非稀疏访问器和未压缩三角网格。
- 报贴图错误：确认图片嵌进 GLB、没有平铺或外部路径。每张底色图最长边 2048 像素，转 PNG 后最多 4 MiB。旧 TR01 里的一张内嵌图集也遵守这一上限。`model.tray` 单文件最多 9 MiB，仍计入[全包配额](README.md#校验报错时)。
- 运行 `python -B -m unittest discover -s tools/pack -p test_model.py -v` 可重建正反例，包括导入模板、镜像节点、坏索引、损坏图集和无效槽。无效输入不会覆盖已有作品。

## 复用与格式

青花碟及示例茶纹来自项目[青花与茶纹生成器](../art/players/export.py)，青釉碗来自[早餐食器原件](../breakfast/kitchen.py)，蛋形、摆盘及可编辑导出见[模板脚本](templates.py)。两件官方碗盘模板允许修改并随食运资源包分发，范围见[模板许可](example/LICENSE)。

工具维护者：源格式是 [glTF 2.0](https://github.com/KhronosGroup/glTF/blob/main/specification/2.0/Specification.adoc) 的静态子集。手机 TR02 沿用 TR01 的小端 14 浮点顶点和 32 位索引；文件头第四项改记槽数，索引后顺序存每槽的索引数、槽名长度、布局长度、UV 标志及两段 UTF-8 文字，见[写入与校验](tray_model.py)和[手机读取](../../app/src/main/java/com/suian/shiyungacha/TrayGLMesh.kt)。旧 TR01 有无内嵌图都可读，槽表为空，不把蛋纹套到整张旧图集上。
