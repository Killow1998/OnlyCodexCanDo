---
name: lark-worklog-archive
description: Publish dated project progress to the user's monthly Feishu/Lark worklog on request, e.g. “把今天的项目进展归档到飞书工作记录”. Local progress updates, handoffs and ordinary cloud document edits do not trigger an archive.
---

# Lark Worklog Archive

Use the project's maintained records as the source. Publish only the changes for the requested day. Session [renewal](references/setup.md#automatic-user-session-renewal) never publishes work.

## Workflow

1. Identify the requested project, date and destination. Default to today in Asia/Shanghai. Treat “今日归档” as a cloud request only in an established Feishu worklog context. For a specific project document outside the monthly worklog, use the document editor instead.
2. Reuse the passages supplied by `organized-proj` or read the project's existing progress entry and relevant dated links directly. No companion Skill or fixed layout is required. For an archive alone, leave project files unchanged.
3. Extract what changed that day. If a date or outcome is missing, use the user's account or targeted session or commit evidence. Do not infer a day's work from the entire current plan. If nothing can be attributed to that day, skip the write and report the gap.
4. Group by project and objective using the [writing guide](references/worklog-writing-guide.md). Include only relevant results, decisions and open work. Preserve distinctions between implementation, deployment and acceptance. Keep private identifiers, credentials and unrelated project details out of the summary.
5. Merge the selected items into the monthly worklog. Report the date and verified outcome. If the write fails, keep local progress intact and retry only the archive.

## Publish

Bash examples use `python3` from the repository root. On Windows use `py -3.12` on one line. For an installed copy, replace `skills/lark-worklog-archive` with its installed path.

Use `--preview` for a draft or to check uncertain grouping offline. For an authorized write to an existing monthly document:

```bash
python3 skills/lark-worklog-archive/scripts/archive_worklog.py \
  --existing-only --queue-failed --no-replay-failed \
  --item "导航 / 路径规划::结果::已在仿真中解决绕行问题，实机尚未验证。"
```

- Supply `--date YYYY-MM-DD` for a different day. Omit `--existing-only` only when creating a missing monthly document is in scope.
- On failure, run `--doctor` before retrying or requesting login. Omit `--no-replay-failed` to retry queued items only when all pending entries for that registry and date are in scope. A preview excludes queued items.
- Keep real document URLs, OpenIDs, app IDs and local registry data out of Git.

The helper uses a per-month lock, latest Feishu revision, retry, dedupe, and post-write verification. Same-day writes first try guarded section replace. Automatic full-document fallback is allowed only for supported list-only worklogs; unsupported blocks require explicit `--force-overwrite` after review.

For a shared team worklog, `--team` mode with explicit author attribution is documented in [references/setup.md](references/setup.md).

## Checks

Use the current stable CLI. Check for updates during setup and maintenance.

Run doctor when setup, auth, registry, or document access may be stale:

```bash
python3 skills/lark-worklog-archive/scripts/archive_worklog.py --doctor
```

Use the passthrough for this helper's selected configuration. Credential storage is platform-specific; a different config directory does not prove a separate token store:

```bash
python3 skills/lark-worklog-archive/scripts/archive_worklog.py --lark-cli auth status
```

Run release checks before sharing changes:

```bash
python3 skills/lark-worklog-archive/scripts/check.py
```

## References

- Setup, install, auth, reinstall, repair, team mode, and troubleshooting: [references/setup.md](references/setup.md)
- Writing guide and old-entry migration: [references/worklog-writing-guide.md](references/worklog-writing-guide.md)
- Completed changes: [references/CHANGELOG.md](references/CHANGELOG.md)
- Future plans: [references/todo.md](references/todo.md)
