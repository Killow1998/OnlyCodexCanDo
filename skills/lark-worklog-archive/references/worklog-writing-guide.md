# Worklog Writing Guide

Use one monthly document titled `MM-YYYY 工作记录`. Each day is an H1 in `MM-DD-YYYY`, newest first. Use only unordered lists below the date.

## From project progress to a daily entry

- Use a stable project or objective as the first bullet. Combine related work from multiple sessions or hosts, keeping distinct outcomes separate.
- Write the day's change in terms a teammate can use. For a backfill, keep the status as of that day. When an existing entry already says the same thing, skip it. The helper deduplicates text, not paraphrases.
- Include only sections with useful content. Use `背景与目标` for motivation, `工作内容` for a consequential approach, `结果` for what changed, and `问题与下一步` for a remaining decision or action.
- Link to an accessible document, issue or commit when it helps readers follow up. Leave the full plan, local paths, command history and raw logs in the project.

For example, a project note records a route-planning fix, a simulation result and pending hardware validation. If the fix was already archived yesterday and only simulation finished today, publish today's change:

```markdown
- 导航 / 路径规划
  - 结果
    - 仿真回放中，机器人已能绕过临时障碍物。
  - 问题与下一步
    - 待实机确认绕行距离。
```

## Existing entries

Merge into the same date and objective. Preserve other contributors' work. For a requested migration, fold old `代码与仓库`, `验证与测试` and `开发环境` details into the relevant work or result. Move unresolved `问题与风险` to `问题与下一步`. Use [repair commands](setup.md#repair-and-checks) only for a requested structural rewrite.
