# 晚餐四案 · V27 离线分镜

四案固定用红烧肉饭比较揭晓动作。单片 9 秒，720 × 1280，30 fps，只有拟音；四联片按帧同步，无声。旧片已移出片库。《折夜成席》后来改用[三维灰模](../fold/README.md)，[晚餐 1.0](../fold/NIGHT.md) 不依赖这批试拍素材。

| 版本与脚本 | 关键动作（从 F0 起） |
| --- | --- |
| [V27.1 坠阳拉灯](sun.py) | F120 夕阳压下木珠，F141 脱扣泼光，F210 落碗 |
| [V27.2 折夜成席](paper.py) | F127 弯月落印，F180 四页扑平，F207 碰瓷 |
| [V27.3 影先开席](shadow.py) | F106 器影扑空，F182 钻回碗底，F195 落瓷 |
| [V27.4 万灯择一](lights.py) | F173 江灯收环，F198 碗沿合焦 |

## 另有原图时重建

[共用摄影台](stage.py)需要同一目录下的空桌背景 `room.png` 和透明食器图集 `bowls.png`（1122 × 1402，四通道，上空碗、下满碗）。两张图由内置生图工具绘制，未入库，也不在[七件历史原件](../../docs/archive-originals.md)中。若另有旧版产物备份，可查 `v27/art/`；缺图就无法按原样重建单片。

四案创意来自 AGY CLI 的 Gemini Neon XHigh，原提案见 `git show 3917f79:tools/supper/BOARD.md`。

在独立工作树根目录准备 Python 3.13、[Python 依赖](../art/requirements.txt)和 FFmpeg。四联片标题另用 Windows 字体 `simkai.ttf`、`msyh.ttc`。[制片脚本](reel.py)从 `--root` 直接读图，调用[拟音台](../lunch/foley.py)和[纯拟音母带](../../art/audio/foley.wav)，不调用在线服务。

~~~powershell
$art = Read-Host '包含 room.png 和 bowls.png 的目录（不带引号）'
$out = 'build/supper/v27'
New-Item -ItemType Directory -Path $out -ErrorAction Stop | Out-Null
python -B tools/supper/reel.py $out --root $art *> "$out/render.log"
$rc = $LASTEXITCODE; Add-Content "$out/render.log" "EXIT=$rc"
if ($rc) { throw "$out/render.log" }
~~~

默认生成 `V27.1.mp4` 至 `V27.4.mp4`、同名 WAV 和四联片 `V27.mp4`。只出第二案，在重定向前加 `--take 2`。只重做四联片时，把四支同名单片的副本放进新的 `$out` 目录，运行 `python -B tools/supper/reel.py $out --compare-only`，不读原图。
