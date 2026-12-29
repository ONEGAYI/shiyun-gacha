# 天外一筷 · 早市晴光场景（V18.3）

在[本地样片室](http://127.0.0.1:47652/)搜「三菜同屏」。点「揭晓」，上一格还是相同的笼盖和雾，下一格看青花碟上装的是什么。三条单片都是 684 格、60 格/秒、11.40 秒。

- **场景表演**：[早市晴光场景](../../app/src/animatic/java/com/suian/shiyungacha/BoardChoice.kt)只读一份 [take1.csv](take1.csv) 和一条《云上来客》音轨 `t1.ogg`。F270 触梁、F334 撞镜、F443 开始露菜、F504 朱砂起笔、F589 笼盖偷看。换菜不改变后半段运镜，也不重新编排声音。
- **菜品呈现**：[DishReveal](../../app/src/main/java/com/suian/shiyungacha/BreakfastShow.kt) 选择食物和菜名字版。[摆盘](../../app/src/main/java/com/suian/shiyungacha/SpecialDish.kt)跟随场景给出的碟心、盘面高度与落盘起伏。蒸蛋碗内的肉末随整碗显露，不从筷子落下。新菜补自己的造型、局部接触和题字，不加放映表、镜头分支或声轨。

[重建安卓样片](#手机放映与重建) · [三卷底片合片](#早市三菜合片) · [设计约定](../../docs/adr/0005-scene-and-dish.md)

## 历史分镜 · V16.1、V16.2、V16.3

在[本地样片室](http://127.0.0.1:47652/)搜「云上来客」听 V16.1 的新曲，展开同组可听晨光版和原声版。搜「三版同屏」可比较三个故事。三支都是独立的竖屏动态分镜，触梁和撞镜同拍，其他段落各有自己的时长。历史三联片从左到右依次为下表三版，只用中间的声轨，短片在末帧停住等长片。

| 片目 | 片长 | 值得逐帧看的动作（60 格/秒，从 0 起） |
| --- | --- | --- |
| [16.1 第一筷，给你](take1.csv) | 684 格 · 11.40 秒 | F500 双筷停在右后盘沿；F510 起镜头不动，盘和蛋向前走，刹住后蛋再蹭一下。 |
| [16.2 神筷偷嘴](take2.csv) | 756 格 · 12.60 秒 | F611 盖沿藏在画底，F636 两筷才探出来。F676 张口僵住，F701 顶起，F707 夹空。 |
| [16.3 千钧一葱](take3.csv) | 744 格 · 12.40 秒 | 筷子穿云时一直夹着一圈葱花，只能用侧面挑盖。F540 落进水蒸蛋，余波散开，笼盖又探回来看。 |

## 从原片重做声音

从源码重做旧场景前请先[还原原件包](../../docs/archive-originals.md)。以下路径均为还原后的相对路径。

三条 V16.1 画面都是同一份 684 帧。晨光版把原配乐 `score.wav`整句放慢；《云上来客》使用新写的 11.4 秒配乐 `skyguest.wav`，不剪开、不变速。[新曲混音](skyguest.py)与[晨光版](morning.py)共用[四路环境及动作声](bamboo.py)和[放映表](take1.csv)。第 334 帧笼盖贴镜，木管在停顿中回应两次回抓；第 444 帧开场旋律回来，接住落碟和推盘。第 589 帧，低音与探头的笼盖同时出现。

已有 V16.1 的任一版 MP4 时，只需 Python、NumPy、FFmpeg 和 ffprobe，无需安卓包或取帧。在独立工作树根目录执行，使用新的临时目录。以下从晨光版复用画面，完全丢弃它的音轨：

~~~powershell
$work = "D:/CODE/temp/shiyun-gacha/skyguest-pass"
$source = "D:/CODE/Project/_Artifacts/shiyun-gacha/v16.1/animatic/V16.1-morning.mp4"
python -B tools/triptych/mix.py --skyguest --out $work --first-wav "$work/guest.wav"
python -B tools/triptych/rescore.py $source "$work/guest.wav" "$work/V16.1-skyguest.mp4"
~~~

[换声工具](rescore.py)核对 48 kHz 双声道时长，并逐包比对视频字节与时间戳。原片保持不变，WAV 和 MP4 均不覆盖已有同名文件。将核验好的 MP4 放进样片室的版本目录即可，不归档工作声轨。

要复建晨光版，在新的目录中把 `--skyguest` 换成 `--morning`，成片命名为 `V16.1-morning.mp4`。只传 `--out` 可生成三支原声。三种用法都输出 `t1.ogg`、`t2.ogg`、`t3.ogg`，只有第一支不同。以上为历史混音工具的用法。当前 `-Ptriptych` 使用 `--skyguest --first-only`，只生成《云上来客》音轨，单独生成手机资源用 `.\gradlew.bat --offline -Ptriptych :app:prepareThreeTakes`。

## 手机放映与重建

双击项目根目录的普通构建脚本仍然制作家庭用的试演版。早市晴光场景用单独的「食运 · 天外一筷」APK（`com.suian.shiyungacha.probe.animatic.trio`）。启动默认看茶叶蛋，轻点画面暂停，选底栏里的菜名换菜；可拖动、逐帧、重播。包内没有预渲染视频，也不访问家庭奖池。安装后无需代理或网络，重开仍可看三条。

按[项目构建环境](../../README.md#在电脑上一键构建)准备依赖。在 Windows 使用系统楷书 `%WINDIR%/Fonts/simkai.ttf` 制作两个固定菜名字样。其他环境用 `SHIYUN_CALLIGRAPHY` 指定可用的中文楷体文件。字体本身不随包分发。

~~~powershell
.\gradlew.bat --offline -Ptriptych :app:assembleAnimatic
~~~

取 `app/build/outputs/apk/animatic/app-animatic.apk`。模拟器取景完成且核对成片后，清理临时 APK 和暂存副本。仅在明确要求真机测试时保留对应安装包。不加 `-Ptriptych` 仍是旧流星轨道，不是这三条。需要检查原版 V15 时使用其留版分支。

## 哪一拍改哪里

- 表格链接的 CSV：左列为实际放映帧，中列为相机和特效使用的美术时间 `n`，最后一列为事件名。第一帧从天空 `n=22` 开始，不经过桌边。三条在 F270 触梁（4.50 秒）、F334 贴镜（约 5.57 秒）。修改表格后同步核对[样片室定位点](../screening/history.py)与[剪辑台](mix.py)。
- [握筷原画 `hand.png`](../../docs/archive-originals.md)是本次制作的透明原画，不是视频。手部用[实时透视形变](../../app/src/main/materials/celestial.glsl)驱动；筷子入云后，在[模拟镜头](../../app/src/main/materials/banquet.mat)中按[手势投影](../../app/src/main/java/com/suian/shiyungacha/Lacquer.kt)续接，使用[竹漆、遮挡和反光](../../app/src/main/materials/lacquer.glsl)。笼口的低汽按场景深度截断，不挡住前方的提梁。
- [挑盖、推盘与机位](../../app/src/main/java/com/suian/shiyungacha/TableAct.kt)和[盖底表演](../../app/src/main/java/com/suian/shiyungacha/LidAct.kt)都按绝对时刻采样。三只包子、青花碗、水蒸蛋和上面的酱香肉末由[程序网格](../../app/src/main/java/com/suian/shiyungacha/DishMesh.kt)和[表面材质](../../app/src/main/materials/special.mat)绘制。烟雾、蒸笼、街巷、茶叶蛋沿用已有三维场景。
- 原版音乐、空气和木质拟音取自[声音母带目录](../../art/audio/)，另有一份 V16.1 专属配乐。两枚新菜名由[题字制版](titles.py)生成。工作声轨、题字印和运行时的握筷图均在 `app/build/generated/three/assets/triptych/`，不是制作输入。

## 逐格取景与合片

仅在专用模拟器中安装上述审片包。沿用[取景请求与回读方式](../animatic/README.md#复拍与检查)，包名换成上文的独立包名。每条片先停止该应用，再将 `all` 写进本应用私有缓存的 `cache/board.frames`。每次冷启动通过 `--ei take 1`、`--ei take 2` 或 `--ei take 3` 向 `com.suian.shiyungacha.AnimaticActivity` 传菜品编号（茶叶蛋、鲜肉包、水蒸蛋）。确认 `cache/proof/finished` 中的完整有序帧号后，只导出该清单对应的四位 PNG。不要把上一次较长片的尾帧一起拷出。

### 早市三菜合片

把每次取出的 `0000.png` 到 `0683.png` 分别放入 `final-1`、`final-2`、`final-3`。在独立工作树根运行，按实际取景位置修改 `$work`：

~~~powershell
$work = "D:/CODE/temp/shiyun-gacha/skyguest-plates"
$master = "D:/CODE/Project/_Artifacts/shiyun-gacha/v18.2/animatic/V18.2-skyguest.mp4"
python -B tools/triptych/one_show.py "$work/final" --master $master --out "$work/films"
~~~

[合片器](one_show.py)先核对三卷实拍。F0–442 像素须一致，F443–683 须能区分三盘菜。共用镜头只编码一次，揭晓后分开编码。三支单片和一支同屏对照都直接复制 V18.2《云上来客》版的完整音轨，并逐包比对内容和时间戳。母片用于交付合片，手机构建不依赖它。样片室会自动收录 `v18.3/animatic/` 下的四支 MP4。单片文件名保留「晨光」以兼容已有链接；样片室标题和 MP4 标题使用音轨名「云上来客」。

### 重建早市晴光、初照湖心与朱砂拓印

用历史版本（早市晴光为标签 `v18.2`）从第一支取出 `0000.png` 至 `0683.png` 后，使用以下命令。把 `$work` 换成独立取景目录，输出目录应为新目录。

~~~powershell
$work = "D:/CODE/temp/shiyun-gacha/vermilion"
python -B tools/triptych/check_dawn.py "$work/reel"
python -B tools/triptych/check_market.py "$work/reel"
python -B tools/triptych/vermilion.py "$work/reel" "D:/CODE/Project/_Artifacts/shiyun-gacha/v16.1/animatic" "$work/film" --version V18.2
~~~

[初照湖心](../../app/src/main/materials/models.mat)让暖色竹编从出云开始就可见。提梁和盖沿在各自的模型位置受光，约 4 秒时回到原有近景亮度。[逐帧测光](check_dawn.py)读取同一工作树生成的 `board.bin`、`lead.bin` 和 F150–240 原始回读，沿机位投影同一圈竹篾，检查 3.23–4.00 秒的亮度差和相邻帧变化。

早市晴光在滑盖之后让桥洞、粉墙和湿石板分别受光。用[片尾检查](check_market.py)看 F439–683 的关键帧：路面亮度、远处的暖光和题字与背景的对比。[天空材质](../../app/src/main/materials/world.mat)处理屋檐和桥洞间的光，街巷着色与笼屉同在 `models.mat`。

[朱砂合片器](vermilion.py)只编码一次画面，从 V16.1 的两条 MP4 分别复制音轨。核对 684 个视频包、时间戳和两条声音后，交付 `V18.2-morning.mp4` 和 `V18.2-skyguest.mp4`。已留存的底片可按对应版本使用 `--version V18.1` 或 `--version V18`（默认值）。要复拍历史原画面，请使用对应的留版代码（V18.1 为 `00b6a1b`，V18 为 `f41a7f8`），不要覆盖历史成片。

### 历史早餐精修分镜

仅在留版 `e0718c2` 使用下列命令。它要求旧版的 756、744 帧底片与各自音轨，不能合成当前的早市三菜。该版第二、三支沿用各自的片号和拍点。16.2 是手捏鲜肉包，16.3 的新片名为《揭盖见鲜》。空筷只挑盖，整碗水蒸蛋在笼盖撞镜时已经就位，随后从雾中显露。肉末、酱汁和亮黄蛋面同时出现。旧时间表里的 `touch` 只保留为对齐位置，不触发落料、涟漪或落水声。原版《千钧一葱》请用标签 `v18.2` 的源码和原声复拍。

将模拟器取出的文件分别放入 `reel-2`、`reel-3`，再从独立工作树根目录运行：

~~~powershell
$work = "D:/CODE/temp/shiyun-gacha/plates"
python -B tools/triptych/finish.py "$work/reel" --out "$work/films" --breakfast --only 2
python -B tools/triptych/finish.py "$work/reel" --out "$work/films" --breakfast --only 3
~~~

新片名为 `V16.2-手捏鲜肉包.mp4` 和 `V16.3-揭盖见鲜-肉末水蒸蛋.mp4`。核对后分别放入样片室对应版本的 animatic 目录，保留旧片。重做[离线餐单](../breakfast/README.md)无需取帧。

### 历史三片的合片流程

以下只适用于 V16 原始时间表和旧版金字画面。三个文件夹分别命名为 `reel-1`、`reel-2`、`reel-3`。以下命令的前缀只写到 `reel`。使用空的临时输出目录，合片不会覆盖同名文件。

~~~powershell
python -B tools/triptych/check_frames.py D:/CODE/temp/shiyun-gacha/takes/reel
python -B tools/triptych/finish.py D:/CODE/temp/shiyun-gacha/takes/reel --out D:/CODE/temp/shiyun-gacha/takes/films
~~~

[合片器](finish.py)检查编号、帧率、声画时长与编码。它读取第一条 Ogg 的混音标记，《云上来客》输出 `V16.1-skyguest.mp4`，晨光版输出 `V16.1-morning.mp4`，原声版输出 `V16.1-for-you.mp4`。只需一条时加 `--only 1`、`--only 2` 或 `--only 3`；三条在同目录后，`--only panels` 单独重做同屏版。单片 720 × 1600，三联 1644 × 1264，均为 H.264 与 48 kHz 立体声 AAC。逐帧回读用于审片，不能据此推算真机实时帧率。
