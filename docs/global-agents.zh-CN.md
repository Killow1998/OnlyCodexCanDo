# 主机全局 AGENTS 指南

[English](global-agents.md) | 中文

[最小核心](../templates/AGENTS.global.md)简短保留跨任务的判断、主动执行、授权边界与阶段记录。

## 渐进式项目记录

用户选装后，全局文件才将项目重要阶段及明确的文档整理、交接请求转入 [`organized-proj`](../skills/organized-proj/SKILL.md)，需要时才加载完整流程。

配置全局文件时：

1. 检查 `organized-proj` 是否已全局安装。
2. 未安装时说明行为，并集中询问一次是否从本仓库安装。
3. 用户拒绝时不写入 Skill 引用，改用更新项目现有记录的通用规则。
4. 以后不再逐项目询问，也不自动安装项目文档目录。

详见[渐进式项目记录](workspace-continuous-documentation.zh-CN.md)。

## 可选主机偏好

只添加用户实际选择的偏好：

| 模块 | 行为 |
| --- | --- |
| [中文优先](../templates/optional/chinese-first.md) | 中文交流和说明，技术标识保留原文。 |
| [协作称呼](../templates/optional/collaboration-names.md) | 设置私有称呼，以协作开头鼓励独立判断。 |
| [提交署名](../templates/optional/commit-attribution.zh-CN.md) | 助手提交自己参与完成的改动时，以共同作者署名，用户保留主作者身份。 |
| [仅在明确要求时使用子 Agent](../templates/optional/subagent-context.md) | 用户未授权当前任务或范围时不委派。 |
| [默认不使用 Git worktree](../templates/optional/no-worktrees.md) | 除非用户要求，否则留在当前 checkout。 |
| [记录时区](../templates/optional/timezone.md) | Agent 创建的记录使用选定 IANA 时区。 |
| [仓库安全](../templates/optional/repository-safety.md) | 增加 Git 与无关工作保护。 |
| [UI 验证](../templates/optional/ui-verification.md) | 不写 UI 单元测试，视觉验收交给用户。 |
| [自主验证](../templates/optional/test-policy.zh-CN.md) | 替换核心验证条目。自主决定如何验证，只保留有长期回归价值的测试。 |

选用后，按用户选定的语言，将称呼说明放在首句，协作开头紧随其后。个人称呼和已填写的主机参数不进入公共模板。

提交署名与对话称呼独立选择。用用户同意写入提交历史的署名和邮箱，在所选主机的全局 `AGENTS.md` 中填好两个占位符。仅推送已有提交时保留原署名。

## 按需开发规范

以下可选规范使用普通 Markdown 文件；配置全局入口时选择一次，无需逐项目安装，也不新增 Skill。

| 规范 | 读取时机 | 内容 |
| --- | --- | --- |
| [编码与 lint](../templates/optional/lint-toolchains.zh-CN.md) | 编写或修改代码 | 单一职责、可检索命名、禁止代码注释与项目 lint；默认使用 clang-tidy/clang-format、Ruff、Clippy/rustfmt。 |
| [后端](../templates/optional/guides/backend.zh-CN.md) | 后端或编译型算法开发 | CMake/catkin/colcon 快速迭代、诊断日志限额、接口独立。 |
| [前端](../templates/optional/guides/frontend.zh-CN.md) | 设计或修改界面 | 信息层级、克制表达、交互与人的视觉验收。 |
| [审阅、提交与推送](../templates/optional/guides/git.zh-CN.md) | 代码收尾、审阅、提交或推送 | “收尾推送”先执行完整代码简化再发布；普通 Git 操作跳过简化。 |

只把选定语言的所选规范复制到实际全局 `AGENTS.md` 同目录下的 `guides/`，统一命名为 `code.md`、`backend.md`、`frontend.md`、`git.md`。选定的 `lint-toolchains.md` 或 `lint-toolchains.zh-CN.md` 安装为 `code.md`；其他中文规范同样改为上述统一名称。更新时保留本地修改。采用规范时先检查项目现有约定。

全局文件只需一条入口，列出已选规范：

```markdown
- 按任务读取本文件同目录规范：编码→`guides/code.md`；后端或算法→`guides/backend.md`；界面→`guides/frontend.md`；审阅、简化或 Git→`guides/git.md`。
```

只保留指向已安装规范的引用。这是要求 Agent 按条件主动读文件，不应假定 `@file.md` 自带条件加载功能；规范正文不复制进常驻核心。`templates/workspace/` 下的领域参考仍按需选用，避免重复安装内容重叠的 UI 规则。

选用 `simplify-codebase` 时，若尚未安装，集中提供一次安装选项。未安装该 Skill 时，将[备用提示](../templates/optional/guides/closeout.zh-CN.md)按原文件名 `closeout.zh-CN.md` 放在已安装的 `git.md` 旁，仅在简化或代码收尾时读取。详见[安装提示词](skill-management.zh-CN.md#simplify-codebase)。

采用 `code.md` 后，将选定的编码和 lint 规则移出常驻全局文件；代码任务仍会读取，普通查询无需加载。

## 写给实际读者

选择此偏好时，替换原有报告规则，不另加同义条目：

> 按读者的问题组织回复和文档，把工具输出和工作笔记里的简写换成读者熟悉的说法。用户要决策，先给建议和取舍边界。用户要结果，先说目标达成到什么程度。版本、分支或运行场景会改变结论时，直接点明。事实与未知直说，推论标注“推测”并给出依据。影响判断的限制只说一次。

公共模板使用通用的推论标记。个人配置可使用用户选定的助手昵称。

用户可以分别选择在哪些地方省略句号。

- 选择即时消息时，写入 `即时消息句末不加句号`。
- 选择全局 `AGENTS.md` 时，每句一行，句末不加句号。保留路径、命令和标识符中的点号。

[ASD-STE100](https://www.asd-ste100.org/STE_faq.html) 可作为术语一致、主体明确和句意清楚的参考。

## 可选的 Codex 默认设置

按用户选择更新现有 `$CODEX_HOME/config.toml`（默认 `~/.codex/config.toml`）中对应的顶层配置项。其他设置沿用各主机的原值。

```toml
personality = "none"
model_verbosity = "medium"
```

第一项省略内置人格指令。第二项将回复的详细程度设为中等，需模型支持。详见[交流风格](https://learn.chatgpt.com/docs/config-file/config-basic#communication-style)和[模型设置](https://learn.chatgpt.com/docs/config-file/config-advanced#model-reasoning-verbosity-and-limits)。

## 部署工作流

选择一种模式，把对应提示词交给目标主机上运行的 Codex。两种模式都使用[最小核心](../templates/AGENTS.global.md)、同一份[编排指南](../templates/optional/guides/orchestration.zh-CN.md)和[事件脚本](../scripts/project_event.py)，不需要逐项目安装。

### 部署单 Agent

默认由当前会话执行并验收，仅在用户明确要求时委派。后台命令仍可唤醒原会话。

```text
请从 https://github.com/Killow1998/OnlyCodexCanDo.git 为这台主机配置单 Agent 模式。
按 docs/global-agents.zh-CN.md 的「共用部署步骤」操作：用 templates/optional/single-agent.zh-CN.md 替换全局 AGENTS.md 中的委派条款，保留命令完成后的事件唤醒。不改委派开关，不安装或删除 Worker 角色。先展示拟议 diff，获准后再改这台主机。
```

### 部署多 Agent

主会话自己处理小事；复杂任务交给一名 Worker，主会话负责决策和验收。把此模式选为默认，并不扩大任务本身的授权。

```text
请从 https://github.com/Killow1998/OnlyCodexCanDo.git 为这台主机配置多 Agent 模式。
按 docs/global-agents.zh-CN.md 的「共用部署步骤」与 docs/project-delegation.zh-CN.md 的「选用」操作：把项目内委派条款并入全局 AGENTS.md，配置一名 Worker 的并发上限、主动委派提示和选定角色，安装共用事件脚本。委派只限选定项目与当前任务已获授权的范围；不扩大任务权限，也不授权跨项目。先展示拟议 diff，获准后再改这台主机。
```

### 共用部署步骤

1. 确认实际使用的 Codex 主目录（`$CODEX_HOME`，默认为 `~/.codex`）与全局 `AGENTS.md`。检查现有规则、配置、指南与已安装的 Skills；保留本地修改，集中询问未定选项。
2. 以 [最小核心](../templates/AGENTS.global.md) 为基础，按含义合并所选模式与偏好，保留授权边界和条件入口。只复制所选语言及指南，按规范改为安装文件名。把同语言的编排指南放在全局文件旁的 `guides/orchestration.md`，将事件脚本放到 Codex 主目录的 `scripts/project_event.py`；连接方式与依赖见[事件回传](project-delegation.zh-CN.md#接收任务结果)。
3. 配置时集中提供 `organized-proj` 和 `simplify-codebase` 等适用的安装选项。拟议全局规则只引用选定的规范和 Skill。
4. 展示准确 diff、所选项、拟删除内容和授权变化；获准后备份并应用，只安装获准的 Skill，再读回核对。从源码运行已安装 Skill 的 `check.py --check-global`。用新会话验证所选模式：单 Agent 默认独立完成任务；以一次短后台命令核对结果确实回到发起会话，不把 `started` 或 `queued` 当作送达。多 Agent 再以独立任务验证 Worker 交接。
5. 只改目标主机。部署不授权更改项目仓库、远程主机、已有会话的权限或发布内容。

### 切换模式

重新使用目标模式的提示词。替换旧的模式条款，而不是叠加一条冲突的规则；保留编排指南、事件脚本和其他偏好。正在执行的任务按原约定收尾，在新会话验证切换结果。

- **多 Agent → 单 Agent**：替换全局委派条款，保留工具和角色。若之前配置了 OCCD 主动委派提示，只移除该提示，不改功能开关。
- **单 Agent → 多 Agent**：移除单 Agent 条款，按[多 Agent 配置](project-delegation.zh-CN.md#选用)合并所选角色、委派提示和并发上限。保留原来的授权、主模型和推理档位。

参见 [Codex 的多 Agent 配置与模型选择](https://github.com/openai/codex/blob/main/codex-rs/core/src/config/mod.rs)。若受管理的客户端仍强制注入冲突指令，应说明冲突，不能只凭全局文件已写入就报告切换成功。

多主机比较时，分别比较核心和已选选项。无法访问的主机保持「未核实」；主机清单和私有路径不进入本仓库。
