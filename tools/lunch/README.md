# 午餐 · 一匙载舟 1.0

[播放午餐原片（过桥听水 · 实录拟音版）](http://127.0.0.1:47652/#0c4fba421d4c5757bd100ed105f17b51) · [本地样片室](../screening/README.md)

从青花碗进入水乡，过桥时听见滴水回声。4.30 秒水面收进匙心，4.69 秒一声瓷碰，4.73 秒镜头沿匙颈后撤，露出同一只漆盘上的小馄饨。6.85 秒停盘，7.55 秒落印。原片 9.6 秒，540 × 1200，60 fps。

## 家庭版上桌

[手机舞台](../../app/src/feast/java/com/suian/shiyungacha/NoonStage.kt)把馄饨换成本次抽中的首盘或手写食签。7.26 秒转入上菜段，第一盘在 9.16 秒入格，9.60 秒原曲收束；多份接着入格。「跳过动画」直达同一桌，「整餐重抽」不重放水乡前奏。

按[构建说明](../../README.md#在电脑上一键构建)准备环境。只做午餐素材，依赖已缓存时在独立工作树根目录运行 `.\gradlew.bat --offline --max-workers=2 :app:prepareLunch`。[构建任务](../../app/lunch.gradle)调用[手机导出器](river/mobile.py)，不读影片或旧渲染目录。输出在 `app/build/generated/lunch-*/assets/noon/`：

- `camera`：从 [A 版摄影表](river/motion.py)导出盘底坐标、投影宽度、姿态和深度。[首盘跟镜](../../app/src/feast/java/com/suian/shiyungacha/NoonLens.kt)按绝对时间把食器网格交给入格轨迹。
- `canal`、`room`：[水乡](../../app/src/feast/java/com/suian/shiyungacha/RiverScene.kt)分层移动，茶室重投影 13 个空景机位，食物和题字不烘进漆盘。[NRM1 网格](river/room_grid.py)用小端有符号 16 位整数记录 1/8 像素坐标。各机位首帧独立，先做帧间差分，再做相邻行差分。[手机加载时逆序还原](../../app/src/feast/java/com/suian/shiyungacha/NoonGrid.kt)，跳帧可直接寻址。
- 桥、拱腹、柳、金叶使用无损 WebP，已按 Android 舍入规则预乘透明度，解码时不能再乘。釉面、远岸和茶室 JPEG 只优化熵编码，不改尺寸、量化或采样。
- `sound`：直接从定稿分轨生成混音、纯配乐、纯拟音三条 Ogg；两个开关都关时不启动播放器。

## 重做定稿混音

已有定稿 MP4 时，直接输入本机文件路径。没有影片时，先[从零出片](#从零出片与瓷匙图纸)，再输入 `build/river/v22/delivery/A.video.mp4`。在独立工作树根目录用 PowerShell、Python 3.13、[制片依赖](../art/requirements.txt)和 PATH 中的 ffmpeg、ffprobe 执行；输出目录须尚不存在。

~~~powershell
$video = Read-Host '定稿或重建的 A 版影片路径（不带引号）'
python -B -m unittest -v tools.lunch.river.test_field
if ($LASTEXITCODE) { throw '请检查实录和乐轨' }
python -B -m tools.lunch.river.field $video build/river/recorded
~~~

[合片器](../field_audio.py)只复制从 0 起的 576 帧 H.264 画面，忽略输入片的声音。输出 `V22.3.mp4`、同名混音 WAV 和独立的 `music.wav`、`effects.wav`。[实录剪辑](river/field.py)沿用 V22.1 的[原创器乐母带](../../art/audio/river-light.wav)（48 kHz 双声道 PCM16，460800 个采样帧）和音量曲线。水面、入水、陶碗、木板和轻擦的录音作者、选段与公有领域声明见[桌上实录](../../art/audio/table/README.md)。

## 从零出片与瓷匙图纸

另需上面的构建环境和 Blender 5.3.1。Blender 从 PATH 或 `BLENDER` 取用；[图录](river/sheet.py)默认读 Windows Fonts，可用 `SHIYUN_FONT_DIR` 指定含所需字体的目录。以下先准备共用素材，后渲染两版画面，不生成 APK。首次下载依赖时去掉 `--offline`；只做 V22 时可省去 `:app:prepareFeastPlates`。

~~~powershell
$work = 'build/river/v22'
New-Item -ItemType Directory -Path $work -ErrorAction Stop | Out-Null
.\gradlew.bat --offline :app:generateStageVisuals :app:prepareFeastPlates :app:prepareFeastInk :app:prepareFeastTable *> "$work/assets.log"
$rc = $LASTEXITCODE; Add-Content "$work/assets.log" "EXIT=$rc"
if ($rc) { throw "$work/assets.log" }
python -B tools/lunch/river/compose.py $work *> "$work/render.log"
$rc = $LASTEXITCODE; Add-Content "$work/render.log" "EXIT=$rc"
if ($rc) { throw "$work/render.log" }
~~~

[制片脚本](river/compose.py)在 `$work/delivery/` 输出 A 版《一匙载舟》V22.1 和 B 版《穿窗入席》V22.2，回读检查帧数与双声道 AAC。**用 A 版画面完成[实录混音](#重做定稿混音)才是 1.0**。B 版从桥下穿窗，不作定稿输入。

分步时沿用同一 `$work`，在重定向前加 `--step` 和步骤名：

- `prepare` 生成釉画 `atlas/` 和片首 `ink/`。`film` 用 [Blender](river/film.py) 渲到 `final/`；两台相机共用[水榭](river/teahouse.py)和[托盘](river/tableau.py)坐标，1 单位为 1 cm。[瓷匙与金叶](river/inkboat.py)、[小馄饨](river/wontons.py)随托盘运动。
- `model` 只需准备好的 `atlas/`。[制图摄影棚](river/study.py)从同一[瓷匙母型](../art/porcelain/README.md#青花瓷汤匙--形制参照)输出内嵌釉画的 `.blend` 和等比例正交三视图到 `study/`。长宽按实拍标尺，侧形按轮廓拟合，图纸标注模型实算尺寸。
- `finish` 读取 `ink/` 和 `final/`，加蒸汽、题字、声音并编码。只重混旧版 V22.1 时，用 `python -B tools/lunch/river/compose.py $work --step music` 复用 `delivery/A.video.mp4`，覆盖 `delivery/V22.1-一匙载舟.mp4`。

局部检查无需出整片。第二条在 `prepare` 后用 PATH 中的 Blender [检查光轴、落叶净空、瓷匙闭合和三视图标尺](river/check_blender.py)。图录、影片、模型与缓存不入库。

~~~powershell
python -B -m unittest discover -s tools/lunch/river
blender -b --factory-startup --python-exit-code 1 -P tools/lunch/river/check_blender.py -- "$work/atlas"
~~~

## V20、V21 离线分镜

旧片已移出片库。只执行上面准备素材的 Gradle 步骤（含 `:app:prepareFeastPlates`），再用[单片脚本](shoot.py)按名称选镜头。

- V20（30 fps）：[glaze 釉里行舟](glaze.py) 5.90 秒、[skiff 穿柳泊席](skiff.py) 5.80 秒、[wind 推窗走牌](wind.py)和 [broth 一勺金澜](broth.py) 5.70 秒、[sunfish 瓷匙捞日](sunfish.py) 6.50 秒。时间指遮挡中切换承托物，不是第一次看到菜。`render(t, studio)` 按绝对秒返回 540 × 1200 的 RGB PIL 图像，交接后用 `studio.final(t - reveal)` 共用落桌和题签。
- V21（9 秒，60 fps）：[入画](porcelain_in.py)后，[return_glaze 滑釉归桌](return_glaze.py)在 4.00 秒沿碗壁收弯，[through_window 借桥穿窗](through_window.py)在 3.10 秒从桥洞显出远岸。[两路摄影](glaze_pair.py)都在 5.45 秒接入[同一餐位](studio.py)，6.43 秒碗足着桌。

~~~powershell
$shot = 'sunfish'
python -B -m unittest discover -s tools/lunch
if ($LASTEXITCODE) { throw '请检查分镜测试' }
python -B tools/lunch/shoot.py $shot build/lunch --step look
if ($LASTEXITCODE) { throw '请检查分镜预览' }
python -B tools/lunch/shoot.py $shot build/lunch *> "build/lunch/$shot.log"
$rc = $LASTEXITCODE; Add-Content "build/lunch/$shot.log" "EXIT=$rc"
if ($rc) { throw "build/lunch/$shot.log" }
~~~

把 `sunfish` 换成对应脚本名，不带扩展名。`look` 只出预览；默认生成视频、[纯拟音](foley.py)和检查图并回读合片。`--step mix` 可复用同目录下 `--step film` 产生的画面。
