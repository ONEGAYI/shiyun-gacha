# 家庭版 APK 体积对账

拿到两个 APK 就能比较，不用重新构建。把下面的路径换成本地文件，在仓库根目录运行。只需 Python 3.13 标准库，不联网、不解包、不改 APK。

~~~powershell
python -B tools/release/apk_size.py build/distribution/family-unsigned.apk
python -B tools/release/apk_size.py build/current.apk --baseline build/previous.apk --json build/reports/compare.json
~~~

**最终结论看同口径的已签名 APK**：正式家庭版、同一组 ABI，比较整个文件的字节数。目标为 60–80 MiB，只设上限。用 `--baseline` 指定对照包，脚本不内置历史测量值。差额是候选减基线，负数表示缩小。

[本地和云端发行](releasing.md)在 [stage](../tools/release/distribution.py) 暂存后自动计量本次 **未签名** 的 `family-unsigned.apk`，更新 `build/reports/apk-size.md` 和 `build/reports/apk-size.json`。报告不进入暂存目录，也不上传。若报告写入告警，直接用第一条命令重测现有文件，不要沿用旧报告。

## 看哪里省下了空间

- **包内 B** 是 ZIP 目录记录的 `compress_size`；**压缩前 B** 是 `file_size`。以字节计算，MiB 只作显示（1 MiB = 1,048,576 B）。一级分类的包内字节之和，加上 ZIP 文件头、目录、对齐填充及 APK 签名块等开销，等于文件大小。JAR 签名相关条目已在一级分类中，不再算进开销。
- **官方资源包** 分三行：食运家常、饮品与汤、西餐分别对应 `assets/packs/` 下的 `base.sypack`、`drinks-soups.sypack`、`western.sypack`。每包只计 APK 里的 ZIP 条目，不再加独立附件或内层文件。菜单、用户导入的包和其他手机数据不计入 APK。
- **三餐** 对应 `assets/sparrow/`、`assets/noon/`、`assets/fold/`。每餐的音轨、场景与轨道、整屏序列帧分别计量，晚餐另列旧遮罩。午餐重投影素材属于场景。子项已计入上级，原生库按 ABI 拆分也一样。
- **舞台与材质** 合计 `assets/stage/` 和 `assets/materials/`。首页保留 `stage/market/`、`stage/assets.glb`、`stage/grain.rgba` 和 `black`、`breath`、`canal`、`passage`、`vessel` 五种材质，其余列作旧舞台。旧审片与散装食器另列。

与只有食运家常的旧版对账时，旧版两个主题包均记 0 B。比较[全部随附餐品](base-pack.md)的净变化，要合看三行差额，避免把从基础包移入主题包的餐品误算成节省的空间。JSON 中对应的分组键为 `base_pack`、`drinks_soups_pack` 和 `western_pack`。

要查哪道菜变大了，先确认两个版本各自的[随附包快照](../art/official.lock.json)，再比较对应批次[实包清单](base-pack.md#准备随附包) `catalog.csv` 中各餐品的 `packed_bytes`。这是 `.sypack` 内的压缩字节，不含共享文件和 ZIP 头，不能拿单菜合计代替 APK 内的三行实测。

## 可选检查

~~~powershell
python -B tools/release/apk_size.py build/current.apk --check --json build/reports/candidate.json
~~~

默认只诊断。显式加 `--check` 后，**候选超过 83,886,080 B 或命中禁带路径** 时，仍输出报告并返回 `1`；基线不参与判定。正常返回 `0`，参数或文件错误返回 `2`。发行暂存不启用此门禁。

[路径检查](../tools/release/apk_size.py)列出三餐 `frames/`、`fold/cover.bin`、旧舞台、`animatic/`、`triptych/`、旧版 `plunge.ogg` 和 `board_mix.ogg`、散装 `feast/mesh/` 和 `feast/catalog/`，以及常见视频扩展名。它只看 ZIP 路径；改名的序列帧或拼成图集的整屏画面仍须核对资源生成与播放代码。签名、餐品完整性和实际观感由各自的发行检查与演出验收确认。

JSON 的 `current` 和可选 `baseline` 各含 `apk_bytes`、`stored_bytes`、`raw_bytes`、`overhead_bytes`、`groups` 和逐条 `entries`。按 `entries[].issue` 非空筛出残留，连同每张图的路径和字节数都能查到。`passed` 表示候选是否满足以上两项检查；有基线时 `delta_bytes` 给出整包差额。
