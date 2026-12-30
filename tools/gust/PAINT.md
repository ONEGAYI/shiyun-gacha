# 早餐《早雀打滑》1.0 · 晨窗听雀

[启动样片室](../screening/README.md) · [播放早餐原片](http://127.0.0.1:47652/#c4aece9524655231b843161c217fe23a) · [动作与摄影表](BLOCKING.md)

原片用 V26.4 画面、V26.7 实录拟音和《扑进晨光》。试镜揭帘见包子，[家庭版](MOBILE.md)在同一段缓推里绘制抽中的首盘。以下命令在独立树根目录运行，用 Python 3.13、NumPy、PATH 中的 FFmpeg 和 ffprobe。

## 只重做声音

有早餐 1.0 原片时，把 `$video` 换成本地文件；没有就先[重建画面](#重建画面)。[混音台](dawn.py)只复制视频轨，要求 H.264、720 × 1280、30 fps、从 0 开始的 300 帧，长 10 秒。输出目录须尚不存在。

~~~powershell
$video = 'build/gust/paint.mp4'
python -B -m unittest discover -s tools/gust -p test_dawn.py -v
if ($LASTEXITCODE) { throw '检查原声与动作同步' }
python -B tools/gust/dawn.py $video build/gust/recorded --recorded
~~~

`--recorded` 输出 `V26.7.mp4`、同名混音 WAV 和 `music.wav`、`effects.wav` 两条分轨。缺实录时停止。复建旧混音要换新目录：改用 `--linen` 是 V26.6（两爪搭沿、实录拂帘）；不加开关是 V26.5（[原拟音](cues.py)加配乐）。

[《扑进晨光》原轨](../../art/audio/sparrow-sun.wav)由 Sound 为本片生成。混音把勾沿处的乐句延后 9 帧，不变速。对齐实录时听 F52、62 两啄，F76 落脚、2.63 秒溅水、F93 勾沿；F181、184 两爪先后搭沿，F206 纱帘掠镜。

## 实录来源与授权

[实录剪辑](field_sound.py)只读下表的本地片段，按动作剪辑、调速、滤波并调整声像和音量。选段时间相对公开原带。Freesound 片段取自官方高品质试听 MP3，采用 [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/)；木门取自作者释放到公有领域的 Ogg。均存为 48 kHz PCM16，庭院为立体声，其余为单声道。拂帘选段做了 175 Hz 高通和首尾淡化。

| 动作 | 原声、录音者及授权页 | 选段（秒） |
| --- | --- | --- |
| [枝间扑翅](../../art/audio/gust/wings.wav) | 真麻雀在玫瑰枝间短飞，[walthamstow_walker · 543773](https://freesound.org/people/walthamstow_walker/sounds/543773/) | 0–4.99 |
| [庭院远景](../../art/audio/gust/garden.wav) | 清晨山野鸟声，[Nordliecht · 855957](https://freesound.org/people/Nordliecht/sounds/855957/) | 0.55–10.55 |
| [啄窗](../../art/audio/gust/beak.wav) | 铅笔点桌，[CaptainYulef · 594226](https://freesound.org/people/CaptainYulef/sounds/594226/) | 0.35–0.97 |
| [落脚、抓沿](../../art/audio/gust/claws.wav) | 指甲轻敲木桌，[AlbertCoetser · 492141](https://freesound.org/people/AlbertCoetser/sounds/492141/) | 0.50–3.24 |
| [溅水](../../art/audio/gust/drop.wav) | 浴室水滴，[bolkmar · 451126](https://freesound.org/people/bolkmar/sounds/451126/) | 0.01–0.55 |
| [滑脚、开窗](../../art/audio/gust/wood.wav) | 木门与金属把手的两处摩擦，[stephan · PDSounds 171，公有领域](https://commons.wikimedia.org/wiki/File:Door_handle_creaking.ogg) | 0.065–2.59 |
| [起风](../../art/audio/gust/pines.wav) | 风过松树，[keweldog · 181801](https://freesound.org/people/keweldog/sounds/181801/) | 4.75–6.99 |
| [纱帘掠镜](../../art/audio/veil-pass.wav) | 毛巾抖开（`CLOTH_Towel_Shack.wav`），[JonnyRuss01 · 478192](https://freesound.org/people/JonnyRuss01/sounds/478192/) | 20.15–20.67 |

## 重建画面

- **画版**：另需 OpenCV。从[原画目录](../../art/gust/)读取 `a.png` 至 `d.png` 和空桌 `room.png`（均为 941 × 1672）。先[还原固定餐盘原画 d.png](../../docs/archive-originals.md)，家庭版不需要它。若自备旧归档，可给 [painted.py](painted.py) 传 `--root`，指向含 `v25/keyframes/`（按文件名排序的四张 PNG）和 `v26.2/art/room.png` 的共同目录。
- **灰模**：把 `$takes` 改为 `@('clay')`，不读原画。[总装](studio.py)用 Blender 5.3.1（PATH 中的 `blender`），默认 OptiX，可设 `$env:SHIYUN_RENDER_DEVICE='CPU'`。另存 `clay/V26.blend`；540 × 960 的灰模不用于上面的换声命令。

~~~powershell
$work = (New-Item -ItemType Directory -Path build/gust -ErrorAction Stop).FullName
$takes = @('paint')  # 两版都做时用 @('paint','clay')
function Run-Step($name, $exe, $argv) {
    & $exe @argv *> "$work/$name.log"
    $rc = $LASTEXITCODE
    Add-Content "$work/$name.log" "EXIT=$rc"
    if ($rc) { throw "检查 $work/$name.log" }
}
Run-Step sound python @('-B','tools/gust/cues.py',"$work/sound.wav")
foreach ($take in $takes) {
    if ($take -eq 'clay') {
        Run-Step clay blender @('-b','--factory-startup','-noaudio','--python-exit-code','1','-P','tools/gust/studio.py','--',"$work/clay",'--width','540','--samples','20','--save')
    } else {
        Run-Step paint python @('-B','tools/gust/painted.py',"$work/paint")
    }
    Run-Step "encode-$take" ffmpeg @('-nostdin','-n','-framerate','30','-start_number','0','-i',"$work/$take/%04d.png",'-i',"$work/sound.wav",'-t','10','-c:v','libx264','-crf','15','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-movflags','+faststart',"$work/$take.mp4")
}
~~~

两版先合成纯拟音 MP4。在 `paint.mp4` 上[重做声音](#只重做声音)即可得到实录版。只查动作可给渲染脚本加 `--frames 52 76 93 132 181 184 201 211 228 238 299`，跳过编码。V26.2 原画版和 V26.3 停镜版分别见 `96b3c2b` 和 `f517194`。

改画层时，[窗景](paint_garden.py)沿灰模铰轴投影，[角色](paint_tumble.py)在 A 的侧身与 B 的腹面间交接，[前帘](paint_veil.py)从 C 提取绢面和滚边。满帘时换到室内视角，D 的餐盘、空桌与后墙等比推近。还原原画后执行 `python -B -m unittest discover -s tools/gust -p test_sequence.py -v`，分层检查把模式改成 `'test_paint*.py'`。[灰模投影检查](test_studio.py)需在 Blender 中用 GPU 运行。
