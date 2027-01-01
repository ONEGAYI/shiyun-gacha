# 官方餐品：从 16 道精选到 136 道目录

家庭版内置[十个主题里的 16 道精选](adr/0018-food-market.md)，其余餐品从市场取得。菜单从空开始，只有用户选中并保存的菜可以抽取。

## 在手机上换回原样

- **找回一道菜**：打开「设置 → 资源包 → 餐品市场」。停用的餐品可以再启用，移除过的餐品可以重新安装。不方便联网时从来源管理导入同一发布者的离线目录 ZIP。
- **只想换回原茶纹**：停用蛋纹覆盖包，再点「应用更改」。手工整包仍按原有的优先级逐文件叠加。市场单菜更新不会盖住手工覆盖包。
- **只更新咖啡**：先核对来源、版本和体积，再选择安装。更新改变的是这道餐品的资源与建议，不自动改掉用户的菜名、价格、照片或标签。可[逐项套用建议或回退](resource-pack-updates.md)。
- **重开时缺包**：如果餐品定义暂不可用，菜单保留引用，仍能用菜名签抽取；补齐后原格恢复，无须重抽。目录打不开也不影响已保存的菜单和本机资源。

### 整包和单菜分开管理

首次启用市场时只安装这 16 道。内测版不识别或接管旧官方包，现有整包仍由「资源包」管理，不计入市场安装数。整包和市场版提供了同一路径时，启用的整包优先。想看市场更新后的样子，可以先停用对应整包并应用更改。市场里移除过的精选不会因重开而补装。

## 准备随附包

家庭版消费 [市场锁](../art/market.lock.json) 列出的 153 个文件：`market/shiyun-index.json`、136 张预览和 16 份精选单菜。把 `market/` 复制到应用仓根目录的 `official/`，或将 `SHIYUN_OFFICIAL` 设为其父目录的绝对路径。不需要餐品仓源码或旧整包。不要把离线 ZIP 解压到 APK 源集。

按[一键构建环境](../README.md#在电脑上一键构建)准备依赖。运行 `.\gradlew.bat --offline :app:prepareMarketAssets`，由[市场交接工具](../tools/pack/market_assets.py)校验并同步到 `app/build/generated/market/assets/market/`。普通家庭构建也会执行此任务。文件不符时请找回匹配的那一批交付物，不要通过改锁跳过检查。

### 制作整包和独立审片

这一批 136 道餐品分成五个整包，供制作、出厂对照和样片室使用。家庭版不安装整包。把以下交付物放在 `market/` 旁，运行 `.\gradlew.bat --offline :app:prepareBasePack`。工具按[整包锁](../art/official.lock.json)核对[声明的整包和报告](../tools/pack/official.py)，输出到 `app/build/packs/` 和 `app/build/reports/base-pack/`。

| 制作整包 | 包 ID | 包版本 | 餐品数 |
| --- | --- | --- | ---: |
| 家常菜肴 | `@shiyun/base` | 1.7.0 | 44 |
| 米面主食 | `@shiyun/staples` | 1.0.0 | 26 |
| 早餐与轻食 | `@shiyun/breakfast` | 1.0.0 | 22 |
| 外食与聚餐 | `@shiyun/western` | 1.3.0 | 25 |
| 汤饮与甜点 | `@shiyun/drinks-soups` | 1.4.0 | 19 |

| 发布目录中的文件 | 用途 |
| --- | --- |
| `<短 ID>.sypack` | 每个整包一份，如 `staples.sypack`；文件名不带版本号 |
| `catalog.json` | `packs` 给出包的交接顺序，`foods[].pack` 明确每道菜的归属；另含分栏和标签 |
| `catalog.csv`、`plates.json`、`bowl.json` | 实包体积与面数、135 道食器及红烧肉饭的画质报告 |
| `legacy/` | 仅复建独立审片、旧食器和题字时另需；家庭版不用 |

## 从制作原件重建

应用仓和 [shiyun-food](https://github.com/ONEGAYI/shiyun-food) 交换版本锁定的文件，不互相读取源码。只更换市场目录时，不必重烘焙场景。

1. **导出套件**：应用仓运行 `python -B tools/release/creator_kit.py --output build/shiyun-pack-kit-1.2.0.zip`，将 ZIP 原样交给餐品仓。制作方用 `sdk.lock.json` 核对版本和摘要。第三方也能[用套件做三色团子](../tools/pack/SDK.md)。
2. **制作餐品**：在餐品仓准备独立 Kotlin/JVM、JDK 17、Blender、楷体和套件依赖，按该仓 README 运行 `python -B build.py`。整包按[制作清单](adr/0019-production-packs.md)的顺序生成。
3. **生成市场**：餐品仓在出厂目录就绪后运行 `python -B market.py` 可得到 `build/release/market/`，不需要配置发布者密钥。上一批目录、单菜版本及固定地址的约定见[发布指南](../tools/pack/MARKET.md)。
4. **采用新批次**：在应用仓运行 `python -B tools/pack/official.py pin official` 锁定整包与审片原件，复核下方清单并执行 `:app:prepareBasePack`。只有市场内容也改变时，才需核对来源和精选后运行 `python -B tools/pack/market_assets.py pin official/market`。最后执行 `:app:prepareMarketAssets`。普通构建不会自动改锁。

## 手机出厂标准

**先看实拍，再建模**。新增或重做官方餐品时，每道菜的作者在画轮廓前先完成实物对照：

- 按菜名、做法和用户描述搜图，打开并看清至少两张真实成品照片。优先用用户提供的照片，不足再补搜。先看整份的轮廓和份量，再看侧面、表皮或断面。带馅、夹层、卷制的餐品必须看清切面或开口。
- 对照照片写下最能认出这道菜的两三个特征。例如炸肉饼要看油炸面皮上鼓起的小泡，以及切口处面皮怎样包住肉馅；整块炸肉排不能当参照。搜到标题、文字摘要或生成图不算看过实拍。找不到符合描述的照片时，先说明缺的角度或做法，请用户补图或确认，不凭印象开模。
- 交付时把压缩后的近景和入格小图逐道与实拍对照，检查缩小后能否认出、形体和材质是否相符。不符就修模复看。交付记录写明照片来源（原页链接或用户提供的图片）、观察到的特征和成品核对结果。参考图不贴进模型，不随包分发，构建和手机运行不依赖联网。

**新菜先做轻模，再把面数加给能看见的地方**。先定盘径、底足、食物与食器的接触，以及端盘时的刚性和惯性分组。用手机近景和入格小图看过一遍后，再给碗沿弧线、面皮收褶、食材轮廓加面；盘底和平面不靠均匀细分堆精度。酱汁亮斑、细纹和微小色差优先留给材质。已有高精度制片模型用来对照，不要为缩包回写破坏原件。

1. **登记**：在 `shiyun-food` 的 `tools/breakfast/recipes.py` 登记配方，在该仓 `art/pack/catalog.json` 写入唯一的原件键 `model`、餐品路径末段 `id`、显示名、分类和[标签](../tools/pack/LABELS.md)，同步所属包清单。`pack` 必须是顶部 `packs` 声明的短 ID，每个包至少一道菜。新包须在餐品仓 `art/pack/manifests/` 放同名 JSON。迁包不改餐品 ID。可用 `aliases` 补上手机搜索别名，用 `description` 写图鉴介绍。预览、题字、分栏和样片室用同一批目录键。包内保持目录顺序，跨包展示按手机里的启用顺序。新增菜不需要在生成器里写死总数或单设预算。
2. **构建**：在餐品仓[从制作原件重建](#从制作原件重建)。烘焙接触阴影和反光后，[手机交付步骤](../tools/breakfast/mobile_trays.py)从原模依次试 L3、L2、L1，第一档通过即停止，每盘只交付一份模型。L3 优先合并低误差内边；L2 收紧几何合并；L1 进一步保留顶点精度与原图。带材质槽的模型保留面索引、UV 和活动权重；近邻描边、底足、硬边和指定薄皮受保护。图集不缩尺寸，青花与蛋纹分别选色，避免杯盘渐变出现色环。
3. **查退档**：在餐品仓 `build/release/` 看 `plates.json` 和 `bowl.json` 的档位、最差指标与被拒绝的原因。对每一档用**同一份未优化食器**锁定取景，比较两个机位。取两张中各指标最差值，不用大块透明背景摊低误差。每个机位都要过线。未通过会重试更细的一档；三档均不合格则停止，先修超标的部位。
4. **查预算**：打开同目录的 `catalog.csv`，按 `pack` 分组，再按 `packed_bytes` 从大到小看。它包括模型、贴图、预览、题字和定义在 ZIP 中实际占用的压缩字节。整包另计共享资源和 ZIP 头。超标时调整配方或材质，构建失败不会用不合格包替换上次通过的成品。

| 项目 | 自动检查 |
| --- | --- |
| 近景 / 入格 | 360 × 285、39° / 168 × 132、26°；同一机位、光照、背景与参考物框 |
| 前景颜色 | PSNR ≥ 40 dB；任一 RGB 通道差值超过 8 的像素不多于 3% |
| 轮廓和局部 | 轮廓变化不超过前景的 0.2%；任一 8 × 8 窗口的逐像素最大通道差均值 ≤ 12（含透明度） |
| 新菜预算 | 建议初稿先做到 3 万面以内；交付最多 50,000 面、850 KiB。每个包平均每道 ≤ 680 KiB |
| 整包容量 | 解压总量达到 96 MiB 时提示拆包，超过 128 MiB 拒绝交付 |
| 既有资产例外 | 红烧肉饭的独立米粒与图集：72,000 面、1,600 KiB；茶叶蛋双槽：900 KiB。仍计入整包平均值 |

判定以套件的[几何保护](../tools/breakfast/compact.py)、[机位和阈值](../tools/breakfast/tray_quality.py)、[成品预算](../tools/pack/food_cost.py)为准。餐品仓检查配方、包子与肉末蒸蛋的实际网格、米粒与饭面的贴合，以及每个整包的完整性。两个机位检的是**压缩相对原模的损失**。新造型是否像实物、运动时会不会穿插，仍要在设计新食器或运动方式时看一次真实演出。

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
| 启用家常菜肴 | 原茶纹、青花盘 |
| 置顶导入 `shiyun-red` | 红曲云纹；盘、题字不变 |
| 再置顶导入 `shiyun-mint` | 详情提示 `egg-v2` 与 `egg-v1` 不合；继续用红曲 |
| 导入 `shiyun-gold` 并确认替换 | 与红曲同包 ID，换成金桂；回退恢复红曲 |
| 停用红曲并应用 | 跳过不合的薄荷纹，恢复原茶纹 |

只想画自己的图，见[贴图路径与布局](../tools/pack/TEXTURES.md)。仅仅同名，不会自动套用上述模型或蛋纹。

## 餐品清单

136 道的单菜版本、模型和缩略图保持不变，17 个市场主题和 16 道精选也不随制作分组调整。菜名、分类和归属见[整包快照](../art/official.lock.json)；[配方与实拍对照](https://github.com/ONEGAYI/shiyun-food/blob/main/tools/breakfast/README.md)由餐品仓维护。

| 包名 | 道数 | 实际字节 | 每道平均 | 解压总量 |
| --- | ---: | ---: | ---: | ---: |
| 家常菜肴 | 44 | 18,933,595 | 420.22 KiB | 53.11 MiB |
| 米面主食 | 26 | 14,149,649 | 531.46 KiB | 40.14 MiB |
| 早餐与轻食 | 22 | 9,659,934 | 428.80 KiB | 27.92 MiB |
| 外食与聚餐 | 25 | 10,618,886 | 414.80 KiB | 30.67 MiB |
| 汤饮与甜点 | 19 | 7,207,028 | 370.43 KiB | 21.70 MiB |

五包合计 57.76 MiB、4,307,774 面。最大包的解压总量从 124.02 MiB 降到 53.11 MiB。135 道在 L3 通过，农家小炒肉用 L2。近景和入格均通过，最低 PSNR 为 41.75 dB。

逐盘核对：136 份定义、136 份模型、136 张 192 × 152 的 WebP 图片签面和 136 份透明 PNG 题字齐全。135 份 TR01 直接使用通过出厂检查的网格；茶叶蛋拆成 TR02，两张独立 PNG 的像素和手机优化后图集的对应区域一致。分类是建议。浏览时只预览菜单已有的类别，勾选新菜时才补齐可用的推荐类别。停用的组和已删除的预设不会自动补回。

| 原件键 | 餐品 ID | 菜名 | 推荐分类 | 所属包 | 模型 | 三角面 |
| --- | --- | --- | --- | --- | --- | ---: |
| `shaomai` | `shiyun:food/shaomai` | 糯米烧卖 | 主食、点心 | 早餐与轻食 | TR01 | 42,046 |
| `har_gow` | `shiyun:food/har_gow` | 水晶虾饺 | 点心 | 早餐与轻食 | TR01 | 23,504 |
| `tea_egg` | `shiyun:food/egg` | 茶叶蛋 | 蛋品 | 家常菜肴 | TR02 | 21,888 |
| `lava_bun` | `shiyun:food/lava_bun` | 奶黄流沙包 | 点心 | 早餐与轻食 | TR01 | 24,036 |
| `buns` | `shiyun:food/buns` | 鲜肉包 | 主食、点心 | 早餐与轻食 | TR01 | 35,862 |
| `huajuan` | `shiyun:food/huajuan` | 葱香花卷 | 主食、点心 | 早餐与轻食 | TR01 | 33,218 |
| `custard` | `shiyun:food/custard` | 水蒸蛋 | 蛋品 | 家常菜肴 | TR01 | 28,532 |
| `braise` | `shiyun:food/braise` | 红烧肉饭 | 主食、主菜 | 米面主食 | TR01 | 71,190 |
| `wontons` | `shiyun:food/wontons` | 鲜肉小馄饨 | 主食、粥汤 | 米面主食 | TR01 | 31,942 |
| `congee` | `shiyun:food/congee` | 皮蛋瘦肉粥 | 粥汤 | 汤饮与甜点 | TR01 | 31,546 |
| `soy_cruller` | `shiyun:food/soy_cruller` | 豆浆油条 | 主食 | 早餐与轻食 | TR01 | 38,686 |
| `scallion_pie` | `shiyun:food/scallion_pie` | 葱油饼 | 主食 | 早餐与轻食 | TR01 | 28,654 |
| `jianbing` | `shiyun:food/jianbing` | 煎饼果子 | 主食 | 早餐与轻食 | TR01 | 41,794 |
| `roujiamo` | `shiyun:food/roujiamo` | 肉夹馍 | 主食 | 早餐与轻食 | TR01 | 28,612 |
| `hot_noodles` | `shiyun:food/hot_noodles` | 热干面 | 主食 | 米面主食 | TR01 | 33,310 |
| `rice_roll` | `shiyun:food/rice_roll` | 粢饭团 | 主食 | 米面主食 | TR01 | 30,880 |
| `sandwich` | `shiyun:food/sandwich` | 鸡蛋三明治 | 主食 | 外食与聚餐 | TR01 | 30,080 |
| `corn_yam` | `shiyun:food/corn_yam` | 玉米红薯 | 主食 | 早餐与轻食 | TR01 | 44,334 |
| `fried_meat_pie` | `shiyun:food/fried_meat_pie` | 炸肉饼 | 主食、点心 | 早餐与轻食 | TR01 | 28,274 |
| `kao_leng_mian` | `shiyun:food/kao_leng_mian` | 烤冷面 | 主食 | 米面主食 | TR01 | 31,662 |
| `cheung_fun` | `shiyun:food/cheung_fun` | 肠粉 | 主食、点心 | 早餐与轻食 | TR01 | 23,022 |
| `pepper_pork` | `shiyun:food/pepper_pork` | 青椒肉丝 | 主菜 | 家常菜肴 | TR01 | 23,958 |
| `farmhouse_pork` | `shiyun:food/farmhouse_pork` | 农家小炒肉 | 主菜 | 家常菜肴 | TR01 | 26,084 |
| `yuxiang_pork` | `shiyun:food/yuxiang_pork` | 鱼香肉丝 | 主菜 | 家常菜肴 | TR01 | 29,640 |
| `sweet_sour_pork` | `shiyun:food/sweet_sour_pork` | 糖醋里脊 | 主菜 | 家常菜肴 | TR01 | 32,284 |
| `braised_ribs` | `shiyun:food/braised_ribs` | 红烧排骨 | 主菜 | 家常菜肴 | TR01 | 31,228 |
| `kung_pao_chicken` | `shiyun:food/kung_pao_chicken` | 宫保鸡丁 | 主菜 | 家常菜肴 | TR01 | 30,608 |
| `cola_wings` | `shiyun:food/cola_wings` | 可乐鸡翅 | 主菜 | 家常菜肴 | TR01 | 30,110 |
| `potato_beef` | `shiyun:food/potato_beef` | 土豆炖牛腩 | 主菜 | 家常菜肴 | TR01 | 27,664 |
| `pickled_fish` | `shiyun:food/pickled_fish` | 酸菜鱼 | 主菜 | 家常菜肴 | TR01 | 30,504 |
| `braised_prawns` | `shiyun:food/braised_prawns` | 油焖大虾 | 主菜 | 家常菜肴 | TR01 | 24,700 |
| `tomato_eggs` | `shiyun:food/tomato_eggs` | 番茄炒蛋 | 配菜、蛋品 | 家常菜肴 | TR01 | 30,342 |
| `mapo_tofu` | `shiyun:food/mapo_tofu` | 麻婆豆腐 | 配菜、主菜 | 家常菜肴 | TR01 | 30,036 |
| `minced_pork_eggplant` | `shiyun:food/minced_pork_eggplant` | 肉末茄子 | 配菜、主菜 | 家常菜肴 | TR01 | 26,866 |
| `sour_spicy_potato` | `shiyun:food/sour_spicy_potato` | 酸辣土豆丝 | 配菜 | 家常菜肴 | TR01 | 45,306 |
| `egg_fried_rice` | `shiyun:food/egg_fried_rice` | 蛋炒饭 | 主食 | 米面主食 | TR01 | 48,044 |
| `yangzhou_fried_rice` | `shiyun:food/yangzhou_fried_rice` | 扬州炒饭 | 主食 | 米面主食 | TR01 | 47,844 |
| `sausage_fried_rice` | `shiyun:food/sausage_fried_rice` | 腊肠炒饭 | 主食 | 米面主食 | TR01 | 47,620 |
| `beef_chow_fun` | `shiyun:food/beef_chow_fun` | 干炒牛河 | 主食 | 米面主食 | TR01 | 34,732 |
| `pork_rice_noodles` | `shiyun:food/pork_rice_noodles` | 肉丝炒米粉 | 主食 | 米面主食 | TR01 | 43,758 |
| `egg_chow_mein` | `shiyun:food/egg_chow_mein` | 鸡蛋炒面 | 主食 | 米面主食 | TR01 | 35,666 |
| `pork_chow_mein` | `shiyun:food/pork_chow_mein` | 肉丝炒面 | 主食 | 米面主食 | TR01 | 35,572 |
| `steamed_rice` | `shiyun:food/steamed_rice` | 白米饭 | 主食 | 米面主食 | TR01 | 45,848 |
| `chilli_chicken` | `shiyun:food/chilli_chicken` | 辣子鸡 | 主菜 | 家常菜肴 | TR01 | 42,410 |
| `huangmen_chicken` | `shiyun:food/huangmen_chicken` | 黄焖鸡 | 主菜 | 家常菜肴 | TR01 | 27,834 |
| `potato_chicken` | `shiyun:food/potato_chicken` | 土豆烧鸡 | 主菜 | 家常菜肴 | TR01 | 23,124 |
| `poached_chicken` | `shiyun:food/poached_chicken` | 白切鸡 | 主菜 | 家常菜肴 | TR01 | 38,948 |
| `black_pepper_beef` | `shiyun:food/black_pepper_beef` | 黑椒牛柳 | 主菜 | 家常菜肴 | TR01 | 28,034 |
| `hunan_beef` | `shiyun:food/hunan_beef` | 小炒黄牛肉 | 主菜 | 家常菜肴 | TR01 | 31,430 |
| `scallion_beef` | `shiyun:food/scallion_beef` | 葱爆牛肉 | 主菜 | 家常菜肴 | TR01 | 24,558 |
| `chilli_fish` | `shiyun:food/chilli_fish` | 水煮鱼 | 主菜 | 家常菜肴 | TR01 | 29,124 |
| `steamed_bass` | `shiyun:food/steamed_bass` | 清蒸鲈鱼 | 主菜 | 家常菜肴 | TR01 | 26,454 |
| `braised_fish` | `shiyun:food/braised_fish` | 红烧鱼 | 主菜 | 家常菜肴 | TR01 | 26,046 |
| `shrimp_eggs` | `shiyun:food/shrimp_eggs` | 虾仁滑蛋 | 主菜、蛋品 | 家常菜肴 | TR01 | 27,336 |
| `pepper_eggs` | `shiyun:food/pepper_eggs` | 青椒炒蛋 | 配菜、蛋品 | 家常菜肴 | TR01 | 22,538 |
| `chive_eggs` | `shiyun:food/chive_eggs` | 韭菜炒蛋 | 配菜、蛋品 | 家常菜肴 | TR01 | 29,718 |
| `bitter_melon_eggs` | `shiyun:food/bitter_melon_eggs` | 苦瓜炒蛋 | 配菜、蛋品 | 家常菜肴 | TR01 | 30,590 |
| `homestyle_tofu` | `shiyun:food/homestyle_tofu` | 家常豆腐 | 配菜 | 家常菜肴 | TR01 | 29,512 |
| `di_san_xian` | `shiyun:food/di_san_xian` | 地三鲜 | 配菜 | 家常菜肴 | TR01 | 18,446 |
| `dry_fried_beans` | `shiyun:food/dry_fried_beans` | 干煸四季豆 | 配菜 | 家常菜肴 | TR01 | 31,088 |
| `torn_cabbage` | `shiyun:food/torn_cabbage` | 手撕包菜 | 配菜 | 家常菜肴 | TR01 | 27,954 |
| `garlic_lettuce` | `shiyun:food/garlic_lettuce` | 蒜蓉生菜 | 配菜 | 家常菜肴 | TR01 | 28,522 |
| `stir_fried_broccoli` | `shiyun:food/stir_fried_broccoli` | 清炒西兰花 | 配菜 | 家常菜肴 | TR01 | 36,568 |
| `shiitake_bok_choy` | `shiyun:food/shiitake_bok_choy` | 香菇油菜 | 配菜 | 家常菜肴 | TR01 | 29,184 |
| `dry_pot_cauliflower` | `shiyun:food/dry_pot_cauliflower` | 干锅花菜 | 配菜 | 家常菜肴 | TR01 | 38,736 |
| `vinegar_cabbage` | `shiyun:food/vinegar_cabbage` | 醋溜白菜 | 配菜 | 家常菜肴 | TR01 | 27,226 |
| `curry_cutlet_rice` | `shiyun:food/curry_cutlet_rice` | 咖喱鸡排饭 | 主食、主菜 | 米面主食 | TR01 | 38,770 |
| `teriyaki_rice` | `shiyun:food/teriyaki_rice` | 照烧鸡腿饭 | 主食、主菜 | 米面主食 | TR01 | 36,956 |
| `char_siu_rice` | `shiyun:food/char_siu_rice` | 广式叉烧饭 | 主食、主菜 | 米面主食 | TR01 | 37,062 |
| `eel_rice` | `shiyun:food/eel_rice` | 鳗鱼饭 | 主食、主菜 | 米面主食 | TR01 | 41,646 |
| `beef_rice` | `shiyun:food/beef_rice` | 肥牛饭 | 主食、主菜 | 米面主食 | TR01 | 38,182 |
| `claypot_rice` | `shiyun:food/claypot_rice` | 腊味煲仔饭 | 主食、主菜 | 米面主食 | TR01 | 30,758 |
| `pork_cabbage_dumplings` | `shiyun:food/pork_cabbage_dumplings` | 猪肉白菜水饺 | 主食 | 米面主食 | TR01 | 28,492 |
| `beef_potstickers` | `shiyun:food/beef_potstickers` | 牛肉锅贴 | 主食 | 米面主食 | TR01 | 34,362 |
| `lanzhou_noodles` | `shiyun:food/lanzhou_noodles` | 兰州牛肉面 | 主食 | 米面主食 | TR01 | 30,192 |
| `chongqing_noodles` | `shiyun:food/chongqing_noodles` | 重庆小面 | 主食 | 米面主食 | TR01 | 40,148 |
| `luosifen` | `shiyun:food/luosifen` | 螺蛳粉 | 主食 | 米面主食 | TR01 | 30,044 |
| `guilin_noodles` | `shiyun:food/guilin_noodles` | 桂林米粉 | 主食 | 米面主食 | TR01 | 39,462 |
| `malatang` | `shiyun:food/malatang` | 麻辣烫 | 主菜、主食 | 外食与聚餐 | TR01 | 25,798 |
| `maocai` | `shiyun:food/maocai` | 冒菜 | 主菜 | 外食与聚餐 | TR01 | 32,342 |
| `mala_pot` | `shiyun:food/mala_pot` | 麻辣香锅 | 主菜 | 外食与聚餐 | TR01 | 36,210 |
| `chuanchuan` | `shiyun:food/chuanchuan` | 串串香 | 主菜 | 外食与聚餐 | TR01 | 32,634 |
| `nine_grid_hotpot` | `shiyun:food/nine_grid_hotpot` | 九宫格火锅 | 主菜 | 外食与聚餐 | TR01 | 37,564 |
| `lamb_skewers` | `shiyun:food/lamb_skewers` | 羊肉串 | 主菜 | 外食与聚餐 | TR01 | 27,768 |
| `grilled_wings` | `shiyun:food/grilled_wings` | 烤鸡翅 | 主菜 | 外食与聚餐 | TR01 | 34,112 |
| `grilled_eggplant` | `shiyun:food/grilled_eggplant` | 烤茄子 | 配菜 | 外食与聚餐 | TR01 | 23,594 |
| `grilled_oysters` | `shiyun:food/grilled_oysters` | 烤生蚝 | 主菜 | 外食与聚餐 | TR01 | 28,498 |
| `crayfish` | `shiyun:food/crayfish` | 小龙虾 | 主菜 | 外食与聚餐 | TR01 | 37,332 |
| `fried_skewers` | `shiyun:food/fried_skewers` | 炸串 | 点心、配菜 | 外食与聚餐 | TR01 | 25,650 |
| `smashed_cucumber` | `shiyun:food/smashed_cucumber` | 拍黄瓜 | 配菜 | 家常菜肴 | TR01 | 34,814 |
| `wood_ear_salad` | `shiyun:food/wood_ear_salad` | 凉拌木耳 | 配菜 | 家常菜肴 | TR01 | 31,902 |
| `fuqi_feipian` | `shiyun:food/fuqi_feipian` | 夫妻肺片 | 主菜、配菜 | 家常菜肴 | TR01 | 33,060 |
| `braised_duck_leg` | `shiyun:food/braised_duck_leg` | 卤鸭腿 | 主菜 | 家常菜肴 | TR01 | 35,008 |
| `spiced_beef` | `shiyun:food/spiced_beef` | 酱牛肉 | 主菜、配菜 | 家常菜肴 | TR01 | 34,924 |
| `soy_milk` | `shiyun:food/soy_milk` | 豆浆 | 饮品 | 汤饮与甜点 | TR01 | 21,930 |
| `yogurt` | `shiyun:food/yogurt` | 鲜果燕麦酸奶杯 | 点心、饮品 | 汤饮与甜点 | TR01 | 39,210 |
| `hulatang` | `shiyun:food/hulatang` | 胡辣汤 | 粥汤 | 汤饮与甜点 | TR01 | 29,206 |
| `coffee` | `shiyun:food/coffee` | 咖啡 | 饮品 | 汤饮与甜点 | TR01 | 21,214 |
| `seaweed_egg_soup` | `shiyun:food/seaweed_egg_soup` | 紫菜蛋花汤 | 汤羹、粥汤 | 汤饮与甜点 | TR01 | 30,158 |
| `cola` | `shiyun:food/cola` | 可乐 | 饮品 | 汤饮与甜点 | TR01 | 20,026 |
| `ice_cream` | `shiyun:food/ice_cream` | 冰淇淋 | 饮品、点心 | 汤饮与甜点 | TR01 | 28,442 |
| `tomato_egg_soup` | `shiyun:food/tomato_egg_soup` | 番茄蛋汤 | 汤羹、粥汤 | 汤饮与甜点 | TR01 | 33,416 |
| `hot_sour_soup` | `shiyun:food/hot_sour_soup` | 酸辣汤 | 汤羹、粥汤 | 汤饮与甜点 | TR01 | 34,458 |
| `mushroom_tofu_soup` | `shiyun:food/mushroom_tofu_soup` | 菌菇豆腐汤 | 汤羹、粥汤 | 汤饮与甜点 | TR01 | 25,380 |
| `melon_rib_soup` | `shiyun:food/melon_rib_soup` | 冬瓜排骨汤 | 汤羹、粥汤 | 汤饮与甜点 | TR01 | 26,342 |
| `corn_chicken_soup` | `shiyun:food/corn_chicken_soup` | 玉米胡萝卜鸡汤 | 汤羹、粥汤 | 汤饮与甜点 | TR01 | 38,030 |
| `radish_beef_soup` | `shiyun:food/radish_beef_soup` | 萝卜牛肉汤 | 汤羹、粥汤 | 汤饮与甜点 | TR01 | 35,890 |
| `pearl_milk_tea` | `shiyun:food/pearl_milk_tea` | 珍珠奶茶 | 饮品 | 汤饮与甜点 | TR01 | 22,556 |
| `lemon_tea` | `shiyun:food/lemon_tea` | 柠檬茶 | 饮品 | 汤饮与甜点 | TR01 | 19,236 |
| `milk` | `shiyun:food/milk` | 牛奶 | 饮品 | 汤饮与甜点 | TR01 | 18,728 |
| `orange_juice` | `shiyun:food/orange_juice` | 鲜榨橙汁 | 饮品 | 汤饮与甜点 | TR01 | 25,440 |
| `mango_pomelo` | `shiyun:food/mango_pomelo` | 杨枝甘露 | 点心、饮品 | 汤饮与甜点 | TR01 | 32,274 |
| `mushroom_soup` | `shiyun:food/mushroom_soup` | 奶油蘑菇汤 | 汤羹、粥汤 | 外食与聚餐 | TR01 | 23,566 |
| `fruit_platter` | `shiyun:food/fruit_platter` | 水果拼盘 | 点心 | 早餐与轻食 | TR01 | 30,920 |
| `oatmeal` | `shiyun:food/oatmeal` | 燕麦碗 | 主食 | 早餐与轻食 | TR01 | 35,084 |
| `burger` | `shiyun:food/burger` | 汉堡 | 主食 | 外食与聚餐 | TR01 | 26,170 |
| `french_fries` | `shiyun:food/french_fries` | 薯条 | 配菜、点心 | 外食与聚餐 | TR01 | 23,740 |
| `ramen` | `shiyun:food/ramen` | 拉面 | 主食 | 米面主食 | TR01 | 30,124 |
| `fried_chicken` | `shiyun:food/fried_chicken` | 炸鸡 | 主菜 | 外食与聚餐 | TR01 | 30,230 |
| `steak` | `shiyun:food/steak` | 牛排 | 主菜 | 外食与聚餐 | TR01 | 26,116 |
| `spaghetti` | `shiyun:food/spaghetti` | 意大利面 | 主食 | 外食与聚餐 | TR01 | 37,322 |
| `pizza` | `shiyun:food/pizza` | 披萨 | 主食 | 外食与聚餐 | TR01 | 35,568 |
| `baked_rice` | `shiyun:food/baked_rice` | 焗饭 | 主食 | 外食与聚餐 | TR01 | 27,032 |
| `sushi` | `shiyun:food/sushi` | 寿司 | 主食 | 外食与聚餐 | TR01 | 27,196 |
| `onigiri` | `shiyun:food/onigiri` | 饭团 | 主食、点心 | 外食与聚餐 | TR01 | 35,488 |
| `tonkatsu` | `shiyun:food/tonkatsu` | 日式炸猪排 | 主菜 | 外食与聚餐 | TR01 | 36,196 |
| `bibimbap` | `shiyun:food/bibimbap` | 石锅拌饭 | 主食、主菜 | 外食与聚餐 | TR01 | 37,622 |
| `tteokbokki` | `shiyun:food/tteokbokki` | 韩式炒年糕 | 主食、点心 | 外食与聚餐 | TR01 | 26,432 |
| `croissant` | `shiyun:food/croissant` | 牛角包 | 主食、点心 | 早餐与轻食 | TR01 | 32,866 |
| `toast` | `shiyun:food/toast` | 吐司 | 主食 | 早餐与轻食 | TR01 | 27,328 |
| `egg_tart` | `shiyun:food/egg_tart` | 蛋挞 | 点心 | 早餐与轻食 | TR01 | 31,660 |
| `pineapple_bun` | `shiyun:food/pineapple_bun` | 菠萝包 | 点心、主食 | 早餐与轻食 | TR01 | 27,992 |
| `bagel` | `shiyun:food/bagel` | 贝果 | 主食 | 早餐与轻食 | TR01 | 30,832 |
| `doughnut` | `shiyun:food/doughnut` | 甜甜圈 | 点心 | 早餐与轻食 | TR01 | 32,880 |
| `chicken_salad` | `shiyun:food/chicken_salad` | 鸡胸肉沙拉 | 主菜、配菜 | 早餐与轻食 | TR01 | 32,420 |
| `avocado_salad` | `shiyun:food/avocado_salad` | 牛油果沙拉 | 配菜 | 早餐与轻食 | TR01 | 26,904 |

旧菜单和待选餐只按[冻结字典](../app/src/main/java/com/suian/shiyungacha/home/LegacyFoods.kt)恢复引用，不从当下的包猜身份。最早的按名称存档只有 20 道，不含红烧肉饭。单品按菜单与单品编号对应待选格和近期食记。同一草稿内取消后重新勾选保留身份；保存移除后另加的菜是新单品，即使两次用了同一外观。其他菜单或导入的副本互不影响。

家庭版若缺少整段场景所需的文件，会从揭晓直接端盘入格，仍可跳过、换菜和重抽。独立开席审片仍用原来的 20 道和旧食器。菜单分享见[离线补包](menu-sharing.md)，替换与分类调整见[更新和回退](resource-pack-updates.md)。
