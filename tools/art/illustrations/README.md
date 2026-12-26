# 三餐远岸、揭晓与题字

[bake.py](bake.py) 从仓库根目录下的 `art/illustrations/` 读取三张 PNG 原画，生成五张随应用打包的 WebP。无需连接绘图服务。只重建插画时，在仓库根目录运行：

```powershell
python -B tools/art/illustrations/bake.py
python -B tools/art/illustrations/test_bake.py
```

使用 Python 3.13 和带 WebP 编码器的 ImageMagick 7（复建验证版本为 7.1.2-29 Q16-HDRI）。默认从 PATH 调用 `magick`，也可以把环境变量 `MAGICK` 设为可执行文件的绝对路径。[测试](test_bake.py) 另需 Pillow，使用临时目录独立验证输出清单、取景和题字透明通道。

| 原画 | 处理 | 输出 |
| --- | --- | --- |
| `horizons.png` | 从 (3,3)、(727,3)、(1451,3) 各裁 718×718，质量 96 | `bridge.webp`、`willow.webp`、`festival.webp` |
| `fortune.png` | 取双联画右幅，从 (597,3) 裁 592×1316，质量 96 | `fortune.webp` |
| `wordmark.png` | 裁去透明边缘，等比缩至宽 1100，直接编码，质量 97 | `wordmark.webp` |

三张远岸写入 `SHIYUN_STAGE/market`，揭晓与题字写入 `SHIYUN_RES/drawable-nodpi`。默认两个根目录分别为 `app/build/generated/shiyun/assets/stage` 和 `app/build/generated/shiyun/res`。ImageMagick 临时文件使用 `SHIYUN_WORK`，默认为 `app/build/tmp/shiyun/illustrations`。
