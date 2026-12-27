# V26.3 · 早雀打滑的揭帘停镜

[同屏看 V26.2 和 V26.3](http://127.0.0.1:47652/#a76019654a385f76937c5a69c22222eb:7d08cb66e65159d68b1143133c18feab)。新版把室内摄影的推近和俯角变化收进 F201–213 的遮幅。[合成器](painted.py)在露出餐盘前就位，桌面、后景与食器共用同一个余势，F249 后不再推进。布料、蒸汽和雀影仍按原时钟播放。[画面测试](test_painted.py)跟踪包子、盘沿和环境纹理，分别检查水平和垂直缩放。旧版源码为 `ab6405b`。以下命令重建原灰模和新版绘画动画。

## 原版对照

[在样片室同时播放灰模与原画](http://127.0.0.1:47652/#490be27a30da5340b18f27741706fbb2:a76019654a385f76937c5a69c22222eb)，按「共始」对齐。先静音看 F76–138 的落脚、单爪悬挂和脱手，随后看 F175–238 的视差、遮挡和穿窗。影片 F0 对应 Blender 第 1 帧。每版 10 秒，30 fps；灰模 540 × 960，绘画 720 × 1280。两条视频是相同秒表下的离线试拍，没有改变手机端。

## 画面是怎么来的

- [摄影表](lens.py)定义左右扇的开启角、摄影机位置、焦距和画面投影。[动作参考](BLOCKING.md)和[Blender 现场](studio.py)用相同的厘米坐标。[投影测试](test_studio.py)在 Blender 里比对相机实际取景。
- [木窗与青石台](paint_garden.py)将原画的木纹、粉墙、花窗和湿石分面投影，使用[灰模窗](garden.py)的尺寸与铰轴。两次啄落到右扇中心框，踩滑后勾的是固定石沿。
- [角色表演](paint_tumble.py)根据[关节运动](tumble.py)给脸、喙、脚、尾和飞羽分别定位。A 的侧身与 B 的腹面在翻身时交接，C 的小雀在开窗后从画左下露眼。视角取自有限的原画，不能任意绕到背面。
- [布料](paint_veil.py)在内景和前景之间交接，分离 C 图的纱褶和双道滚边，沿[灰模下摆](veil.py)及其在画面中的轮廓形变。F201–213 帘子盖满，F211 越过窗线，F228 揭开画心。
- [合成](painted.py)用空桌作为房间底景，单独投影第四张里的餐盘与包子，程序绘制上升的热气、桌角雀影和银杏飞溅。[声音](cues.py)使用项目原有纯拟音和生成的风声。灰模与原画共用这一条声音，没有音乐。

## 本地重建

使用 Python 3.13、NumPy、OpenCV、FFmpeg。灰模另需 Blender 5.3 和 OptiX。素材位于 `D:/CODE/Project/_Artifacts/shiyun-gacha/`：`v25/keyframes/` 的四张 941×1672 PNG（01 小雀催饭、02 自救失败、03 风满画屏、04 入室见晨光），以及 `v26.2/art/room.png`。后者是用内置生图工具基于第四张延展的空桌底画，专供移动镜头露出原构图以外区域。无需联网或重新生图。更换素材根目录用 painted.py 的 `--root`。图像、混音、模型、视频不进源码库。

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
