# 天外一筷 · 早市晴光独立审片（V18.3）

[手机放映与重建](#手机放映与重建)不需要旧视频。[三菜合片](#早市三菜合片)另需 V18.2 母片；没有母片时可从[历史分镜](#历史分镜与母片)逐级重建。已有 V16.1 原片、只想[换声音](#从原片重做声音)，无需装包或取景。

从源码制作前，按[原件归档说明](../../docs/archive-originals.md)还原输入。旧快照用当前树的还原工具，`--root` 指向对应独立树。以下命令在各自树根执行，示例中的 `build/` 路径按实际素材位置替换，输出用支持硬链接的新目录。剪辑用 Python 3.13、NumPy、FFmpeg 和 ffprobe；处理底片另需 Pillow。

## 手机放映与重建

按[项目构建环境](../../README.md#在电脑上一键构建)准备依赖。完整构建需要 `art/celestial/hand.png` 和 `art/audio/` 下的 `air.wav`、`score.wav`、`skyguest.wav`。Windows 默认用系统楷体制作[菜名印版](titles.py)，可用 `SHIYUN_CALLIGRAPHY` 指定中文字体路径，字体不随包分发。

~~~powershell
.\gradlew.bat -Ptriptych :app:assembleAnimatic
~~~

取 `app/build/outputs/apk/animatic/app-animatic.apk`。同一任务去掉 `-Ptriptych` 是流星分镜，用 `-Ptriptych -Pfeast` 则是开席原型。只生成[审片资源](../../app/animatic.gradle)用 `.\gradlew.bat -Ptriptych :app:prepareThreeTakes`；依赖已缓存可加 `--offline`。

「食运 · 天外一筷」包名为 `com.suian.shiyungacha.probe.animatic.trio`。默认放映茶叶蛋，点画面暂停，选鲜肉包或水蒸蛋，可拖动、逐帧和重播。安装后可离线重开，不读写家庭奖池。模拟器取景和成片核对完即清理临时 APK 及暂存副本；仅在明确要求真机测试时留包。

### 场景与菜品的分工

- [三菜共用](../../app/src/animatic/java/com/suian/shiyungacha/BoardChoice.kt)一份 [take1.csv](take1.csv) 和《云上来客》`t1.ogg`，全长 684 帧、60 fps、11.40 秒。F270 触梁、F334 撞镜、F443 露菜、F504 朱砂起笔、F589 笼盖偷看。[放映时钟](../../app/src/animatic/java/com/suian/shiyungacha/BoardTiming.kt)按放映帧 `frame` 在相邻拍点间插值得到美术时间 `source`；例如 F443 对应 `n=378`。改表时核对[剪辑](mix.py)与[定位点](../screening/history.py)。
- 握筷原画做[透视形变](../../app/src/main/materials/celestial.glsl)，入云后由[模拟镜头](../../app/src/main/materials/banquet.mat)接续[筷子投影](../../app/src/main/java/com/suian/shiyungacha/Lacquer.kt)、[漆面与遮挡](../../app/src/main/materials/lacquer.glsl)。[机位与推盘](../../app/src/main/java/com/suian/shiyungacha/TableAct.kt)、[笼盖](../../app/src/main/java/com/suian/shiyungacha/LidAct.kt)和[朱砂五印](../../app/src/main/java/com/suian/shiyungacha/SealMotion.kt)不随菜品变化。
- [菜品](../../app/src/main/java/com/suian/shiyungacha/BreakfastShow.kt)只换[摆盘](../../app/src/main/java/com/suian/shiyungacha/SpecialDish.kt)、[网格](../../app/src/main/java/com/suian/shiyungacha/DishMesh.kt)、[材质](../../app/src/main/materials/special.mat)与题字。肉末随蒸蛋碗一起显露，筷子仍推盘。见[场景与菜品约定](../../docs/adr/0005-scene-and-dish.md)。

## 早市三菜合片

1. 仅在专用模拟器安装上述审片包。每次先停止该应用，按[取景与回读方法](../animatic/README.md#复拍与检查)把 `all` 写入**本审片包**私有的 `cache/board.frames`。冷启动 `com.suian.shiyungacha.AnimaticActivity`，分别传 `--ei take 1`、`--ei take 2`、`--ei take 3`（茶叶蛋、鲜肉包、水蒸蛋）。
2. 每次核对 `cache/proof/finished` 的有序帧号，只导出清单内的 `0000.png` 至 `0683.png`（720 × 1600），依次存入 `build/triptych/final-1`、`final-2`、`final-3`。逐格取景不能用来推算实时帧率。
3. 自备或[重建 V18.2 母片](#重建早市晴光母片)，文件名必须是 `V18.2-skyguest.mp4`。传入底片目录的共同前缀，输出目录须为空。

~~~powershell
$work = 'build/triptych'
python -B tools/triptych/one_show.py "$work/final" --master "$work/v18/V18.2-skyguest.mp4" --out "$work/films"
~~~

[合片器](one_show.py)检查原始底片和三支单片解码结果：F0–442 像素完全相同，F443–683 逐帧两两不同。三支 `V18.3-晨光-菜名.mp4` 和 `V18.3-三菜同屏.mp4` 都复制《云上来客》完整音轨，逐包核对字节和时间戳。「晨光」是沿用的文件名，不是音轨名。

## 从原片重做声音

在当前树用任一版 V16.1 MP4（H.264、60 fps、从 0 开始、684 帧）。[晨光版](morning.py)（`--morning`）放慢配乐 `score.wav`，[《云上来客》](skyguest.py)（`--skyguest`）原速使用完整的 `skyguest.wav`；两版共用[四路环境及动作声](bamboo.py)，需要 `air.wav` 和仓内 `foley.wav`。

~~~powershell
$source = 'build/triptych/input/V16.1-morning.mp4'  # 换成自备或重建的原片
$out = 'build/triptych/v16'
foreach ($mix in 'morning','skyguest') {
    python -B tools/triptych/mix.py "--$mix" --first-only --out "$out/$mix" --first-wav "$out/$mix.wav"
    if ($LASTEXITCODE) { throw "$mix 混音失败" }
    python -B tools/triptych/rescore.py $source "$out/$mix.wav" "$out/V16.1-$mix.mp4"
    if ($LASTEXITCODE) { throw "$mix 换声失败" }
}
~~~

[换声工具](rescore.py)丢弃原音轨，读入 48 kHz 立体声 PCM16（547200 个采样帧），逐包核对视频与时间戳，不覆盖同名成片。只做一版就只列该版。现行审片任务用 `--skyguest --first-only --switches`，在 `app/build/generated/three/assets/triptych/` 生成 `t1.ogg` 及配乐、动作分轨，没有历史三片的 `t2.ogg`、`t3.ogg`。

## 历史分镜与母片

### 重建 V16 三片

在标签 `v16.1` 的独立树还原原件，按上文构建并逐格取景。此时 `take` 选的是三支独立分镜，不是同一镜头下的三道菜。按下表顺序将各自的 720 × 1600 金字底片存入 `build/takes/reel-1` 至 `reel-3`。**只为复建母片**时，取第一卷即可，跳过三卷检查，在合片命令末尾加 `--only 1`，再用成片[重做声音](#从原片重做声音)。

| 放映表 | 帧数 | 定位动作 |
| --- | ---: | --- |
| [V16.1 第一筷，给你](take1.csv) | 684 | F500 筷尖停在盘沿，F510 推盘。 |
| [V16.2 神筷偷嘴](take2.csv) | 756 | F636 探筷，F701 顶起，F707 夹空。 |
| [V16.3 千钧一葱](take3.csv) | 744 | F540 葱圈落进水蒸蛋。 |

~~~powershell
python -B tools/triptych/check_frames.py build/takes/reel
python -B tools/triptych/finish.py build/takes/reel --out build/takes/films
~~~

[金字检查](check_frames.py)用三卷底片。[合片器](finish.py)默认读该留版生成的三条 Ogg，或用 `--sound` 指定该版 `mix.py --out` 生成的目录。第一支按混音标记命名：`morning`、`skyguest` 或原声 `for-you`。`--only` 接片号 1、2、3 可单独合片；三支齐备后，`--only panels` 单独合三联，短片停在末帧，取中间一支的声音。

### 重建早市晴光母片

在标签 `v18.2` 的独立树按上文取第一支的 684 帧，放进 `build/triptych/reel`。把[重做声音](#从原片重做声音)得到的 `V16.1-morning.mp4` 和 `V16.1-skyguest.mp4` 放入同一树的 `build/triptych/v16/`，或替换下方路径。

~~~powershell
$work = 'build/triptych'
python -B tools/triptych/check_dawn.py "$work/reel"
python -B tools/triptych/check_market.py "$work/reel"
python -B tools/triptych/vermilion.py "$work/reel" "$work/v16" "$work/v18" --version V18.2
~~~

[竹笼测光](check_dawn.py)需同一树生成的 `board.bin`、`lead.bin` 和 F150–240；[片尾检查](check_market.py)看 F439–683 的街景与字面反差。[朱砂合片器](vermilion.py)只编码一次画面，分别复制两条原声。取 `V18.2-skyguest.mp4` 供[三菜合片](#早市三菜合片)。重建初照湖心或朱砂拓印时改用对应底片和参数：`00b6a1b` 配 `--version V18.1`，`f41a7f8` 配 `--version V18`。

### 早餐精修分镜

仅在 `e0718c2` 还原并重拍第二、三支，用各自的 756、744 帧和该版音轨。第三支《揭盖见鲜》的肉末随蒸蛋一起出现，`touch` 只对时，不落料。[离线餐单](../breakfast/README.md)无需这些底片。

~~~powershell
python -B tools/triptych/finish.py build/takes/reel --out build/takes/films --breakfast --only 2
python -B tools/triptych/finish.py build/takes/reel --out build/takes/films --breakfast --only 3
~~~
