# 官方餐品的手机食器

新增或重做餐品，先按[手机出厂标准](../../docs/base-pack.md#手机出厂标准)搜看实拍、记录特征。用[造型工具](kitchen.py)按厘米建模，Z 轴朝上。把生成器登记到[配方表](recipes.py)，同步[官方目录](../../art/pack/catalog.json)的模型键、菜名和分类，再运行 `./gradlew :app:prepareBasePack`。成品和报告见[食运家常](../../docs/base-pack.md#餐品清单)。

鲜肉包与水蒸蛋的[原生网格](../../app/src/main/java/com/suian/shiyungacha/DishMesh.kt)由 [WritePlates](WritePlates.java) 导出，在[上桌造型](native_dishes.py)里处理面团、肉末和蛋羹。茶叶蛋、单杯豆浆与[红烧肉饭](../fold/tray.py)另有入口。

单杯和豆浆油条共用[同一只青花杯](soyware.py)。`cup(k)` 的原点是杯底正中，杯体、把手、釉彩、液面和泡沫一起落桌。`soy_milk()` 配碟；[油条套餐](cruller.py)用位移把杯子放在长碟左后方。两者共用制作代码，各自导出完整的手机食器，单独替换其中一道不会破坏另一道。

改配方后在根目录运行 `python -B -m unittest discover -s tools/breakfast -p "test_*_real.py" -v`，检查面皮、断面、浸水深度与杯底落点等。包子和蒸蛋需要真实部件，`:app:prepareFeastPlates` 导出后会自动检查包脚、蛋色和肉末接触。然后按[手机出厂标准](../../docs/base-pack.md#手机出厂标准)验收实际成品。

选菜参考：[上海早餐](https://english.shanghai.gov.cn/en-GlobalTasteinShanghai2026-LocalFlavors/20260515/83c642503a5049a68673b4d85c677222.html)、[汉味早点](https://www.wuchang.gov.cn/zjwc/wcly/chi/hwzd/202103/t20210324_1655434.html)、[广州早茶](https://sw.gz.gov.cn/swzx/gnmy/content/post_11016191.html)。[肉末蒸水蛋实拍](https://omnivorescookbook.com/steamed-egg-with-minced-pork/)用来观察肉粒、油光和酱汁的边界。

## 新品实拍对照

[西餐、饮品与汤的六款新品](THEMES.md)包含汉堡断面、炸衣、冰棱等细节的实拍与双机位核对。

按批次查看午餐的实拍来源、造型与手机成品：[1.3.0 的 11 道主菜和 12 道配菜](LUNCH.md#130--配一桌家常菜)、[1.2.0 的家常菜与主食](LUNCH.md#120--家常菜与主食)。

1.1.0 的咖啡、炸肉饼、烤冷面和肠粉先出了轻模，精修前逐道看过实拍，再改造型。压缩后核对了 360 × 285 近景和 168 × 132 入格图，并在 1080 × 2400 的 Android 模拟器上看了四份同桌的端盘、落定和重抽。

| 配方 | 实拍来源 | 成品核对 |
| --- | --- | --- |
| [咖啡](coffee.py) | [WMF 拉花](https://www.wmf.com/de/de/stories/latte-art.html)、[Double Tall 杯碟](https://tabelog.com/miyagi/A0401/A040105/4007523/dtlphotolst/smp2/) | 矮杯配短耳，奶泡收成郁金香。小图里能看清深色咖啡和白色花心，落盘时拉花与液面不分离。 |
| [炸肉饼](fried_meat_pie.py) | [阿云的整饼与切面](https://ifoodie.tw/post/5f200ac702935e109534aadc)、[高雄美食地图的馅饼近照](https://inmap.tw/archives/71522) | 两半错开摆放，金黄的炸皮上有细泡。切面能看见一圈浅色面瓤包住肉馅。 |
| [烤冷面](kao_leng_mian.py) | [铁板制作与切段](https://www.theworldofchinese.com/2022/01/the-ubiquitous-street-snack-thats-neither-noodle-nor-roll/)、[卷口特写](https://fabulousfusionfood.com/recipes/misc-kao-lengmian-grilled-cold-noodles) | 面片裹蛋卷肠，切成宽窄不同的扁卷。入格后还能认出酱色焦边和露出的肠。 |
| [肠粉](cheung_fun.py) | [Epicurious 鲜虾肠粉](https://www.epicurious.com/recipes/food/views/shrimp-cheung-fun-rice-rolls-nom-wah)、[CiCi Li 的卷口和豉油](https://cicili.tv/shrimp-cheung-fun-recipe/) | 三条薄米皮错开铺在浅碟里，卷口透出虾色。豉油贴着盘底，端盘时没有跟着粉卷滑动。 |

## V19.1 食签墙 · 三维食器

先[还原历史原件](../../docs/archive-originals.md)，再在[交互原型](../../README.md#独立审片--出笼跟镜-v192)的独立工作树运行 `.\gradlew.bat --offline -Ptriptych -Pfeast :app:assembleAnimatic`。依赖尚未缓存时去掉 `--offline`。按[项目构建环境](../../README.md#在电脑上一键构建)准备工具，无需先跑 V19 棚拍。如果 Blender 未在 PATH 内，先设置 `$env:BLENDER`。

- [实模导出](tray_mesh.py)从配方、茶叶蛋与杯装豆浆生成网格，为食物与食器烘焙法线、颜色和环境遮蔽。纹理图集只负责青花纹与蛋纹。TR01 的 `u < 0` 表示无纹理；这时 `v` 记录[面皮柔光](../../app/src/feast/java/com/suian/shiyungacha/TrayGLShaders.kt)的权重。仅为包子、馄饨皮和烧卖皮标记，其他部件为 `-1`，不按颜色猜材质。每个 `.tray` 的原点在底足，直径为一单位，分开记录刚性部分和可轻移的食物。渲染时由同一相机投影食物、盛器和落影。
- [漆面与拟音](feast_worktop.py)输出青漆桌面和起盘、落盘两段拟音，声音取自项目已有的 `art/audio/foley.wav`。这些与模型都在构建目录生成，不放进源码。
- 构建后用 `python -B tools/breakfast/test_tray_mesh.py app/build/generated/feast-trays/assets/feast/mesh` 核对该目录下所有食器的顶点、索引、法线、活动部位和图集。只重建模型可把 Gradle 任务换为 `:app:prepareFeastPlates`。

## 回看 V19 · 生成透明食器

旧原型使用[当年的 20 个食器键](check_feast.py)，不随家庭版菜品库扩充。每份都带着盛器，由 Blender 从 25° 到 37° 每隔 2° 取一个俯角。手机按实际倾角选取相邻投影实时合成入格动作，不用随包携带 Blender 场景或二十份独立影片。

从仓库根目录执行下列命令，输出到一个新目录：

~~~powershell
pwsh -NoProfile -File tools/breakfast/build_feast.ps1 -OutDir ../feast-plates -Offline
~~~

[重建脚本](build_feast.ps1)准备手机网格、驱动[透明棚拍](feast_plates.py)，再[逐盘核对](check_feast.py)。未缓存 Gradle 依赖时去掉 `-Offline`。如已有同一版模型的 `app/build` 目录，同时含 `exports/breakfast` 和 `generated/shiyun/assets/stage/acting`，可加 `-MeshBuild <该目录>` 跳过 Gradle。不会安装 APK 或连接手机。

- `<slug>.png` 为常规视角，`low/<slug>.png` 为低视角，`tilt1` 至 `tilt5` 为中间视角。每张 640 × 512，RGBA 透明背景，保留食物在器皿上的阴影，不含桌面投影。单品名使用餐单的 slug，另两份为 `tea_egg`、`soy_milk`。
- `bounds.csv` 用同一行对应两端投影。前四个坐标为常规视角，后四个为低视角，单位是原图像素；非零透明度外接矩形包含左、上边界，不含右、下边界。
