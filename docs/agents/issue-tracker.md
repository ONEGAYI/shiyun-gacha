# 工单约定 · GitHub Issues

规格和实施工单使用 GitHub Issues，通过 `gh` 操作。在本仓库运行 `git remote -v` 确认目标。没有远端或无法确认目标时，只在当前对话中准备草稿，不代建仓库、绑定远端或发布内容。

## 查阅与记录

- 查找已有需求：`gh issue list --state open --json number,title,labels`。
- 阅读工单和讨论：`gh issue view <编号> --comments`。需要结构化数据时用 `gh issue view <编号> --json title,body,labels,comments`。
- 规格写明使用场景、范围和验收条件。需要拆分时，每个可独立验收的任务单独建工单，关联原规格和依赖项。

## 获得相应授权后

- 发布工单：`gh issue create --title "<标题>" --body-file <正文文件>`。
- 补充结论或验证证据：`gh issue comment <编号> --body-file <正文文件>`。
- 调整标签前先用 `gh label list` 核对已有名称。按需使用 `gh issue edit <编号> --add-label "<标签>"` 或 `--remove-label`。
- 关闭工单：`gh issue close <编号> --comment "<处理结果与依据>"`。

**PRs as a request surface: no**。需求归入 Issue，PR 用于提交和审查实现。遇到单独的 `#编号` 时，先确认它指向 Issue 还是 PR。
