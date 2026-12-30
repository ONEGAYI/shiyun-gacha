# 折夜成席 · V28 三维灰模

这是从 [V27.2 纸匣分镜](../supper/BOARD.md)到[晚餐 1.0 定稿](NIGHT.md)的动作样片。旧片已移出片库，可直接从源码重建，不需要 V27 图集或 V29 原画。要改手机上的首盘和遮罩，见[家庭版晚餐](MOBILE.md)。

## 对照折页和碗底

[动作表](score.py)以厘米为单位，桌面 z=0。全片一镜到底，10 秒，30 fps，9:16。影片 F0 对应 Blender 第 1 帧。

- F72、85 左右内盖合拢；F108、135 近远尖角盖好，F139 月牙落印。[纸匣](paper.py)合严后才藏入[红烧肉饭](dinner.py)。
- [月印](seal.py)散开，F171 外盖先开，F182 内盖跟上，F203 四壁拍桌。镜头沉到碗沿，露出纸上月痕。
- F203–239 用 1.20 秒托起再落碗。F221 碗底高出托圈 7.30 cm，F239 落瓷，F242 回弹 0.32 cm。按摄影节拍打关键帧，不按自由落体计时。

## 重建灰模

从独立工作树根目录运行。用 Blender 5.3.1 自带的 Python 和 NumPy，合片另需 FFmpeg。[渲染入口](studio.py)复用[摄影插值](../gust/lens.py)、[几何助手](../sparrow/kitchen.py)和 [Cycles 设置](../sparrow/film.py)。默认用 OptiX；没有对应设备时先设 `$env:SHIYUN_RENDER_DEVICE='CPU'`，降噪改用 OpenImageDenoise，画面可能有差异。

~~~powershell
$out = 'build/fold/gray'
New-Item -ItemType Directory -Path $out -ErrorAction Stop | Out-Null
blender -b --factory-startup -t 8 --python-exit-code 1 -P tools/fold/studio.py -- $out --width 720 --samples 16 *> "$out/render.log"
$rc = $LASTEXITCODE; Add-Content "$out/render.log" "EXIT=$rc"
if ($rc) { throw "$out/render.log" }
~~~

只看关键帧，在重定向前加 `--frames 0 85 139 171 194 203 221 239 299`；只导出场景和声音，改加 `--export-only`。三种模式都写 `V28.blend` 和 `V28.wav`。[拟音](foley28.py)取自[纯拟音母带](../../art/audio/foley.wav)，48 kHz 双声道 PCM16，从 F0 起，无配乐。

用装有 NumPy 的 Python 检查动作与声音，再让 Blender 重开场景检查机位、铰链、饭菜净空和脚圈落点。只有渲全 `0000.png` 至 `0299.png` 后才执行合片。

~~~powershell
python -B -m unittest -v tools.fold.test_fold
if ($LASTEXITCODE) { throw '请检查动作表和拟音' }
blender -b --factory-startup -t 8 --python-exit-code 1 "$out/V28.blend" -P tools/fold/test_scene.py
if ($LASTEXITCODE) { throw '请检查灰模场景' }
ffmpeg -nostdin -framerate 30 -start_number 0 -i "$out/%04d.png" -i "$out/V28.wav" -t 10 -c:v libx264 -crf 15 -pix_fmt yuv420p -c:a aac -b:a 192k -movflags +faststart "$out/V28.mp4" *> "$out/encode.log"
$rc = $LASTEXITCODE; Add-Content "$out/encode.log" "EXIT=$rc"
if ($rc) { throw "$out/encode.log" }
~~~

V29 的六张美术关键帧沿用这些机位。对应帧号、制作用图和 F194 参考图的还原方式见[原画和摄影](NIGHT.md#原画和摄影)。
