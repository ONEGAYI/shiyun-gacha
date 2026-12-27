# 菜市食器 · 首页模型

Gradle 从本目录的 Python 源码生成五件 GLB，再随应用打包。模型不需要输入图片、[远岸插画](../illustrations/README.md) 或摊位配置，手机断网也无需补下载。

只调器型或釉色时，在独立工作树根目录运行下列命令。使用 Python 3.13 和[项目锁定的依赖](../requirements.txt)。

```powershell
$art = 'tools/art/porcelain'
$work = New-Item -ItemType Directory -Force 'app/build/tmp/shiyun/porcelain'
$env:OPENBLAS_NUM_THREADS = '1'
foreach ($step in 'market', 'check', 'preview') {
    $log = Join-Path $work.FullName "$step.log"
    python -B "$art/$step.py" > $log 2>&1
    $code = $LASTEXITCODE; Add-Content $log "EXIT=$code"
    if ($code) { throw "请检查 $log" }
}
```

生成、校验和预览共用 `SHIYUN_STAGE/market`，默认是 `app/build/generated/shiyun/assets/stage/market`。预览图写入 `SHIYUN_WORK/contact.jpg`，默认在 `app/build/tmp/shiyun/porcelain`；也可给 `preview.py` 传一个输出文件路径。预览不进入应用。

- [market.py](market.py) 定义参数化器型和摆放。可带一个或多个模型名，例如 `market.py noon night` 只重建两个主角。每份有独立随机种子。
- [rice_spoon.py](rice_spoon.py) 定义瓷匙内外截面和沿口菱纹。`surface()` 供手机烘焙；`surface(dense=True)` 只加密同一曲面，供微距拍摄。
- [ink.py](ink.py) 用矢量笔触和淡墨分层绘制环绕青花，按角度和高度施到碗身。[glaze.py](glaze.py) 按表面坐标、法线、环境遮挡和主机位反射烘焙材质；高光位置为初始机位的近似，随视角的动态光由舞台补充。
- [kiln.py](kiln.py) 将参数岛打包成一张 sRGB JPEG，写出单网格、单 primitive、双面 unlit GLB。坐标 Y 朝上、Z 朝观众。静态半球遮挡不包含桌面，接触影由舞台绘制。
- [check.py](check.py) 回读全部模型，检查索引、UV、图集、实体高度、接触尺寸和总预算，以及烘焙前的管面、叶片朝向和筷尖着地。[preview.py](preview.py) 从 GLB 回读三维数据，以深度缓冲渲染正面和两侧，未叠加舞台背景、接触影、蒸汽和 UI。早餐笼子由舞台单独提供。

| 资产 | 接触参数（桌面 Y=0，位置按 X、Z） |
| --- | --- |
| noon | 圈足半径 0.45，碗口高 0.855，汤面高约 0.766 |
| night | 圈足半径 0.565，锅口高 0.739，蒸汽从盖前缝 (X=0, Y=0.815, Z=0.71) 附近出 |
| atbreakfast | 豆浆碗 (-1.21, -0.82)，底半径 0.19；筷子中心线 (-1.495, 1.462) 至 (-0.437, 1.08) |
| atlunch | 瓷匙 (0.73, 1.03)，影半径约 0.12；筷子中心线 (-0.285, 1.48) 至 (-1.36, 0.613) |
| atdinner | 瓷匙同午餐，酱碟 (-1.21, -0.72)，底半径 0.19 |

## 青花瓷汤匙 · 形制参照

长宽按[景德镇青花瓷匙的标尺实拍](https://cbu01.alicdn.com/img/ibank/O1CN01pOLwvY28wg8aesLw7_!!2215138967997-0-cib.jpg?__r__=1669722260586)取 13 × 4.5 厘米。轮廓对照[玲珑瓷匙的正反面](https://muratashokai.theshop.jp/items/96788245)、[中式白瓷汤匙侧影](https://www.chefstation.com.my/product/por-chinese-soup-spoon-5inch/)和[景德镇瓷匙多角度图](https://www.mountainairevintage.com/listing/906652950/jingdezhen-chinese-spoon-dragon-pattern)。后三组不是标尺图的同一型号，弯颈、腹深、圆唇和柄高由实物轮廓拟合，青花由代码绘制。生产不读取网络或商品图。

1. 母型坐标单位为厘米，Z 朝上。由匙尖沿 +Y 方向排 29 个控制环，环内从外底翻过圆唇接到内底。平底支住重心，柄内凹槽延至尾端。
2. 手机低模使用 2,793 个顶点、5,280 个三角形。首页沿用既有匙心和筷子位置。微距版在相同坐标系下加密，收合两端和底缝，组装成闭合网格。
3. 用 `python -B tools/art/porcelain/test_rice_spoon.py` 检查内外法线、接触面与重心、两档采样及釉线位置。纹样或形体改动后按上文重建并回读 GLB。
