# 折夜成席 · 纸雕夜宴

## 晚餐《折夜成席》1.0 · 月归灯下（弦乐连奏版）

[家庭版晚餐](MOBILE.md)使用该版分轨和原作的机位，纸匣中显示实际抽到的菜。

[听连奏版](http://127.0.0.1:47652/#d1f033b6d09b5c23b1daa61d030d3559) · [和 V30.3 同屏对听](http://127.0.0.1:47652/#d1f033b6d09b5c23b1daa61d030d3559:ca92bfc9a4b950ffb4be2082071a4b39)。从压印前听到碗落桌；同屏时听左侧，交换左右重播即可换版。

V30.3 的前一句在月印开裂前就已淡出。此前为让钢琴避开落碗，另在休止处腾出了 11 帧。[连奏剪辑](legato.py)只在 3.68–6.92 秒接续原曲前后两弓，不移动钢琴回句。实录、月印和金箔直接使用 V30.3 的同一条拟音，视频轨原样复制。

用定稿本身作画面输入，仅读取视频轨。在独立树根目录使用 Python、NumPy、FFmpeg 和 ffprobe。输出目录须尚不存在，包含 V30.4.mp4、同名混音 WAV、music.wav 和 effects.wav。

~~~powershell
$video='D:/CODE/Project/_Artifacts/shiyun-gacha/v30.4/animatic/V30.4-折夜成席·月归灯下（弦乐连奏版）.mp4'
python -B -m unittest -v tools.fold.test_legato
if ($LASTEXITCODE) { throw '检查配乐衔接、碎裂和琴句时刻' }
python -B -m tools.fold.legato $video build/fold/legato
~~~

## V30.3 · 纸落月明（实录拟音审片）

[播放实录版](http://127.0.0.1:47652/#ca92bfc9a4b950ffb4be2082071a4b39) · [与 V30.2 对听](http://127.0.0.1:47652/#ca92bfc9a4b950ffb4be2082071a4b39:a7471e312a575240a3c3f3636cd2fdc8)。2.40–4.50 秒依次听左右内盖、近翼和远尖，6.77 秒听纸页与桌面同时拍实，7.97 秒听碗底和瓷口的先后。

[新拟音轨](field.py)把河水、纸翼、压印和落碗改用[实录](../../art/audio/table/README.md)。只有月印裂开、飞箔和星尖回嵌沿用[设计声](acoustics.py)，其高频尾音在纸面铺开时收短。《月归灯下》沿用 V30.2 的分轨。默认 V30.1 和 V30.2 的命令与素材不变。

在独立树根目录用 Python、NumPy、FFmpeg、ffprobe 与 V30.2 合片，只复制原视频轨。输出到新目录，包含 V30.3.mp4、同名混音 WAV、music.wav 和 effects.wav。

~~~powershell
$video='D:/CODE/Project/_Artifacts/shiyun-gacha/v30.2/animatic/V30.2-折夜成席·纸页新声.mp4'
python -B -m unittest -v tools.fold.test_field tools.fold.test_nocturne tools.fold.test_crease
if ($LASTEXITCODE) { throw '检查纸页、月印和乐轨' }
python -B -m tools.fold.field $video build/fold/recorded
~~~

## V30.2 · 纸页新声

[听新纸声](http://127.0.0.1:47652/#a7471e312a575240a3c3f3636cd2fdc8) · [与 V30.1 对听](http://127.0.0.1:47652/#a7471e312a575240a3c3f3636cd2fdc8:0167f398272f57acb3feaf636f7d3823)。先听 2.1–4.6 秒四翼合拢，再听 5.8–6.9 秒打开铺平。点「交换左右画面」后重播可听原版。

[单页纸声素材 `hand-fold.wav`](../../docs/archive-originals.md)由 Sound 生成。[新纸轨](crease.py)把弯曲、折棱贴合分到左右内盖和近远两翼，接触点是 F72、85、108、135。展开时去掉原本持续到星尖回嵌的沙尾，纸面和桌身在 F203 合为一次落响。保留《月归灯下》、月印断口和落瓷；[原纸轨](foley28.py)仍提供旧版本的电平参照和随机数顺序。

用下方同一套依赖和 V30 或 V30.1 画面，加上 `--crease` 输出 V30.2.mp4、同名 WAV 和两条分轨。不带此选项仍生成 V30.1。

~~~powershell
$video='D:/CODE/Project/_Artifacts/shiyun-gacha/v30.1/animatic/V30.1-折夜成席·月归灯下（配乐版）.mp4'
python -B -m unittest -v tools.fold.test_crease tools.fold.test_nocturne
if ($LASTEXITCODE) { throw '请检查纸声和月印节拍' }
python -B -m tools.fold.nocturne $video build/fold/paper --crease
~~~

## V30.1 · 月归灯下

[听配乐版](http://127.0.0.1:47652/#0167f398272f57acb3feaf636f7d3823) · [与 V30 纯拟音版同屏](http://127.0.0.1:47652/#0167f398272f57acb3feaf636f7d3823:4ace2753e0e450a3b9009db3afb59b32)。对比页播放左侧声音，点中间的「交换左右画面」再重播可听另一版。

[新作器乐母带](../../art/audio/fold-light.wav)由 Sound 生成，48 kHz、双声道、PCM16。用中低音区的毡音钢琴和弓弦首尾相答，区别于午餐的高笛与拨弦。四次收折用同一个长句衬底，初裂和主断时留下休止。原曲的钢琴回句与 F239 落瓷重合；[混音](nocturne.py)在休止处把后半句推迟 11 帧，瓷碗轻弹落稳后再收束。V30 拟音不变，只复制 H.264 画面，不重渲。

在独立树根目录用 Python、NumPy、FFmpeg 和 ffprobe 合片。第二个参数是尚不存在的输出目录。使用原片或按下文重建的 V30 均可。

~~~powershell
$video='D:/CODE/Project/_Artifacts/shiyun-gacha/v30/animatic/V30-折夜成席·纸雕夜宴.mp4'
python -B -m unittest -v tools.fold.test_nocturne
if ($LASTEXITCODE) { throw '请检查声音拍点和余量' }
python -B -m tools.fold.nocturne $video build/fold/moonlight
~~~

结果为 `V30.1.mp4` 和同名混音 WAV；`music.wav`、`effects.wav` 为对齐后的独立音轨。V30.1 仅供审片，未更换手机客户端中的音乐。

## V30 · 纸雕夜宴（纯拟音）

[样片室看成片](http://127.0.0.1:47652/#4ace2753e0e450a3b9009db3afb59b32) · [与 V28 同屏](http://127.0.0.1:47652/#53b096fa159651059597878b2bf09c92:4ace2753e0e450a3b9009db3afb59b32)

**要看月印怎么变成碗下的压痕，先看 5.47–7.97 秒**。片长 10 秒，30 帧/秒，1080 × 1920。与 [V28 灰模](README.md) 按「共始」对比。以下帧号从 0 起算；在 Blender 里需加 1。这条固定菜品的样片仅供审片。

| 影片帧 | 画面 | 实现 |
| --- | --- | --- |
| F0–45 | 镜头从桥前退开，两岸开始立起 | [桥塔](vellum_quay.py)有厚度；分层图案贴在各自的纸片上。六层碎光沿同一条河错开滑动。 |
| F46–155 | 四翼折成匣，月牙扣住纸尖 | [纸页](vellum.py)按原铰链转动。F136–143 匣盖挡住河面时，压低桥塔、向两侧展开，给碗底留出空地。 |
| F164–194 | 蜡边先亮出裂纹，两路金箔让出一碗饭 | [蜡瓣与箔片](amber_gold.py)沿同一条弧线裁开。八瓣蜡翻卷成细箔，飞在纸翼上方，避开食器。 |
| F203–221 | 纸页拍桌，碗底露出月痕 | [回流轨迹](amber.py)让原来的碎片从两侧回到纸上。蜡瓣压成一圈金线，原来那枚四芒星到 F218 最后扣入。F221 足圈离席 7.30 cm。 |
| F239–299 | 碗落回原位，热气沿碗口升起 | [食器](braise.py)与饭菜共用一个支点，落瓷后轻弹 0.32 cm。镜头回升时收光圈，焦面移向前排肉皮。 |

## 原画和摄影

[原画目录](../../art/fold/)里的五张制作输入，加上[独立归档的 `04.png`](../../docs/archive-originals.md)，按 01–06 顺序对应 F0、45、155、194、221、299。01 分层投影到江岸、塔檐和桥洞；02 取近翼的楮纸纤维，交叉错开，随模型受光；03 取山带，按匣盖折叠后的透视反推各页的纹样。04 用作开匣时的构图和灯色标尺，05、06 提供碗壁釉下墨和红烧肉表面局部。图层沿[各自的纸面坐标](vellum_stock.py)运动，镜头与折页动作来自同一份 [V28 动作表](score.py)。

[夜窗](parlour.py)使用 Cycles OptiX、AgX Medium High Contrast。匣底的柔影随高度回收；开盖后暖光让给菜品。新旧片的摄影机路径、朝向与焦距相同；新片在 F193 后单独调节光圈和对焦距离。[纯拟音](acoustics.py)沿用水、纸、桌、瓷的旧节拍，F164、168、218 分别对应初裂、主断和星尖落纸，无配乐。

## 从源码重建

从独立工作树根目录运行。需要 Blender 5.3.1、OptiX 显卡、FFmpeg。使用 Blender 自带的 Python 和 NumPy。给输出指定一个新目录；不要把序列、成片和工作场景加入 Git。

~~~powershell
$out = 'build/fold/night'
New-Item -ItemType Directory -Path $out -ErrorAction Stop | Out-Null
$blender = 'D:/APP/_ForArt/Blender/blender.exe'
function Run-NightStep($step,$exe,$argv) {
    & $exe @argv *> "$out/$step.log"
    $rc=$LASTEXITCODE
    Add-Content "$out/$step.log" "EXIT=$rc"
    if ($rc) { throw "$out/$step.log" }
}
$flags = @('-b','--factory-startup','-t','8','--python-exit-code','1')
Run-NightStep render $blender ($flags + @('-P','tools/fold/studio.py','--',$out,'--night','--width','1080','--samples','32'))
Run-NightStep reopen $blender ($flags + @("$out/V30.blend",'-P','tools/fold/test_scene.py'))
Run-NightStep encode ffmpeg @('-nostdin','-framerate','30','-start_number','0','-i',"$out/%04d.png",'-i',"$out/V30.wav",'-map','0:v:0','-map','1:a:0','-t','10','-vf','scale=in_range=full:out_range=tv:out_color_matrix=bt709','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709','-c:v','libx264','-crf','15','-preset','medium','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-movflags','+faststart',"$out/V30.mp4")
~~~

只取局部：在 render 参数数组末尾加 `'--frames','0','45','155','168','194','203','215','218','221','239','299'`，跳过 encode。只要场景与声音，改为加 `'--export-only'`。美术素材已经打包到 `V30.blend`；外置的 `V30.wav` 与影片第一帧对齐。同一入口不传 `--night` 时仍生成 V28 灰模。

各层检查可分别运行（不渲染整片）：

~~~powershell
foreach ($part in 'vellum','amber','braise','night') {
    Run-NightStep $part $blender ($flags + @('-P',"tools/fold/test_$part.py"))
}
~~~
