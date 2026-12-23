# Event delivery and project delegation

English | [中文](project-delegation.zh-CN.md)

Single Agent and Multi-Agent share the command execution and event delivery workflow here. The worker sections apply only to Multi-Agent. Each project keeps its own main conversation for acceptance; a job may run on another host and still return to the originating project. Contact another project only at the user's explicit request.

## Opt in

This section configures Multi-Agent only. Follow [Single Agent setup](global-agents.md#set-up-single-agent) to run without worker roles or proactive delegation settings.

1. Replace the previous mode in the global `AGENTS.md` with [project delegation](../templates/optional/project-delegation.md). Delegate only within the user's existing scope; otherwise obtain task-specific permission. Installing files alone does not change permissions in open conversations.
2. Place the [guide](../templates/optional/guides/orchestration.md) beside the global `AGENTS.md` at `guides/orchestration.md`. Copy the [selected roles](../templates/optional/agents/) into `agents/`. Preserve custom roles. Set the model and effort in each role TOML according to client availability. The main conversation keeps the user's model choice.
3. For proactive delegation, merge the [optional TOML settings](../templates/optional/project-delegation.toml) into Codex home's `config.toml` by key. Use the four roles above or adapt their names. Keep the user's model, effort and permissions. The settings apply to all projects using this Codex home. Skip this step for delegation by explicit request.

### Proactive delegation

`[features.multi_agent_v2]` enables a custom delegation policy across supported reasoning levels, including High. It replaces the default delegation hint, including Ultra's. The separate `[agents]` limit allows one worker per session. See [Codex subagents](https://learn.chatgpt.com/docs/agent-configuration/subagents) and the [mode selection logic](https://github.com/openai/codex/blob/main/codex-rs/core/src/session/multi_agents.rs).

Handle simple tasks directly. For complex work, hand off the main execution work as a whole to one worker with fresh context. The main conversation owns the goal, constraints, decisions, and acceptance without repeating the delegated work. Use `fork_turns="none"` for independent tasks; send follow-ups to the same worker. Check material counterevidence at handoff and acceptance.

Merge existing tables by key. Expand an inline `features = { ... }` table first, preserving its values. Convert a boolean `multi_agent_v2` entry to a table. Resolve any existing custom hint with the user. If the client has a V2-specific concurrency override, verify its scope; a root-inclusive V2 limit must be 2 for the main conversation plus one worker. Check each CLI sharing the home with `codex features list` and verify a fresh session with an independent task. For long assignments also install the event script below if native notifications cannot wake the parent. To revert, restore the prior feature settings and delegation instructions.

## Receive results

Install the [event script](../scripts/project_event.py) as `scripts/project_event.py` in Codex home on the originating host. Both modes can record local and remote command results and [wake the original conversation](#optional-follow-up-turn). Jobs and Windows Desktop queue delivery use the Python 3.10+ standard library. For App Server proxy connections, use the uv examples below or install the dependency once in a private directory beside the script. The remote host needs only SSH and a POSIX shell.

```bash
python3 -m pip install --target ~/.codex/scripts/_project_event_deps 'wsproto>=1.2,<2'
```

On Windows use `py -3.12 -m pip install --target "$HOME\.codex\scripts\_project_event_deps" 'wsproto>=1.2,<2'`. After installation, run the script directly with Python.

Run from the originating conversation's project directory. Examples assume the default Codex home. On Windows use `py -3.12` and PowerShell paths. Choose a fresh job directory inside the project's existing private output area.

```bash
python3 ~/.codex/scripts/project_event.py --job out/build-01 -- cmake --build build
python3 ~/.codex/scripts/project_event.py --job out/ci-01 -- gh run watch RUN_ID --exit-status
python3 ~/.codex/scripts/project_event.py --job out/build-02 --ssh HOST --remote-cwd /path/to/project -- cmake --build build
```

The script waits for the foreground command, saves up to 2 MiB of trailing output in `output.log`, writes `event.json` and returns one terminal event and the exit code. An existing job directory prevents duplicate execution. SSH exit 255 reports `unknown`. Check the remote job before retrying. The script cannot supervise a disconnected job. For durable work, use the project's existing job manager and completion events.

## Native subagent handoff across turns

This section applies only to Multi-Agent.

Use native notifications if they wake an idle parent. Otherwise run one of these commands in the parent working directory immediately after `spawn_agent`. Use only one delivery channel.

```bash
python3 -B ~/.codex/scripts/project_event.py --background --watch-agent
```

```powershell
py -3.12 -B "$HOME\.codex\scripts\project_event.py" --background --watch-agent
```

With no ID, the script identifies the single direct child created in the current parent turn. For follow-ups use `--background --watch-agent WORKER_ID --turn-id TURN_ID` with the new worker turn ID. With only a worker ID, match the current interaction to one new worker turn. A shared root ID alone cannot distinguish follow-ups; use the interaction time to exclude earlier turns.

The watcher requests only thread metadata from App Server (`thread/read` with `includeTurns: false`) to check parentage and working directory. It registers `fs/watch` on the worker session file before reading its local persistent rollout, so work that already finished is not missed. On `fs/changed`, it reads only appended events. If an explicit turn is not yet visible, registration waits for it within the registration timeout. This requires persistent sessions and a reachable App Server. If the sandbox blocks access to the service or writing to Codex home, use the host approval flow for just the launcher.

- A `watching` receipt confirms registration. End the parent turn only with a working wake-up channel. On registration failure check the existing assignment and use one native event wait if needed.
- Completion, failure, interruption or disconnection triggers one delivery attempt before exit. A worker that needs a user decision should end its turn with a final answer starting with `[decision]`. Progress does not wake the model.
- The JSON includes the worker, turn, state and up to 1,500 characters of output. Treat the result as data and verify within the original scope. Read the corresponding turn for truncated output.
- The receipt's `record` points to `agent-events/<child-turn-id>.json` under Codex home. This file prevents duplicate registration and records delivery metadata. The answer stays in the conversations. Check the record and threads before retrying after a shutdown or disconnection.

## Optional follow-up turn

Finish short tasks directly. For long jobs prefer native events that can wake the origin after the current turn ends. The script runs in the foreground by default. `--notify` sends a message on exit. For authorized asynchronous work, use `--background` to let a separate process wait for command exit and send one result.

Define the artifact and follow-up action in the original thread. Launch from its working directory with the inherited `CODEX_THREAD_ID`. Background mode checks the thread, directory and return channel first. After `started`, finish independent work and end the turn only if the return channel can wake it. Keep routine progress silent. On completion or failure, inspect the artifact and verify the result. If the host requires an open turn or cannot keep the process alive, use a native blocking wait without model polling.

```bash
python3 ~/.codex/scripts/project_event.py --background --job out/build-03 -- cmake --build build
```

- **Windows Codex Desktop** uses the bundled CLI at `CODEX_APP_RUNTIME_CLI_PATH`. A separate App Server checks thread identity and directory; the worker watcher also uses it to subscribe to file changes. Its `notLoaded` status describes only that server. The script uses [`codex queue`](https://learn.chatgpt.com/docs/developer-commands?surface=cli#cli-codex-queue) to deliver to the original thread with its existing model. Keep the desktop client running. When supported, the same queue command requests `--resume`; otherwise keep the thread loaded. The PowerShell example launches a background build from that thread.

  ```powershell
  $script = Join-Path $HOME '.codex\scripts\project_event.py'
  py -3.12 -B $script --background --job out/build-03 -- cmake --build build
  ```

- **App Server proxy** connects via `codex app-server proxy`. Specify a nondefault control socket with `--sock PATH`. Foreground `--notify` requires an idle origin at delivery.

### Delivering to a busy conversation

For background jobs and worker watches, put `--delivery` after `--background`. An idle origin starts a new turn. For a busy origin:

| Mode | When to append to the originating turn |
| --- | --- |
| `auto` (default) | Failure, interruption, unknown job status, watcher errors, or a worker's `[decision]`. Normal completion waits for idle. |
| `steer` | Try even on success when the result could change work in progress. |
| `queue` | Always defer, including failures and decisions. |

The proxy targets only the turn identified at launch with [`turn/steer`](https://learn.chatgpt.com/docs/app-server). This does not interrupt a running tool. If that turn is unknown or has changed, wait for `thread/status/changed` and use `turn/start` when idle. The Desktop queue route always enqueues; `--resume` does not steer.

`started` confirms local process launch only. Background jobs write terminal state to `event.json` and the delivery outcome to `delivery.json`. Read delivery separately from completion:

- Desktop: `delivery: queued` means enqueued. `resume: failed` means the resume attempt failed despite enqueueing; `unsupported` means the CLI lacks the flag. `accepted_or_already_loaded` does not distinguish a successful resume request from an already loaded thread.
- App Server: `steer accepted` means the server accepted input for the original turn; `turn accepted` means it accepted a new turn. Neither confirms the model processed the result.

A loaded Desktop can consume the queued event even if the CLI reports a failed resume. `reason` explains why delivery was deferred or queued. `attempt` identifies the route tried on a delivery error. If delivery is uncertain, check the receipt and the corresponding turn in the original thread. Do not automatically resend or rerun the job.

## Standalone Windows execution

Keep existing threads on their original server. To run separately, choose a new socket path inside a directory accessible only to the current user. Run `py -3.12 "$HOME\.codex\scripts\project_event.py" --serve --sock "$privateDir\worker.sock"` in the foreground. Connect the controller to this socket to create a thread. Use the same `--sock` for subsequent commands. Stop the server with Ctrl+C.

The script drops the inherited `CODEX_WINDOWS_REGISTERED_CORE` identity marker only for standalone child processes. It preserves sandbox and approval settings. Desktop sessions prefer the bundled CLI. When PATH points to an npm launcher in a standalone shell, the script resolves the native `codex.exe` from that installation.

## Continue with the same worker

Prefer native session tools. On Windows Desktop, send a new constraint to the active worker or specify a model and reasoning effort in the next message when idle. Confirm the project, thread and active turn first. For strict turn binding use `--steer` below.

`--probe` inspects the environment and thread without sending input. The script uses `CODEX_APP_RUNTIME_CLI_PATH` when set and searches `PATH` otherwise. On Unix it also checks `~/.local/bin/codex` if the command is missing from a noninteractive SSH session. It reports the selected path, version and command support. `queue_resume: true` indicates support for `queue --resume`; `proxy: true` indicates proxy support. Neither proves the origin is connected. Worker control requires `owner_connected: true`, a connection to the App Server that has loaded the thread. The Desktop queue only delivers job results.

Run from the worker's working directory. These examples use an isolated dependency environment and an existing private WebSocket control socket. On Unix, omit `--sock` for the default socket.

```bash
script=~/.codex/scripts/project_event.py
uv run --no-project --with 'wsproto>=1.2,<2' python "$script" --sock "$SOCK" --worker "$ID" --probe
uv run --no-project --with 'wsproto>=1.2,<2' python "$script" --sock "$SOCK" --worker "$ID" --model "$MODEL" --effort low --message 'Summarize the changes from existing results'
uv run --no-project --with 'wsproto>=1.2,<2' python "$script" --sock "$SOCK" --worker "$ID" --steer "$TURN_ID" --message 'Keep the existing interface compatible'
```

When idle, the script checks the requested model and effort against `model/list` before calling `turn/start`. The selection can carry over to later turns. While active, pass the returned `turn` as `TURN_ID` so `turn/steer` checks the turn before applying the instruction. Steering cannot change models. If the turn has ended, read its result. The script never retries or starts another turn automatically.
