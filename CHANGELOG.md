# 食运降临更新日志

新变化先记在「开发中」。发布时把这一段转为 `## X.Y.Z - YYYY-MM-DD`，并在上方重建空的开发段。版本概述后按「新增、改进、修复」选用分类，大主题附工单号或提交号，零星变化直接列为条目。

## Unreleased - 开发中

## 0.9.0 - 2026-12-29

今天吃什么？先把常吃的菜放进菜单，选好「两份主食、一杯饮品」这样的搭配，再一次抽出整餐。菜单可以发给家人，即使对方没装齐资源包，也能先用菜名签开抽。

### 新增

**给三餐各存几套菜单**（家庭版，[e5d7116]、[8ebb5df]）

- 按类别、口味、做法和食材筛选，也可以手写自家的菜名，用手机里的照片做签面。
- 把「一份主食、一杯饮品」存成「赶车」，下次在首页就能选。临时多加一份，不用改常用搭配。
- 同一餐能不能抽到重复的菜，有四种规则可选。打开「最近吃过的少来点」后，默认把这套菜单里近 3 天（含今天）定过的菜的抽取权重减半，同一道菜只降一次。

**从开席到食记**（家庭版，[5b0cad8]、[9934c9a]）

- 早餐《早雀打滑》、午餐《一匙载舟》、晚餐《折夜成席》端出的都是这次抽中的菜。跳过动画也能看到同一桌。
- 「换一道」只换选中的那一格。整餐重抽后，还可以恢复上一桌。
- 拿不准就先返回，下次点「接着选」。只有点「就吃这个」才记一餐，之后可在食记月历里查看和更正。

**把菜单发给家人**（菜单分享，[#11]）

- 导出的 ZIP 带上已选菜、照片签面和常用搭配，不带食记。导入时另存一套，同名也不会覆盖。
- 预览里能看到缺哪些菜。可以从本机补包，也可以先导入，日后补齐再点「接着选」，原来的格子就能恢复图片或模型。

**给菜品库添菜**（资源包，[#5]、[#12]）

- 随附的「食运家常」有 21 道带模型的菜，三餐都能选。先勾选并保存到自己的菜单里，再参与抽取。
- 收到 `.sypack` 后，从「设置 → 资源包」导入，无需解压。安装后可以移走原文件，不用登录或代理，断网重开仍能抽。
- 想把自家的菜做成资源包？开发者套件附带命令行工具、食器模板和中文指南。只写两份 JSON 文件，就能做出第一道带名字的菜（[#14]）。

### 改进

**换资源包，保留自己的搭配**（资源包，[#6]、[#7]）

- 拖动已启用的包来调整优先级。比如上层只换了茶叶蛋的题字，图片仍能沿用下层的。
- 替换前可以对照新旧内容，替换后能回退上一版。自己改过的菜名、待选餐和食记都保留。
- 新包建议的分类变了，可以逐道决定要不要同步，不会自动改动常用搭配的份数。

### 修复

- 读取食记失败时，首页和月历会保留原来的数据，可以点「重新读取」再试（[d6ae778]）。

<!-- 变更链接 -->

[0.9.0]: https://github.com/ONEGAYI/shiyun-gacha/commits/v0.9.0
[#14]: https://github.com/ONEGAYI/shiyun-gacha/pull/14
[e5d7116]: https://github.com/ONEGAYI/shiyun-gacha/commit/e5d711687711d058dc8096fa747da37cb2a1e4c3
[8ebb5df]: https://github.com/ONEGAYI/shiyun-gacha/commit/8ebb5df9400fa3cb58808d48d1510de87d5dab94
[5b0cad8]: https://github.com/ONEGAYI/shiyun-gacha/commit/5b0cad809f1f8143298e7aaf6bed5bcbeea771ab
[9934c9a]: https://github.com/ONEGAYI/shiyun-gacha/commit/9934c9ae5395c7ea0c18293cc53954d717415ad3
[#11]: https://github.com/ONEGAYI/shiyun-gacha/issues/11
[#5]: https://github.com/ONEGAYI/shiyun-gacha/issues/5
[#12]: https://github.com/ONEGAYI/shiyun-gacha/issues/12
[#6]: https://github.com/ONEGAYI/shiyun-gacha/issues/6
[#7]: https://github.com/ONEGAYI/shiyun-gacha/issues/7
[d6ae778]: https://github.com/ONEGAYI/shiyun-gacha/commit/d6ae778b686a97867b1da147c656786d755472c3
