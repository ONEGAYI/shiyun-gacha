# 官方餐品：三个包，77 道可搭配

第一次打开家庭版，三个包一起装好。早餐、午餐和晚餐都能跨包选菜。菜单从空开始；导入资源包不会替你选菜，更新也不会改动待选餐和食记。

| 随附包 | 包 ID | 包版本 | 选哪些菜 |
| --- | --- | --- | --- |
| 食运家常 | `@shiyun/base` | 1.3.0 | 66 道。家常菜、米饭、粉面和早点，包括豆浆油条、皮蛋瘦肉粥和鲜肉小馄饨。 |
| 饮品与汤 | `@shiyun/drinks-soups` | 1.0.0 | 7 道。单杯豆浆、鲜果燕麦酸奶杯、胡辣汤、咖啡、紫菜蛋花汤、可乐、冰淇淋。 |
| 西餐 | `@shiyun/western` | 1.0.0 | 4 道。汉堡、薯条、拉面和炸鸡。 |

**从单包升级**：先导入并启用「饮品与汤」，再换「食运家常」，最后按需导入「西餐」。如果先换了基础包，菜单里的咖啡等会暂时用菜名签，补上饮品与汤包即可恢复。详见[更新与回退](resource-pack-updates.md)。

## 在手机上换回原样

首页点齿轮 →「资源包」。资源包保存在本机，不需要代理、账号或网络。

- **只想换回茶纹**：把提供蛋纹的包移到「食运家常」下方，或停用它，再点「应用更改」。菜单缩略图随生效的食器重拍；一桌从开始到结束只使用开席时的版本。
- **想更新或回退**：点「从手机导入资源包」，选择新 `.sypack`，核对包 ID、版本、作者和变化，确认后才替换。停用状态和顺序不变。点包名 →「回退上一版」→「确认回退」，可换回上一次安装的版本。回退不撤销自己改的菜名、分类和搭配。
- **恢复随附包**：停用过的包在「已停用」中启用，再应用。卸载过的包可以分别点「导入随附基础包」「导入随附饮品与汤包」或「导入随附西餐包」，预览后确认。此入口取的是当前应用附带的版本，和「回退上一版」不同。已经装有同 ID 的包时也要先确认替换。
- **缺包或中断**：少了最后一份餐品定义，已选行仍能用菜名签抽取；补齐后点「接着选」可恢复原格。首次安装随附包失败时保留原菜品库，检查空间后在资源包页点「重新读取」。删除下载文件、断网重开均不影响已装包。

只有初次交付会把随附包放在已有启用包的下方。同 ID 已安装时保留原版，不自动替换；停用或卸载后也不会在重启时自动恢复。第三方包和随附包都按同一完整路径、同一排序选取文件。安装前请自己核对来源，包名和作者名不是签名。

## 准备随附包

构建家庭版只需要 `shiyun-food` 交付的成品，不用检出餐品仓或重做 77 道菜。把该仓 `build/release/` 的**内容**复制到应用仓根目录的 `official/`，或将环境变量 `SHIYUN_OFFICIAL` 设为发布目录的绝对路径。两种方式都可用本地文件，不联网取最新版。

| 发布目录中的文件 | 用途 |
| --- | --- |
| `base.sypack`、`drinks-soups.sypack`、`western.sypack` | 随附的三个原包，文件名不带版本号 |
| `catalog.json` | 餐品、所属包、分栏和标签的目录 |
| `catalog.csv`、`plates.json`、`bowl.json` | 实包体积与面数、76 道食器及红烧肉饭的画质报告 |
| `legacy/` | 仅复建独立审片、旧食器和题字时另需；家庭版不用 |

按[一键构建环境](../README.md#在电脑上一键构建)准备工具，在应用仓根目录运行：

~~~powershell
.\gradlew.bat :app:prepareBasePack
.\shiyun-pack.cmd validate app/build/packs/base.sypack
.\shiyun-pack.cmd validate app/build/packs/drinks-soups.sypack
.\shiyun-pack.cmd validate app/build/packs/western.sypack
~~~

`build.cmd` 也会自动准备随附包。Gradle 依赖已缓存时可以加 `--offline`。[构建任务](../app/build.gradle)调用[成品校验器](../tools/pack/official.py)，对照[锁定快照](../art/official.lock.json)核对三包、目录和报告。缺件或不符时先换回匹配的整套成品，不要改锁跳过检查。

成功后，从 `app/build/packs/` 取单独转发给手机的 `.sypack`，从 `app/build/reports/base-pack/` 查实包与画质报告。只有三包进入 `assets/packs/`；公共按钮和食记字形由应用单独制作，不随菜停用。只查[样片室文字菜单](../tools/screening/README.md#像在手机上一样搜菜)、跑日常菜单单测或核对下方餐品清单时，仓内快照就够了。

## 从制作原件重建

改官方菜名、标签、配方或模型，在 **shiyun-food** 做。两个仓库用制作套件 ZIP 和发布目录交换文件，不要求放在相邻目录。

1. **导出套件**：应用仓根目录运行 `python -B tools/release/creator_kit.py --output build/shiyun-pack-kit-1.0.1.zip`。把 ZIP 原样交给餐品仓。套件按 `SDK_VERSION` 单独计版；餐品仓的 `sdk.lock.json` 固定套件版本和文件摘要。第三方作者可直接[用套件做三色团子](../tools/pack/SDK.md)。
2. **制作餐品**：餐品仓准备 JDK 17、独立 `kotlinc`、Blender 5.3.1、Python 3.13、套件中的 `tools/art/requirements-sdk.txt` 依赖和本地楷体。按下方标准制作、验收。在该仓根目录运行 `python -B build.py --sdk "shiyun-pack-kit-1.0.1.zip"`（替换为实际 ZIP 路径），取得 `build/release/`。无需 Android SDK 或应用源码。
3. **采用新批次**：只有确定更新应用随附内容时，才在应用仓设置 `SHIYUN_OFFICIAL` 指向验收后的完整发布目录（含 `legacy/`），执行 `python -B tools/pack/official.py pin "$env:SHIYUN_OFFICIAL"`。复核锁中的目录、包清单和摘要，同步下方餐品清单，再按[准备随附包](#准备随附包)验证。锁随应用源码保存；不要手改锁或提交成品。

## 手机出厂标准

**先看实拍，再建模**。新增或重做官方餐品时，每道菜的作者在画轮廓前先完成实物对照：

- 按菜名、做法和用户描述搜图，打开并看清至少两张真实成品照片。优先用用户提供的照片，不足再补搜。先看整份的轮廓和份量，再看侧面、表皮或断面。带馅、夹层、卷制的餐品必须看清切面或开口。
- 对照照片写下最能认出这道菜的两三个特征。例如炸肉饼要看油炸面皮上鼓起的小泡，以及切口处面皮怎样包住肉馅；整块炸肉排不能当参照。搜到标题、文字摘要或生成图不算看过实拍。找不到符合描述的照片时，先说明缺的角度或做法，请用户补图或确认，不凭印象开模。
- 交付时把压缩后的近景和入格小图逐道与实拍对照，检查缩小后能否认出、形体和材质是否相符。不符就修模复看。交付记录写明照片来源（原页链接或用户提供的图片）、观察到的特征和成品核对结果。参考图不贴进模型，不随包分发，构建和手机运行不依赖联网。

**新菜先做轻模，再把面数加给能看见的地方**。先定盘径、底足、食物与食器的接触，以及端盘时的刚性和惯性分组。用手机近景和入格小图看过一遍后，再给碗沿弧线、面皮收褶、食材轮廓加面；盘底和平面不靠均匀细分堆精度。酱汁亮斑、细纹和微小色差优先留给材质。已有高精度制片模型用来对照，不要为缩包回写破坏原件。

1. **登记**：在 `shiyun-food` 的 `tools/breakfast/recipes.py` 登记配方，在该仓 `art/pack/catalog.json` 写入唯一的原件键 `model`、餐品路径末段 `id`、显示名、分类和[标签](../tools/pack/LABELS.md)，同步所属包清单。归属字段 `pack` 省略时进基础包；`drinks-soups` 和 `western` 分别进饮品与汤包和西餐包。迁包不改餐品 ID。可用 `aliases` 补上手机搜索别名，用 `description` 写图鉴介绍。预览、题字、分栏和样片室用同一批目录键。包内保持目录顺序，跨包展示按手机里的启用顺序。新增菜不需要在生成器里写死总数或单设预算。
2. **构建**：在餐品仓[从制作原件重建](#从制作原件重建)。烘焙接触阴影和反光后，[手机交付步骤](../tools/breakfast/mobile_trays.py)从原模依次试 L3、L2、L1，第一档通过即停止，每盘只交付一份模型。L3 优先合并低误差内边；L2 收紧几何合并；L1 进一步保留顶点精度与原图。带材质槽的模型保留面索引、UV 和活动权重；近邻描边、底足、硬边和指定薄皮受保护。图集不缩尺寸，青花与蛋纹分别选色，避免杯盘渐变出现色环。
3. **查退档**：在餐品仓 `build/release/` 看 `plates.json` 和 `bowl.json` 的档位、最差指标与被拒绝的原因。对每一档用**同一份未优化食器**锁定取景，比较两个机位。取两张中各指标最差值，不用大块透明背景摊低误差。每个机位都要过线。未通过会重试更细的一档；三档均不合格则停止，先修超标的部位。
4. **查预算**：打开同目录的 `catalog.csv`，按 `pack` 分组，再按 `packed_bytes` 从大到小看。它包括模型、贴图、预览、题字和定义在 ZIP 中实际占用的压缩字节。整包另计共享资源和 ZIP 头。超标时调整配方或材质，构建失败不会用不合格包替换上次通过的成品。

| 项目 | 自动检查 |
| --- | --- |
| 近景 / 入格 | 360 × 285、39° / 168 × 132、26°；同一机位、光照、背景与参考物框 |
| 前景颜色 | PSNR ≥ 40 dB；任一 RGB 通道差值超过 8 的像素不多于 3% |
| 轮廓和局部 | 轮廓变化不超过前景的 0.2%；任一 8 × 8 窗口的逐像素最大通道差均值 ≤ 12（含透明度） |
| 新菜预算 | 建议初稿先做到 3 万面以内；交付最多 50,000 面、850 KiB。每个包平均每道 ≤ 680 KiB |
| 既有资产例外 | 红烧肉饭的独立米粒与图集：72,000 面、1,600 KiB；茶叶蛋双槽：900 KiB。仍计入整包平均值 |

判定以套件的[几何保护](../tools/breakfast/compact.py)、[机位和阈值](../tools/breakfast/tray_quality.py)、[成品预算](../tools/pack/food_cost.py)为准。餐品仓检查配方、包子与肉末蒸蛋的实际网格、米粒与饭面的贴合，以及三包的完整性。两个机位检的是**压缩相对原模的损失**。新造型是否像实物、运动时会不会穿插，仍要在设计新食器或运动方式时看一次真实演出。

茶叶蛋沿用青花盘，裂纹只画进可替换的蛋纹图。装配时还原两张材质图及各自的 UV，保留面、顶点色、法线、环境遮蔽和活动权重。盘身布局为 `plate-v1`，蛋纹布局为 `egg-v1`。

## 只替换正式茶叶蛋的蛋纹

~~~powershell
python -B tools/pack/egg_patterns.py build/patterns
.\shiyun-pack.cmd validate build/patterns/shiyun-red.sypack --against app/build/packs/base.sypack
.\shiyun-pack.cmd validate build/patterns/shiyun-mint.sypack --against app/build/packs/base.sypack
~~~

用空的输出目录。每个包仅含清单与 `assets/shiyun/food/egg/textures/egg.png`，不会再注册一颗蛋。选一颗「茶叶蛋」保存，固定餐段和画质，先看菜单与开席，再逐项对照：

| 操作 | 菜单和开席应看到 |
| --- | --- |
| 启用食运家常 | 原茶纹、青花盘 |
| 置顶导入 `shiyun-red` | 红曲云纹；盘、题字不变 |
| 再置顶导入 `shiyun-mint` | 详情提示 `egg-v2` 与 `egg-v1` 不合；继续用红曲 |
| 导入 `shiyun-gold` 并确认替换 | 与红曲同包 ID，换成金桂；回退恢复红曲 |
| 停用红曲并应用 | 跳过不合的薄荷纹，恢复原茶纹 |

只想画自己的图，见[贴图路径与布局](../tools/pack/TEXTURES.md)。仅仅同名，不会自动套用上述模型或蛋纹。

## 餐品清单

本批餐品在原 48 道基础上增加 23 道午餐和 6 道西餐、饮品。原 48 道沿用餐品 ID、定义、题字和模型。单杯豆浆和豆浆油条共用青花杯配方，各自的包内都有完整模型。菜名、分类和归属见[随附包快照](../art/official.lock.json)；配方和实拍对照由 `shiyun-food` 维护。

| 包名 | 道数 | 实际字节 | 每道平均 |
| --- | ---: | ---: | ---: |
| 食运家常 | 66 | 30,662,783 | 453.70 KiB |
| 饮品与汤 | 7 | 2,537,406 | 353.99 KiB |
| 西餐 | 4 | 1,526,220 | 372.61 KiB |

三包合计 33.12 MiB、2,437,316 面。76 道在 L3 通过；农家小炒肉因 L3 有一处 8 × 8 区域色差超标，改用 L2 后局部误差降到 4.21。所有餐品的近景和入格均通过，最低 PSNR 为 42.40 dB，29 道新品中最低为 43.88 dB。

逐盘核对：77 份定义、77 份模型、77 张 192 × 152 的 WebP 图片签面和 77 份透明 PNG 题字齐全。76 份 TR01 直接使用通过出厂检查的网格；茶叶蛋拆成 TR02，两张独立 PNG 的像素和手机优化后图集的对应区域一致。分类是建议。浏览时只预览菜单已有的类别，勾选新菜时才补齐可用的推荐类别。停用的组和已删除的预设不会自动补回。

| 原件键 | 餐品 ID | 菜名 | 推荐分类 | 所属包 | 模型 | 三角面 |
| --- | --- | --- | --- | --- | --- | ---: |
| `shaomai` | `shiyun:food/shaomai` | 糯米烧卖 | 主食、点心 | 食运家常 | TR01 | 42,046 |
| `har_gow` | `shiyun:food/har_gow` | 水晶虾饺 | 点心 | 食运家常 | TR01 | 23,504 |
| `tea_egg` | `shiyun:food/egg` | 茶叶蛋 | 蛋品 | 食运家常 | TR02 | 21,888 |
| `lava_bun` | `shiyun:food/lava_bun` | 奶黄流沙包 | 点心 | 食运家常 | TR01 | 24,036 |
| `buns` | `shiyun:food/buns` | 鲜肉包 | 主食、点心 | 食运家常 | TR01 | 35,862 |
| `huajuan` | `shiyun:food/huajuan` | 葱香花卷 | 主食、点心 | 食运家常 | TR01 | 33,218 |
| `custard` | `shiyun:food/custard` | 水蒸蛋 | 蛋品 | 食运家常 | TR01 | 28,532 |
| `braise` | `shiyun:food/braise` | 红烧肉饭 | 主食、主菜 | 食运家常 | TR01 | 71,190 |
| `wontons` | `shiyun:food/wontons` | 鲜肉小馄饨 | 主食、粥汤 | 食运家常 | TR01 | 31,942 |
| `congee` | `shiyun:food/congee` | 皮蛋瘦肉粥 | 粥汤 | 食运家常 | TR01 | 31,546 |
| `soy_cruller` | `shiyun:food/soy_cruller` | 豆浆油条 | 主食 | 食运家常 | TR01 | 38,686 |
| `scallion_pie` | `shiyun:food/scallion_pie` | 葱油饼 | 主食 | 食运家常 | TR01 | 28,654 |
| `jianbing` | `shiyun:food/jianbing` | 煎饼果子 | 主食 | 食运家常 | TR01 | 41,794 |
| `roujiamo` | `shiyun:food/roujiamo` | 肉夹馍 | 主食 | 食运家常 | TR01 | 28,612 |
| `hot_noodles` | `shiyun:food/hot_noodles` | 热干面 | 主食 | 食运家常 | TR01 | 33,310 |
| `rice_roll` | `shiyun:food/rice_roll` | 粢饭团 | 主食 | 食运家常 | TR01 | 30,880 |
| `sandwich` | `shiyun:food/sandwich` | 鸡蛋三明治 | 主食 | 食运家常 | TR01 | 30,080 |
| `corn_yam` | `shiyun:food/corn_yam` | 玉米红薯 | 主食 | 食运家常 | TR01 | 44,334 |
| `fried_meat_pie` | `shiyun:food/fried_meat_pie` | 炸肉饼 | 主食、点心 | 食运家常 | TR01 | 28,274 |
| `kao_leng_mian` | `shiyun:food/kao_leng_mian` | 烤冷面 | 主食 | 食运家常 | TR01 | 31,662 |
| `cheung_fun` | `shiyun:food/cheung_fun` | 肠粉 | 主食、点心 | 食运家常 | TR01 | 23,022 |
| `pepper_pork` | `shiyun:food/pepper_pork` | 青椒肉丝 | 主菜 | 食运家常 | TR01 | 23,958 |
| `farmhouse_pork` | `shiyun:food/farmhouse_pork` | 农家小炒肉 | 主菜 | 食运家常 | TR01 | 26,084 |
| `yuxiang_pork` | `shiyun:food/yuxiang_pork` | 鱼香肉丝 | 主菜 | 食运家常 | TR01 | 29,640 |
| `sweet_sour_pork` | `shiyun:food/sweet_sour_pork` | 糖醋里脊 | 主菜 | 食运家常 | TR01 | 32,284 |
| `braised_ribs` | `shiyun:food/braised_ribs` | 红烧排骨 | 主菜 | 食运家常 | TR01 | 31,228 |
| `kung_pao_chicken` | `shiyun:food/kung_pao_chicken` | 宫保鸡丁 | 主菜 | 食运家常 | TR01 | 30,608 |
| `cola_wings` | `shiyun:food/cola_wings` | 可乐鸡翅 | 主菜 | 食运家常 | TR01 | 30,110 |
| `potato_beef` | `shiyun:food/potato_beef` | 土豆炖牛腩 | 主菜 | 食运家常 | TR01 | 27,664 |
| `pickled_fish` | `shiyun:food/pickled_fish` | 酸菜鱼 | 主菜 | 食运家常 | TR01 | 30,504 |
| `braised_prawns` | `shiyun:food/braised_prawns` | 油焖大虾 | 主菜 | 食运家常 | TR01 | 24,700 |
| `tomato_eggs` | `shiyun:food/tomato_eggs` | 番茄炒蛋 | 配菜、蛋品 | 食运家常 | TR01 | 30,342 |
| `mapo_tofu` | `shiyun:food/mapo_tofu` | 麻婆豆腐 | 配菜、主菜 | 食运家常 | TR01 | 30,036 |
| `minced_pork_eggplant` | `shiyun:food/minced_pork_eggplant` | 肉末茄子 | 配菜、主菜 | 食运家常 | TR01 | 26,866 |
| `sour_spicy_potato` | `shiyun:food/sour_spicy_potato` | 酸辣土豆丝 | 配菜 | 食运家常 | TR01 | 45,306 |
| `egg_fried_rice` | `shiyun:food/egg_fried_rice` | 蛋炒饭 | 主食 | 食运家常 | TR01 | 48,044 |
| `yangzhou_fried_rice` | `shiyun:food/yangzhou_fried_rice` | 扬州炒饭 | 主食 | 食运家常 | TR01 | 47,844 |
| `sausage_fried_rice` | `shiyun:food/sausage_fried_rice` | 腊肠炒饭 | 主食 | 食运家常 | TR01 | 47,620 |
| `beef_chow_fun` | `shiyun:food/beef_chow_fun` | 干炒牛河 | 主食 | 食运家常 | TR01 | 34,732 |
| `pork_rice_noodles` | `shiyun:food/pork_rice_noodles` | 肉丝炒米粉 | 主食 | 食运家常 | TR01 | 43,758 |
| `egg_chow_mein` | `shiyun:food/egg_chow_mein` | 鸡蛋炒面 | 主食 | 食运家常 | TR01 | 35,666 |
| `pork_chow_mein` | `shiyun:food/pork_chow_mein` | 肉丝炒面 | 主食 | 食运家常 | TR01 | 35,572 |
| `steamed_rice` | `shiyun:food/steamed_rice` | 白米饭 | 主食 | 食运家常 | TR01 | 45,848 |
| `chilli_chicken` | `shiyun:food/chilli_chicken` | 辣子鸡 | 主菜 | 食运家常 | TR01 | 42,410 |
| `huangmen_chicken` | `shiyun:food/huangmen_chicken` | 黄焖鸡 | 主菜 | 食运家常 | TR01 | 27,834 |
| `potato_chicken` | `shiyun:food/potato_chicken` | 土豆烧鸡 | 主菜 | 食运家常 | TR01 | 23,124 |
| `poached_chicken` | `shiyun:food/poached_chicken` | 白切鸡 | 主菜 | 食运家常 | TR01 | 38,948 |
| `black_pepper_beef` | `shiyun:food/black_pepper_beef` | 黑椒牛柳 | 主菜 | 食运家常 | TR01 | 28,034 |
| `hunan_beef` | `shiyun:food/hunan_beef` | 小炒黄牛肉 | 主菜 | 食运家常 | TR01 | 31,430 |
| `scallion_beef` | `shiyun:food/scallion_beef` | 葱爆牛肉 | 主菜 | 食运家常 | TR01 | 24,558 |
| `chilli_fish` | `shiyun:food/chilli_fish` | 水煮鱼 | 主菜 | 食运家常 | TR01 | 29,124 |
| `steamed_bass` | `shiyun:food/steamed_bass` | 清蒸鲈鱼 | 主菜 | 食运家常 | TR01 | 26,454 |
| `braised_fish` | `shiyun:food/braised_fish` | 红烧鱼 | 主菜 | 食运家常 | TR01 | 26,046 |
| `shrimp_eggs` | `shiyun:food/shrimp_eggs` | 虾仁滑蛋 | 主菜、蛋品 | 食运家常 | TR01 | 27,336 |
| `pepper_eggs` | `shiyun:food/pepper_eggs` | 青椒炒蛋 | 配菜、蛋品 | 食运家常 | TR01 | 22,538 |
| `chive_eggs` | `shiyun:food/chive_eggs` | 韭菜炒蛋 | 配菜、蛋品 | 食运家常 | TR01 | 29,718 |
| `bitter_melon_eggs` | `shiyun:food/bitter_melon_eggs` | 苦瓜炒蛋 | 配菜、蛋品 | 食运家常 | TR01 | 30,590 |
| `homestyle_tofu` | `shiyun:food/homestyle_tofu` | 家常豆腐 | 配菜 | 食运家常 | TR01 | 29,512 |
| `di_san_xian` | `shiyun:food/di_san_xian` | 地三鲜 | 配菜 | 食运家常 | TR01 | 18,446 |
| `dry_fried_beans` | `shiyun:food/dry_fried_beans` | 干煸四季豆 | 配菜 | 食运家常 | TR01 | 31,088 |
| `torn_cabbage` | `shiyun:food/torn_cabbage` | 手撕包菜 | 配菜 | 食运家常 | TR01 | 27,954 |
| `garlic_lettuce` | `shiyun:food/garlic_lettuce` | 蒜蓉生菜 | 配菜 | 食运家常 | TR01 | 28,522 |
| `stir_fried_broccoli` | `shiyun:food/stir_fried_broccoli` | 清炒西兰花 | 配菜 | 食运家常 | TR01 | 36,568 |
| `shiitake_bok_choy` | `shiyun:food/shiitake_bok_choy` | 香菇油菜 | 配菜 | 食运家常 | TR01 | 29,184 |
| `dry_pot_cauliflower` | `shiyun:food/dry_pot_cauliflower` | 干锅花菜 | 配菜 | 食运家常 | TR01 | 38,736 |
| `vinegar_cabbage` | `shiyun:food/vinegar_cabbage` | 醋溜白菜 | 配菜 | 食运家常 | TR01 | 27,226 |
| `soy_milk` | `shiyun:food/soy_milk` | 豆浆 | 饮品 | 饮品与汤 | TR01 | 21,930 |
| `yogurt` | `shiyun:food/yogurt` | 鲜果燕麦酸奶杯 | 点心、饮品 | 饮品与汤 | TR01 | 39,210 |
| `hulatang` | `shiyun:food/hulatang` | 胡辣汤 | 粥汤 | 饮品与汤 | TR01 | 29,206 |
| `coffee` | `shiyun:food/coffee` | 咖啡 | 饮品 | 饮品与汤 | TR01 | 21,214 |
| `seaweed_egg_soup` | `shiyun:food/seaweed_egg_soup` | 紫菜蛋花汤 | 汤羹、粥汤 | 饮品与汤 | TR01 | 30,158 |
| `cola` | `shiyun:food/cola` | 可乐 | 饮品 | 饮品与汤 | TR01 | 20,026 |
| `ice_cream` | `shiyun:food/ice_cream` | 冰淇淋 | 饮品、点心 | 饮品与汤 | TR01 | 28,442 |
| `burger` | `shiyun:food/burger` | 汉堡 | 主食 | 西餐 | TR01 | 26,170 |
| `french_fries` | `shiyun:food/french_fries` | 薯条 | 配菜、点心 | 西餐 | TR01 | 23,740 |
| `ramen` | `shiyun:food/ramen` | 拉面 | 主食 | 西餐 | TR01 | 30,124 |
| `fried_chicken` | `shiyun:food/fried_chicken` | 炸鸡 | 主菜 | 西餐 | TR01 | 30,230 |

旧菜单和待选餐只按[冻结字典](../app/src/main/java/com/suian/shiyungacha/home/LegacyFoods.kt)恢复引用，不从当下的包猜身份。最早的按名称存档只有 20 道，不含红烧肉饭。单品按菜单与单品编号对应待选格和近期食记。同一草稿内取消后重新勾选保留身份；保存移除后另加的菜是新单品，即使两次用了同一外观。其他菜单或导入的副本互不影响。

家庭版若缺少整段场景所需的文件，会从揭晓直接端盘入格，仍可跳过、换菜和重抽。独立开席审片仍用原来的 20 道和旧食器。菜单分享见[离线补包](menu-sharing.md)，替换与分类调整见[更新和回退](resource-pack-updates.md)。
