---
name: taskwatch
description: Scaffold or update a reusable read-only Codex monitor for long-running tasks. Use when the user wants hourly Codex summaries, final email delivery, a systemd user timer, a cross-platform global Codex Stop hook for goal-terminal email alerts, or a Linux workspace-local `.codex_monitor` setup for training, goal-mode runs, evaluation, or other long tasks with meaningful logs and artifacts.
---

# TaskWatch

Send failure and completion alerts for selected commands and Codex goals; optionally generate Linux progress reports.

This skill is for long-running jobs that already have a real entrypoint, log path or artifact trail, and a meaningful completion condition. Typical targets include training, evaluation, batch goal-mode runs, and offline processing. It does not design the job logic itself.

Use Python 3.9 or newer (`zoneinfo` is required). On hosts with multiple runtimes, locate a compatible interpreter and use its absolute path for background commands; do not assume the default `python3` is suitable.

## Select the requested notification

- **Command exit:** use `run_with_alert.py` for a selected job. The process exit code determines success or failure.
- **Linux progress reports:** generate a workspace-local or central monitor for a real job, its logs and artifacts. For goal-mode monitoring, bind a known session or transcript when several goals are active. Add the hourly user timer only when requested.
- **Codex goal status:** the global Stop hook uses the goal's `complete`, `blocked`, or `usageLimited` event. When deploying the hook, tell the host agent to forward the structured goal update to the transcript, e.g. `text(await tools.update_goal({status: "complete"}))`.

Confirm the job or goal, recipient, sender and permitted events before enabling delivery. Reuse standing authorization for matching events. An installed Skill alone does not enable notifications. Verify delivery on the actual client when notifications are enabled.

Use [mail setup](references/agent-mail.md) for Agent Mail or SMTP. For installation, generated files, upgrades, removal and troubleshooting, follow the [usage guide](references/usage.md). Preserve private mail settings and runtime state during upgrades.

## Maintenance

- After source changes, run `check.py`; add `--check-global` after authorized Skill deployment. Updating Skill files is separate from enabling hooks, services, or mail; preserve local edits.
- When changing email templates, installer flags, or hook trigger logic, extend `tests/test_taskwatch_hook.py` or `tests/test_install.py`.
- Never commit `taskwatch.env`, SMTP secrets, reports, or state files.
