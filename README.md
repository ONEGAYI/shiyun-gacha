# 食运降临 · Shiyun Gacha

给家人用的手机抽签器。把平时吃得到的菜放进自己的菜单，点「今天吃什么」，让一道普通的菜享受五星登场的待遇。

[下载正式版](https://github.com/ONEGAYI/shiyun-gacha/releases) · [更新日志](CHANGELOG.md) · [制作资源包](docs/pack-developer.md) · [在电脑上一键构建](#在电脑上一键构建) · [维护者发版](docs/releasing.md)

## 手机上装哪一个文件

**只想选一餐，装 `shiyun-vX.Y.Z.apk` 就够了**。应用自带[食运家常](docs/base-pack.md)，48 道餐品三餐都能选。需要 Android 9 及以上、arm64-v8a 或 x86_64、OpenGL ES 3。

发布页打不开时，可以请家人转发原始 APK。安装后不用登录或联网，菜单、照片签面、待选餐和食记都保存在手机上。升级时直接覆盖安装，别先卸载或清除数据。想换上新版菜品，点「设置 → 资源包 → 导入随附基础包」，核对后确认替换。

另外两份附件按需取用：`shiyun-base-<包版本>.sypack` 用于单独更新或恢复菜品；`shiyun-pack-kit-vX.Y.Z.zip` 给制作者在电脑上解压，从里面的 `README.md` 开始。

## 选好这一餐

### 第一次，自己挑菜

1. 首页可点选或左右滑动切换三餐。以早餐为例，点「挑几道早餐」。菜单从空开始，勾选想吃的菜。点「添加菜品」也能自己起名，选模型、照片或菜名签。
2. 按类别、口味、做法、食材等组合筛选。自己的菜按实际菜名和标签找；找库里的外观还可以搜别名或餐品 ID。比如搜「咸鲜 蒸制」，再选「食材 → 水产」，就能找到水晶虾饺和肠粉。空格分开的词要全部匹配。「×」只清关键词，「清空筛选」只清分栏，已选的菜都还在。
3. 默认从整套菜单抽一份。想点一份主食、一份点心和一杯饮品，点「本次抽 1 份」，按分类加份，再点「用这份搭配」。也可以填上「周末」，点「存为常用」。
4. 点「保存并开抽」看结果，或点「仅保存」。直接返回会留草稿，下次点「继续编辑」。要丢掉草稿，点菜单名旁的下拉箭头 →「取消编辑」。保存空菜单也不会自动补菜。

### 午餐想吃一盘，还是一桌

- **来一盘**：搜「主食 炒制」，从炒饭、炒粉和炒面里勾选爱吃的几样。保持「本次抽 1 份」，就能从这套菜单里抽一盘。
- **配一桌**：勾选白米饭、土豆炖牛腩、酸辣土豆丝和紫菜蛋花汤，再按「主食、主菜、配菜、汤羹」各加一份。喜欢这套搭配，可以存为常用。

### 自己起名，按想法搭配

- **用一个外观做两道菜**：在「已选」里复制一道菜，改名再加入。比如给酥油饼借用葱油饼的外观。它们可以同时抽到，吃过其中一种不会连带降低另一种的机会。同一套菜单里菜名不能重复。
- **换外观还是套用预设**：已有的菜换外观保留菜名和标签；想沿用库里的建议，再挑要套用的字段。后续有更新时可先看差异，选几项更新或保持原样。
- **按店铺挑一餐**：在菜单里管理标签，新建「店铺」组，给几道菜标上「楼下」或「食堂」。分别点进「店铺」「口味」，在「组设置」里打开「按标签搭配」。整餐选「楼下」，再要一份清淡主食和一杯饮品，饮品就不必也标「清淡」。不想指定去哪家，只要求在一家吃完，可改用同一店铺的条件。

### 删除或合并标签

在菜单或编辑菜品时点「管理标签」，选一组。比如点「类别」：

- **标签**：搜索、排序或新建标签。当前菜单的类别和其他菜单的类别分开列。点进一个标签，可以批量标注、合并、替换或删除。
- **组设置**：「标注和筛选菜品」和「按标签搭配」只影响当前菜单。只想用标签找菜，关掉「按标签搭配」就行。关闭「标注和筛选菜品」会同时关掉搭配，原来的标注仍保留。改组名或切换单选、多选会影响所有菜单。要删除整组，点「删除标签组」。类别、口味、做法、食材都是可删除的预设。

删除会同时解除各套菜单和草稿中的标注，不会删菜或改写食记。若还有搭配引用，先按提示调整。删掉全部标签组后仍可按菜名找菜、离线抽取。

- **刚刚删错了**：在管理页点「撤销」，连同菜品原来的标注一起恢复。只在下一次修改前可用。
- **后来想用回默认项**：返回标签组列表，点「重置预设」再确认。只补缺失的内置组和标签，保留自建内容和已有改名，不会重新给菜品打标签。

### 每天，抽取和决定分开

- **开席**：点「今天吃什么」。首页能切换常用搭配，「抽 N 份」只调这一次。配不齐时可以减份，或「去加菜」后「保存并返回」。要给同一餐段另建菜单，进菜单页点顶部菜单名旁的下拉箭头，也能切换、改名或删除。
- **换菜**：完整播放、点「跳过动画」或播放中按返回，看到的都是同一桌。每份一格，超过一屏上下滑。「换一道」只换原格，仍遵守整餐和该格的条件；没有其他选择时按钮置灰。「整餐重抽」不重播长前奏，还能「恢复上一桌」。
- **暂时不定**：返回首页，点「接着选」恢复原桌。菜单草稿和待选餐互不覆盖。放弃不记食记，误点可立即撤销。
- **定下来**：只有「就吃这个」才记一餐。原桌可「撤销定餐」，也可点「看食记」直达当天。首页「食记」打开月历，点日期看详情。更正中途返回可续改，取消才丢弃修改。撤销历史记录后可以恢复记录，不会把旧餐重新端上桌。

点首页齿轮，选择一餐里是否允许重复。「不够才补」只在菜不够时重复补齐；「自由重复」即使菜够也可能抽到同一道菜。同一道菜跨分类仍算一道。打开「最近吃过的少来点」后，默认把这套菜单里近 3 个自然日（含今天）定过的单品降权 50%，不叠加。天数、降幅都能改。下方的「抽取演出」可分别调配乐、音效和画质。

## 把菜单或菜品发给家人

两种文件都能直接转发，保存在手机「下载」目录，**不用解压**。有了本地文件，导入、重开和抽取都可以离线完成。

### 菜单 ZIP：发一套选好的搭配

在菜单页点顶部菜单名旁的下拉箭头 →「导出菜单」。文件包含已选的菜、照片签面、分类、标签和常用搭配，不带食记、个人设置或资源包。导出不替你保存草稿。

接收方在任一餐的同一位置点「导入菜单」，预览后确认。系统切到文件所属餐段，另存一套菜单，同名自动编号。缺菜时可以先用菜名签抽，或点「从本机补包」。[分享范围、旧版兼容和补包](docs/menu-sharing.md)

### 资源包 .sypack：给菜品库添菜或换外观

1. 点「设置 → 资源包 → 从手机导入资源包」。先核对作者、依赖、新增菜和覆盖文件。点「确认导入」才会保存，新包默认置顶；也可选「仅安装」，以后再启用。
2. 启用带新菜的包后，点菜名下带「›」的一行，核对餐品 ID 和素材来源。**勾选并保存到菜单**后才会抽到。移走下载文件不影响使用。
3. 要换回原图，拖动已启用包左侧的把手调整顺序（越靠上越优先），或停用覆盖包，再点「应用更改」。上层包只改茶叶蛋的题字时，图片仍用下层的。取消或应用失败会保留原配置。

缺模型时先用图片签，没有图片再用立体菜名签。提供这道菜的包全部停用时，菜单保留原菜和 ID，用菜名签也能抽。补齐后自动恢复，不必重选。[更新、回退和预设差异](docs/resource-pack-updates.md) · [只换茶叶蛋的蛋纹](docs/base-pack.md#只替换正式茶叶蛋的蛋纹)

## 在电脑上看片、管理样片

双击交付目录中的「打开样片室.cmd」，或在项目根目录运行 `python -B tools/screening/room_server.py --background --open`。以下播放入口需要本机片库里的原片。

- [家庭版实录](http://127.0.0.1:47652/#98f01d046bb954af8de7b1512972d77c)：从空菜单到食记，00:04 早餐、00:26 午餐、00:45 晚餐。
- [样片室菜单](http://127.0.0.1:47652/#menu)可搜索官方菜品，不读取私人菜单。[逐帧对比、收录与备份](tools/screening/README.md)

三餐原片各自为 1.0。手机沿用镜头和声音，揭晓的是这次真正抽中的菜。

| 餐段 | 看原片 | 制作与复核 |
| --- | --- | --- |
| 早餐 | [早雀打滑](http://127.0.0.1:47652/#c4aece9524655231b843161c217fe23a) · 风推开花窗，镜头跟白纱入室 | [帘沿、首盘和实测](tools/gust/MOBILE.md) |
| 午餐 | [一匙载舟](http://127.0.0.1:47652/#0c4fba421d4c5757bd100ed105f17b51) · 水乡收进瓷匙，镜头沿匙颈后撤 | [摄影表、瓷匙与分轨](tools/lunch/README.md) |
| 晚餐 | [折夜成席](http://127.0.0.1:47652/#d1f033b6d09b5c23b1daa61d030d3559) · 纸匣打开，碗底露出月痕 | [纸翼遮挡与食器](tools/fold/MOBILE.md) |

## 在电脑上一键构建

在 Windows 项目根目录双击 **build.cmd** 或运行 `.\build.cmd`。

脚本会重建模型、纹理、动作、混音与着色器，运行家庭版单元测试。成功后，终端末尾的 `APK:` 会显示安装包路径。构建日志在 `build/logs/one-click.log`，末行是退出码；构建失败时不要取用旧 APK。脚本不会自动连接或安装到手机。

**首次准备**

- JDK 17、Android SDK 36（含 Build Tools 36），设置 `JAVA_HOME` 和 `ANDROID_HOME`。
- Blender 5.3.1（默认用 OptiX 制作场景纹理；没有显卡时可设 `SHIYUN_RENDER_DEVICE=CPU`）、带 OpenMP 的 g++（C++17）、支持 WebP 的 ImageMagick 7，以及带 `libvorbis` 编码器和 `alimiter` 滤镜的 FFmpeg（用 8.0.1 验证）。
- Python 3.13。用 `python -m pip install -r tools/art/requirements.txt` 在你的开发环境准备 Python 包。
- 题字默认使用 Windows 楷体，其他系统可用 `SHIYUN_CALLIGRAPHY` 指定中文字体的绝对路径。命令默认从 PATH 查找；`SHIYUN_PYTHON`、`BLENDER`、`CXX`、`MAGICK`、`FFMPEG` 可分别指定可执行文件的完整路径。脚本不安装软件，也不改系统配置。

首次构建需能访问 Gradle 分发源、Google Maven 和 Maven Central。依赖已缓存时用 `.\build.cmd --offline`，无需外接旧工程、视频或生图服务。也可以直接用 Gradle Wrapper：

| 想做什么 | 在根目录执行 |
| --- | --- |
| 生成共用的模型、纹理、动作和界面图 | `.\gradlew.bat :app:generateStageVisuals` |
| [还原原件](docs/archive-originals.md)后为原版单抽和独立审片生成完整舞台（含旧混音） | `.\gradlew.bat :app:generateStage` |
| 生成随附餐品和[资源清单](docs/base-pack.md#餐品清单) | `.\gradlew.bat :app:prepareBasePack` |
| 只生成早雀部件、动作谱、帘沿与分轨 | `.\gradlew.bat :app:prepareSparrow` |
| 只生成午餐摄影表、场景与分轨 | `.\gradlew.bat :app:prepareLunch` |
| 只生成折夜纸片、折页轨迹、分轨与红烧肉饭 | `.\gradlew.bat :app:prepareDinner :app:prepareFoldAudio :app:prepareDinnerBowl` |
| 只打 APK（仍会生成所需资源） | `.\gradlew.bat :app:assembleProbe` |
| 丢弃构建缓存后从头构建 | `.\build.cmd :app:clean` |

## 改源文件，不要改生成物

- **菜单与抽取**：[挑菜](app/src/main/java/com/suian/shiyungacha/home/PantryEditor.kt) · [搭配与返回](app/src/main/java/com/suian/shiyungacha/home/MealPath.kt) · [分类匹配](app/src/feast/java/com/suian/shiyungacha/Recipe.kt) · [待选与食记](app/src/feast/java/com/suian/shiyungacha/MealLedger.kt) · [页面恢复](docs/adr/0009-family-flow.md)。
- **随附菜品**：在[目录原件](art/pack/catalog.json)改菜名、分类和标签。按[手机出厂标准](docs/base-pack.md#手机出厂标准)生成 `app/build/packs/base.sypack`。想做自己的包，从[源码树制作指南](tools/pack/README.md)开始。
- **首页与三餐**：[沿街换景](docs/adr/0001-street-rail.md)用同一条轨道连接三个摊位，新增菜单不增机位。改[场景与相机](art/scene/)、[远景](art/illustrations/)、[摊位](art/market/stalls.json)、[早雀](art/gust/)、[折夜](art/fold/)或[音轨](art/audio/)，由[美术任务](app/art.gradle)分组生成。家庭版[按时钟绘制场景](docs/adr/0013-live-scenes.md)，不打包样片。
- **制作与发行**：[美术制作入口](tools/art/ART_DIRECTION.md) · [着色器](app/src/main/materials/) · [镜头取舍](docs/adr/0002-locked-optics.md) · [资产边界](docs/adr/0003-source-assets.md) · [签名包体积对账](docs/apk-size.md)。构建产物、模拟器、预览和运行日志不进 Git。

[领域用语](CONTEXT.md) · [协作约定](AGENTS.md) · [日常检查](docs/releasing.md#日常检查与完整验收)

## 历史原型与源码重建

独立审片包使用示例餐单或固定菜品，不读家庭菜单。复建前先[还原所需原件](docs/archive-originals.md)，家庭版构建不需要这一步。

### 独立审片 · 出笼跟镜 V19.2

在独立树根目录运行 `.\gradlew.bat --offline -Ptriptych -Pfeast :app:assembleAnimatic`，取 `app/build/outputs/apk/animatic/app-animatic.apk`（包名后缀 `.animatic.feast`）。[早餐食器](tools/breakfast/README.md)沿用 V19.1 的实时网格，首盘由[笼内跟镜](app/src/feast/java/com/suian/shiyungacha/BasketLens.kt)交给[上菜轨迹](app/src/feast/java/com/suian/shiyungacha/TableService.kt)。

要复现换菜和重抽，确认没有待选餐，关闭独立审片包，将纯文本 `46488946` 写入该包私有的 `cache/feast.seed`。下次启动会读取并删除种子。选「日常」、加一份主食、开席，换掉左上鲜肉包（应换成糯米烧卖），再整餐重抽。见[相同输入契约](app/src/feastTest/java/com/suian/shiyungacha/FeastSessionTest.kt)。

只检查交互与几何时，将 `:app:assembleAnimatic` 换为 `:app:testAnimaticUnitTest --tests "*Feast*" --tests "*PlaceSettings*" --tests "*TableService*" --tests "*ServingTest" --tests "*Tray*"`。

### 更早的独立分镜

- **V18.3**：去掉 `-Pfeast` 复建[早市三菜与合片](tools/triptych/README.md)。[画质与呈现测量](tools/phone/README.md)只适用于旧版；有 V16.1 原片时可[单独重混](tools/triptych/README.md#从原片重做声音)。
- **V15**：在留版 `2ea3814` 还原原件，不传上述两个项目参数，按[动态分镜拍点表](tools/animatic/README.md)复拍《偷看一眼》。
