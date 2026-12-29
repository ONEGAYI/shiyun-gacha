# 午餐 · 一匙载舟 1.0

[播放原画版](http://127.0.0.1:47652/#b21e2b19b9b1555f98afbd6519087153)。画面从主菜单的青花碗进入水乡，4.30 秒收成匙心的釉画，4.73 秒沿匙颈后撤看见小馄饨。6.85 秒漆盘停稳。全长 9.6 秒，540 × 1200，60 fps。

## 过桥听水（1.0 实录拟音定稿）

[播放实录版](http://127.0.0.1:47652/#0c4fba421d4c5757bd100ed105f17b51) · [与 V22.1 对听](http://127.0.0.1:47652/#0c4fba421d4c5757bd100ed105f17b51:b21e2b19b9b1555f98afbd6519087153)。同屏时只听左侧，交换左右后重播。听 3.6 秒桥下滴水的短回声、4.69 秒回到瓷匙的一碰，以及 6.85 秒木托停稳后的余响。

[实录剪辑](river/field.py)用水面、入水、陶碗、木板和轻擦的[本地录音选段](../../art/audio/table/README.md)完成全部拟音。沿用 V22.1 的乐轨及原来的音量曲线。家庭版使用这一版的混音和分轨。V22.2 是另一支《穿窗入席》，不作本片输入。

在独立树根目录用下述制片依赖和定稿本身合片。只复制 H.264 画面；输出到新目录，包含 V22.3.mp4、同名混音 WAV、music.wav 和 effects.wav。

~~~powershell
$video='D:/CODE/Project/_Artifacts/shiyun-gacha/v22.3/animatic/V22.3-一匙载舟·过桥听水（实录拟音版）.mp4'
python -B -m unittest -v tools.lunch.river.test_field
if ($LASTEXITCODE) { throw '检查午餐实录和乐轨' }
python -B -m tools.lunch.river.field $video build/river/recorded
~~~

## 家庭版 · 把这一餐端上桌

在午餐菜单选好菜，点「今天吃什么」。桥洞和金叶跟着同一条摄影轨迹，漆盘上端出的是这次抽到的第一道菜或自写食签。6.85 秒停盘，7.26 秒进入上菜段，第一盘在 9.16 秒入格，9.60 秒原曲收束；多份接着入格。「跳过动画」直接到同一桌，「整餐重抽」不重放水乡前奏。

家庭包由根目录的 [build.cmd](../../build.cmd) 生成。只重建午餐素材，可在安装好仓库美术依赖、已缓存 Gradle 依赖的环境执行：

~~~powershell
.\gradlew.bat --offline --max-workers=2 :app:prepareLunch
~~~

[构建任务](../../app/lunch.gradle)调用[手机导出器](river/mobile.py)，不依赖外部影片或旧版渲染目录。输出位于 `app/build/generated/lunch-*/assets/noon/`：

- `camera`：从 [A 版摄影机](river/motion.py)导出盘底位置、焦距和姿态；[首盘跟镜](../../app/src/feast/java/com/suian/shiyungacha/NoonLens.kt)按绝对时间把真实网格交给入格轨迹。独立食器审片的单测也只需这张数表。
- `canal`、`room`：[水乡](../../app/src/feast/java/com/suian/shiyungacha/RiverScene.kt)分别移动岸、柳、桥、倒影与金叶；[水榭](../../app/src/feast/java/com/suian/shiyungacha/NoonStage.kt)由 13 个空景机位及其射线采样网格重投影。画幅以原片为准，不把食物、题字烘进漆盘。
  - 茶室的 [NRM1 网格](river/room_grid.py) 保留 1/8 像素坐标。每个机位首帧独立，随后记录相对前一帧的变化；每帧再按列存相邻行差值，仍是小端有符号 16 位整数。[手机读取](../../app/src/feast/java/com/suian/shiyungacha/NoonGrid.kt)按相反顺序还原，随机跳帧不需要补算前面的画面。
  - 桥、拱腹、柳与金叶用无损 WebP。四层按原 PNG 的 Android 舍入规则预乘透明度，解码时不能再乘一次。釉面、远岸和茶室的 JPEG 沿用原图尺寸、量化与采样，只优化熵编码。
- `sound`：从本仓库原件输出整段混音、单独音乐、单独拟音三条 Ogg。两个开关都关时不启动播放器。

## 只换声音，不重画镜头

把 A 的原画面放在工作目录的 `delivery/A.video.mp4`。在独立工作树根目录运行：

~~~powershell
python -B tools/lunch/river/compose.py D:/CODE/temp/shiyun-gacha/lunch-v22 --step music
~~~

[制片入口](river/compose.py)使用[原创器乐母带](../../art/audio/river-light.wav)（48 kHz、16 位、双声道，460800 个采样帧）和原始拟音。乐句贯穿釉画与实景，在碰瓷、落盘和落印时给动作让出音量。命令只复制 H.264 画面，重新编码双声道 AAC，回读 `delivery/V22.1-一匙载舟.mp4` 验证。切勿把已混好的配乐再叠回新片。

## 从零出片与瓷匙图纸

完整构建仍可在临时目录复现两种走法，只有 A 版进入样片室。B 版《穿窗入席》经拱桥、窗台进入实景，保留原拟音，供追溯镜头设计。两条共用手机首页的瓷匙母型，均为离线分镜。

使用本仓库的 Python 3.13、FFmpeg / FFprobe 和 Blender 5.3.1。在独立工作树执行；准备共用的釉画、餐盘和题字不需要打包 APK。用电脑现有的字体排图，默认从 Windows Fonts 取字，字体目录可用 `SHIYUN_FONT_DIR` 指定。

~~~powershell
$work = 'D:/CODE/temp/shiyun-gacha/lunch-v22'
New-Item -ItemType Directory -Force $work | Out-Null
$env:BLENDER = 'D:/APP/_ForArt/Blender/blender.exe'
.\gradlew.bat --offline :app:generateStageVisuals :app:prepareFeastPlates :app:prepareFeastInk :app:prepareFeastTable > "$work/assets.log" 2>&1
$rc = $LASTEXITCODE; Add-Content "$work/assets.log" "EXIT=$rc"
if ($rc) { throw '请检查 assets.log' }
python -B tools/lunch/river/compose.py $work > "$work/render.log" 2>&1
$rc = $LASTEXITCODE; Add-Content "$work/render.log" "EXIT=$rc"
if ($rc) { throw '请检查 render.log' }
~~~

- `delivery/` 中的两支 `V22.*.mp4` 是合片结果，附检查图。合片时回读视频流，要求每支 576 格、双声道 AAC。只将 A 版正式 MP4 放进 `v22.1/animatic/`。
- `study/` 提供内嵌釉画、可单独打开的 `.blend` 和正交三视图。形制与参考资料见[菜市食器](../art/porcelain/README.md#青花瓷汤匙--形制参照)。标尺实拍给出长宽，图纸标注的是模型实算尺寸，包含由实物轮廓拟合的高度。
- [制片入口](river/compose.py)支持 `--step prepare`（青花与片首）、`film`（Blender 镜头）、`model`（模型与图纸）和 `finish`（蒸汽、题字、拟音、编码）。分步时在同一个工作目录依次执行，改定稿音轨用上面的 `music`。渲染需要 `atlas/`，合片需要 `ink/` 和 `final/`。
- 1 单位为 1 厘米。[摄影表](river/motion.py)定义两台相机与同一条托盘轨迹，[渲染器](river/film.py)逐帧设置快门、对焦和物件姿态。B 中[临河水榭](river/teahouse.py)、[餐桌与托盘](river/tableau.py)始终处在同一坐标系；[瓷匙与金叶](river/inkboat.py)使用真实网格，落叶绕开汤面，不临时缩放桌子。
- [小馄饨](river/wontons.py)挂在托盘的食器位，汤面在减速后回荡。[制图摄影棚](river/study.py)与[器物图录](river/sheet.py)从同一母型出图。图录、影片、模型与缓存不进 Git。

### 不出整片时，怎样检查改动

普通 Python 负责镜头轨迹、合片、拟音与图纸；[Blender 专项检查](river/check_blender.py)负责真实光轴、逐帧落叶净空、瓷匙闭合与三视图标尺。在 `prepare` 生成 `atlas` 后运行：

~~~powershell
python -B -m unittest discover -s tools/lunch/river
& $env:BLENDER -b --factory-startup --python-exit-code 1 --python tools/lunch/river/check_blender.py -- "$work/atlas"
~~~

## 釉里行舟 · 双版动态分镜 V21

同一片金叶、同一座桥、同一份小馄饨。先看桥洞，再看金叶怎样把视线带回桌上。两片时长均为 9 秒，每秒实算 60 帧，打样时采用共始模式查看，现已移出片库。

| 版本 | 镜头 | 出画方法 |
| --- | --- | --- |
| V21.1 | [滑釉归桌](return_glaze.py) | 4.00 秒后，水乡沿瓷碗外壁收弯，金叶掠过瓷匙，再扫向桌心。 |
| V21.2 | [借桥穿窗](through_window.py) | 3.10 秒后，彩色远岸从桥洞里显露，金叶掠水过窗，桌沿从木格后升起。 |

[共同入口](porcelain_in.py)从碗腹经纬反求桥影。两版均在 5.45 秒开始绘制新餐位，镜头向右扫出食器和餐具，6.43 秒碗足着桌。[镜头衔接](glaze_pair.py)负责视线交接，[公共摄影台](studio.py)按食器网格投影、计算漆面倒影和接触阴影。相同桌面与题字便于只比较出画方式。

按下文「重建单片」准备共用素材后，分别执行：

~~~powershell
python -B tools/lunch/shoot.py return_glaze app/build/lunch
python -B tools/lunch/shoot.py through_window app/build/lunch
~~~

## 午餐五案 · 动态分镜 V20

五支探索版已移出片库，可按下文重建。五片共享同一张午餐桌，结尾都端出鲜肉小馄饨。请先看首次揭晓前的一拍，再把喜欢的两支选到「对比放映」。这些是离线分镜，不会改变家庭版的开席流程。

| 版本 | 片名 | 镜头调度 | 揭晓交接点 | 总长 |
| --- | --- | --- | ---: | ---: |
| V20.1 | [釉里行舟](glaze.py) | 贴近碗腹，花瓣引路穿过青花桥洞，冲出描金弦纹 | 5.90 s | 9.20 s |
| V20.2 | [穿柳泊席](skiff.py) | 贴水倒飞跟住漆舫，船身横刹，荷盖乘势翻起 | 5.80 s | 9.40 s |
| V20.3 | [推窗走牌](wind.py) | 穿堂风掠过一排木牌，最后一块脱钩拍案 | 5.70 s | 8.80 s |
| V20.4 | [一勺金澜](broth.py) | 瓷匙舀汤，镜头钻入倾下的汤线，微距穿过油珠和热汽 | 5.70 s | 9.00 s |
| V20.5 | [瓷匙捞日](sunfish.py) | 日光成鱼，瓷匙扑空、打滑，再从碗影另一侧截住它 | 6.50 s | 9.50 s |

交接点是遮挡中切换承托物的时刻，不是第一帧看到菜的时间。每支只演一次；未做额外配乐，听得到与各自动作同步的环境声和拟音。

## 重建单片

在独立工作树根目录使用[安卓构建工具链](../../README.md)及 FFmpeg / FFprobe。Python 3.13 需有 NumPy、Numba、Pillow、OpenCV。先准备生成物，不需要 APK 或设备。以《瓷匙捞日》为例：

~~~powershell
.\gradlew.bat --offline :app:generateStageVisuals :app:prepareFeastPlates :app:prepareFeastInk :app:prepareFeastTable
python -B -m unittest discover -s tools/lunch -p "test_*.py"
python -B tools/lunch/shoot.py sunfish app/build/lunch --step look
python -B tools/lunch/shoot.py sunfish app/build/lunch
~~~

将 `sunfish` 换成同目录相应的脚本名（不含扩展名）。默认在指定输出目录生成临时画面、拟音、检查图和合片。只将完成校验的 `V版本号-片名.mp4` 放入项目产物目录的 `v版本号/animatic/`。缩略预览不需要先出整片；只改声音时可用 `--step mix` 复用上一次 `--step film` 的视频。

## 制作接口

- [studio.py](studio.py) 读取现有的午餐 GLB、柳岸、漆面、食物网格与题字。主体按三维顶点、UV 或顶点颜色做透视投影和深度测试。独立镜头可以使用自己的程序绘景、变形和遮罩。
- V20 各镜头的 `render(t, studio)` 以绝对秒返回 540 × 1200 RGB 帧。揭晓前不按菜品分叉；遮挡换底后以 `studio.final(t - reveal)` 共享食器落桌、题签和收势。
- [foley.py](foley.py) 复用项目纯拟音母带并合成环境与器物声音；[shoot.py](shoot.py) 负责按分镜帧率编码（V20 为 30 fps，V21、V22 为 60 fps）、双声道合片、完整回读和检查图。高速镜头在每帧曝光内多次求解运动、投影和遮挡，题签与落稳的食器不做帧间混合。
