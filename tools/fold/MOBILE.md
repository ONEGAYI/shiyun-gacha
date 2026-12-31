# 家庭版晚餐 · 折夜成席 1.0

在晚餐菜单里挑一道菜开席。两扇内盖打开时，先从缝里看见这次抽到的首盘；纸页拍平后，整盘升起露出月痕，落下轻弹。第 10 秒从最后一个机位接入食签墙。手写菜用同一条轨道上的立体菜名签。

[手机舞台](../../app/src/feast/java/com/suian/shiyungacha/PaperStage.kt)按[定稿](NIGHT.md)的相机和折痕实时铺纸。窗棂前后的灯火分层投影，四壁、四盖各有正反两面，月印按原蜡瓣的刀口裂开。食器、盘影和热气不在纸上，随本次抽到的菜一起绘制。纸片、摄影表及[独立音轨](legato.py)随家庭包安装，断网重开也能从已存菜单抽取。

## 重建

在独立工作树根目录执行。按[工程说明](../../README.md#在电脑上一键构建)准备 Python 和 Pillow、Blender 5.3.1。命令默认查找 PATH 中的 Python 和 Blender，可用 `SHIYUN_PYTHON`、`BLENDER` 指定。

默认用 OptiX。没有显卡时，先在 PowerShell 执行 `$env:SHIYUN_RENDER_DEVICE='CPU'`，或在 Bash 执行 `export SHIYUN_RENDER_DEVICE=CPU`。切换设备会重新制作静态分版；CPU 用 OpenImageDenoise 降噪，像素可能有差异。

Gradle 依赖已缓存时，以下两项就能重建家庭版晚餐场景和分轨：

~~~powershell
.\gradlew.bat --offline :app:prepareDinner :app:prepareFoldAudio
~~~

[prepareDinner](../../app/dinner.gradle) 只把下表列出的 30 个文件同步到 `app/build/generated/dinner-live/assets/fold/`。中间版在 `app/build/dinner-parts/`，不合入 APK。

- `prepareDinnerRail` 用[原相机和剪纸坐标](hinges.py)生成食器轨迹和九个纸面的投影、画序。单跑此任务无需 Blender。
- `prepareDinnerPaper` 用 Blender 读[原场景](mobile.py)和[形变键](filigree.py)。只拍 [11 张物件正射版](pressroom.py)，保留原纸纹、桥塔和山带，不渲染影片序列。
- `prepareDinnerStock` [裁出可重用纹理](stock.py)。外盖尖角在制版时展宽，手机按[四角深度](../../app/src/feast/java/com/suian/shiyungacha/PaperMesh.kt)折回实际轮廓。

| 文件 | 格式和用途 |
| --- | --- |
| `stock/*.webp` | 16 张双面纸纹，另有河面、江岸、餐笺、远山、窗格、木桌、茶杯、灯笼、月箔和蜡印。开席时一次解码，省电档减半边长。 |
| `rail.bin` | 无表头，300 行，每行 10 个小端 float32，顺序见下。 |
| `hinges.bin` | 300 行 × 130 个小端 float32：3 × 4 齐次投影矩阵，九面各四角的 x、y 与深度，九个画序索引，匣底高度。 |
| `waves.bin` | 六层江灯的横移和开卷、铺席时的六边形刀口。 |
| `gold.bin` | 月牙、蜡底的透视四角，破碎到回嵌时的裂线、蜡瓣和飞箔轮廓。画内坐标精度 1/32。 |

`prepareFoldAudio` 把音乐、音效和混音分别写入 `fold/music.ogg`、`effects.ogg` 和 `mix.ogg`。三者都保留原长 10 秒。

红烧肉饭由 `shiyun-food` 制作，随「食运家常」进入菜品库，保存菜单前不会入池。家庭版按[随附包流程](../../docs/base-pack.md#准备随附包)取用。独立审片另需同批发布目录的 `legacy/dinner-bowl/`，运行 `.\gradlew.bat --offline :app:prepareDinnerBowl` 还原旧食器、选菜小图和题字。

## 按同一拍取纸翼和首盘

[原碗](braise.py)的 18.66 cm 参考口径对应食器的一个模型单位。摄影机、支点和折页取自同一份[动作表](score.py)，30 帧/秒，影片 F0 对应 Blender 第 1 帧。以画心为光轴，按当前时间取同一行，不在两幅纸翼之间插值。

1. `x, y, width`：360 × 640 画内的盘底中心和盘底深度处的单位宽度。左上为原点，画幅居中时只给 y 加 `(窗口画内高度 - 640) / 2`。
2. `pitch, yaw, roll, tip`：角度制。手机坐标 +Y 向上，+Z 朝观众。眼矩阵为 `Rx(pitch) Rz(roll) Rx(tip) Ry(yaw)`。
3. `depth, lift, visible`：光轴方向到盘底的距离（盘径）、支承面投影 y 减盘底 y（画内单位）、是否送入绘制。y 已含腾空位移，不能再减一次 lift。

Android 10 及以上的硬件画布只保留当前一拍的绘制指令，尺寸改变、换拍或显示列表被系统回收时重录。食器和盘影仍独立提交。Android 9 与软件画布直接绘制，纸翼细分、纹理与光影采样不变。

F0–181 不画盘。开席准备时，[遮罩](../../app/src/feast/java/com/suian/shiyungacha/PaperSheet.kt)按同一份折页轮廓在手机上生成并缓存：4 × 4 子像素，360 × 640 单通道，左上起算，0 全遮，255 全露。F182–202 同步裁切食器和阴影，F182 仍全遮；F203 起不再读遮罩。检查 F185 内盖细缝、F189 近翼、F221 月痕、F239 落点、F242 轻弹和 F299 交接。末帧盘底约为 (180, 382.70)，单位宽 270.75。

## 局部检查

前三条分别检查轨道与裁纸、原版物件和刀线、手机投影与 GL 遮挡。最后两条只在需要对照原版空景时使用。`prepareDinnerFrames` 和 `mobile.py --rail-only` 保留给离线审片；旧 `frames/` 和 `cover.bin` 不进入家庭包。

~~~powershell
python -B -m unittest -v tools.fold.test_hinges tools.fold.test_stock tools.fold.test_mobile.RailTest
blender -b --factory-startup --python-exit-code 1 -P tools/fold/test_pressroom.py
.\gradlew.bat --offline :app:testProbeUnitTest --tests "*FoldLensTest" --tests "*Paper*Test"
blender -b --factory-startup --python-exit-code 1 -P tools/fold/test_mobile.py
blender -b --factory-startup --python-exit-code 1 -P tools/fold/mobile.py -- build/fold/mobile --frames 185 189 194 221
~~~
