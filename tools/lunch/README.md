# 釉里行舟 · 双版动态分镜 V21

同一片金叶、同一座桥、同一份小馄饨。先看桥洞，再看金叶怎样把视线带回桌上。两片时长均为 9 秒，每秒实算 60 帧，用「对比放映」的共始模式查看。

| 版本 | 镜头 | 出画方法 |
| --- | --- | --- |
| V21.1 | [滑釉归桌](return_glaze.py) | 4.00 秒后，水乡沿瓷碗外壁收弯，金叶掠过瓷匙，再扫向桌心。 |
| V21.2 | [借桥穿窗](through_window.py) | 3.10 秒后，彩色远岸从桥洞里显露，金叶掠水过窗，桌沿从木格后升起。 |

[共同入口](porcelain_in.py)从碗腹经纬反求桥影。两版均在 5.45 秒开始绘制新餐位，镜头向右扫出食器和餐具，6.43 秒碗足着桌。[镜头衔接](glaze_pair.py)负责视线交接，[公共摄影台](studio.py)按食器网格投影、计算漆面倒影和接触阴影。相同桌面与题字便于只比较出画方式。

在下文的准备步骤后，分别执行：

~~~powershell
python -B tools/lunch/shoot.py return_glaze app/build/lunch
python -B tools/lunch/shoot.py through_window app/build/lunch
~~~

## 午餐五案 · 动态分镜 V20

在[样片室](http://127.0.0.1:47652/)搜 V20。五片共享同一张午餐桌，结尾都端出鲜肉小馄饨。请先看首次揭晓前的一拍，再把喜欢的两支选到「对比放映」。这些是离线分镜，不会改变家庭版的开席流程。

| 版本 | 片名 | 镜头调度 | 揭晓交接点 | 总长 |
| --- | --- | --- | ---: | ---: |
| V20.1 | [釉里行舟](glaze.py) | 贴近碗腹，花瓣引路穿过青花桥洞，冲出描金弦纹 | 5.90 s | 9.20 s |
| V20.2 | [穿柳泊席](skiff.py) | 贴水倒飞跟住漆舫，船身横刹，荷盖乘势翻起 | 5.80 s | 9.40 s |
| V20.3 | [推窗走牌](wind.py) | 穿堂风掠过一排木牌，最后一块脱钩拍案 | 5.70 s | 8.80 s |
| V20.4 | [一勺金澜](broth.py) | 瓷匙舀汤，镜头钻入倾下的汤线，微距穿过油珠和热汽 | 5.70 s | 9.00 s |
| V20.5 | [瓷匙捞日](sunfish.py) | 日光成鱼，瓷匙扑空、打滑，再从碗影另一侧截住它 | 6.50 s | 9.50 s |

交接点是遮挡中切换承托物的时刻，不是第一帧看到菜的时间。每支只演一次；未做额外配乐，听得到与各自动作同步的环境声和拟音。

## 重建单片

在独立工作树根目录使用[安卓构建工具链](../../README.md)及 FFmpeg / FFprobe。Python 3.13 需有 NumPy、Numba、Pillow、OpenCV。先准备生成物，不需要 APK 或设备。以《瓷匙捞日》为例：

~~~powershell
.\gradlew.bat --offline :app:generateStage :app:prepareFeastPlates :app:prepareFeastInk :app:prepareFeastTable
python -B -m unittest discover -s tools/lunch -p "test_*.py"
python -B tools/lunch/shoot.py sunfish app/build/lunch --step look
python -B tools/lunch/shoot.py sunfish app/build/lunch
~~~

将 `sunfish` 换成同目录相应的脚本名（不含扩展名）。默认在指定输出目录生成临时画面、拟音、检查图和合片。只将完成校验的 `V版本号-片名.mp4` 放入项目产物目录的 `v版本号/animatic/`。缩略预览不需要先出整片；只改声音时可用 `--step mix` 复用上一次 `--step film` 的视频。

## 制作接口

- [studio.py](studio.py) 读取现有的午餐 GLB、柳岸、漆面、食物网格与题字。主体按三维顶点、UV 或顶点颜色做透视投影和深度测试。独立镜头可以使用自己的程序绘景、变形和遮罩。
- V20 各镜头的 `render(t, studio)` 以绝对秒返回 540 × 1200 RGB 帧。揭晓前不按菜品分叉；遮挡换底后以 `studio.final(t - reveal)` 共享食器落桌、题签和收势。
- [foley.py](foley.py) 复用项目纯拟音母带并合成环境与器物声音；[shoot.py](shoot.py) 负责按分镜帧率编码（V20 为 30 fps，V21 为 60 fps）、双声道合片、完整回读和检查图。高速镜头在每帧曝光内多次求解运动、投影和遮挡，题签与落稳的食器不做帧间混合。
