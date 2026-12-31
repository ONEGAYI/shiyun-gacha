# 本地发版，云端备用

日常发布用开发机完成三餐烘焙、检查、签名和上传。**推标签只标记源码，不触发全量烘焙或公开发布**。维护者在独立、干净的工作树内操作。制作自己的菜请看[资源包指南](pack-developer.md)。

| 入口 | 做什么 | 公开发布 |
| --- | --- | --- |
| PR 到 main 或推送 main | 日常 CI：编译家庭版，检查逻辑、资源包格式、发行工具和各变体的任务依赖。只改指定说明文档时查版本、日志、链接、清单和制作示例 | 否 |
| 本机 `local.py v1.2.3` | 用本地标签完整构建，检查并暂存未签名 APK 和发布材料 | 否 |
| 本机 `local.py v1.2.3 --publish --keystore …` | 核对远端，构建、签名、验签，再上传并回读 | 是 |
| Actions → **CI** → Run workflow | 指定食品仓成品地址，用托管机 CPU 完整构建，不签名 | 否 |
| 手动对版本标签运行 **Release** | 指定同一批成品的地址，在云端完整构建、签名、发布 | 是 |

## 日常检查与完整验收

[日常 CI](adr/0014-code-check.md) 不下载官方包或 Blender，不安装制片用系统包、不烘焙三餐。只缓存 Gradle 和 pip 依赖。仅当[差异判断](../tools/ci/scope.py)确认所有改动都是允许的说明文档时，才跳过 Android；历史缺失、混合改动仍跑代码检查。

所有 CI 路径先做以下文档检查。本地在仓库根目录用 Python 3.13 运行，无需下载依赖：

~~~sh
python -B -m unittest -v tools.ci.test_doc_links tools.ci.test_doc_contracts
python -B tools/ci/doc_links.py
~~~

- [链接检查](../tools/ci/doc_links.py)按 Git 索引核对路径大小写，读取工作树正文。新增目标先加入索引。检查单行链接、图片、块首引用定义和 Markdown 章节；跳过 `fixtures/`、`testdata/`、`docs/archive/` 下的文档，不访问外网或本机片库。复杂嵌套、跨行行内代码和任意 HTML 需人工确认。
- [清单检查](../tools/ci/test_doc_contracts.py)核对[原件还原表](archive-originals.md)、还原脚本与忽略项；用[随附包快照](../art/official.lock.json)核对[餐品清单](base-pack.md#餐品清单)的原件键、餐品 ID、菜名、推荐分类和所属包。面数与画质仍看实际构建报告。

在本机复现日常 Android 检查（Windows 用 `gradlew.bat`）：

```sh
./gradlew -PshiyunDistribution=true -PshiyunCodeOnly :app:testProbeUnitTest
```

这个入口直接用两张首页原画编译资源 ID，输出在 `app/build/code-check/`，不能组装 APK。需要真实模型、摄影表或资源包的 JUnit 测试标记为 `BakedAssets`，仅此入口排除。修改制片、模型或打包流程后，用下方本机预演或手动完整 CI 检查实包、全部单测、Lint 和未签名 APK。普通构建和发版不加这个开关。

### 完整构建用哪批餐品

在本机[准备随附包](base-pack.md#准备随附包)：将餐品仓 `shiyun-food` 交付的七个文件放到应用工作树根目录的 `official/`，或设置 `SHIYUN_OFFICIAL` 指向那批成品的绝对目录。文件可以离线转交，不需要在发版机检出餐品仓。只有本地文件时，选本机预演或本机发版。

本机和云端都先运行 `:app:prepareBasePack`，按应用仓的 `art/official.lock.json` 核对三份包、`catalog.json` 和出厂报告 `catalog.csv`、`plates.json`、`bowl.json`。缺件或不符时，取回与当前提交匹配的整批文件，不要改锁。报告在 `app/build/reports/base-pack/`，Python 与 Android 使用同一批 `app/build/packs/` 下的成品：

| 官方包 | 成品文件 | 实包测试变量 |
| --- | --- | --- |
| 食运家常 | `base.sypack` | `SHIYUN_BASE_PACK` |
| 饮品与汤 | `drinks-soups.sypack` | `SHIYUN_DRINKS_SOUPS_PACK` |
| 西餐 | `western.sypack` | `SHIYUN_WESTERN_PACK` |

配方几何、米粒与饭面的贴合、模型和题字与原件的逐项比对，在餐品仓[出厂前完成](base-pack.md#手机出厂标准)。应用仓验收目录与实包、体积和画质报告、手机导入与覆盖，还会解压[制作套件](../tools/release/creator_kit.py)，用独立示例从配方做到成品。

## 维护者首次准备

- 按 [README 构建环境](../README.md#在电脑上一键构建) 准备工具与依赖。另装 `python -m pip install PyYAML==6.0.3`。使用 JDK 17，设置 `JAVA_HOME` 和 `ANDROID_HOME`，SDK Build Tools 36.0.0 必须可用。默认使用本机 OptiX；仅无显卡时指定 `SHIYUN_RENDER_DEVICE=CPU`。不改变帧数、分辨率或采样数。
- 正式上传使用已登录 github.com 的 GitHub CLI，需支持 `gh api --slurp`，且有此仓库的内容读写权限，以便检查同名草稿。限制 main 和 `v*` 的写权限，只对已审查合入 main 的可信提交发版。
- 沿用首发证书，保管好**仓库外**的 PKCS12 文件和密码备份。脚本用已发布 v0.9.0 的公开证书指纹验签；临时证书、debug 证书或多个签名者都不能发布。改指纹不是密钥轮换，不能保证旧手机覆盖升级。
- 本机默认由 Android SDK 交互询问密码。也可在 Windows 上显式指定当前账户用 `Export-Clixml` 加密保存的 PSCredential 文件，要求单密钥 PKCS12、库和私钥密码相同、系统带 Windows PowerShell 5.1 与 .NET Framework 4.x。凭据只供签名子进程使用；不要把密码放在脚本、参数、日志、环境文件或聊天里。换机或重装前确认另有可恢复备份。

## 准备一个版本

1. 平时将用户可感知的变化写在 [CHANGELOG.md](../CHANGELOG.md) 顶部的 `## Unreleased - 开发中`。发版时在它下面新建版本段，把条目转入该段，留下空的开发中标题。标题不带 v 和方括号，日期写实际发版日；先写一两句概述，再用「新增、改进、修复」分类。大主题下分条写，普通小改进直接列一行。只写有内容的分类。下面仅演示格式，不代表已发布版本：

   ~~~markdown
   ## Unreleased - 开发中

   ## 1.2.3 - 2026-12-29

   这次可以先把菜单收下，缺少的餐品稍后再补。

   ### 新增

   **离线补包**（[#11](https://github.com/ONEGAYI/shiyun-gacha/issues/11)）

   - 导入前能看到缺哪些餐品。
   - 没装包也能先抽，装好后原格自动恢复。
   ~~~

2. 修改 [app/version.properties](../app/version.properties)：`versionName` 与最新版本段一致，`versionCode` 是递增正整数。三份官方包各自计版。更新随附内容时，在餐品仓递增有变化的包的 `version`，按[从制作原件重建](base-pack.md#从制作原件重建)验收，再把新快照随应用改动一起提交。普通发版不重制餐品，也不更新锁。
3. 提交前在仓库根目录检查格式并预看正文，例中的版本号要换成计划发布的版本。正文保留原有 Markdown，发版时再附安装、换包、制作指南；不把开发中或历史版本的条目发出去。

   ~~~powershell
   python -B tools/release/notes.py check
   python -B tools/release/notes.py extract --tag v1.2.3 --output build/preview.md
   ~~~

4. PR 合入后检查主线 CI。把下面的 `v1.2.3` 换成真实版本号，选定提交并建立独立工作树。在已有标签上恢复时跳过创建步骤，先确认它仍指向原提交，不移动标签。已发布的旧版本标签也要同步，才能检查 Android 版本号递增；若发现同名标签指向不同内容，先排查，不能强制覆盖。

~~~powershell
git fetch --prune origin --tags
git log -1 --oneline origin/main
git tag -a v1.2.3 origin/main -m "食运降临 v1.2.3"
git worktree add --detach ../release-1.2.3 refs/tags/v1.2.3
cd ../release-1.2.3
~~~

在新工作树里[指定成品目录](#完整构建用哪批餐品)。若已经把文件放在新工作树的 `official/`，省略第一行。只想看本机结果时才执行第二行：

~~~powershell
$env:SHIYUN_OFFICIAL = (Resolve-Path "E:/shiyun-food/build/release").Path
python -B tools/release/local.py v1.2.3
~~~

输出在 `build/distribution/`，包括未签名的 `family-unsigned.apk`、三份官方包、开发者套件和 `notes.md`。不覆盖已有预演目录。正式发布不拿旧预演目录上传。`--offline` 只限制 Gradle 依赖解析，首次必须备齐缓存，正式发版仍须联网。

本机和云端共用[暂存检查](../tools/release/distribution.py)：逐包校验格式、包 ID、版本和能否单装，对照锁检查清单与 SHA-256，再与 APK 中 `assets/packs/` 下的同名文件逐字节比对。缺包、多包、同名重复或内容不一致时都不能交给签名步骤。交接前还会按套件源文件核对 ZIP 的文件清单和每项内容。

## 正式发布，只选一条路

确认主线未前移、没有其他人正在发同一版后，推送**这一个**标签。若已推送，不要重复推。

~~~powershell
git fetch --prune origin --tags
git log -1 --oneline origin/main
git log -1 --oneline HEAD
git push origin refs/tags/v1.2.3
~~~

### 首选：在本机完成

在上述独立工作树里运行。示例路径是占位符，换成你保管的文件。交互签名时只输入给 SDK，不用生成新的密钥。

~~~powershell
python -B tools/release/local.py v1.2.3 --publish --keystore "E:/keys/shiyun-release.p12"
~~~

使用 Windows 加密凭据时，在**同一条命令**末尾加 `--credential "E:/keys/shiyun-release.credential.xml"`，不要把两种方式各跑一次。命令明确指定哪个文件才会使用它，不自动搜索个人目录。上传使用本次独立暂存的五份附件和完整说明，退出后释放临时目录。

### 备用：在云端手动执行

**云端完整构建**需要已有的公开 HTTPS 目录，能按原名直接下载[上述七个文件](#完整构建用哪批餐品)。手动 CI 和 Release 都要填 `official_url`，不带凭据、查询串或片段。工作流不会代为托管文件，也不自动选最新版。没有这样的地址时，用本机路径。

**云端发布**仅在本地发版已终止、没有同名 Release 或草稿、没有别的发布在运行时使用。在仓库根目录显式指定正式标签和目录：

~~~powershell
$officialUrl = Read-Host "本批成品的公开 HTTPS 目录"
gh workflow run release.yml --ref v1.2.3 -f "official_url=$officialUrl"
~~~

不要在 main 分支上点 Release。标签必须包含支持手动触发的工作流；旧版本 v0.9.0 不改签也不重发。备选工作流在 GitHub 自己的发布队列中串行；本机和 Actions 不共用队列。托管机从头用 CPU 烘焙，字体、降噪器和编码器可能与本机不同。

首次配置备用环境时，在 GitHub 仓库的 **Settings → Environments** 新建 `android-release`，部署范围仅允许正式版本标签（Tags → `v*`）。如需人工把关可加审核人。把下列值保存在这个环境，不放进源码、仓库级变量、PR 或聊天。

| 类型 | 名称 | 内容 |
| --- | --- | --- |
| Secret | `ANDROID_KEYSTORE_BASE64` | 整个发布密钥库文件的单行 Base64，不含文件名或引号 |
| Secret | `ANDROID_KEYSTORE_PASSWORD` | 密钥库密码 |
| Secret | `ANDROID_KEY_ALIAS` | 例如 `shiyun` |
| Secret | `ANDROID_KEY_PASSWORD` | 私钥密码。使用同一密码的 PKCS12 也要单独填这项 |
| Variable | `ANDROID_CERT_SHA256` | 与本地入口核对一致的正式证书 SHA-256 指纹，有无冒号均可。不是 APK 文件摘要 |

云端只在独立签名作业读取签名 Secret，不运行 Gradle。仅最后的发布作业有 `contents: write`。不要对来自 fork 的 PR 开放签名环境。

## 包体计量

正式构建保留双 ABI、三餐和三份官方包，启用 R8 和资源缩减。暂存完成后，在 `build/reports/apk-size.md` 查看未签名 APK 的分类与异常路径。比较已发布版本或核对 80 MiB 上限，用[体积对账命令](apk-size.md)检查同口径的签名包。报告和 R8 映射表不公开上传；发布时另存 `app/build/outputs/mapping/probe/mapping.txt`，便于定位崩溃。

## 发布后与中断恢复

在 [Releases](https://github.com/ONEGAYI/shiyun-gacha/releases) 核对标题、说明和以下五个附件。`notes.md` 用作发布正文，不作附件。GitHub 自动显示的两种源码归档也不计入附件。

- `shiyun-vX.Y.Z.apk`：内置以下三包，日常只装这一个。正式版 ID 是 `com.suian.shiyungacha`。
- `shiyun-base-<包版本>.sypack`：食运家常，`@shiyun/base`。
- `shiyun-drinks-soups-<包版本>.sypack`：饮品与汤，`@shiyun/drinks-soups`。
- `shiyun-western-<包版本>.sypack`：西餐，`@shiyun/western`。
- `shiyun-pack-kit-vX.Y.Z.zip`：文件名沿用应用标签，套件独立计版，查看 ZIP 根目录的 `SDK_VERSION`。解压后从 README.md 开始，制作一个示例验证。

三份 `.sypack` 不单独签名。发布页打不开时，可请家人转发原始 APK 或所需的包。手机上点「设置 → 资源包 → 从手机导入资源包」，无需解压、联网或使用代理。断网重开仍可读取已存菜单并抽取。

**上传中断或返回不明**：先检查同名正式版和草稿（包括仅有部分附件的草稿）。已有正式版就核对内容，不再重发；如有草稿，由维护者核对后处理。只有确认未发布、无草稿、无活动任务、标签未移动，才重新选一条发布路径。不要用 `--clobber`。若源码有问题，修复后走新版本，不强推原标签。

[本机入口](../tools/release/local.py) · [日常检查](../.github/workflows/ci.yml) · [云端备选](../.github/workflows/release.yml) · [发版边界](adr/0011-release-boundary.md) · [本机优先的决定](adr/0012-local-release.md)
