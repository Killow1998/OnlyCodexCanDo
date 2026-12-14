# Progressive Project Records

English | [中文](workspace-continuous-documentation.zh-CN.md)

Projects do not need to install a documentation workflow. The host-global `AGENTS.md` may route a meaningful completed stage to the globally installed [`organized-proj`](../skills/organized-proj/SKILL.md) Skill. Load it for that stage or an explicit documentation or handoff request, reuse existing records, and skip small edits.

## When to update records

Update the project's existing record when its conclusion, a lasting decision, or the next action changes. For an explicit documentation or handoff request, follow the [Skill procedure](../skills/organized-proj/SKILL.md).

## Resume from current state

The Skill's [current-state and handoff guide](../skills/organized-proj/references/editing-guide.md#current-state-and-handoff) owns evidence applicability, linked context, and superseded records. Follow the [Skill procedure](../skills/organized-proj/SKILL.md) when reconciling a stage.

## Optional Feishu/Lark archive

Project records tell the next contributor where to resume. The monthly worklog tells readers what changed on a given day. When both are requested, let `organized-proj` update the project record and pass the relevant passages to [`lark-worklog-archive`](../skills/lark-worklog-archive/SKILL.md). For archive-only requests, read those passages directly. If publishing fails, the local work is still complete. Retry only the cloud write.

## Global deployment

When configuring a host-global `AGENTS.md`, check whether `organized-proj` is installed globally. If absent, explain its stage-close behavior and ask once whether to install it from `skills/organized-proj/`. If the user declines, omit the Skill reference and retain a generic instruction to use the project's existing record. Do not ask again in each project.

## Domain references remain on demand

The files under [`templates/workspace/`](../templates/workspace/) are references, not project installation requirements:

- [`experiments.md`](../templates/workspace/experiments.md) for real experiments;
- [`robotics-validation.md`](../templates/workspace/robotics-validation.md) for simulation or hardware evidence;
- [`ui-conventions.md`](../templates/workspace/ui-conventions.md) for interface work;
- the worklog templates when a project has no preferred record format.

Read only the reference relevant to the current task. Add a project-local rule only when the project has a stable convention that cannot be discovered from its existing files.
