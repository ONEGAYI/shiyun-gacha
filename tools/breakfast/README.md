# 食器工具与独立审片

[制作套件](../pack/SDK.md)提供 [Kitchen](kitchen.py)、[网格和近场遮蔽](tray_core.py)、[压缩](mobile_trays.py)、[双机位画质检查](tray_quality.py)和[预览图](catalog_stills.py)。这些工具接受制作者的几何输入，不包含官方配方。应用只在这里制作[公共按钮字模](feast_type.py)和[漆面与拟音](feast_worktop.py)。

## V19.1 食签墙 · 三维食器

按[准备随附包](../../docs/base-pack.md#准备随附包)取得带 `legacy/` 的交付目录。独立审片使用其中的 TR01 食器，家庭版则从已启用的资源包读取。改菜名、调整模型或重做包装，请在餐品仓 `shiyun-food` 修改原件，重新交付。

先[还原历史原件](../../docs/archive-originals.md)，再在[交互原型](../../README.md#独立审片--出笼跟镜-v192)的独立工作树运行 `.\gradlew.bat --offline -Ptriptych -Pfeast :app:assembleAnimatic`。依赖尚未缓存时去掉 `--offline`。按[项目构建环境](../../README.md#在电脑上一键构建)准备工具，无需先跑 V19 棚拍。如果 Blender 未在 PATH 内，先设置 `$env:BLENDER`。

- `:app:prepareFeastPlates` 读取锁定的食器；`:app:prepareFeastInk` 合并旧审片题字和公共按钮。网格的原点在底足，直径一单位；TR01 中 `u < 0` 表示无纹理，这时 `v` 记录[面皮柔光](../../app/src/feast/java/com/suian/shiyungacha/TrayGLShaders.kt)权重。
- `:app:prepareFeastCatalog` 可从食器拍摄小图。随后运行 `python -B tools/breakfast/test_catalog_stills.py app/build/generated/feast-catalog/assets/feast/catalog` 检查透明边界、尺寸和身份。家庭版菜单直接拍摄当前生效的模型。

## 回看 V19 · 生成透明食器

七视角棚拍是菜品制作流程的一部分。请在 `shiyun-food` 根目录使用同一命令 `pwsh -NoProfile -File tools/breakfast/build_feast.ps1 -OutDir ../feast-plates -Offline`，传入一个新目录。历史的 20 份食器、两个端点视角、五个中间视角和 `bounds.csv` 继续随该入口验证。
