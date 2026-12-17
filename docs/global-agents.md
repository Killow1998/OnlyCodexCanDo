# Host-Global AGENTS Guide

English | [中文](global-agents.zh-CN.md)

The [minimal core](../templates/AGENTS.global.md) keeps cross-task judgment, initiative, authorization boundaries, and stage records concise.

## Progressive project records

When the user selects and installs the Skill, route meaningful project stages and explicit documentation or handoff requests to [`organized-proj`](../skills/organized-proj/SKILL.md); its procedure loads only when needed.

During global setup:

1. Check whether `organized-proj` is installed globally.
2. If absent, explain its behavior and ask once whether to install it from this repository.
3. If declined, omit the Skill reference and use a generic existing-record instruction.
4. Never ask again for each project or install a project documentation layout automatically.

See [Progressive Project Records](workspace-continuous-documentation.md).

## Optional host preferences

Add only preferences the user has actually selected:

| Module | Behavior |
| --- | --- |
| [Chinese-first](../templates/optional/chinese-first.md) | Uses Chinese prose while preserving technical identifiers. |
| [Collaboration names](../templates/optional/collaboration-names.md) | Sets private names and a collaborative opening that encourages independent judgment. |
| [Commit attribution](../templates/optional/commit-attribution.md) | Credits the assistant as a co-author on commits it creates for work it contributed to. The user stays the primary author. |
| [Subagents by explicit request](../templates/optional/subagent-context.md) | Prevents delegation until the user authorizes the current task or scope. |
| [Project delegation](project-delegation.md) | Replaces per-task approval with one worker at a time in the current project. Includes event-based waits and SSH execution. |
| [No Git worktrees by default](../templates/optional/no-worktrees.md) | Keeps work in the current checkout unless requested otherwise. |
| [Recorded time zone](../templates/optional/timezone.md) | Applies a chosen IANA zone to agent-created records. |
| [Repository safety](../templates/optional/repository-safety.md) | Adds stricter Git and unrelated-work protections. |
| [UI verification](../templates/optional/ui-verification.md) | Avoids UI unit tests and gives visual acceptance to the user. |
| [Independent verification](../templates/optional/test-policy.md) | Replaces the core verification rule. Choose verification methods independently and keep tests with lasting regression value. |

When selected, place the naming instruction first, followed by the collaborative opening, in the user's chosen language. Keep personal names and resolved host values out of the public template.

Choose commit attribution separately from conversation names. Use the name and email the user approves for the commit history. Resolve both placeholders in the global `AGENTS.md` on each selected host. A push of existing commits preserves their authorship.

## On-demand development guides

These optional guides are ordinary Markdown files. Select the relevant guides once during global setup; no per-project installation or new Skill is needed.

| Guide | Read when | Focus |
| --- | --- | --- |
| [Coding and lint](../templates/optional/lint-toolchains.md) | Writing or changing code | Single responsibility, searchable names, no code comments, and project lint; defaults to clang-tidy/clang-format, Ruff, and Clippy/rustfmt. |
| [Backend](../templates/optional/guides/backend.md) | Backend or compiled algorithm work | Fast CMake/catkin/colcon iteration, bounded diagnostic logs, and independent interfaces. |
| [Frontend](../templates/optional/guides/frontend.md) | Designing or changing an interface | Information hierarchy, restrained presentation, interaction, and human visual acceptance. |
| [Review, commits, and pushes](../templates/optional/guides/git.md) | Code closeout, review, commits, or pushes | “收尾推送” runs full code simplification before publication; Git-only operations skip simplification. |

Copy only the selected language and guides to `guides/` beside the actual global `AGENTS.md`, using the canonical names `code.md`, `backend.md`, `frontend.md`, and `git.md`. Install the selected `lint-toolchains.md` or `lint-toolchains.zh-CN.md` as `code.md`; Chinese guide sources likewise use the canonical names when installed. Preserve local edits during updates. Inspect existing project conventions when applying a guide.

For the selected guides, the global file needs one routing line:

```markdown
- Read the relevant guide beside this file: coding → `guides/code.md`; backend or algorithms → `guides/backend.md`; interfaces → `guides/frontend.md`; review, simplification, or Git → `guides/git.md`.
```

Keep references only to installed guides. These are explicit instructions to read a file when needed; do not assume that an `@file.md` mention implements conditional loading. Keep the guide bodies out of the always-loaded core. Existing domain references under `templates/workspace/` remain optional; avoid installing overlapping UI instructions twice.

If `simplify-codebase` is selected, offer installation once when absent. The Git guide uses it when installed and works directly otherwise. See the [install prompt](../README.md#simplify-codebase).

When adopting `code.md`, move the selected coding and lint rules out of the always-loaded global file. Their behavior remains available for code work without loading it for unrelated queries.

## Writing for the reader

For this selected preference, replace the existing reporting line rather than append a second rule:

> Organize replies and documents around the reader’s question. Use familiar technical terms for findings from tools and working notes. When the user needs a decision, lead with your recommendation and where it applies. When the user asks for a result, say how much of the goal was achieved. Name the version, branch, or operating conditions when they affect the conclusion. State facts and unknowns directly, label inferences with their basis, and state each limitation that affects judgment once.

Keep inference labels generic in public templates. A private configuration may use the assistant nickname the user chose.

Users can choose where to omit sentence-final periods independently.

- For instant messages, add `Omit sentence-final periods in instant messages` when requested.
- For the global `AGENTS.md`, use one sentence per line without a final period when requested. Preserve dots in paths, commands, and identifiers.

[ASD-STE100](https://www.asd-ste100.org/STE_faq.html) provides a reference for consistent terminology, explicit actors, and unambiguous sentences.

## Optional Codex defaults

When the user selects either setting, update that top-level key in the existing `$CODEX_HOME/config.toml` (default `~/.codex/config.toml`). Keep other settings local to each host.

```toml
personality = "none"
model_verbosity = "medium"
```

`personality = "none"` omits the built-in personality section. `model_verbosity = "medium"` requests a moderate level of detail from supported models. See [communication style](https://learn.chatgpt.com/docs/config-file/config-basic#communication-style) and [model settings](https://learn.chatgpt.com/docs/config-file/config-advanced#model-reasoning-verbosity-and-limits).

## Deployment

Compose the core and selected preferences by meaning: merge overlaps while preserving authorization boundaries and read triggers. When the user selects independent verification, replace legacy test bans and per-check approval rules. Preserve explicit user constraints and required project checks. Use a short opening and compact list unless the user prefers another format. Omit module headings, explanations, and examples; time-zone and guide-routing preferences need only one line each. Keep conditional procedures in the linked guides or Skills.

Inspect the existing global file, remove obsolete or repeated rules, and show the proposed result before writing. Ask only about unresolved choices. Back up the old file, apply the selected core and options once, and verify the read-back. Host-specific deployment does not authorize project edits, remote writes, commits, or publication.

For multiple hosts, compare the core and selected options separately. An unavailable host remains unverified; host inventories and private paths do not enter this repository.
