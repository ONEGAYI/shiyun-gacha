# 早市十八味

打开交付目录中的 **早市十八味.html**，点菜名看食单照，选「3D 转动」后拖动旋转、滚轮或双指缩放。「下载模型」取出当前这道菜的 GLB。HTML 已内嵌图片、模型、查看器和许可，可以单独转存并断网打开。浏览器不支持 WebGL 2 时仍可看食单照、下载或打印。

## 餐单

| 一栏 | 菜品 |
| --- | --- |
| 招牌两味 | 鲜肉包、水蒸蛋（酱香肉末） |
| 蒸笼点心 | 糯米烧卖、葱香花卷、水晶虾饺、奶黄流沙包 |
| 街边早点 | 豆浆油条、葱油饼、煎饼果子、肉夹馍 |
| 热汤粥面 | 热干面、鲜肉小馄饨、皮蛋瘦肉粥、胡辣汤 |
| 家常快手 | 粢饭团、鸡蛋三明治、玉米红薯、鲜果燕麦酸奶杯 |

## 手机餐品造型

家庭版的 21 道菜来自[食运家常](../../docs/base-pack.md)。这里的十八道早餐采用厘米制配方，另有茶叶蛋和单杯豆浆；红烧肉饭单独从[晚餐食器](../fold/tray.py)导出。鲜肉包与水蒸蛋继续读取原生网格，在[上桌造型](native_dishes.py)里处理面团、肉末和蛋羹，不改旧菜单对应的键。

单杯和豆浆油条共用[同一只青花杯](soyware.py)。`cup(k)` 的原点是杯底正中，杯体、把手、釉彩、液面和泡沫一起落桌。`soy_milk()` 配碟；[油条套餐](cruller.py)用位移把杯子放在长碟左后方。两者共用制作代码，各自导出完整的手机食器，单独替换其中一道不会破坏另一道。

改配方后在根目录运行 `python -B -m unittest discover -s tools/breakfast -p "test_*_real.py" -v`，检查面皮、断面、浸水深度与杯底落点等。包子和蒸蛋需要真实部件，`:app:prepareFeastPlates` 导出后会自动检查包脚、蛋色和肉末接触。然后按[手机出厂标准](../../docs/base-pack.md#手机出厂标准)验收实际成品。

选菜参考：[上海早餐](https://english.shanghai.gov.cn/en-GlobalTasteinShanghai2026-LocalFlavors/20260515/83c642503a5049a68673b4d85c677222.html)、[汉味早点](https://www.wuchang.gov.cn/zjwc/wcly/chi/hwzd/202103/t20210324_1655434.html)、[广州早茶](https://sw.gz.gov.cn/swzx/gnmy/content/post_11016191.html)。[肉末蒸水蛋实拍](https://omnivorescookbook.com/steamed-egg-with-minced-pork/)用来观察肉粒、油光和酱汁的边界。图录里的食物和器皿均由模型渲染，没有把参考照片贴到几何上。

## V19.1 食签墙 · 三维食器

在[交互原型](../../README.md)的独立工作树运行 `.\gradlew.bat --offline -Ptriptych -Pfeast :app:assembleAnimatic`。依赖尚未缓存时去掉 `--offline`。使用下方的 Android、Python 和 Blender 环境，不需要 npm、Chrome 或先跑 V19 棚拍；如果 Blender 未在 PATH 内，先设置 `$env:BLENDER`。

- [实模导出](tray_mesh.py)复用十八道早餐、茶叶蛋与杯装豆浆，为食物与食器烘焙法线、颜色和环境遮蔽。纹理图集只负责青花纹与蛋纹。TR01 的 `u < 0` 表示无纹理；这时 `v` 记录[面皮柔光](../../app/src/feast/java/com/suian/shiyungacha/TrayGLShaders.kt)的权重。仅为包子、馄饨皮和烧卖皮标记，其他部件为 `-1`，不按颜色猜材质。每个 `.tray` 的原点在底足，直径为一单位，分开记录刚性部分和可轻移的食物。渲染时由同一相机投影食物、盛器和落影。
- [漆面与拟音](feast_worktop.py)输出青漆桌面和起盘、落盘两段拟音，声音取自项目已有的 `art/audio/foley.wav`。这些与模型都在构建目录生成，不放进源码。
- 构建后用 `python -B tools/breakfast/test_tray_mesh.py app/build/generated/feast-trays/assets/feast/mesh` 核对 20 份成品的顶点、索引、法线、活动部位和图集。只重建模型可把 Gradle 任务换为 `:app:prepareFeastPlates`。

## 回看 V19 · 生成透明食器

旧原型复用餐单十八道的三维配方，并加入原片茶叶蛋和独立的青花杯豆浆。每份都带着盛器，由 Blender 从 25° 到 37° 每隔 2° 取一个俯角。手机按实际倾角选取相邻投影实时合成入格动作，不用随包携带 Blender 场景或二十份独立影片。

从仓库根目录执行下列命令，输出到一个新目录。只做签墙时不需要 Node.js、Chrome 或图录的 npm 依赖：

~~~powershell
pwsh -NoProfile -File tools/breakfast/build_feast.ps1 -OutDir D:/CODE/temp/shiyun-gacha/feast-run/plates -Offline
~~~

[重建脚本](build_feast.ps1)准备手机网格、驱动[透明棚拍](feast_plates.py)，再[逐盘核对](check_feast.py)。未缓存 Gradle 依赖时去掉 `-Offline`。如已有同一版模型的 `app/build` 目录，同时含 `exports/breakfast` 和 `generated/shiyun/assets/stage/acting`，可加 `-MeshBuild <该目录>` 跳过 Gradle。不会安装 APK 或连接手机。

- `<slug>.png` 为常规视角，`low/<slug>.png` 为低视角，`tilt1` 至 `tilt5` 为中间视角。每张 640 × 512，RGBA 透明背景，保留食物在器皿上的阴影，不含桌面投影。单品名使用餐单的 slug，另两份为 `tea_egg`、`soy_milk`。
- `bounds.csv` 用同一行对应两端投影。前四个坐标为常规视角，后四个为低视角，单位是原图像素；非零透明度外接矩形包含左、上边界，不含右、下边界。

## 从独立工作树重建

准备[项目构建环境](../../README.md#在电脑上一键构建)，另需 PowerShell 7、Node.js 和已安装的 Chrome。首次在仓库根目录执行 `npm install --prefix tools/breakfast --no-package-lock`，只在本地准备[图录依赖](package.json)。之后运行：

~~~powershell
$env:BLENDER = 'D:/APP/_ForArt/Blender/blender.exe'
pwsh -NoProfile -File tools/breakfast/build.ps1 -OutDir D:/CODE/temp/shiyun-gacha/menu-run/edition
~~~

Blender 在 PATH 时可省略第一行。Gradle 依赖已缓存时，可加 `-Offline`。指定一个**源码外的新目录**；脚本不会覆盖已有餐单，不安装 APK，不连接设备。构建过程记在输出目录旁的 `.build.log`，按各步退出码定位错误。浏览器检查会在断网状态验证转动、复位、切换、原始文件下载和手机尺寸排版。

- **纸质与浏览**：`早餐餐单.pdf` 是单页 A4，`早餐餐单.jpg` 可以直接转发。单份食单照在 `stills/`。
- **建模**：`Shiyun-Breakfast.blend` 以菜名分组，相机对准全桌。`models/*.glb` 按米、Y 朝上导出，颜色来自顶点，模型不引用外部贴图。中文菜名、尺寸、面数与文件名见 `catalog.json`。
- **修改**：先看[餐单与配方入口](recipes.py)。[造型工具](kitchen.py)用厘米、Z 朝上；[棚拍](studio.py)和[单份导出](export.py)复用同一份网格。换菜时同步考虑分组、排版和测试。
- **手机同源**：[手机网格](../../app/src/main/java/com/suian/shiyungacha/DishMesh.kt)由[只读导出任务](native.gradle)调用 [WritePlates](WritePlates.java)，写到 `app/build/exports/breakfast/`。[图录材质](native_dishes.py)使用静态配色与棚灯，手机用[实时材质](../../app/src/main/materials/special.mat)处理镜头反光和蒸汽，取景见[早市晴光场景的合片方法](../triptych/README.md#早市三菜合片)。
