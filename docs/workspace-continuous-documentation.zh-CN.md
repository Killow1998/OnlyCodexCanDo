# 渐进式项目记录

[English](workspace-continuous-documentation.md) | 中文

项目不再需要单独安装文档工作流。主机全局 `AGENTS.md` 可以在重要阶段完成时转入全局安装的 [`organized-proj`](../skills/organized-proj/SKILL.md) Skill。阶段收尾或用户明确要求整理文档、交接时才加载，复用现有记录，小改动直接跳过。

## 何时更新记录

阶段成果改变了原记录中的结论、长期决定或下一步时，更新对应记录。用户明确要求整理文档或交接时，按 [Skill 流程](../skills/organized-proj/SKILL.md)执行。

## 从当前状态接续

证据适用性、文档关联与旧记录替代关系由 Skill 的[当前状态与交接指南](../skills/organized-proj/references/editing-guide.md#current-state-and-handoff)统一说明。整理阶段记录时，按 [Skill 流程](../skills/organized-proj/SKILL.md)执行。

## 按需归档到飞书

项目记录回答“现在从哪里接着做”，飞书月度工作记录回答“这一天推进了什么”。用户同时要求整理和归档时，先由 `organized-proj` 更新项目记录，再由 [`lark-worklog-archive`](../skills/lark-worklog-archive/SKILL.md) 复用更新的段落。仅要求归档时直接读取相关记录。飞书写入失败不影响本地收尾，重试时只补云端。

## 全局部署

配置主机全局 `AGENTS.md` 时，先检查 `organized-proj` 是否已全局安装。未安装时，说明它只负责阶段收尾，并集中询问一次是否从 `skills/organized-proj/` 安装。用户拒绝时，不在 `AGENTS.md` 留下失效的 Skill 引用，改用“按项目现有方式留记录”的通用规则。以后不再逐项目询问。

## 领域参考仍按需读取

[`templates/workspace/`](../templates/workspace/) 下的文件是参考，不再是项目安装项：

- [`experiments.md`](../templates/workspace/experiments.md)：真实实验；
- [`robotics-validation.md`](../templates/workspace/robotics-validation.md)：仿真或真机证据；
- [`ui-conventions.md`](../templates/workspace/ui-conventions.md)：界面工作；
- 项目没有既定记录格式时才参考 worklog 模板。

只读取当前任务相关的参考。只有项目存在无法从现有文件发现的稳定约定时，才新增项目级规则。
