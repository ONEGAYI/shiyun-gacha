# 早雀打滑 · 画版与配乐

## 早餐《早雀打滑》1.0 · 晨窗听雀

[播放实录拟音版](http://127.0.0.1:47652/#c4aece9524655231b843161c217fe23a) · [与 V26.6 对听](http://127.0.0.1:47652/#c4aece9524655231b843161c217fe23a:68e725573bbe583188194ab21b68f33a)。先听落脚和两啄是不是两种材质，再听 2.53 秒溅水、勾沿后的两次扑腾。风只带动木窗，进屋前是两只爪尖先后着力和一幅纱帘拂过。所有画帧和《扑进晨光》与 V26.6 一致。[家庭版](MOBILE.md)使用这一版的配乐与实录分轨。

### 实录来源和动作替身

现实动作优先用可追溯、允许剪辑与分发的真实录音。可以用另一件实物拟音，注明原声和用途；现实中没有的幻想动作再另做声音设计。配乐与拟音分开管理。

[剪辑台](field_sound.py)只读下表的本地片段，按动作剪辑、调速、滤波、改变声像与强弱。没有调用旧拟音母带、生成风噪或合成水声。时间为公开录音中的秒数；Freesound 的选段取自官方高品质试听 MP3，采用 [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/)；木门取自作者释放到公有领域的 Ogg。母带按 48 kHz PCM16 保存，庭院为立体声，其余为单声道。

| 动作 | 原声、录音者及授权页 | 选段（秒） |
| --- | --- | --- |
| [枝间扑翅](../../art/audio/gust/wings.wav) | 真麻雀在玫瑰枝间短飞，[walthamstow_walker · 543773](https://freesound.org/people/walthamstow_walker/sounds/543773/) | 0–4.99 |
| [庭院远景](../../art/audio/gust/garden.wav) | 清晨山野鸟声，[Nordliecht · 855957](https://freesound.org/people/Nordliecht/sounds/855957/) | 0.55–10.55 |
| [啄窗](../../art/audio/gust/beak.wav) | 铅笔点桌，[CaptainYulef · 594226](https://freesound.org/people/CaptainYulef/sounds/594226/) | 0.35–0.97 |
| [落脚、抓沿](../../art/audio/gust/claws.wav) | 指甲轻敲木桌，[AlbertCoetser · 492141](https://freesound.org/people/AlbertCoetser/sounds/492141/) | 0.50–3.24 |
| [溅水](../../art/audio/gust/drop.wav) | 浴室水滴，[bolkmar · 451126](https://freesound.org/people/bolkmar/sounds/451126/) | 0.01–0.55 |
| [滑脚、开窗](../../art/audio/gust/wood.wav) | 木门与金属把手的两处摩擦，[stephan · PDSounds 171，公有领域](https://commons.wikimedia.org/wiki/File:Door_handle_creaking.ogg) | 0.065–2.59 |
| [起风](../../art/audio/gust/pines.wav) | 风过松树，[keweldog · 181801](https://freesound.org/people/keweldog/sounds/181801/) | 4.75–6.99 |
| [纱帘掠镜](../../art/audio/veil-pass.wav) | 毛巾抖开，[JonnyRuss01 · 478192](https://freesound.org/people/JonnyRuss01/sounds/478192/) | 20.15–20.67 |

### 重建实录版

在独立树根目录使用 Python、NumPy 和 FFmpeg。用定稿本身作画面输入，只复制视频轨，不叠加原声。输出目录需尚不存在；生成 V26.7.mp4、同名 WAV、music.wav 与 effects.wav。缺少素材时直接报错，不退回旧声音。

~~~powershell
$video='D:/CODE/Project/_Artifacts/shiyun-gacha/v26.7/animatic/V26.7-早雀打滑·晨窗听雀（实录拟音版）.mp4'
python -B -m unittest discover -s tools/gust -p test_dawn.py -v
if ($LASTEXITCODE) { throw '请检查实录与动作同步' }
python -B tools/gust/dawn.py $video build/gust/recorded --recorded
~~~

## V26.6 · 一拂入室

[样片室播放](http://127.0.0.1:47652/#68e725573bbe583188194ab21b68f33a) · [对听 V26.5](http://127.0.0.1:47652/#68e725573bbe583188194ab21b68f33a:f928d566c0f354589e4d1950f229ba7b)。从 5.80 秒听到揭帘。F181、F184 两只爪先后搭上石沿，F206 一幅纱帘掠过，留白后接回原乐句。《扑进晨光》、原画和 5.34 秒以前的混音不变。

[拂帘选段](../../art/audio/veil-pass.wav)取自 JonnyRuss01 在 Freesound 发布的 [CLOTH_Towel_Shack.wav #478192](https://freesound.org/people/JonnyRuss01/sounds/478192/)，[CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/)。取官网高品质试听 MP3 的 20.15–20.67 秒；175 Hz 高通，首尾淡化，存为 48 kHz 单声道 PCM16。只留这一下实录，不需要联网或下载整条素材。[拟音台](cues.py)保留旧版峰值作增益参照，撤掉过窗时叠加的中高频风声。

沿用 V26.5 的构建环境。以下命令另存 V26.6.mp4、同名 WAV 与两条分轨；不传 `--linen` 仍是 V26.5。手机资源没有变化。

~~~powershell
$video='D:/CODE/Project/_Artifacts/shiyun-gacha/v26.5/animatic/V26.5-早雀打滑·扑进晨光（配乐版）.mp4'
python -B -m unittest discover -s tools/gust -p test_dawn.py -v
if ($LASTEXITCODE) { throw '检查啄击、扒沿与拂帘' }
python -B tools/gust/dawn.py $video build/gust/linen --linen
~~~

## V26.5 · 扑进晨光

[听配乐版](http://127.0.0.1:47652/#f928d566c0f354589e4d1950f229ba7b) · [与 V26.4 纯拟音版对听](http://127.0.0.1:47652/#f928d566c0f354589e4d1950f229ba7b:915d79c364ee506c808341c650e709b0)。同屏时只听左侧，交换左右后重播即可听另一版。两版共用原画和拟音；[手机画面](MOBILE.md)源自 V26.4，声音采用早餐 1.0。

[配乐原件](../../art/audio/sparrow-sun.wav)由 Sound 为这段动画生成。F52、62 两啄落在木管的停顿里。F93 勾住石沿后，木管才追着两轮扑翅跳起来；[混音](dawn.py)只把这句推迟 9 帧，没改速度。听过拂帘声，木管迎着室内晨光，把开场的短句拉长唱完。

用下方重建的画版或现有 V26.4 作输入。在独立工作树根目录运行，输出到新目录，画面直接复制，音轨从原始拟音和配乐重新合成。生成 V26.5.mp4、同名 WAV 和两条同步分轨 music.wav、effects.wav。

~~~powershell
$video='D:/CODE/Project/_Artifacts/shiyun-gacha/v26.4/animatic/V26.4-早雀打滑·扒沿缓推.mp4'
python -B -m unittest discover -s tools/gust -p test_dawn.py -v
if ($LASTEXITCODE) { throw '检查原声、乐句与余量' }
python -B tools/gust/dawn.py $video build/gust/dawn
~~~

## V26.4 · 扒沿与缓推

[同屏看 V26.3 和 V26.4](http://127.0.0.1:47652/#7d08cb66e65159d68b1143133c18feab:915d79c364ee506c808341c650e709b0)。看 5.8–6.6 秒的抓沿和 7.1 秒以后的运镜。小雀的胸口在石台外侧，双爪先后搭在台面。纱帘下摆先出窗框，顶部仍在框内，避免前帘右下方出现裁切缺角。

[合成器](painted.py)在 F201–213 的遮幅内完成换视角，揭帘时先露出稍宽的全桌。F213 到片尾共用一段缓推，食器与木纹等比放大。热气、雀影仍独立表演。[投影检查](test_painted.py)测包子、盘沿、桌面与背景的双轴比例；[扒沿检查](test_paint_tumble.py)测胸颈跨过石沿的位置和两爪着力；[前幅检查](test_paint_veil.py)测自由边连续性。

[同屏看 V26.2 和 V26.3](http://127.0.0.1:47652/#a76019654a385f76937c5a69c22222eb:7d08cb66e65159d68b1143133c18feab)。V26.2 原画版为 `96b3c2b`，V26.3 停镜版为 `f517194`；下面命令重建原灰模和 V26.4。

## 原版对照

[在样片室同时播放灰模与原画](http://127.0.0.1:47652/#490be27a30da5340b18f27741706fbb2:a76019654a385f76937c5a69c22222eb)，按「共始」对齐。先静音看 F76–138 的落脚、单爪悬挂和脱手，随后看 F175–238 的视差、遮挡和穿窗。影片 F0 对应 Blender 第 1 帧。每版 10 秒，30 fps；灰模 540 × 960，绘画 720 × 1280。两条视频是相同秒表下的离线试拍。[手机端](MOBILE.md)从 V26.4 分离空景和实时首盘。

## 画面是怎么来的

- [摄影表](lens.py)定义左右扇的开启角、摄影机位置、焦距和画面投影。[动作参考](BLOCKING.md)和[Blender 现场](studio.py)用相同的厘米坐标。[投影测试](test_studio.py)在 Blender 里比对相机实际取景。
- [木窗与青石台](paint_garden.py)将原画的木纹、粉墙、花窗和湿石分面投影，使用[灰模窗](garden.py)的尺寸与铰轴。两次啄落到右扇中心框，踩滑后勾的是固定石沿。
- [角色表演](paint_tumble.py)根据[关节运动](tumble.py)给脸、喙、脚、尾和飞羽分别定位。A 的侧身与 B 的腹面在翻身时交接，回场用 A 的脸胸、B 的翅爪和 C 的远爪，在固定石沿外抬头。视角取自有限的原画，不能任意绕到背面。
- [布料](paint_veil.py)在内景和前景之间交接，分离 C 图的纱褶和双道滚边，沿[灰模下摆](veil.py)及其在画面中的轮廓形变。F201–213 帘子盖满，F211 越过窗线，F228 揭开画心。
- [合成](painted.py)用空桌作为房间底景，单独投影第四张里的餐盘与包子，程序绘制上升的热气、桌角雀影和银杏飞溅。[声音](cues.py)使用项目原有纯拟音和生成的风声。灰模与 V26.4 原画共用这一条声音，没有音乐。

## 本地重建

使用 Python 3.13、NumPy、OpenCV、FFmpeg。灰模另需 Blender 5.3 和 OptiX。旧版试镜先[还原带固定餐盘的 `d.png`](../../docs/archive-originals.md)，当前家庭版无需还原。原画在 [art/gust](../../art/gust/)：`a.png` 至 `d.png` 依次是小雀催饭、自救失败、风满画屏、入室见晨光。`room.png` 是从第四张延展出的空桌底画，供推进时露出原构图以外的区域。无需联网或重新生图。`painted.py --root` 仍接受包含 `v25/keyframes/` 和 `v26.2/art/room.png` 的旧归档根。混音、渲染帧、模型、视频不进源码库。

在单独工作树根目录执行以下 PowerShell。用一个未占用的输出目录；只改画版时跳过 clay 相关命令与编码。

~~~powershell
$work='D:/CODE/temp/shiyun-gacha/rebuild26'
New-Item -ItemType Directory -Path $work -ErrorAction Stop | Out-Null
function Run-Step($name, $exe, $argv) {
    & $exe @argv *> "$work/$name.log"
    $rc = $LASTEXITCODE
    Add-Content "$work/$name.log" "EXIT=$rc"
    if ($rc) { throw "检查 $work/$name.log" }
}
$blender='D:/APP/_ForArt/Blender/blender.exe'
Run-Step clay $blender @('-b','--factory-startup','-noaudio','--python-exit-code','1','-P','tools/gust/studio.py','--',"$work/clay",'--width','540','--samples','20','--save')
Run-Step paint python @('-B','tools/gust/painted.py',"$work/paint")
Run-Step sound python @('-B','tools/gust/cues.py',"$work/sound.wav")
foreach($edition in 'clay','paint'){
    Run-Step "encode-$edition" ffmpeg @('-nostdin','-framerate','30','-start_number','0','-i',"$work/$edition/%04d.png",'-i',"$work/sound.wav",'-t','10','-c:v','libx264','-crf','15','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-movflags','+faststart',"$work/$edition.mp4")
}
~~~

只看局部可在渲染命令末尾传 `--frames 45 92 93 112 133 181 191 205 211 228 245 290`，不能用不全的序列合片。改动绘画合成可在仓库根目录执行 `python -B -m unittest discover -s tools/gust -p test_sequence.py -v`；画层测试按 `test_paint*.py` 选择，灰模几何测试按各自文件头用 Blender 后台执行。
