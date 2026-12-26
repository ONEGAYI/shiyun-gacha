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

前两道沿用分镜里的真实几何。打开 V18.3 审片包，选「鲜肉包」看三只包子的不同收褶，选「水蒸蛋」看整碗成品从蒸汽中露出。两者与茶叶蛋共用全程镜头和《云上来客》音轨。新做的十六道用于挑选下一批要接入的演出，未改变家庭奖池或抽签规则。

选菜参考：[上海早餐](https://english.shanghai.gov.cn/en-GlobalTasteinShanghai2026-LocalFlavors/20260515/83c642503a5049a68673b4d85c677222.html)、[汉味早点](https://www.wuchang.gov.cn/zjwc/wcly/chi/hwzd/202103/t20210324_1655434.html)、[广州早茶](https://sw.gz.gov.cn/swzx/gnmy/content/post_11016191.html)。[肉末蒸水蛋实拍](https://omnivorescookbook.com/steamed-egg-with-minced-pork/)用来观察肉粒、油光和酱汁的边界。图录里的食物和器皿均由模型渲染，没有把参考照片贴到几何上。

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
