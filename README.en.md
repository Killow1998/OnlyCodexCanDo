<p align="center"><img src="assets/occd.svg" width="104" height="104" alt="OnlyCodexCanDo logo"></p>

<h1 align="center">OnlyCodexCanDo</h1>

<p align="center"><a href="README.md">中文</a> | English</p>

OCCD is a modular workflow for Codex. One agent can handle the whole task, or the main conversation can coordinate a worker. Long jobs run in the background and wake the original conversation when results arrive.

## Choose a mode

| Mode | Who does the work | Setup |
| --- | --- | --- |
| **Single Agent** | One conversation investigates, implements, and verifies. It delegates only when you explicitly ask. | [Set up Single Agent](docs/global-agents.md#set-up-single-agent) |
| **Multi-Agent** | Handle small tasks directly. One worker executes substantial tasks while the main conversation makes decisions and accepts the result. | [Set up Multi-Agent](docs/global-agents.md#set-up-multi-agent) |

Both modes use the same core rules and event script. Routine progress stays silent. The original conversation resumes when a task finishes, fails, or a worker needs your decision.

[Event delivery guide](docs/project-delegation.md#receive-results) | [Switch modes](docs/global-agents.md#switch-modes)

## What you get

- [Global rules and on-demand guides](docs/global-agents.md): keep shared rules in the host's `AGENTS.md`; load coding, backend, frontend, and Git guidance only when needed.
- [Execution and acceptance](docs/agent-workflow.md): work within the user's scope and verify the actual deliverable, not a proxy.
- [Progressive project records](docs/workspace-continuous-documentation.md): update existing records after meaningful stages, without imposing a directory structure.

## Install Skills as needed

| Skill | What it does | Setup |
| --- | --- | --- |
| [`organizedProj`](skills/organized-proj/SKILL.md) | Update affected project records and retain verified lessons. | [Install prompt](docs/skill-management.md#organizedproj) |
| [`simplify-codebase`](skills/simplify-codebase/SKILL.md) | Close out, simplify, and review code structure. | [Install prompt](docs/skill-management.md#simplify-codebase) |
| [`codex-home-audit`](skills/codex-home-audit/SKILL.md) | Diagnose Codex state size and startup issues. | [Install prompt](docs/skill-management.md#codex-home-audit) |
| [`lark-worklog-archive`](skills/lark-worklog-archive/SKILL.md) | Archive project progress to a monthly Feishu/Lark worklog on request. | [Install prompt](docs/skill-management.md#lark-worklog-archive) |
