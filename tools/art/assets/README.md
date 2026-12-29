# 竹笼、演员、晨巷与光学表

在仓库根目录运行 `build.cmd` 即可随应用构建。制作端使用 Blender 5.3.1、Python 3、NumPy 和 Pillow。手机离线读取 APK 内的 `assets/stage/`，不依赖 Blender 或网络。

## 从空目录复建

原件为 `art/scene/scene.blend` 和同目录的 `flight.json`。每个 Blender 步骤重新打开场景，不执行内嵌脚本，不回存。默认成品目录为 `app/build/generated/shiyun/assets/stage`，中间目录为 `app/build/tmp/shiyun/bamboo`。单组调试时可将 `SHIYUN_STAGE`、`SHIYUN_WORK` 分别设为独立的绝对路径，整组沿用同一对路径。仅成品进入 APK。

下表的脚本相对 `tools/art/`，按行执行。系统 Python 入口为 `python -B <脚本>`；Blender 入口为 `blender -b --factory-startup -noaudio --disable-autoexec <scene.blend 绝对路径> --python-exit-code 1 -t 4 -P <脚本绝对路径>`，额外参数放在脚本后。

| 入口 | 脚本 | 产物 |
| --- | --- | --- |
| Blender | `assets/bake.py` | 中间目录 `assets/` 的十张分区曝光 |
| Python | `assets/atlas.py` | 中间目录 `assets/atlas.jpg` |
| Blender | `assets/export.py` | `assets.glb` |
| Blender | `players/sample.py -- --geometry` | `acting/{lead,acting}.bin` 和中间目录 `players/local.npz` |
| Blender | `players/bake.py` | 中间目录 `players/{underside,empty}.png` |
| Python | `players/export.py` | 结合本次合盖模型导出 `acting/{egg,lid,plate,shell,token}.glb` |
| Blender | `lane/bake.py` | 按原始飞行轨道裁切的 `lane.glb`，内含 PNG 色阶图集 |
| Blender | `optics/aperture.py` | `optics.bin`，472 帧对焦距离、弥散圆直径和曝光时长 |
| Blender | `optics/lettering.py` | `lettering.bin`，五星和菜名的显现帧与矢量轮廓 |

用 Python 运行 `assets/test_assets.py`、`lane/check.py` 和 [演员校验](../players/README.md)。单测 `assets/test_build.py` 用临时分区检查图集是否读写指定中间目录，不依赖 Blender。

## 合盖蒸笼

- `bake.py` 以 F196 合盖姿态保留实景灯光，排除流火灯和落点替身。两次烘焙均使用 Cycles CPU、12 个样本。默认保留原场景的 OptiX 降噪；无显卡时设置 `SHIYUN_RENDER_DEVICE=CPU`，改用 CPU 上的 OpenImageDenoise 和合成器。切换降噪设备或版本可能改变贴图像素。
- `atlas.py` 生成单张 2048² sRGB JPEG。左上是盖面，右侧是提梁正面、顶面及挂结，底部是六段笼壁。图集坐标原点在左上角。
- `export.py` 保留交错篾条的顶面与厚度、双层提梁、绳结和铜扣，笼壁外轮廓合并成旋转面。世界坐标为 Blender 的 (x, z, −y)，静态双面、无光照材质，额外星光由运行时叠加。
- `test_assets.py` 直接检查成品结构、图集、索引、实体尺寸与方向，可脱离源工程运行。

取景范围是 F114–240。正投影烘焙适用于原镜头从上方俯拍到正面近摄的路径；没有笼底、开盖或背面特写所需的完整内构。
