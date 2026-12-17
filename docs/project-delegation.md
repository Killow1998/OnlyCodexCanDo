# Project delegation

English | [中文](project-delegation.zh-CN.md)

Each project keeps its own main conversation. It coordinates and accepts work from at most one worker at a time. A job may run on another host and still return to its originating project. Contact another project only at the user's explicit request.

## Opt in

1. When selected, replace the [per-task permission](../templates/optional/subagent-context.md) clause in the global `AGENTS.md` with [project delegation](../templates/optional/project-delegation.md). Apply only within the authorized scope and preserve unrelated instructions. Installing files alone does not change permissions in open conversations.
2. Place the [guide](../templates/optional/guides/orchestration.md) at `guides/orchestration.md` under Codex home. Copy the [selected roles](../templates/optional/agents/) into `agents/`. Preserve custom roles. Set the model and effort in each role TOML according to client availability. The main conversation keeps the user's model choice.
3. For a native concurrency limit, merge the following key into the existing configuration. A host-level setting affects all projects on the host, counted separately per session. Apply it only when that scope is selected. [Codex subagent configuration](https://learn.chatgpt.com/docs/agent-configuration/subagents)

```toml
[agents]
max_concurrent_threads_per_session = 1
```

## Receive results

Prefer native completion notifications. For a saved local or remote command result, place the optional [event script](../scripts/project_event.py) at `scripts/project_event.py` on the originating host. Jobs and Windows Desktop queue delivery use the Python 3.10+ standard library. For App Server proxy connections, use the uv examples below or install the dependency once in a private directory beside the script. The remote host needs only SSH and a POSIX shell.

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

## Optional follow-up turn

By default the script only returns the result. For an authorized automatic follow-up, launch the command from the main conversation in an environment supporting background execution and add `--notify` before `--`. No persistent listener or scheduled check is required.

Inherit `CODEX_THREAD_ID` from the originating conversation and launch the script in its working directory. On completion the script checks the thread ID and working directory and attempts one delivery with the job path, state and exit code. Logs stay local.

- **Windows Codex Desktop** uses the bundled CLI at `CODEX_APP_RUNTIME_CLI_PATH`. A separate App Server checks the thread's identity and directory. Its `notLoaded` status describes only that server. The script uses [`codex queue`](https://learn.chatgpt.com/docs/developer-commands?surface=cli#cli-codex-queue) to deliver to the original thread with its existing model. Keep the desktop client running with the thread loaded. The PowerShell example launches a background build from that thread.

  ```powershell
  $script = Join-Path $HOME '.codex\scripts\project_event.py'
  $arguments = '-3.12 -B "{0}" --job out/build-03 --notify -- cmake --build build' -f $script
  Start-Process -FilePath (Get-Command py.exe).Source -ArgumentList $arguments -WorkingDirectory (Get-Location).Path -WindowStyle Hidden
  ```

- **Unix** uses the existing `codex app-server proxy` connection to request [`turn/start`](https://learn.chatgpt.com/docs/app-server) only on an idle originating thread. Specify a nondefault control socket with `--sock PATH`.

`queued` confirms enqueueing and `turn accepted` confirms server acceptance. Verify the actual reply in the original thread. If the connection is unavailable or delivery is uncertain, keep `event.json` and check the thread before sending another message or rerunning the job.

## Standalone Windows execution

Keep existing threads on their original server. To run separately, choose a new socket path inside a directory accessible only to the current user. Run `py -3.12 "$HOME\.codex\scripts\project_event.py" --serve --sock "$privateDir\worker.sock"` in the foreground. Connect the controller to this socket to create a thread. Use the same `--sock` for subsequent commands. Stop the server with Ctrl+C.

The script drops the inherited `CODEX_WINDOWS_REGISTERED_CORE` identity marker only for standalone child processes. It preserves sandbox and approval settings. Desktop sessions prefer the bundled CLI. When PATH points to an npm launcher in a standalone shell, the script resolves the native `codex.exe` from that installation.

## Continue with the same worker

Prefer native session tools. On Windows Desktop, send a new constraint to the active worker or specify a model and reasoning effort in the next message when idle. Confirm the project, thread and active turn first. For strict turn binding use `--steer` below.

`--probe` inspects the environment and thread without sending input. The script uses `CODEX_APP_RUNTIME_CLI_PATH` when set and searches `PATH` otherwise. On Unix it also checks `~/.local/bin/codex` if the command is missing from a noninteractive SSH session. It reports the selected path, version and command support. `proxy: true` indicates CLI support. Worker control requires `owner_connected: true`, a connection to the App Server that has loaded the thread. The Desktop queue only delivers job results.

Run from the worker's working directory. These examples use an isolated dependency environment and an existing private WebSocket control socket. On Unix, omit `--sock` for the default socket.

```bash
script=~/.codex/scripts/project_event.py
uv run --no-project --with 'wsproto>=1.2,<2' python "$script" --sock "$SOCK" --worker "$ID" --probe
uv run --no-project --with 'wsproto>=1.2,<2' python "$script" --sock "$SOCK" --worker "$ID" --model "$MODEL" --effort low --message 'Summarize the changes from existing results'
uv run --no-project --with 'wsproto>=1.2,<2' python "$script" --sock "$SOCK" --worker "$ID" --steer "$TURN_ID" --message 'Keep the existing interface compatible'
```

When idle, the script checks the requested model and effort against `model/list` before calling `turn/start`. The selection can carry over to later turns. While active, pass the returned `turn` as `TURN_ID` so `turn/steer` checks the turn before applying the instruction. Steering cannot change models. If the turn has ended, read its result. The script never retries or starts another turn automatically.
