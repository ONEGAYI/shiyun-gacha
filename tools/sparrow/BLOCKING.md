# 早雀打滑 · V24 灰模动态分镜

[在本地样片室播放](http://127.0.0.1:47652/#fe9aa5f01fba5897b35580e26d6b44cc) · [对照 V23.4](http://127.0.0.1:47652/#6fffe01ef88a50579da393dffed07e52)

在 Blender 中打开归档的 `v24/study/V24-早雀打滑.blend`，按小键盘 0 进相机视图，在时间轴标记处拖帧。影片为 540 × 1200、30 fps、9 秒。文中的 F0 对应 Blender 第 1 帧。此版核对受力和镜头，使用灰模和动作拟音；早餐盘只作占位，不替换手机中的演出或菜单。

## 看片位置

| 影片时间 | 要看什么 |
|---|---|
| 0–2.53 秒 | 雀先落上横柄。第三声前蹲低，再向球头跳 3 cm，脚离开时杆先回弹。 |
| 2.53–3.13 秒 | 落脚压杆，F81 仍能看到脚和斜柄。F82 切到轴的另一侧，短舌向上离开 U 形扣。 |
| 3.13–4.80 秒 | 两爪先后滑动，一爪扣住球头前的柄颈。向上扑了一次，抓不住才往窗台外掉。 |
| 4.80–6.43 秒 | 屋内先鼓起帘子，5.16 秒后窗扇向外转。摄影机向左避开窗扇，滚边从下往上揭开桌面。 |
| 6.43–9 秒 | 雀从窗台下探回，停在窗台。跟着它的视线，镜头自行进屋看早餐。 |

## 制作与改拍

- [动作与镜头](motion.py)用厘米和秒。角色表演、杆角、风与开窗先按节拍编排，抓握处沿杆局部坐标走，脱手后的一段按重力抛落。不是全片刚体仿真。
- [机械结构](joinery.py)的长柄轴在 (-16, -9.5, 33)，球心距轴 22 cm；7.5 mm 半径的短舌抬起越过固定扣。窗扇绕右铰链 (42, 0, 0) 沿正 Z 轴向室外转，峰值 81°，停在 77°。相机在室外负 Y 一侧，右为 X，上为 Z。
- [麻雀](feather.py)的近爪、远爪分开定位。两脚目标是柄的轴线，握住时掌底高出 0.85 cm；回到窗台时爪趾展开。[厨房](kitchen.py)的桌面顶 Z = -2，餐碟中心 (0, 41, -2)，直径 24 cm。
- [帘与系带](curtain.py)按形态键变形，带子按 56 cm 弧长计算。[总装](film.py)把角色、窗扇和镜头运动烘进场景。[合片](finish.py)使用仓库的纯拟音素材，不需要旧样片。
- 测试：[动作](test_motion.py)、[拟音与帧数](test_finish.py)使用常规 Python；[雀](test_feather.py)、[扣](test_joinery.py)、[桌](test_kitchen.py)及[镜头边界](test_framing.py)在 Blender 内执行。

## 从源码重建

在独立工作树的仓库根运行。使用 Blender 5.3.1、支持 OptiX 的显卡、Python 3.13 与 NumPy、FFmpeg。输出目录使用本次任务的空目录，不写进仓库。

~~~powershell
$out = 'D:/CODE/temp/shiyun-gacha/v24-rebuild'
New-Item -ItemType Directory -Path $out -ErrorAction Stop | Out-Null
function Run-Step($name, $exe, $argv) {
    & $exe @argv *> "$out/$name.log"
    $rc = $LASTEXITCODE
    Add-Content "$out/$name.log" "EXIT=$rc"
    if ($rc) { throw "检查 $out/$name.log" }
}
$blender = 'D:/APP/_ForArt/Blender/blender.exe'
Run-Step paths python @('-B','-m','unittest','discover','-s','tools/sparrow','-p','test_[mf]*.py','-v')
foreach ($part in 'feather','joinery','kitchen') {
    Run-Step $part $blender @('-b','--factory-startup','--python-exit-code','1','-P',"tools/sparrow/test_$part.py")
}
Run-Step film $blender @('-b','--factory-startup','--python-exit-code','1','-P','tools/sparrow/film.py','--',$out,'--samples','24','--save')
Run-Step framing $blender @('-b',"$out/V24.blend",'--python-exit-code','1','-P','tools/sparrow/test_framing.py')
Run-Step reel python @('-B','tools/sparrow/finish.py',$out)
~~~

只查动作时，给 film.py 的输出参数末尾加 `--frames 72 81 89 117 122 129 163 185 187 204 269`。这些帧不够合片。完整合片为 `V24.mp4`，归档到 `v24/animatic/` 即可被样片室发现。
