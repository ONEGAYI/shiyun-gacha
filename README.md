# 食运降临 · Shiyun Gacha

给家人用的手机抽签器。先把平时吃得到的菜放进自己的奖池，再点「今天吃什么」，让一道普通的菜享受五星登场的待遇。

## 一次安装，从三餐选到食记 · 家庭版 0.6.0

双击 [build.cmd](build.cmd) 后，把 `app/build/outputs/apk/probe/app-probe.apk` 传到 Android 手机安装「食运降临」。也可在工程根目录运行 `.\build.cmd --offline`（需有构建依赖缓存）。手机不用配置代理或登录，断网也能改菜单、开席和查食记。

1. 左右滑到早餐、午餐或晚餐，点「新建奖池」。三餐是可预览的场景，第一次打开还没有奖池。可以沿用场景名，也能改名。以后点奖池名可切换或再建一个，同一场景可以有多个奖池。
2. 点「从菜品库选」，勾上想吃的几道，点「加入所选」。例如只选鲜肉包和豆浆，也能点「手写菜名」加上自家的菜。点「保存奖池」才会生效。20 道建好模型的早餐供选用，其余用瓷碟托着菜名签。食物的模型和摆盘不决定抽取机会。
3. 点「搭配」选份数，再点「今天吃什么」。只从当前池中已保存的菜抽取。早餐用《云上来客》和出笼跟镜；午餐、晚餐直接端盘。奖池清空后会提示「添加菜品」，不会自动补回示例。
4. 「跳过动画」直接到当前食签墙。「换一道」只换原格，只有一种可选时置灰。「整餐重抽」不重复长前奏。默认尽量不重复，缺额时先征得同意。
5. 点「就吃这个」才会记下这一餐。暂时不想定，返回时选「留到稍后」，下次到这个奖池点「继续选餐」。明确放弃不会写食记。
6. 点首页的「食记」。有记录的日期会标出餐数，月历下方按日列出菜名概要。左右滑或点两侧月份翻月，点日期或概要查看当天每一餐的时间、奖池、菜名、分类和份数。点「月历」回到刚才的月份，当前奖池已确认且有菜时，点「食单」能查看池内的菜。

[食记月历](app/src/feast/java/com/suian/shiyungacha/JournalCalendar.kt)按手机当前时区归日。它只读[已确认的本机快照](app/src/feast/java/com/suian/shiyungacha/JournalIndex.kt)，不根据今天的菜单重建过去的一餐。

**升级**：沿用家庭包 `com.suian.shiyungacha.probe` 和本机测试签名。通过覆盖安装保留已保存的奖池、当前页、画质、待选餐和食记。旧试演版的菜仍归「未分类」。旧版曾自动填菜：如果某个奖池仍与原出厂清单完全一致，点「确认奖池」，按需要编辑后点「保存奖池」即可。只查看或取消不会确认。若旧预设里还有待选餐，可以先吃这份、留到稍后或放弃；要换菜或重抽，请先结束这餐、确认奖池。不要卸载或清除数据。独立审片包不是升级入口，原型的私有食记不自动迁移。

[选菜与多选草稿](app/src/main/java/com/suian/shiyungacha/home/DishPicker.kt) · [家庭入口](app/src/main/java/com/suian/shiyungacha/home/FamilyLobby.kt) → [奖池搭配与待选餐](app/src/feast/java/com/suian/shiyungacha/FamilyMeals.kt) → [开席和食签墙](app/src/feast/java/com/suian/shiyungacha/FeastDesk.kt)。目前可调整预设份数；自建分类和预设、照片签面、更多重复策略、近期降权与食记更正仍是[玩法设计](CONTEXT.md)。

## 独立审片 · 出笼跟镜 V19.2

[同餐前后对照](http://127.0.0.1:47652/#0ad015759e4d516780d505680bf282f7) · [完整实录](http://127.0.0.1:47652/#1b73b3c056535d43b66e7acbe723fb2d) · [原版实录](http://127.0.0.1:47652/#6a800f887a695e14a23d4930f7bd5d5b)

点「出笼」看首盘跟随笼屉一起推近。想逐帧看接缝，点对照片的「跟镜慢放」：左 V19.1，右 V19.2。第一盘跟随[早市摄影机](app/src/main/java/com/suian/shiyungacha/TableAct.kt)，[从竹篦上端起](app/src/feast/java/com/suian/shiyungacha/BasketLens.kt)后才交给入格轨迹。完整开席和整餐重抽共用这一拍。构建方式与下方 V19.1 相同，以下审片命令产出 V19.2。

## 端上桌 · 手机交互原型 V19.1

[先看左右对照](http://127.0.0.1:47652/#039276df1bc65a349dc8bfda6601adc7) · [看整段模拟器实录](http://127.0.0.1:47652/#6a800f887a695e14a23d4930f7bd5d5b) · [回看 V19](http://127.0.0.1:47652/#5751849195d75403981a889b8ab15788)

选「日常」，加一份主食，点「今天吃什么」。挑盖、撞镜和滑落演一次，接着看四份早点连盘上桌。点「换一道」会先撤走旧盘，再把新菜送到同一个位置；「整餐重抽」从揭盖开始。中断后可接着选，确认后可在「食记」查看。右上角「食单」可浏览 20 份早餐。

这是独立的安卓原型，使用固定的三套示例搭配，支持临时调整分类份数、默认跨类去重和缺额询问。本机可断网使用，不碰家庭试演数据。请用上面的家庭版编辑自己的餐单；这里保留固定示例，便于复现旧镜头。

**重建**：准备下方 Android 工具链和 [Blender 与早餐素材的依赖](tools/breakfast/README.md)，在独立树根运行：

~~~powershell
.\gradlew.bat --offline -Ptriptych -Pfeast :app:assembleAnimatic
~~~

只验证交互和几何时，换成以下命令：

~~~powershell
.\gradlew.bat --offline -Ptriptych -Pfeast :app:testAnimaticUnitTest --tests "*Feast*" --tests "*PlaceSettings*" --tests "*TableService*" --tests "*ServingTest" --tests "*Tray*"
~~~

安装包在 `app/build/outputs/apk/animatic/app-animatic.apk`，包名以 `.animatic.feast` 结尾。更新这个包会沿用 V19 原型的未确认餐和食记。不加 `-Pfeast` 时仍是原审片入口。

[上菜轨迹](app/src/feast/java/com/suian/shiyungacha/TableService.kt)把盘底作为支点；[食器层](app/src/feast/java/com/suian/shiyungacha/TraySurface.kt)在手机上实时投影三维模型。样片取自 Android 模拟器原生录屏，录屏不含系统声音，按两次放映和各次接触的时间戳配回包内《云上来客》和拟音。录屏帧率只反映该次模拟器输出。

要复现同一餐，在没有待选餐时，先关闭独立审片包，把数字 `46488946` 写进该包私有的 `cache/feast.seed`（纯文本）。下次启动会读取并删除这份种子。按上面的顺序搭配，左上鲜肉包换成糯米烧卖，再整餐重抽。[相同输入契约](app/src/feastTest/java/com/suian/shiyungacha/FeastSessionTest.kt)覆盖首餐、替换与重抽；没有种子时照常随机。

## 早市晴光 · 三菜共用《云上来客》（V18.3）

[打开三菜同屏](http://127.0.0.1:47652/#948e905e154d5d628c58b2635f401b40)，点「揭晓」从第一帧差异开始看。从左到右是茶叶蛋、鲜肉包、水蒸蛋。三道菜沿用 V18.2 早市晴光场景，全程共用《云上来客》的配乐与音效。筷子推的是青花碟，蒸蛋和肉末在揭盖前已经装好。

需要在手机上看分镜时，在下方的 Windows 构建环境运行 `.\gradlew.bat -Ptriptych :app:assembleAnimatic`，取 `app/build/outputs/apk/animatic/app-animatic.apk`。审片包名为「食运 · 天外一筷」，轻点画面暂停后选菜名重看同一场景。它可以和旧分镜、试演版并装，不读写抽取数据。模拟器取景用的 APK 验收后清理，只有明确要真机测试时才留包。见[场景、摆盘与合片](tools/triptych/README.md)。

## 早市十八味 · 早餐资产库

从 V18.2 单独制作。打开离线版「早市十八味.html」可以旋转、查看和下载每道早餐。[餐单与重建方式](tools/breakfast/README.md)包含 16 道新模型和 2 道手机分镜精修。这里的「水蒸蛋」揭盖即见肉末和酱汁；样片室里早期的《千钧一葱》仍保留原片。

## 午餐定稿 · V22.1 一匙载舟

[在样片室看带配乐的定稿](http://127.0.0.1:47652/#b21e2b19b9b1555f98afbd6519087153)。笛声从青花水乡延续到桌边。4.30 秒，水面收进瓷匙；镜头顺着匙颈后撤，露出同一只漆盘上的馄饨。6.85 秒漆盘停稳，水声、瓷碰与落印声仍在原拍点。

这支 9.6 秒、60 fps 的离线样片沿用 A 版完整画面。手机首页和样片共用瓷匙母型，家庭版尚未接入这段午餐演出。[配乐源文件、合片和瓷匙重建说明](tools/lunch/README.md)。

## 在电脑上看片、管理样片

双击交付目录的「打开样片室.cmd」，或运行 `python -B tools/screening/room_server.py --background --open`。在本机浏览器里按版本找片、逐帧看动作，或选择两版按触梁时刻同步。把成片放进项目产物的 `v版本号/` 目录，样片室会自动收录，当前放映不会被切走。原有样片只读；需改文件名时先建副本。详见[本地样片室的打开方式与备份位置](tools/screening/README.md)。

## 早市晴光 · V18.2 放映

V18.2 茶叶蛋沿用晨光配乐、镜头和节拍，茶叶蛋登场时，一笔朱砂托起五方星印和题字。同版家庭试演的茶叶蛋也使用这套题签。手机实时绘制，无需联网或另装视频。需要复核时按[晨光版的测量说明](tools/phone/README.md#为第一筷给你区分提交窗口与实际呈现)对照窗口帧号和系统呈现时间。

在样片室[同屏看 V18.2 与 V18.1](http://127.0.0.1:47652/#405b1305c3d75cac98bcb92a1c25f7c7:7f442c780f8a5a3e81d2f37b16c2d129)，点「推盘」看同一镜头下的巷口、桥洞和湿石板。两版都保留湖心岛的暖竹色，左边是新版。安卓模拟器取景：[晨光版](http://127.0.0.1:47652/#090820fde0a4594d803bfbaad17de53f)、[《云上来客》](http://127.0.0.1:47652/#405b1305c3d75cac98bcb92a1c25f7c7)、[同画面对听](http://127.0.0.1:47652/#405b1305c3d75cac98bcb92a1c25f7c7:090820fde0a4594d803bfbaad17de53f)。

### 回看湖心岛与朱砂

[V18.1 晨光版](http://127.0.0.1:47652/#94158cd07c2d54dba536243d40c306a6)和[《云上来客》](http://127.0.0.1:47652/#7f442c780f8a5a3e81d2f37b16c2d129)保留同一段朱砂落印。点[并排看俯冲前后的光线](http://127.0.0.1:47652/#7f442c780f8a5a3e81d2f37b16c2d129:bb0c3aa5119c58028a71ca944b9a77c2)，选「湖心」：左边新版出云时就能看到暖色竹编，右边 V18 到近处才转亮。两版都在 4.50 秒触梁。

原版：[V18 晨光版](http://127.0.0.1:47652/#05a94b825f5f5d5f8046dcfdd0c3e443)、[《云上来客》](http://127.0.0.1:47652/#bb0c3aa5119c58028a71ca944b9a77c2)，或[同画面对听](http://127.0.0.1:47652/#bb0c3aa5119c58028a71ca944b9a77c2:05a94b825f5f5d5f8046dcfdd0c3e443)。

## 历史方案 · 天外一筷的三支独立分镜

在样片室搜「云上来客」听 V16.1《第一筷，给你》的新曲。[和晨光版对听](http://127.0.0.1:47652/#6e153a2731d350c3a726328a642627f5:1bc7f2c19dde52ee8e20b2c849e990a1)时，播放中点击画面上方 A 或 B 的喇叭即可切换声音。同组另有原声版，三版的 684 帧画面一致。只换声音时，[直接用原片重混](tools/triptych/README.md#从原片重做声音)，不需要安卓包。

搜「三版同屏」可以同时看 V16.1、V16.2《神筷偷嘴》和 V16.3《千钧一葱》。三支都以巨手执筷开场，触梁和撞镜对齐，三联片只放中间一支的声音。原 V16 仍是流星开场的去批注试样。

## V15 动态分镜《偷看一眼》

在独立的「食运 · 分镜 15」里看一颗流星怎样把湖心岛变成早餐桌。打开即播放，点画面暂停，拖进度条或按「上一帧」「下一帧」细看；「湖心」「偷看」直达两处关键动作。片尾点「重播」。这是固定茶叶蛋的放映器，能离线运行，可与家庭版并装，不读写家庭奖池。V15 留版对应 `5d291b0`。样片室中的 V16《去批注试样》使用这条分镜，去掉菜名下的批注和朱印，仍是流星开场。旧样片保持原样。

在 V15 留版标签对应源码中，用下方相同的构建环境运行 `.\gradlew.bat :app:assembleAnimatic`，安装 `app/build/outputs/apk/animatic/app-animatic.apk`。摄影、声音、取帧和验收入口见[动态分镜拍点表](tools/animatic/README.md)。

三餐首页能拖到一半停住、反向拉回。竹笼、青花面碗、砂锅和桌边的物件是实时 3D 模型；沿窗经过木柱时，从同一条轨道看到相邻摊位。新增奖池不用制作转场；新增美术场景看[沿街换景约定](docs/adr/0001-street-rail.md)。

## 在同一部手机上比画质

在首页齿轮选择档位，回到早餐点「今天吃什么」。选好这餐后，在首页「齿轮 → 实测记录」查看。统计针对早餐摄影机的提交和纹理回调，不包含停在食签墙上的时间，也不代表物理屏幕的连续显示。见[手机测试指南](tools/phone/README.md)。

| 画质 | 竖屏内部渲染宽度上限 | 目标节拍 | 变化 |
| --- | ---: | ---: | --- |
| 省电 | 540 px | 30 帧/秒 | 上空体积云最多 12 步，大弥散光斑最多 8 点采样 |
| 均衡 | 720 px | 60 帧/秒 | 上空体积云最多 18 步，大弥散光斑最多 14 点采样 |
| 精致 | 900 px | 60 帧/秒 | 上空体积云最多 24 步，大弥散光斑最多 22 点采样 |
| 自动 | 开演前选择 | 随所选档 | 从均衡起步，系统严重热限制或本次会话最近一次完整 60 帧档的提交间隔 P95 超过 28 ms 时用省电 |

自动档有意在同一会话里保守降档。若因为 60 帧档超预算而降档，省电档的数据不会自行解锁；可手动选均衡完整播一轮刷新判断，或重新启动应用。热限制则在每次开演时重新检查。

内部画面按屏幕长宽比等比计算，不放大到超过窗口宽度。实测记录里是生效档位，目标帧率不是实际屏幕帧率。本包不申请网络权限，不上传记录。没有真实手机测量前，不把模拟器结果作为机型预设。

## 在电脑上一键构建

Windows 下在项目根目录双击 **build.cmd**，或在终端执行：

~~~powershell
.\build.cmd
~~~

它会重建所需的模型、纹理、动作、混音与着色器，运行试演版单元测试，再生成 `app/build/outputs/apk/probe/app-probe.apk`。日志在 `build/logs/one-click.log`，末行是退出码。构建失败时不要取用旧 APK。不会自动连接或安装到手机。测试包为 Android 9 起、arm64-v8a / x86_64、OpenGL ES 3；包名 `com.suian.shiyungacha.probe`，使用本机测试签名，`debuggable=false`。

**首次准备**：需要 JDK 17、Android SDK 36（含 Build Tools 36，设置 `JAVA_HOME`、`ANDROID_HOME`）、Python 3.13、Blender 5.3.1、带 OpenMP 的 g++（C++17）、支持 WebP 的 ImageMagick 7，以及带 `libvorbis` 编码器和 `alimiter` 滤镜的 FFmpeg（用 8.0.1 验证）。用 `python -m pip install -r tools/art/requirements.txt` 在你的开发环境准备 Python 包。命令默认从 PATH 查找；`SHIYUN_PYTHON`、`BLENDER`、`CXX`、`MAGICK`、`FFMPEG` 可分别指定可执行文件的完整路径。脚本不安装软件，也不改系统配置。

首次构建需能访问 Gradle 分发源、Google Maven 和 Maven Central。依赖已缓存时用 `.\build.cmd --offline`，无需外接旧工程、视频或生图服务。也可以直接用 Gradle Wrapper：

| 想做什么 | 在根目录执行 |
| --- | --- |
| 生成模型、纹理、动作与混音 | `.\gradlew.bat :app:generateStage` |
| 只打 APK（仍会生成所需资源） | `.\gradlew.bat :app:assembleProbe` |
| 丢弃构建缓存后从头构建 | `.\build.cmd :app:clean` |

## 改源文件，不要改生成物

- **制作原件**：[场景和相机校准](art/scene/)、[街景原画](art/illustrations/)、[握筷原画](art/celestial/hand.png)、[摊位配方](art/market/stalls.json)与[配乐和拟音原件](art/audio/)。这些输入保留在 Git 中。
- **代码**：[Android](app/src/main/java/)、[着色器](app/src/main/materials/)、[美术生成器](tools/art/ART_DIRECTION.md)。[构建任务](app/art.gradle)分组跟踪输入，改菜名或 Kotlin 不重新烘焙竹笼。
- **生成物**：分镜轨道、时钟副本和工作混音在 `app/build/generated/animatic/`。家庭版与三菜审片共用 `app/build/generated/three/` 和 `app/build/three-materials/`。`app/build/generated/shiyun/` 下的 `assets/stage/` 和 `res/` 是运行资源，包括从母带混出的 `res/raw/plunge.ogg`；`app/build/stage-materials/` 存放编译好的材质。它们和家庭版的 `app/build/generated/feast-*/`（包括从三维食器网格[生成的目录小图](tools/breakfast/catalog_stills.py)）、APK、日志、预览、模拟器都不进 Git。

[原轨与手机镜头取舍](docs/adr/0002-locked-optics.md) · [资产构建边界](docs/adr/0003-source-assets.md) · [领域用语](CONTEXT.md) · [协作约定](AGENTS.md)
