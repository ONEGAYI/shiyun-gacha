# 早雀打滑 · V24 横柄脱扣

这版灰模用 9 秒检验小雀踩闩、悬挂和脱手的受力。雀脚踩下横柄，短舌脱扣后，风推开单扇窗。[V26](../gust/BLOCKING.md) 改为湿石打滑、风开双窗；早餐定稿见[早雀制作入口](../gust/PAINT.md)。

## 对照动作

[动作与摄影](motion.py)按厘米和秒编排，X 向右、Y 进屋、Z 向上。影片 540 × 1200、30 fps，F0–269 对应 Blender 第 1–270 帧。

- **压杆**：第三啄前向球头跳 3 cm，2.53 秒落脚。F81 仍见斜柄，F82–93 切到轴另一侧看短舌抬出 U 形扣。[柄轴](joinery.py)在 `(-16, -9.5, 33)`，球心距轴 22 cm。
- **失足**：F94 起两脚先后滑动，F108 只剩一爪抓住柄颈，F130 脱手。[爪子](feather.py)跟随杆轴，握紧时掌底离轴 0.85 cm，脱手后的下落才按重力计算。
- **进屋**：4.80 秒[帘子](curtain.py)先鼓，5.16 秒窗扇绕右铰链 `(42, 0, 0)` 外开，最大 81°，回落至 77°。F185 系带掠镜，F203 雀从台下探回，镜头转向[占位餐碟](kitchen.py)（底心 `(0, 41, -2)`，直径 24 cm）。

## 从源码重建

在独立树根目录运行。用 Python 3.13、NumPy、FFmpeg 和 Blender 5.3.1，命令从 PATH 查找。渲染默认用 OptiX；改用 CPU 可先设 `$env:SHIYUN_RENDER_DEVICE='CPU'`。每次使用新目录，[合片器](finish.py)会重写同名输出。

~~~powershell
$out = (New-Item -ItemType Directory -Path build/v24 -ErrorAction Stop).FullName
function Run-Step($name, $exe, $argv) {
    & $exe @argv *> "$out/$name.log"
    $rc = $LASTEXITCODE
    Add-Content "$out/$name.log" "EXIT=$rc"
    if ($rc) { throw "检查 $out/$name.log" }
}
Run-Step paths python @('-B','-m','unittest','discover','-s','tools/sparrow','-p','test_[mf]*.py','-v')
foreach ($part in 'feather','joinery','kitchen') {
    Run-Step $part blender @('-b','--factory-startup','--python-exit-code','1','-P',"tools/sparrow/test_$part.py")
}
Run-Step film blender @('-b','--factory-startup','--python-exit-code','1','-P','tools/sparrow/film.py','--',$out,'--samples','24','--save')
Run-Step framing blender @('-b',"$out/V24.blend",'--python-exit-code','1','-P','tools/sparrow/test_framing.py')
Run-Step reel python @('-B','tools/sparrow/finish.py',$out)
~~~

[总装](film.py)保存 `V24.blend`。只查动作时在 `--save` 后追加 `--frames 72 81 89 117 122 129 163 185 187 204 269`，跳过 `reel`。合片需要 `0000.png` 至 `0269.png` 和仓内[拟音母带](../../art/audio/foley.wav)，输出 `wind.wav` 与 `V24.mp4`，不需旧片。
