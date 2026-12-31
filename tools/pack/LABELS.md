# 早茶地图：给虾饺加上「菜系 → 粤菜」

在工程根目录执行下面的命令。第一包只加分栏和标签，第二包加一道鲜虾肠粉。源文件在[早茶地图](cuisine/)和[河畔蒸笼](steamer/)，构建会先校验目录，再校验生成的包。只需按[制作说明](README.md)准备 Python 3.13，不需要图片、模型或网络。

~~~powershell
New-Item -ItemType Directory -Force build | Out-Null
.\shiyun-pack.cmd build tools/pack/cuisine -o build/cuisine.sypack
.\shiyun-pack.cmd build tools/pack/steamer -o build/steamer.sypack
~~~

## 手机上先装地图，再添菜

1. 把两个文件传到手机。点首页齿轮 →「资源包」→「从手机导入资源包」，先选 `cuisine.sypack`。「新增 0 道菜」是对的。暂时没有「河畔蒸笼」时，只有肠粉那条关联等待。确认导入后返回首页，进入任一餐的菜单。
2. 顶栏左右滑动找「菜系」，左栏点「粤菜」。官方菜品库启用时能看到水晶虾饺。点菜名下带「›」的一行看图鉴、完整餐品 ID 和图片来源；点菜名、图片或勾框才会改变勾选。
3. 导入 `steamer.sypack` 后再看「粤菜」，现在有虾饺和肠粉。点肠粉下方带「›」的一行看别名、简介和来源。再切「做法 → 蒸制」，只剩有蒸制标签的虾饺。左栏数字保留其他分栏的条件；点「全部」只撤掉当前栏的条件。「清空筛选」不改变勾选。
4. 点顶栏右侧的「分栏」，用「上移」「下移」换顺序，取消勾选可以隐藏，点「完成」。三餐共用这份本机设置；移走下载文件、断网重开仍保留。隐藏分栏不会停用标签组。想只抽粤菜，在「管理标签 → 菜系 → 组设置」里选「找菜和抽菜都能用」，再到「这餐怎么搭」的整餐条件里选「粤菜」。
5. 在资源包列表里停用「河畔蒸笼」，点「应用更改」，粤菜只剩虾饺。原来选入菜单的肠粉还在，缺包时可用菜名签抽取。重新启用便会恢复。停用「早茶地图」时菜系分栏消失，恢复后回到排好的位置。变更不会改动常用搭配、待选餐或食记。

## 三个文件，三种职责

维度和标签由路径决定身份。完整路径相同，排在上方的包整份替换下层 JSON。中文名重复也不合并不同 ID。

| 路径 | 文件内容 |
| --- | --- |
| [assets/china/facet/cuisine.json](cuisine/assets/china/facet/cuisine.json) | `{"name":"菜系"}` |
| [assets/china/tag/cantonese.json](cuisine/assets/china/tag/cantonese.json) | `{"name":"粤菜","facet":"china:facet/cuisine"}` |
| [assets/china/bindings/places.json](cuisine/assets/china/bindings/places.json) | 标签 ID 到餐品 ID 数组的映射，见下例 |

只标一份虾饺，就这样写：

~~~json
{"china:tag/cantonese":["shiyun:food/har_gow"]}
~~~

追加关联请另起文件名，例如 `assets/river/bindings/local.json`。餐品作者也能直接在 [food.json](steamer/assets/river/food/cheung_fun/food.json) 写 `"tags":["china:tag/cantonese"]`。两处都写的肠粉只算一次。格式正确但暂缺餐品、分栏或标签时，其他关联照常生效；依赖补齐后重新解析。写成菜名或不完整 ID 则校验失败。

图鉴可选填 `aliases`（别名数组）和 `description`（介绍文字）。图片取当前生效的模型预览或 `preview.webp`，没有图片也能靠名字选菜。个人菜名优先，资源包原名可在图鉴查看。

## 复用原有的口味、做法和食材

例如让一道新菜默认带「蒸制」：用 `assets/shiyun/facet/method.json` 定义 `{"name":"做法"}`，用 `assets/shiyun/tag/steamed.json` 定义 `{"name":"蒸制","facet":"shiyun:facet/method"}`，在餐品定义里写 `"tags":["shiyun:tag/steamed"]`。如果文件已有提供方，只引用 ID 即可。

这三栏和旧菜单里的可编辑标签按固定 ID 对应。表中的标签键都带前缀 `shiyun:tag/`。只有所属分栏与标签 ID 都匹配，才用作新候选的初始值；已选、暂时取消勾选或自己添加的菜保留个人字段，主动清空的也不会自动补回。其他作者可在同一栏加独立选项，按自己的 ID 关联。

| 分栏 ID | 标签键与原菜单值 |
| --- | --- |
| `shiyun:facet/flavor` | savory 咸鲜、sweet 香甜、light 清淡、spicy 辛辣、rich 浓香、sweet_sour 酸甜、hot_sour 酸辣 |
| `shiyun:facet/method` | steamed 蒸制、boiled 水煮、pan_fried 煎烙、baked 烘烤、mixed 拌制、fried 油炸、braised 烧制、brewed 冲调、stir_fried 炒制、stewed 炖煮、cold 冷制 |
| `shiyun:facet/ingredient` | wheat 面粉、grains 米谷、egg_milk 蛋奶、meat 肉类、seafood 水产、beans 豆类、produce 蔬果、sugar 糖 |
