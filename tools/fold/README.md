# 折夜成席 · V28 三维灰模

[V30 纸雕夜宴的成片与重建](NIGHT.md) · [样片室看 V28](http://127.0.0.1:47652/#53b096fa159651059597878b2bf09c92) · [与 V27.2 对照](http://127.0.0.1:47652/#72c49263fe6a56d589c234c6d92b3988:53b096fa159651059597878b2bf09c92)

先看动作和运镜。[V27.2](../supper/BOARD.md) 的江岸、信封形折页、弯月蜡印和红烧肉饭保留，镜头不切。四页合严后，饭藏在匣中；开盖时先看到一角，纸扑桌的一瞬把整碗饭向上托起。摄影机从侧上方沉到碗沿，待落瓷后升回能看清菜的角度。全片 10 秒，30 fps，9:16。独立离线分镜，不改家庭版。

| 影片帧号 | 看哪里 |
| --- | --- |
| F0–85 | 江岸剪纸有多层高度；水光在动。左、右内盖先后收拢 |
| F86–139 | 近、远尖角依次覆在内盖上；月牙从最后一角落下，F139 扣印 |
| F140–170 | 匣身下沉、回浮、悬停。月印散成银箔 |
| F171–203 | 外盖、内盖先后弹起，四壁同时扑向桌面。F203 纸口抵桌 |
| F204–299 | 碗腾空，底下露出月痕。F221 到顶，F239 落瓷，轻弹后收住 |

## V29 · 折夜成席美术关键帧

在 `D:/CODE/Project/_Artifacts/shiyun-gacha/v29/` 打开「折夜成席-六帧总览.jpg」，从上到下、每行从左向右读。六张竖版 PNG 均为 941 × 1672；`keyframes/` 存原画，「提示词与参考关系.md」列出生图输入，`references/` 存 V28 灰模参考和起碗修订前的画面。单独看机位与节奏仍以 V28 为准。

| 参考帧 | 原画 | 画面重点 |
| --- | --- | --- |
| F0 | 01-纸上江南.png | 金银箔碎片在紫色楮纸上排出灯影，先让观众读成河水。 |
| F45 | 02-两岸起折.png | 母图。让桥还横在江上，两岸却已立成匣壁。 |
| F155 | 03-弯月封缄.png | 月牙与四芒星合成有厚度的蜜色蜡封。 |
| F194 | 04-四翼开席.png | 纸翼翻开，蜡封破碎。酱色、米粒和热气接过画面最亮的位置。 |
| F221 | 05-碗底藏月.png | 降低机位，碗与纸面之间留出亮隙。桥在后，纸上的平面月痕在前。 |
| F299 | 06-灯下热饭.png | 回到碗底压住月痕的机位，纸河的金色灯影还留在碗边。 |

折纸定格感来自切口的浅色纸芯、折脊的明暗面和剪纸之间的短影。灯窗只用少量琥珀光，和早餐的透光纱帘、午餐的青花釉面区分。红烧肉饭是构图参照，不属于场景底图；换餐时月痕和纸桥留在原位，食器与菜一起运动。

## 在独立工作树根目录取景

用 Blender 5.3.1、Cycles OptiX，需可用的 OptiX 设备。Blender 自带 Python 和 NumPy 即可。使用本仓库的 [摄影插值](../gust/lens.py)、[渲染底座](../sparrow/film.py)、[几何助手](../sparrow/kitchen.py)、[拟音台](../lunch/foley.py) 和 [纯拟音母带](../../art/audio/foley.wav)。无配乐，不需要 V27 录屏、图集或在线服务。

~~~powershell
$out = 'build/origami/render'
New-Item -ItemType Directory -Path $out -ErrorAction Stop | Out-Null
& blender.exe -b --factory-startup -t 8 --python-exit-code 1 -P tools/fold/studio.py -- $out --width 720 --samples 16 *> "$out/render.log"
$rc = $LASTEXITCODE; Add-Content "$out/render.log" "EXIT=$rc"
if ($rc) { throw "$out/render.log" }
~~~

在重定向前加 `--frames 0 65 108 139 163 189 203 221 239 299` 只渲染指定帧，或加 `--export-only` 只导出场景和声音。三个模式均生成内含全部网格、灯光和逐帧关键帧的 `V28.blend`，以及独立的 `V28.wav`（48 kHz、立体声、PCM16）。Blender 时间轴从 1 开始，影片 F0 对应场景第 1 帧。合片使用完整序列 `0000.png` 至 `0299.png`，输入帧率 30；WAV 从影片 F0 开始。

F203–239 刻意放慢碗的飞行，用 1.20 秒给镜头下沉、跟进和露月痕。碗底相对托圈的最高点是 7.30 cm，落地的小回弹高 0.32 cm。这段按镜头节拍打关键帧，不是按现实时间模拟自由落体。

完整渲染后用 FFmpeg 合片：

~~~powershell
& ffmpeg.exe -nostdin -framerate 30 -start_number 0 -i "$out/%04d.png" -i "$out/V28.wav" -t 10 -c:v libx264 -crf 15 -pix_fmt yuv420p -c:a aac -b:a 192k -movflags +faststart "$out/V28.mp4" *> "$out/encode.log"
$rc = $LASTEXITCODE; Add-Content "$out/encode.log" "EXIT=$rc"
if ($rc) { throw "$out/encode.log" }
~~~

## 复核

第一行用安装了 NumPy 的 Python；第二行从磁盘重开刚才导出的场景，对照[动作表](score.py)检查机位、铰链、饭菜净空、脚圈落点和音轨长度。两条检查都不重新渲染。

~~~powershell
python -B -s -m unittest -v tools.fold.test_fold
blender.exe -b --factory-startup -t 8 --python-exit-code 1 "$out/V28.blend" -P tools/fold/test_scene.py
~~~
