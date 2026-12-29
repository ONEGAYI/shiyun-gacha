# 第一包：把葱油拌面加入菜品库

在 Windows 的工程根目录打开 PowerShell。只有菜名时，准备 Python 3.13 即可；带图片再安装 [Pillow](../art/requirements.txt)。命令默认使用 `python`，也可以设置 `SHIYUN_PYTHON` 指向解释器。

~~~powershell
.\shiyun-pack.cmd init build/noodles
.\shiyun-pack.cmd validate build/noodles
.\shiyun-pack.cmd build build/noodles -o build/noodles.sypack
.\shiyun-pack.cmd validate build/noodles.sypack
~~~

其他平台把 `.\shiyun-pack.cmd` 换成 `python -B tools/pack/cli.py`。命令不下载工具、不需要 Android SDK，也不会烘焙舞台。`init` 只写空目录。重复制作时改原件，直接从第二行开始。输出放在源目录外；全部校验通过才替换旧成品。

多道菜想指定浏览顺序，在源目录**外面**另存 UTF-8 文本，例如 `build/foods.txt`。按顺序每行写一个完整餐品 ID（如 `home:food/noodles`），把所有定义各列一次。在 `build` 命令末尾加 `--food-order build/foods.txt`。这只安排包内目录顺序，不影响抽取。随附的[食运家常 · 21 道](../../docs/base-pack.md)也用此命令打包。

想让一道菜连盘上桌？用[官方碗盘模板与双材质 GLB 示例](MODEL.md)走一遍 `import → validate → build`。只有菜名或图片时可以直接跳过建模。

想给现成的虾饺加「菜系 → 粤菜」？试试[早茶地图：独立标签包与餐品图鉴](LABELS.md)。不用复制菜品，也不会改变家人的菜单和搭配。

## 先改这两个文件

`build/noodles/manifest.json` 描述这份包。用自己的包 ID、显示名和作者名。

~~~json
{"format":1,"id":"@home/noodles","name":"家常面馆","version":"1.0.0","authors":["我家"]}
~~~

`build/noodles/assets/home/food/noodles/food.json` 只需一句话：

~~~json
{"name":"葱油拌面"}
~~~

餐品 ID 从目录得到：`home:food/noodles`。同包再加一道豆花，就在 `assets/home/food/tofu/food.json` 写菜名。名字可以相同，目录要不同。多个包请分别使用不同的包 ID；要表示另一道菜，餐品 ID 也要不同。

- 想看图片签，在 `food.json` 旁放静态 `preview.webp`，正方形居中构图最易看清。没有图时用菜名签。只有素材、不写定义不会新增菜。
- 想建议分类，可以改成 `{"name":"葱油拌面","categories":["主食"]}`。以当前菜单已有的同名分类为准；不自动新建分类、修改份数或勾选菜。
- 可选字段还有 `aliases`、`tags`（字符串数组，标签用 `scope:tag/key`）和 `description`（字符串）。清单还可写 `description`、`license`、`homepage`、`minEngineVersion` 和 `dependencies`（包 ID 到最低版本的映射）。需要提供补包地址时，`homepage` 填 HTTP 或 HTTPS 网页。应用不会自动访问网址或下载依赖。

## 手机断网也能装

把生成的 `noodles.sypack` 传到手机，放在本机「下载」等目录。打开「设置 → 资源包 → 导入」，用系统文件选择器选它，预览新增项与作者。取消不安装。确认后进入当前餐段的菜单，选「葱油拌面」并保存才可抽。可以移走下载文件，断网重开再选其他餐段。手写同名菜和个人照片仍是独立单品。

再次导入相同包 ID 时，先对比新旧版本和影响，点「确认替换」才生效。原来的启停状态和排序不变，也能回退到上一版。分类建议由你逐项决定，见[更新资源包与同步分类](../../docs/resource-pack-updates.md)。

把菜选进菜单后，还可以[分享菜单 ZIP](../../docs/menu-sharing.md)。手机导出 v2，接收端兼容 v1。缺少资源包时，家人也能先用菜名签抽取。

## 校验报错时

- 文本使用 UTF-8。ZIP 根目录直接放 `manifest.json`，可附 `LICENSE`（最多 256 KiB）和 `icon.png`。不要多包一层文件夹，不混入 `menu.json`、脚本、链接或源工程。
- ID 各段用 1 至 60 个小写英文字母、数字、下划线或连字符。名称单行、可见、首尾无空格，最多 256 个 UTF-16 单元。版本是三段非负整数；资源引擎为 `1.0.0`，与清单整数 `format: 1` 分开。
- 单卷、无注释、未加密的普通 ZIP，最多 1024 个条目。压缩文件和解开后的总计各不超过 128 MiB。单个 JSON 最多 64 KiB，合计 4 MiB，每个对象最多 128 个字段，数组最多 512 项。单张静态图片最多 4 MiB，每边最多 2048 像素。文件不能为空。
- `validate` 可分别指向源目录和收到的包。返回 0 表示通过，校验失败时按报错检查相应文件后重新制作。
