# Project delegation and event waits

The project's main conversation coordinates, delegates, accepts results and communicates with the user. Handle small tasks directly. For isolated work, delegate to one worker at a time. Collect and close that assignment before switching workers. Workers do not delegate.

## Choose a worker

| Task | Role |
| --- | --- |
| Engineering, debugging or repeated tool use | `project-developer` |
| Architecture, algorithms or a difficult diagnosis | `project-analyst` |
| Routine inspection, extraction or cleanup | `project-assistant` |
| Screenshots or interface interaction | `project-visual` |

Use the model and effort in the role TOML. If a role is unavailable, choose an available model with the required capability within the existing authorization. Start fresh with the goal, allowed actions, essential evidence, working directory and completion criteria. Keep the work in the main conversation if fresh context is unavailable. Batch related reads and checks. Return the result, evidence location and remaining decisions.

## Redirect the same worker

- When the user adds a constraint, confirm the worker and current turn before steering it. If the turn has ended, read the result and start another turn only for unfinished work.
- When the difficulty changes materially, select a model and reasoning effort for the next turn on the same worker. Keep its context and leave the main conversation on the user's chosen model.
- Prefer native session tools. Before using the script, run `project_event.py --probe --worker ID` to confirm the connection to the server hosting that worker. Use `--model` when idle or `--steer TURN_ID` while active. Never substitute a queued message for either operation.
- For a standalone Windows server use `project_event.py --serve --sock PATH` in a private directory. Create and control the worker through the same socket. Keep existing Desktop threads on their original server.

## Execute and wait

- Reuse the project's confirmed host, directory and runtime. Check the target revision before remote work. Contact another project only at the user's request, sharing only the requested information with the named project.
- Prefer native completion messages or process exit. Use existing training callbacks and CI events or one `gh run watch RUN_ID --exit-status`. Programs may check status. Keep models out of periodic checks.
- For a saved result or SSH wait, use `../scripts/project_event.py` relative to this guide. Give each run a fresh output directory. Wait for the foreground job. A launcher that exits after submission only confirms submission. Routine progress needs no new turn.
- While the main conversation waits, use the tool or worker result directly. For authorized background follow-up use `--notify`. Before launch, tell the receiving thread which artifact to read, what to do on arrival and when to stop. State when any temporary restriction expires.
- Inherit `CODEX_THREAD_ID` from the origin, plus `CODEX_APP_RUNTIME_CLI_PATH` on Windows Desktop. Never relay a queued event a second time. If delivery is uncertain, check the thread and `event.json` first.
- Check the requested outcome. Diagnose failures from logs. When SSH status is unknown, check the remote job before retrying. Update project records only when conclusions, lasting decisions or the next action change.
