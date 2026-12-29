# 从一条标签到三份发布附件

应用维护者使用这份流程。只想做一道自己的菜，请读[制作资源包](pack-developer.md)。

| 操作 | GitHub Actions 做什么 |
| --- | --- |
| 向 `main` 提 PR 或推送提交 | 检查 CHANGELOG 和发行工具，从原件烘焙官方包，编译家庭版，跑实包、换纹、菜单和变体测试。不用签名凭据。 |
| 在 Actions → CI 选择 Run workflow | 在上述检查之外，生成三餐全片、跑 Lint、组装和检查正式版未签名 APK 与开发套件。没有公开发布动作。 |
| 为已经进入 `main` 的提交推送新的 `vX.Y.Z` 标签 | 从该提交重做完整构建，隔离签名并验签，然后一次创建含完整说明和三份附件的 GitHub Release。 |

日常不为每个 PR 烘焙晚餐全部 300 帧。正式标签和手动完整构建走同一条 [CI](../.github/workflows/ci.yml)，使用 Ubuntu 24.04、Python 3.13、JDK 17、Android SDK 36、Blender 5.3.1。托管机用 CPU 和文鼎楷体，不降低帧数、分辨率或采样数。字体、降噪器和编码器与本机不同时，像素可能不同。

## 首次发布前，只配一次

1. 确认仓库的默认分支为 `main`，有完整源码、制作原件和两份工作流，已开启 GitHub Actions。给 `main` 配置合入检查，给 `v*` 配置规则集，限制创建、移动和删除标签的权限。公开前核对素材、音频和历史文件的分发权限。
2. 使用专门的 Android 发布证书，不用开发机的 debug.keystore。已有正式签名就继续使用它。新项目只需在受控电脑的仓库外运行一次以下命令，按提示设置密码并备份密钥及密码。后续升级沿用这把密钥；不要在 CI 中临时生成。

   ~~~powershell
   keytool -genkeypair -keystore shiyun-release.p12 -storetype PKCS12 -alias shiyun -keyalg RSA -keysize 3072 -validity 10000
   keytool -list -v -keystore shiyun-release.p12 -alias shiyun
   ~~~

3. 在 GitHub 仓库的 **Settings → Environments** 新建 `android-release`，部署范围仅允许正式版本标签（Tags → `v*`）。如需人工把关可加审核人。把下列值保存在这个环境，不放进源码、仓库级变量、PR 或聊天。

| 类型 | 名称 | 内容 |
| --- | --- | --- |
| Secret | `ANDROID_KEYSTORE_BASE64` | 整个发布密钥库文件的单行 Base64，不含文件名或引号 |
| Secret | `ANDROID_KEYSTORE_PASSWORD` | 密钥库密码 |
| Secret | `ANDROID_KEY_ALIAS` | 例如 `shiyun` |
| Secret | `ANDROID_KEY_PASSWORD` | 私钥密码。使用同一密码的 PKCS12 也要单独填这项 |
| Variable | `ANDROID_CERT_SHA256` | 上面 keytool 输出里该别名的证书 SHA256 指纹，有无冒号均可。不是 APK 文件摘要 |

若已安装并登录 GitHub CLI，可从密钥库所在目录直接把编码结果送到已建好的环境，不在终端打印内容：

~~~powershell
[Convert]::ToBase64String([IO.File]::ReadAllBytes((Resolve-Path .\shiyun-release.p12).Path)) | gh secret set ANDROID_KEYSTORE_BASE64 --env android-release --repo ONEGAYI/shiyun-gacha
~~~

签名作业只读取候选和签名脚本，不运行 Gradle；只有签名步骤接触四个 Secret。签名后用 Android SDK 验签，必须只有一个签名者且与配置指纹一致。只有最后的发布作业有 `contents: write`。不要对来自 fork 的 PR 放开签名环境。

## 每次发版

1. 平时将用户可感知的变化写在 [CHANGELOG.md](../CHANGELOG.md) 顶部的 `## Unreleased - 开发中`。发版时在它下面新建版本段，把条目转入该段，留下空的开发中标题。格式与 Vsidian 一致：标题不带 v 和方括号，日期写实际发版日；先写一两句概述，再用「新增、改进、修复」分类。大主题下分条写，普通小改进直接列一行。只写有内容的分类。下面仅演示格式，不代表已发布版本：

   ~~~markdown
   ## Unreleased - 开发中

   ## 1.2.3 - 2026-12-29

   这次可以先把菜单收下，缺少的餐品稍后再补。

   ### 新增

   **离线补包**（[#11](https://github.com/ONEGAYI/shiyun-gacha/issues/11)）

   - 导入前能看到缺哪些餐品。
   - 没装包也能先抽，装好后原格自动恢复。
   ~~~

2. 修改 [app/version.properties](../app/version.properties)：`versionName` 与最新版本段一致，`versionCode` 是递增正整数。如果官方资源包内容变化，同步更新 [art/pack/manifest.json](../art/pack/manifest.json) 中独立的包版本。它不必等于应用版本。
3. 提交前在仓库根目录检查格式并预看正文，例中的版本号要换成计划发布的版本。正文保留原有 Markdown，发版时再附安装、换包、制作指南；不把开发中或历史版本的条目发出去。

   ~~~powershell
   python -B tools/release/notes.py check
   python -B tools/release/notes.py extract --tag v1.2.3 --output build/preview.md
   ~~~

4. PR 合入后，查看目标提交的 CI 结果。首次发版或调整构建链时建议先在 `main` 手动跑一次完整 CI。**确认要公开发布后**，在已同步的仓库核对目标提交，再推送这一个标签。正式标签共用同一个发布队列。请等前一版发布完成后再推下一版，不要批量推送旧标签。

   ~~~powershell
   git fetch --prune origin
   git log -1 --oneline origin/main
   git tag -a v1.2.3 origin/main -m "食运降临 v1.2.3"
   git push origin refs/tags/v1.2.3
   ~~~

5. 在 [Releases](https://github.com/ONEGAYI/shiyun-gacha/releases) 查看说明和附件。安装 `shiyun-vX.Y.Z.apk` 即可体验。独立的 `shiyun-base-<包版本>.sypack` 是从同次构建取出的整包，发布前已与 APK 内嵌版本逐字节比对。开发者可解压 `shiyun-pack-kit-vX.Y.Z.zip` 后按 README 制作示例。签名只用于 Android 安装包，不为资源包增加签名门槛。

## 排查与重试

- **检查失败**：标签、提交、版本、变更日志不一致，或者上次发布的版本号未递增时，先改源码走新版本，不强移已推送的标签。第一次发布没有历史版本也能检查。普通 CI 接受只有开发中内容的 CHANGELOG，标签发布不接受。
- **没有签名或证书不符**：在环境中核对密码、证书别名及指纹，不要上传测试签名顶替。缺密钥时不会创建 Release。「食运降临·正式」的 ID 是 `com.suian.shiyungacha`，本机 [build.cmd](../build.cmd) 保持 `.probe` 及测试签名。
- **网络中断或临时凭据不全**：先检查同名 Release 有没有发布或留下草稿。未创建且标签未变时，可在本次 Actions 运行中重跑失败的作业；中间附件仅保留 1 天，过期后请重跑全部作业。若已有草稿，先人工核对处理；已有正式版本不得覆盖。发布脚本不强制替换任何旧附件。

[发布工作流](../.github/workflows/release.yml) · [签名与发布边界](adr/0011-release-boundary.md) · [官方包重建与恢复](base-pack.md)
