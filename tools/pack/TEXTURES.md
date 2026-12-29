# 只换蛋纹，保留青花碟

先按[青花碟示例](MODEL.md#先做一盘茶香卤蛋)做出 `build/tea.sypack`。在工程根目录运行：

~~~powershell
python -B tools/pack/egg_patterns.py build/patterns
.\shiyun-pack.cmd validate build/patterns/teahouse-red.sypack --against build/tea.sypack
.\shiyun-pack.cmd validate build/patterns/teahouse-mint.sypack --against build/tea.sypack
~~~

[示例脚本](egg_patterns.py)用 NumPy 和 Pillow 生成两组可编辑的源目录和对应的包。第一组 `teahouse-*` 用于示例的「茶香卤蛋」；另一组 `shiyun-*` 可以直接用于[食运家常的茶叶蛋](../../docs/base-pack.md#只替换正式茶叶蛋的蛋纹)（`shiyun:food/egg`），不必安装教学示例。两组都不注册菜。只把目标组的包传到手机，不用传源目录。

## 自己画一张

每份替换包只要两个文件。示例在 `build/patterns/teahouse-red/` 下：

1. `assets/teahouse/food/egg/textures/egg.png`：替换为自己的静态 PNG。示例将蛋壳绕一圈从左铺到右，蛋底在图上方，蛋尖在图下方。左右边缘的纹路要接得上。不要把盘子画进来，也不要把场景灯光烘到图上。
2. `manifest.json`：另取一个包 ID、名称和作者。保留原餐品的目录和槽名。

~~~json
{
  "format": 1,
  "id": "@myshop/red",
  "name": "红曲云纹",
  "version": "1.0.0",
  "authors": ["我家"],
  "textureLayouts": {
    "assets/teahouse/food/egg/textures/egg.png": "egg-v1"
  }
}
~~~

~~~powershell
.\shiyun-pack.cmd validate build/patterns/teahouse-red --against build/tea.sypack
.\shiyun-pack.cmd build build/patterns/teahouse-red -o build/my-red.sypack
~~~

`textureLayouts` 可选。键必须是**本包里实际提供的贴图完整路径**，不能只写 `egg.png`，也不能替别的包标注。值与模型槽一样，使用无首尾空白的非空单行文字，最多 255 个 UTF-8 字节。若自己做的包同时含模型和贴图，`import --layout` 记录的是模型的期望布局，给 PNG 标注布局时仍需在清单中填写这个字段。

## 为什么有的图没出现

手机先选生效的 `model.tray`，再为每个有 UV 映射的槽从上往下分别找图。模型和图都声明了布局且不同，才跳过这张图；任一方没写都不会判定冲突。没有合适贴图时使用模型原色。旧版 TR01 的整张内嵌图集没有独立槽，不能把蛋纹贴满整盘。没有模型的菜仍用图片签或菜名签。

`validate` 会对照同包模型；加 `--against` 可以另给一份下层模型包或源目录。比如上面的薄荷纹声明 `egg-v2`，示例模型要求 `egg-v1`。提示会列出包 ID、文件、槽和两个布局。冲突只针对这套搭配，文件本身仍可安装。手机在「设置 → 资源包」里点包名看当前原因和实际来源。

## 在同一部手机上对照

先导入基础包，选一道目标菜，保存为只抽一份的测试菜单。用同一餐段、同一画质依次取菜单小图、完整揭晓和入格画面。每次换序或停用后点「应用更改」。另起一餐再看新配置，正在播放的那桌沿用开席时的版本。

| 从上往下的顺序 | 菜单和上桌应看到 |
|---|---|
| 基础包 | 原茶纹，青花碟 |
| red、基础包 | 红曲云纹，盘子不变 |
| mint、red、基础包 | 提示布局冲突，仍是红曲云纹 |
| mint、基础包、red，或停用 red | 恢复原茶纹。只在草稿里下移再取消则仍是红曲 |

把 red 放回基础包上方，断网重开应仍是红曲。gold 与 red 同包 ID，版本为 `1.1.0`，可用来对照更新后的金桂蜜纹和回退后的红曲。核对菜名下的餐品 ID、图鉴来源、菜单份数和降权设置；换纹不换菜、不另添一份。保留同一场景的声音设置，再看跳过、整餐重抽；要试「换一道」，另加一道同类菜。
