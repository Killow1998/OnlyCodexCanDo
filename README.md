<p align="center"><img src="assets/occd.svg" width="104" height="104" alt="OnlyCodexCanDo 标志"></p>

<h1 align="center">OnlyCodexCanDo</h1>

<p align="center">中文 | <a href="README.en.md">English</a></p>

OCCD 是一套可组合的 Codex 工作流。你可以让一个 Agent 独立完成任务，也可以让主会话协调一名 Worker。长任务交给后台，结果回来时再唤醒原会话。

## 选一种模式

| 模式 | 谁来做 | 配置 |
| --- | --- | --- |
| **单 Agent** | 当前会话自己调查、实施和验收。只有你明确要求时才委派。 | [部署单 Agent](docs/global-agents.zh-CN.md#部署单-agent) |
| **多 Agent** | 小事直接做；复杂任务由一名 Worker 执行，主会话负责决策和验收。 | [部署多 Agent](docs/global-agents.zh-CN.md#部署多-agent) |

两种模式共用同一套核心规则和事件脚本。普通进度不唤醒模型；任务完成、出错或 Worker 需要你做决定时，原会话再接手。

[事件回传用法](docs/project-delegation.zh-CN.md#接收任务结果) | [切换模式](docs/global-agents.zh-CN.md#切换模式)

## 这套工作流包含什么

- [全局规则与按需规范](docs/global-agents.zh-CN.md)：把跨项目通用规则放进主机的 `AGENTS.md`；编码、后端、前端和 Git 规范只在用到时读取。
- [执行与验收](docs/agent-workflow.zh-CN.md)：按用户给定的边界推进，验证实际交付，不用中间指标代替结果。
- [渐进式项目记录](docs/workspace-continuous-documentation.zh-CN.md)：重要阶段才更新现有记录，不强加目录结构。

## 按需安装 Skills

| Skill | 用途 | 安装 |
| --- | --- | --- |
| <a name="organizedproj"></a>[`organizedProj`](skills/organized-proj/SKILL.md) | 整理本次影响的项目记录，留下经过验证的经验。 | [安装提示词](docs/skill-management.zh-CN.md#organizedproj) |
| <a name="simplify-codebase"></a>[`simplify-codebase`](skills/simplify-codebase/SKILL.md) | 代码收尾、简化和结构审阅。 | [安装提示词](docs/skill-management.zh-CN.md#simplify-codebase) |
| <a name="codex-home-audit"></a>[`codex-home-audit`](skills/codex-home-audit/SKILL.md) | 诊断 Codex 状态目录占用和启动问题。 | [安装提示词](docs/skill-management.zh-CN.md#codex-home-audit) |
| <a name="lark-worklog-archive"></a>[`lark-worklog-archive`](skills/lark-worklog-archive/SKILL.md) | 按请求把项目进展归档到飞书月度工作记录。 | [安装提示词](docs/skill-management.zh-CN.md#lark-worklog-archive) |
