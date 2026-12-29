# 家庭版早餐 · 早雀打滑 V26.7

在早餐菜单挑一道不是包子的菜，点「保存并开抽」。小雀滑落、风掀木窗，纱帘拂过镜头。帘子掀开时，看到的应当是刚抽到的那道菜。它随桌面一起推近，然后连盘进入食签墙。[原片对照](http://127.0.0.1:47652/#c4aece9524655231b843161c217fe23a)中的包子只用于试镜。

- 开席只演一次，《扑进晨光》随音乐开关，风声、啄击、擦帘声随音效开关。点「跳过动画」或按返回，直接落在已抽好的一桌。重抽用短入格，不重播小雀；恢复待选直接看墙。
- [独立审片](../../README.md#独立审片--出笼跟镜-v192)沿用早市摄影机和《云上来客》。午餐、晚餐不共用早雀的轨道。
- 原画、动作、声音都在本地。安装后不用联网；不会把目录中的菜自动加入菜单。

## 看实测记录

齿轮 → 实测记录。标注「早雀」的记录只算从开演到交盘前的空景：每个实际交给画布的不同帧号计一次，分母是这段时间应出现的帧数。重复绘制和停在片尾的时间不增加计数。完整播放为 10 秒、每秒 30 拍，共 300 拍。跳过或离开会留下短记录；整餐重抽和恢复待选不新增一轮。新帧间隔不是屏幕实际刷新率，也不使用旧版 60 帧的阈值调档。旧版早市提交记录仍可查看。

## 重建空景与食器

按[家庭版说明](../../README.md#在电脑上一键构建)运行 `build.cmd`。只重建早餐可用 `.\gradlew.bat :app:prepareSparrow`。[生成任务](../../app/sparrow.gradle)先分别生成原画部件与分轨，再把本次清单同步到 `app/build/generated/sparrow-live/assets/sparrow/`。旧的逐帧目录不再参与打包。生成物不提交。

| 产物 | 用途 |
| --- | --- |
| `parts/*.webp` | 从[原画](PAINT.md)拆出的窗扇、青石、羽翼、喙爪、帘布、空桌和雀影等可复用部件。不读取试镜餐盘原画 `d.png`。省电档各边按一半解码。 |
| `rig.bin` | [动作谱](live.py)：按绘制顺序记录每拍的部件引用、透视矩阵、网格、明暗与帘子探出窗外的轮廓。网格按原片 720 × 1280 坐标记到 1/8 像素。 |
| `music.ogg`、`effects.ogg`、`mix.ogg` | [配乐](dawn.py)、[实录拟音](field_sound.py)和二者混音，48 kHz 双声道。`:app:prepareSparrowSound` 只更新暂存分轨，`:app:prepareSparrow` 再同步。 |
| `rail.bin` | 300 行，每行 6 个小端 float32，无表头。按画幅归一化：盘心 x、盘心 y、盘宽、下摆中点、斜率、弯度。 |

[晨窗画布](../../app/src/feast/java/com/suian/shiyungacha/SparrowStage.kt)只在开场解码部件；每拍直接定位[动作谱](../../app/src/feast/java/com/suian/shiyungacha/SparrowRig.kt)，按 360 × 640 居中绘制。帘沿以左上为原点，设 `u = x − 0.5`，则 `y = 中点 + 斜率 × u + 弯度 × sin(2πu)`。F0–213 全遮；F214–237 帘沿顶点与食器、盘影的裁切线读取[同一行摄影表](../../app/src/feast/java/com/suian/shiyungacha/GustLens.kt)；F238 起无遮挡。第 10 秒从最后一个镜头交给[入格动画](../../app/src/feast/java/com/suian/shiyungacha/Serving.kt)，不另起一盘。

只检查手机原画和摄影表可用 `python -B tools/gust/live.py <空目录>`，测试用 `python -B tools/gust/test_live.py -v`。离线对照仍可运行 `python -B tools/gust/mobile.py <空目录> --scene-only` 生成无盘空景序列；[原画版试镜](painted.py)另用第四张原画里的餐盘。改动构图时，同时核对宽景揭晓、近景、交接和落座。
