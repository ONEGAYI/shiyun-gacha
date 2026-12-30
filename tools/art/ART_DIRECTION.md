# 一笼山河 · V14 早餐实时演出

## 先对拍，再看光

原片以 60 格/秒拍摄。实际播放用经过时间求帧号，不靠每画一帧加一。打开[手机舞台](../../app/src/main/java/com/suian/shiyungacha/Breakfast.kt)，可以沿下表从取景追到合成。原版有一处闪光换机位；换机位之前，出云、露桌和触梁是同一条轨迹。

| 原片时刻 | 对片要点 | 场景与实效 |
| --- | --- | --- |
| F0–21 | 从笼缝或上一道菜升起一颗光点 | [起手](../../app/src/main/java/com/suian/shiyungacha/FirstLight.kt)与[掠镜热汽](../../app/src/main/materials/first_light.glsl)在 F22 接回星核位置及速度，F39 前露出高空 |
| F22–113 | F89 云遮住星头，F93 先露出星头再遮过尾丝 | [积云](heaven/README.md)从同一片空间取密度；[光辉](comet/README.md)只计算到星核的透射率 |
| F114–173 | 湖心构图保留整整 60 格，雾仍留在边上 | [远湖与漆面](../../app/src/main/materials/water.mat)共享水痕和实物比例；筷尖与竹笼在同一张桌上 |
| F174–239 | 碗沿先透过雾，桌沿和屋檐随后显形，镜头追过星核 | [选景射线](../../app/src/main/materials/shore.glsl)在近岸雾最厚的位置换边；305 个空间点在一个绘制批次里产生经过镜头的短线 |
| F240–287 | 触梁、细芒沿两脚落到竹篾，F252 切到开笼 | [实体与表演](players/README.md)从触梁前就参与抬盖；碰撞用本次提梁最高点的投影，不靠居中闪白 |
| F288–377 | 撞镜、短震、慢滑、两次回抓后坠出 | [视角和物体的运动](../../app/src/main/java/com/suian/shiyungacha/FilmSample.kt)分别计算；盖背与远巷不共用一条拖影。[凝露](../../app/src/main/materials/condensation.glsl)留在镜片上 |
| F378–471 | 蛋或食签跃出薄雾。F402 落碟，F426 起每六格点一颗星，F456 落款 | [贴盘镜头](../../app/src/main/java/com/suian/shiyungacha/HeroShot.kt)推进，四层蒸汽让出主体，釉光和影子留在实物表面。[原字形](../../app/src/main/java/com/suian/shiyungacha/PrizeLettering.kt)按轮廓绘制，其他结果动态排字 |
| F472–560 | F471 末姿保持 89 格，声音收尾 | [混音](sound/mix.py)在首帧成功提交后启动，结束、跳过或离开时释放；余汽的时钟跨过结果页并接住再抽 |

[实景镜头](../../app/src/main/materials/lens.glsl)从实景颜色和深度取得每个点的离焦弥散圆与快门位移。大光圈先用[缩小的底色](../../app/src/main/materials/aperture.mat)抑制稀疏取样的亮点，再按邻域深度过滤。亮核与尾丝按各自的曝光范围积分，不把整张图一起拉糊。画质预算与母版保持的内容见[镜头决策](../../docs/adr/0002-locked-optics.md)。

首页用[合盖竹笼](assets/README.md)和[午晚餐食器](porcelain/README.md)，不播放演出底片。水面倒影、接触影、热汽和窗柱跟着[沿街轨道](../../docs/adr/0001-street-rail.md)移动。午餐和晚餐仍是轻量金签揭晓。

## 从原件复建

家庭版 [build.cmd](../../build.cmd) 通过 [Gradle 美术任务](../../app/art.gradle) 取画面，单独制备共用画面用 `.\gradlew.bat :app:generateStageVisuals`。复建原版舞台和旧混音，先[还原历史原件](../../docs/archive-originals.md)，再用 `.\gradlew.bat :app:generateStage`。旧 V12 工作树、预渲染视频、逐帧 PNG、旧 GLB 和手工复制的 WebP 都不是 Android 构建输入。手机只读构建后的运行资源。

| 修改对象 | 制作输入与入口 | 生成内容 |
| --- | --- | --- |
| 竹笼、街巷、开盖和落款 | [母场景](../../art/scene/scene.blend)、[相机校准表](../../art/scene/flight.json)与[烘焙顺序](assets/README.md) | 7 个 GLB，`acting.bin`、`lead.bin`、`optics.bin`、`lettering.bin` |
| 摄影、星光、桌面噪声 | [轨道公式](motion/)、[导出](../bake_stage.py)与相机校准表 | `rail.bin`、`drift.bin`、`shutter.bin`、`grain.rgba` |
| 云体和近岸风卷 | [CPU 密度与光照](heaven/README.md) | `cloud.rgba`、`bankField.rgba` |
| 午晚餐主角与三餐陪衬 | [程序建模、绘纹、施釉](porcelain/README.md) | 5 个内嵌纹理的 GLB |
| 三餐远景、午晚餐揭晓和品牌题字 | [PNG 原件](../../art/illustrations/)与[裁切编码](illustrations/README.md) | 3 张舞台 WebP 和 2 张 Android drawable |
| 原版单抽声音 | [原版配乐、风声](../../docs/archive-originals.md)、[共用拟音](../../art/audio/foley.wav)及[混音](sound/mix.py) | 48 kHz 双声道 `res/raw/plunge.ogg` |
| 摊位参数 | [stalls.json](../../art/market/stalls.json) | 随生成舞台原样复制，不参与网格烘焙 |

每组有自己独立的 `SHIYUN_STAGE`、`SHIYUN_WORK` 和 `SHIYUN_RES` 目录。只在任务成功后汇总。手动试验时将这三个环境变量设在独立临时目录，避免碰到别组文件。提交时只提交原件和生成逻辑。Gradle 的 `compileStage` 另用与 Android Filament 同版本的 `matc` 编译材质。

## 复核

完整构建的单测检查资源清单、实景网格、逐帧轨迹、快门、落款与播放状态。单独运行下面的检查时先完成一次 `generateStage`，不要沿用其他工作目录下的环境变量。

~~~powershell
python -B tools/art/players/check.py
python -B tools/art/players/test_surface.py
python -B tools/art/sound/check.py
python -B tools/art/motion/check.py
python -B tools/art/porcelain/check.py
python -B tools/art/lane/check.py
python -B tools/art/assets/test_assets.py
~~~

`optics.bin` 每行是焦平面距离、远处弥散圆直径和快门帧数。摄影机与姿态使用小端 float32；字形表按[落款导出](optics/lettering.py)编码。轨迹变化须单独复核：[独立基准](../qa/lock_reference.py)由 Blender 读取母版，输出到新 CSV 后审查，不能从手机结果回填测试基准。

原速对片用 9:20 竖屏实录，`$startSeconds` 是整段演出唯一的时间原点（秒）。可选执行 `python -B tools/qa/check_dive.py $capture $startSeconds "$work/dive.csv" --v12 $originalMp4`（另需 OpenCV）。不带 `--v12` 时只验 V12.5 的持续下坠镜头。V13 和 V14 在追赶时会向上回提，亮核还会受曝光和录制时刻影响。

## 插画原件

三餐远岸、双联画与品牌题字由 ImageGen 生成。[三张 PNG](../../art/illustrations/)是复建输入，不需要重跑生成提示词。裁切坐标、编码参数和输出路径见[插画制作说明](illustrations/README.md)。
