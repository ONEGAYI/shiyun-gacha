# 晚餐 · 折夜成席 1.0

[播放晚餐原片（月归灯下 · 弦乐连奏版）](http://127.0.0.1:47652/#d1f033b6d09b5c23b1daa61d030d3559) · [本地样片室](../screening/README.md) · [家庭版晚餐](MOBILE.md)

定稿用 V30「纸雕夜宴」的画面和 V30.4 的连奏混音。原片固定为红烧肉饭，家庭版沿用机位和分轨，纸匣里换成本次抽到的首盘。以下命令在独立工作树根目录用 PowerShell 执行。

## 重做定稿混音

已有定稿 MP4 时，直接输入本机文件路径。没有影片时，先[从源码重建](#从源码重建)，再输入 `build/fold/night/V30.mp4`。两条路都不需要旧版样片。用 Python 3.13、NumPy 和 PATH 中的 ffmpeg、ffprobe，输出目录须尚不存在。

~~~powershell
$video = Read-Host '定稿或重建的 V30 影片路径（不带引号）'
python -B -m unittest -v tools.fold.test_legato tools.fold.test_field tools.fold.test_nocturne
if ($LASTEXITCODE) { throw '请检查纸翼、月印、落瓷和琴句' }
python -B -m tools.fold.legato $video build/fold/legato
~~~

[合片器](../field_audio.py)只复制从 0 起的 H.264 视频轨（1080 × 1920，30 fps，300 帧，10 秒），不叠加输入片的声音。输出 `V30.4.mp4`、同名混音 WAV 和独立的 `music.wav`、`effects.wav`。

- [《月归灯下》母带](../../art/audio/fold-light.wav)由 Sound 生成，48 kHz 双声道 PCM16。[配乐剪辑](nocturne.py)在休止处把钢琴回句推迟 11 帧，避开 F239 落瓷；[连奏剪辑](legato.py)只在 3.68–6.92 秒接续两弓，让弦乐越过月印开裂的一拍。
- [拟音剪辑](field.py)用河水、书页、木板和陶碗录音表现水面、折纸、压印和落碗。作者、选段与公有领域声明见[桌上实录](../../art/audio/table/README.md)。月印裂开、飞箔和星尖回嵌保留[设计声](acoustics.py)。

## 从源码重建

用 Blender 5.3.1 自带的 Python 和 NumPy、FFmpeg。Cycles 默认用 OptiX，没有对应设备时先设 `$env:SHIYUN_RENDER_DEVICE='CPU'`。新建输出目录，[制片入口](studio.py)须传 `--night`，否则生成的是 [V28 灰模](README.md)。

~~~powershell
$out = 'build/fold/night'
New-Item -ItemType Directory -Path $out -ErrorAction Stop | Out-Null
function Run-NightStep($step,$exe,$argv) {
    & $exe @argv *> "$out/$step.log"
    $rc = $LASTEXITCODE; Add-Content "$out/$step.log" "EXIT=$rc"
    if ($rc) { throw "$out/$step.log" }
}
$flags = @('-b','--factory-startup','-t','8','--python-exit-code','1')
Run-NightStep render blender ($flags + @('-P','tools/fold/studio.py','--',$out,'--night','--width','1080','--samples','32'))
Run-NightStep reopen blender ($flags + @("$out/V30.blend",'-P','tools/fold/test_scene.py'))
Run-NightStep encode ffmpeg @('-nostdin','-framerate','30','-start_number','0','-i',"$out/%04d.png",'-i',"$out/V30.wav",'-map','0:v:0','-map','1:a:0','-t','10','-vf','scale=in_range=full:out_range=tv:out_color_matrix=bt709','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709','-c:v','libx264','-crf','15','-preset','medium','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-movflags','+faststart',"$out/V30.mp4")
~~~

此时 `V30.mp4` 只有拟音。要得到 1.0，回到[定稿混音](#重做定稿混音)换轨。只取景时，在 render 的参数数组末尾追加 `'--frames','0','45','155','168','194','203','218','221','239','299'`；只导出内嵌素材的 `V30.blend` 和配套的 `V30.wav`，改加 `'--export-only'`。两种情况都跳过 encode。模型、序列与影片不入库。

## 原画和摄影

V29 的六张原画（941 × 1672）按 01–06 对应 F0、45、155、194、221、299。[仓内五张](../../art/fold/)足够重建：01 裁桥塔江岸，02 取纸纤维，03 取山带，05、06 提供碗壁釉下墨和肉皮纹理。只有核对 F194 开匣构图与灯色时才需[从原件 ZIP 还原](../../docs/archive-originals.md) `art/fold/04.png`。

[摄影与折痕](score.py)沿用 V28 的时钟，影片 F0 对应 Blender 第 1 帧。[夜窗](parlour.py)从 F193 后调光圈，再把焦面移到前排肉皮。

| 影片帧 | 核对动作 |
| --- | --- |
| F0–155 | [纸面纹样](vellum_stock.py)随[折页](vellum.py)移动。左、右内盖和近、远尖角依次在 F72、85、108、135 合拢，F139 扣印。F136–143 趁匣盖遮严，压低[桥塔](vellum_quay.py)给碗底让位。 |
| F164–194 | F164 初裂、F168 主断。[八瓣蜡](amber_gold.py)沿断口卷起，飞箔从两侧让出饭碗。 |
| F203–221 | 纸翼拍桌，碗腾空。[金箔回流](amber.py)压成月痕，F218 星尖扣入，F221 足圈离座 7.30 cm。 |
| F239–299 | [碗与饭菜](braise.py)共用一个支点。F239 落瓷，轻弹 0.32 cm 后收稳。 |

单查纸页、月印、食器或夜景时，先运行上面创建目录、定义函数和 `$flags` 的部分，再运行下列检查，不渲染整片。

~~~powershell
foreach ($part in 'vellum','amber','braise','night') {
    Run-NightStep $part blender ($flags + @('-P',"tools/fold/test_$part.py"))
}
~~~

## 复建早期混音

各版可直接使用上面的 `$video`，选一条命令即可，不必逐版串接。每条命令都要用新的输出目录。

- V30.1 原拟音加配乐：`python -B -m tools.fold.nocturne $video build/fold/moonlight`。
- V30.2 [纸页新声](crease.py)：先[还原](../../docs/archive-originals.md) Sound 生成的 `art/audio/hand-fold.wav`，再运行 `python -B -m tools.fold.nocturne $video build/fold/paper --crease`。`tools.fold.test_crease` 也需要该原件，[原纸轨](foley28.py)提供电平参照。
- V30.3 纸落月明（实录拟音、弦乐未接续）：`python -B -m tools.fold.field $video build/fold/recorded`。
