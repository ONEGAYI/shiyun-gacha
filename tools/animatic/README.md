# V15 动态分镜 · 偷看一眼

先看 9 秒原速，再用暂停和单步判断揭底、失手、缩回这三次速度变化。手机按实际经过时间放映；无损取景会等到画面更新才存下一张。两者共用 [Filament 舞台](../../app/src/main/java/com/suian/shiyungacha/Stage.kt) 和原来的矢量题字，安装包不含视频。

| 原速时间 | 放映帧（从零起） | 看什么 |
| --- | --- | --- |
| 0.00–2.00 秒 | 0–119 | 镜头微微下压，抬头追随光点，穿出一层厚云。近侧蒸汽还暖，远处已见冷天。 |
| 2.00–2.90 秒 | 120–173 | 机位收慢，星和水光继续走。湖面上只给一座背光小岛和一笔亮弧。 |
| 2.90–3.85 秒 | 174–230 | 加速俯冲。筷尖、碗沿、编纹、屋檐依次露出，近雾绕开提梁。 |
| 3.85–4.55 秒 | 231–272 | 星触提梁，相机顺冲击甩退。笼盖飞出，镜头不在亮场换机位。 |
| 4.55–5.88 秒 | 273–352 | 撞镜震动，贴住，再滑。第 299、317 帧附近回抓，第二次只拽回约一半，随后失手。 |
| 5.88–7.48 秒 | 353–448 | 余汽让开，蛋在第 377 帧落盘。星印从第 404 帧起每六格一枚，随后题名。 |
| 7.48–9.00 秒 | 449–539 | 落款后空半拍。右下角先探一截、停一下，再歪过来偷看；第 520 帧已躲回去。 |

## 哪一格改哪里

- [timing.csv](timing.csv) 的 `frame` 是 60 格/秒的放映帧，`source` 是美术曲线和材质用的采样坐标，`beat` 是拍点名。[放映时钟](../../app/src/animatic/java/com/suian/shiyungacha/BoardTiming.kt) 在节点间插值，[声音剪辑](sound.py) 反查同一张表。修改节奏时同步检查音乐落点，不能直接把 source 当成放映帧。
- [dive.py](dive.py) 以原场景、提梁和演员的坐标重算星轨、机位、焦点、快门。曲线在贴镜前接回原演员机位。[LidAct.kt](../../app/src/main/java/com/suian/shiyungacha/LidAct.kt) 控制两次回抓与回头看，尾声仍是同一件三维笼盖，用近景替身比例让压篾可读。偷窥暂时按拍点自动播放，不依赖触摸。
- [独立构建](../../app/animatic.gradle) 仅向 `animatic` 变体添加轨道和声音；沿用 [V14 的生成入口](../../app/art.gradle)。原来的 `build.cmd` 仍构建 `probe`，不换应用身份。

## 复拍与检查

在仓库根目录运行。已缓存依赖可以给 Gradle 加 `--offline`。

~~~powershell
.\gradlew.bat :app:assembleAnimatic :app:testAnimaticUnitTest --tests "*.AnimaticTest" --tests "*.LidActTest"
$stage = 'app/build/generated/shiyun/assets/stage'
$track = 'app/build/generated/animatic/assets/animatic/board.bin'
python -B tools/animatic/test_dive.py --stage $stage --track $track
python -B tools/animatic/test_sound.py
# 下面一项使用 Windows 桌面 OpenGL，检查三档雾场交界和遮挡。
python -B tools/qa/check_island.py --stage $stage --rail $track
~~~

[取景入口](../../app/src/animatic/java/com/suian/shiyungacha/BoardTexture.kt) 仅用于调试包。确认目标是项目模拟器且已安装本次 APK 后，用 `run-as com.suian.shiyungacha.probe.animatic` 在包的私有缓存写入 `cache/board.frames`，内容是 `all` 或严格递增的帧号（如 `120,231,273,502`）。冷启动时只消费一次请求。等 `cache/proof/finished` 与所选帧列表完全一致，再从同一目录导出四位数 PNG。每次只取清单中的文件，避免混入以前的取景。底片、混音和 MP4 均为构建产物，不进 Git。

按 60 格/秒从 0000 起合片，声音用 `app/build/generated/animatic/res/raw/board_mix.ogg`，无需加模拟器录屏偏移。逐帧成片不代表手机可以实时跑满 60 帧。
