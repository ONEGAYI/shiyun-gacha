# 离线还原七份历史制作原件

当前家庭版的构建和手机开席都不需要这份 ZIP。要重做旧分镜、审片混音或核对试镜原画时，向保管人取得原件 ZIP，复制到电脑即可。以下命令在当前仓库根目录用 Python 3.13 运行，只用标准库，不联网。把示例路径换成实际位置。

## 还原到当前源码树

~~~powershell
python -B tools/archive/originals.py restore "E:/食运归档/originals.zip"
~~~

脚本先核对完整归档和七个目标位置，再按下表的相对路径补齐缺件。已有文件内容相同就跳过；任一文件内容不同则整批停止，另选干净目录即可。写入出错时会撤回本次新增的文件和空目录。清单只留在 ZIP 中。

## 还原到旧快照或空目录

即使旧快照里没有还原工具，也可以从当前仓库运行同一条命令，把 `--root` 指向旧快照的根目录：

~~~powershell
python -B tools/archive/originals.py restore "E:/食运归档/originals.zip" --root "D:/复建/旧快照"
~~~

要先试还原，可将目标换成空目录，例如 `--root build/originals-check`。工具只补这七件，其他源码和素材仍取自对应版本。当前仓库[按这七条完整路径忽略还原件](../.gitignore)；旧快照可能把它们显示为未跟踪文件，不要重新提交。

| 还原路径 | 何时需要 |
| --- | --- |
| `art/gust/d.png` | [早雀试镜](../tools/gust/PAINT.md)的第四幅带餐盘原画 |
| `art/celestial/hand.png` | [天外一筷](../tools/triptych/README.md)的透明握筷原画 |
| `art/audio/skyguest.wav` | [《云上来客》混音](../tools/triptych/skyguest.py)的配乐原轨 |
| `art/fold/04.png` | [折夜 F194](../tools/fold/NIGHT.md)开匣构图与灯色参照 |
| `art/audio/hand-fold.wav` | [折夜 V30.2](../tools/fold/crease.py)的折纸拟音素材 |
| `art/audio/score.wav` | [原版](../tools/art/sound/mix.py)和[晨光版](../tools/triptych/morning.py)的配乐原轨 |
| `art/audio/air.wav` | [原版](../tools/art/sound/mix.py)和[旧分镜](../app/animatic.gradle)的风声素材 |

## 保管人制作归档

在七件齐全的源码树中执行，ZIP 存到仓库外。也可用 `--root` 指向保有完整原件的另一份源码树。

~~~powershell
python -B tools/archive/originals.py create "E:/食运归档/originals.zip"
~~~

只读原件，不改 Git，不覆盖已有 ZIP。归档后先用上面的空目录命令试还原，再另存一份备份。原件 ZIP 保存的是这一次的七份文件；需要不同版本时，分别命名保存。

[归档工具](../tools/archive/originals.py)只接受七个固定路径和一份 `manifest.json`，拒绝多项、缺项、重名及链接。每个文件非空且不超过 16 MiB。清单按路径记录字节数和 SHA-256，用于还原前核对传输完整性。请保留工具生成的原始清单，并从可信来源取得归档。

不需要真实原件即可运行[回归测试](../tools/archive/test_originals.py)：`python -B -m unittest -v tools.archive.test_originals`。
