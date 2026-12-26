# V14 · 积云与近岸风卷

在同一全屏材质中依次包含 `shore.glsl`、`heaven.glsl`，用 `heaven(screen,clock,visible)` 取得显示域预乘散射与遮挡率。星核和尾丝只用 `visible`（沿当前射线到星核深度的透过率），不受岸边雾的二次遮挡。相机和星核使用 V12 原始 `sky.shot`，`airEye.w` 为焦距像素，`airStar.w` 为沿光轴深度，`eye` 为桌景坐标相机。示例见 `check-v13.mat`。

## 三种世界采样

- 高空复用 `cloud.rgba`：1536 × 1344、RGBA8，存完整密度、日光透射、穿孔密度及天光可见度。在星轴附近加入上翻的云冠、弯曲孔壁和入口薄丝。沿视线最多走 12 / 18 / 24 步，每步两次切面查询、一次噪声查询；仅穿过入口薄丝时再查一次局部湍流。
- 余雾沿天幕与桌景两套世界坐标漂移，复用 `grain.rgba`（512 × 512、repeat）。分别积分 3 / 5 / 7 步；经过杯口时附加 5 次蒸汽采样。
- 近岸复用 `bankCenter13` 的真实镜头深度和 `clock.z` 轨道刻度。在 136 < travel < 192 时才可能穿过雾脊，每条射线最多 8 / 12 / 16 步、每步两次切面查询。交替采样短曝光两侧的风移，代替离线版的五条完整子帧射线。提前退出条件包括视线离开雾脊、被地面截断及透过率小于 0.002。

`bankField.rgba` 为新增的 1536 × 896 RGBA8 世界体，5.25 MiB。与 `cloud` 一样使用线性数据、双线性过滤、clamp、无 mip。前 31 格沿风卷局部 Z 轴从 −1.125 到 1.125、步长 0.075，每格 192 × 224，8 格一行。A 存密度平方根 `sqrt(d/2)`，RGB 存晨光及天光散射色乘 `2.5*A`。末格 R 存共用笼腰处的风切噪声，GBA 存入云口三层湍流。运行时可离线使用，无帧索引或场景颜色输入。

## 重建与检查

高空用 [cloud.cpp](cloud.cpp) 重建。近岸由 [bank.py](bank.py) 编译 [density.hpp](density.hpp) 中的 CPU 密度函数，保留原噪声的融合乘加和无符号溢出。两者需要支持 C++17 和 OpenMP 的 g++，不需要 CUDA。日常使用根目录的 `build.cmd`。单独调试时，在仓库根按下列顺序执行，先生成[轨道和噪声](../comet/README.md)，再生成两张云图。

~~~powershell
$stage = if ($env:SHIYUN_STAGE) { $env:SHIYUN_STAGE } else { 'app/build/generated/shiyun/assets/stage' }
$work = if ($env:SHIYUN_WORK) { $env:SHIYUN_WORK } else { 'app/build/tmp/shiyun/heaven' }
$cxx = if ($env:CXX) { $env:CXX } else { 'g++' }
New-Item -ItemType Directory -Force $work | Out-Null
python -B tools/bake_stage.py
& $cxx -O3 -std=c++17 -fopenmp tools/art/heaven/cloud.cpp -o "$work/cloud.exe"
& "$work/cloud.exe" "$stage/cloud.rgba"
python -B tools/art/heaven/bank.py
python -B tools/art/motion/check.py
~~~

最后一行只读检查六项产物及触梁快门。另在 Windows + OpenGL 3.3 + NumPy 环境下运行 `python -B tools/art/heaven/verify.py`，以 144 × 320 检查三档穿云方向、F114 远壁和湖面露出，也检查 F145 边缘还有余雾、F220 近岸雾已离场。

另运行 `python -B tools/qa/check_shore.py`，在 90 × 200 射线上检查新版的三档掠镜：碗出现的瞬间应被包住，换岸前能看到碗口。比较相隔一格和两格时选景发生变化的点，用前后遮挡率较小值的第 1 百分位检验雾脊厚度。它检查着色器，不代替手机实录。

## 可选的原稿对比

`$source` 指向原版 V12 的 `source` 目录。若要对照密度公式，可先将 `SHIYUN_STAGE` 指向另一个输出目录，再用 `python -B tools/art/heaven/bank.py $source` 直接从原版 `volume.cu` 和 `bank.cuh` 提取并在 CPU 上计算。以下量测使用完整的三张纹理，请将 `SHIYUN_STAGE` 恢复到完整输出目录。

~~~powershell
matc -p mobile -a opengl -o "$work/check.filamat" tools/art/heaven/check-v13.mat
python -B tools/art/heaven/probe.py $source
python -B tools/art/heaven/probe.py $source --preview "$work/preview.jpg"
~~~

`probe.py` 需要 Windows OpenGL 3.3、NumPy 和原版 `sky.py` 的 CUDA 13 / NVRTC 环境（`CUDA_PATH`）；预览另需 Pillow。下面是旧版校准工具：旧版对照应在 V13 源码中运行。V14 的风速和卷边有意改动，不能用旧版的雾脊误差门槛验收。旧版默认按原片契约在 90 × 200 对比三档遮星、F169–194 雾脊换边、F182 竹纹及 F184/187 实物露出。高空误差按 12 个关键帧、黑底散射、不含星核与镜头光晕计算；F102 起实际输出还含余雾。`--old 旧版heaven.glsl` 可复现旧稿近岸遮挡缺口。预览模式在 720 × 1600 执行均衡档：首两行分别为 CUDA / GLSL 高空散射，末两行为 CUDA 雾脊遮挡率 / GLSL 含薄雾的预乘散射。打印的 GL 时间只含桌面单层绘制，不代表 Android 帧率。
