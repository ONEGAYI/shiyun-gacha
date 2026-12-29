# 折夜成席 · 家庭版晚餐 V30.4

在晚餐菜单里挑一道菜开席。两扇内盖打开时，先从缝里看见这次抽到的首盘；纸页拍平后，整盘升起露出月痕，落下轻弹。第 10 秒从最后一个机位接入食签墙。手写菜用同一条轨道上的立体菜名签。

[定稿](NIGHT.md)的夜窗、纸雕、月印和对焦由[手机导出器](mobile.py)从原场景生成。空景没有红烧肉饭、固定盘影或热气。食器和投影均由手机实时绘制。画面、摄影表及[独立音轨](legato.py)随家庭包安装，播放时无需联网或读取样片。

## 重建

在独立工作树根目录执行。按[工程说明](../../README.md#在电脑上一键构建)准备 Python 和 Pillow、Blender 5.3.1。命令默认查找 PATH 中的 Python 和 Blender，可用 `SHIYUN_PYTHON`、`BLENDER` 指定。

默认用 OptiX。没有显卡时，先在 PowerShell 执行 `$env:SHIYUN_RENDER_DEVICE='CPU'`，或在 Bash 执行 `export SHIYUN_RENDER_DEVICE=CPU`。渲染、OpenImageDenoise 降噪和烛光合成都在 CPU 上完成；保留 540 × 960、32 采样、运动模糊和 JPEG 质量 92。设备切换会重烘空景，像素可能有差异。

Gradle 依赖已缓存时：

~~~powershell
.\gradlew.bat --offline :app:prepareDinner :app:prepareFoldAudio :app:prepareDinnerBowl
~~~

[prepareDinner](../../app/dinner.gradle) 只为家庭版生成画面资源，分为 `prepareDinnerFrames` 和 `prepareDinnerRail`。输出在 `app/build/generated/dinner/assets/fold/`。只核对轨迹可单独运行后者，无需 Blender。

| 文件 | 格式和用途 |
| --- | --- |
| `frames/000.jpg` 至 `299.jpg` | 540 × 960，30 帧/秒，影片 F0 对应 Blender 第 1 帧。 |
| `rail.bin` | 无表头，300 行，每行 10 个小端 float32，顺序见下。 |
| `cover.bin` | 无表头，F182–202 共 21 张 360 × 640 单通道图，逐行从左上开始。每像素 1 字节，0 全遮，255 全露。 |

`prepareFoldAudio` 把音乐、音效和混音分别写入 `fold/music.ogg`、`effects.ogg` 和 `mix.ogg`。三者都保留原长 10 秒。`prepareDinnerBowl` 从[原模](braise.py)生成[手机食器](tray.py)、选菜小图和题字。红烧肉饭只在菜品库中供选择，保存菜单前不会入池。

## 按空景帧取首盘

[原碗](braise.py)的 18.66 cm 参考口径对应食器的一个模型单位。摄影机、支点和折页取自同一份[动作表](score.py)。以画心为光轴，按实际显示的空景帧读取一整行，不在两幅纸翼之间插值。

1. `x, y, width`：360 × 640 画内的盘底中心和盘底深度处的单位宽度。左上为原点，画幅居中时只给 y 加 `(窗口画内高度 - 640) / 2`。
2. `pitch, yaw, roll, tip`：角度制。手机坐标 +Y 向上，+Z 朝观众。眼矩阵为 `Rx(pitch) Rz(roll) Rx(tip) Ry(yaw)`。
3. `depth, lift, visible`：光轴方向到盘底的距离（盘径）、支承面投影 y 减盘底 y（画内单位）、是否送入绘制。y 已含腾空位移，不能再减一次 lift。

F0–181 不画盘。F182–202 同步用遮罩裁切食器和阴影，F182 仍全遮；F203 起不再读遮罩。检查 F185 内盖细缝、F189 近翼、F221 月痕、F239 落点、F242 轻弹和 F299 交接。末帧盘底约为 (180, 382.70)，单位宽 270.75。

## 局部检查

第一条回放手机投影并验证遮挡表，第二条核对 Blender 空景，不渲染整片。最后一条仅在需要检查画面时使用。

~~~powershell
python -B -m unittest -v tools.fold.test_mobile.RailTest
blender -b --factory-startup --python-exit-code 1 -P tools/fold/test_mobile.py
blender -b --factory-startup --python-exit-code 1 -P tools/fold/mobile.py -- build/fold/mobile --frames 185 189 194 221
~~~
