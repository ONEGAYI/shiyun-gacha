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

## 保留的绘图素材

应用只用三张远景色图、题字和午晚餐揭晓图。题字和菜名不是背景图里的小字。原始图由内置 ImageGen 生成，裁切矩形以左上角为原点，最终像素以随包 WebP 为准。

| 用途 | 来源与处理 | 输出 |
| --- | --- | --- |
| 三餐远岸 | `exec-15adc59c-837f-442b-903a-ef98dc8bf98a.png`，2172×724，依次截取 718×718，左上角 (3,3)、(727,3)、(1451,3)，质量 96 | `bridge.webp`、`willow.webp`、`festival.webp` |
| 午晚餐揭晓 | `exec-03ef0f0e-0322-435c-8c24-09a799b0c156.png`，双联画右幅，截取 592×1316，左上角 (597,3)，质量 96 | `fortune.webp` |
| 品牌题字 | `exec-6814ddc7-3dec-4cdd-b533-4ebbfcab900e.png`，裁去透明边缘后等比缩放至宽 1100，质量 97 | `wordmark.webp` |

### 三段远景

~~~text
Create one ultra-wide panoramic texture atlas for the far environment of an original 3D mobile game. Exact ratio 3:1 landscape. Three EQUALLY WIDE SQUARE side-by-side tiles, absolutely edge to edge, no seams or decorative dividers or margins; there will be a mathematical cut at exactly 1/3 and 2/3. Think of a continuous time-lapse pan past three adjoining canal views. No game UI, labels or text at all. No people. No food, no dishes, no pots, no counters, no indoor or sidewalk foreground. NO wooden pillars, framing or tabletop in foreground (the game adds these in 3D). These three adjoining slices are DISTANT backgrounds, painterly photographic, dramatic but gentle lighting, beautiful restrained color grading, cinematic Chinese animated feature quality, believable architecture and wet specular surfaces, soft thin atmospheric depth, subtle defocus and wonderfully layered buildings of an ancient southern Chinese riverside town. Spacious central air. Each of the three squares is a view over a canal, horizon just below center height, reflections in the canal fill the lower 1/3, silhouettes along the edges, slate tile eaves, traditional timber houses a little softened by distance. Leave the upper center in each image quiet and gently dark for our later title overlay. Cinematic deep colors, clean, inviting, and great depth. No signs, letters or writing.
LEFT ONE THIRD: Blue hour DAWN. Look down a narrow winding canal past a single hump arched stone bridge centered in that square, layers of grey blue roofs fading into blue mist. A little peach morning sunlight breaking through cool haze on right, a few distant warm golden window reflections. Mostly deep muted teal-blue.
MIDDLE THIRD: bright verdant NOON. A bend in the same canal flanked by whitewashed dark-roof houses receding into the distance on the right of the panel, a few willow leaves hanging from the top-left, cool jade mountains stacked in the background, dappled sunlight speckling azure rippling water; rich emerald against teal. No bridge in this tile.
RIGHT THIRD: magical EVENING. Look across the canal at elegant ancient gabled wooden buildings lit with strings of hanging small deep red silk lanterns and golden light on the left side, distant pagoda spire against rich soft dark indigo twilight and hazy clouds on the right. The rippled water catches the glow with lovely elongated soft red gold streaks. Plenty of dark negative space in the upper sky. Keep all three waterfronts at a similar height. Artwork only, NO letters or borders.
~~~

### 轻量揭晓的原始双联画

```text
Produce a sprite sheet of TWO game background paintings for a vertical Android result screen. One image, exact aspect 9:10 overall. It is cropped down the centre into two 9:20 phone artworks. Each half runs from top edge to bottom edge with no divider, no border, no gutters. ABSOLUTELY ZERO text, graphics, letters, stars, buttons, logos, icons, numbers, status bars or UI. This is only the raw art beneath the reference UI. The references are the prior app art: borrow the exact props from the middle view of image one, AND the rightmost view of image two. Authentic rendering of a misty Chinese riverside eatery featuring a whimsical dish brought to life with dramatic warm rim lighting, tactile PBR material, bokeh, painterly cinematography, tiny dust motes. Premium and inviting. Cool blue ink dark hazy rooftops and faint lights at the top of each panel, delicate rising white steam curling in front of the roofs. IMPORTANT: a generous broad, light warm ivory steam cloud in the upper area of EACH half at 18% to 34% height, clear and EMPTY, for later placing dark Chinese type, but DO NOT draw ANY TEXT OR STARS OR GRAPHICS yourself. Main object center at 52% height. Dark quiet richly toned surface at bottom 25%, no text or patterns. Lit from the right by sunrise.
LEFT half: one authentic amber brown marbled Chinese tea egg, with subtle light areas between the delicate darker cracks. Beautiful small blue and white porcelain plate inside an open slatted golden bamboo steamer with a little red knot. Plate 76% of panel width. Egg only 38% of panel width. Faithfully adapt the elegant egg in first picture and fine blue rim drawing. No lid. No labels.
RIGHT half: the little gilded Chinese fortune slip with a steaming rice bowl EMBOSSED SYMBOL only, red cord and tassel, angled slightly upright on a blue and white porcelain plate. The slip is 32% of panel width. No writing. Plate on a glossy dark peacock blue old wooden table with warm gold glints on the right. Behind are warm lanterns softly blurred. No steamer and no egg on this side, as this panel is a general result for other meals. Refine the fortune slip with precious golden wood, tactile twist and weave in its cord.
Do not include any signage or words or control elements, even if pictured in reference. Two full bleed vertical scenes with no border.
```

### 题字

```text
Extract and redraw ONLY the four Chinese characters “食运降临” from the calligraphic app title in the top of the LEFT panel of the reference, for use as the official original mobile game wordmark. Exactly 食 运 降 临, no other words, no numbers. A single horizontal line; place a tiny ornate vermilion red engraved square seal with a simple carved white cloud symbol immediately after the title near the upper right. The lettering has fluid, strong handsome Chinese running-brush calligraphy in warm pale creamy champagne ivory with a slight tactile hand-inked texture like the reference, good legibility at 230 pixels display width. Broad confident strokes, avoid thin strokes. Very subtle, narrow dark brown drop shadow hugging the strokes, no extruded metal. Composition should have a width to height ratio ~3.6:1, centered in the wide horizontal 3:1 image, evenly spaced and occupying the width, safe margin 5%, no cuts. TRANSPARENT TRUE ALPHA canvas all around the characters and through gaps and counters. It will be put over a dark photo later. DO NOT draw the scenery or a plate, phone, paper, canvas, background, checkerboard, strip, label or box. No other decoration.
```
