# 项目内委派

[English](project-delegation.md) | 中文

每个项目保留自己的主会话，由它编排和验收，一次最多使用一名 Worker。任务可以在另一台主机运行，结果仍回到发起项目。只有用户明确指定时才联系其他项目。

## 选用

1. 选用[项目内委派](../templates/optional/project-delegation.zh-CN.md)后，以其替换全局 `AGENTS.md` 中的[按次授权](../templates/optional/subagent-context.md)条目。仅在用户授权的范围内替换，保留其他指令。只安装文件不会改变已打开会话的权限。
2. 将[编排指南](../templates/optional/guides/orchestration.zh-CN.md)放到 Codex 主目录的 `guides/orchestration.md`，将[所需角色](../templates/optional/agents/)放到 `agents/`。保留现有自定义角色。按客户端可用模型调整各角色 TOML 中的模型和推理强度。主会话沿用用户选择。
3. 需要限制原生并发时，将下列键合入现有配置。主机级设置影响这台主机上的所有项目，每个会话分别计数。只在用户选择该范围时应用。[Codex 子 Agent 配置](https://learn.chatgpt.com/docs/agent-configuration/subagents)

```toml
[agents]
max_concurrent_threads_per_session = 1
```

## 接收任务结果

优先使用原生完成通知。要保留本地或远程命令的结果时，可把[事件脚本](../scripts/project_event.py)放到发起端的 `scripts/project_event.py`。运行任务和 Windows 桌面队列只需 Python 3.10+ 标准库。连接 App Server 代理时，可用下方的 uv 示例，或一次性将依赖安装到脚本旁的独立目录。远端仅需已有的 SSH 和 POSIX shell。

```bash
python3 -m pip install --target ~/.codex/scripts/_project_event_deps 'wsproto>=1.2,<2'
```

Windows 使用 `py -3.12 -m pip install --target "$HOME\.codex\scripts\_project_event_deps" 'wsproto>=1.2,<2'`。安装后可直接用 Python 运行脚本。

在发起会话的项目目录运行。以下示例使用默认 Codex 主目录。Windows 改用 `py -3.12` 和 PowerShell 路径。运行目录应位于项目已有的私有输出区，每次使用新名称。

```bash
python3 ~/.codex/scripts/project_event.py --job out/build-01 -- cmake --build build
python3 ~/.codex/scripts/project_event.py --job out/ci-01 -- gh run watch RUN_ID --exit-status
python3 ~/.codex/scripts/project_event.py --job out/build-02 --ssh HOST --remote-cwd /path/to/project -- cmake --build build
```

脚本等待前台命令退出，保存最多 2 MiB 尾部输出到 `output.log`，写入 `event.json`，并向调用方返回一条终态和退出码。已有任务目录会阻止重复执行。SSH 返回 255 时标记为 `unknown`，先核对远端状态。脚本不会在 SSH 断开后接管远端任务。需要跨断线运行时，使用项目已有的作业管理器及其完成事件。

## 可选的会话续做

默认只返回结果。需要自动续做时，由原主会话在支持后台运行的环境启动命令，并在 `--` 前加 `--notify`。先确认用户已授权该任务自动续做。无需常驻监听，也不要同时安排定时检查。

从发起会话继承 `CODEX_THREAD_ID`，在该会话的工作目录启动脚本。任务结束后脚本核对会话 ID 和工作目录，只投递一次任务路径、状态和退出码。日志留在本地。

- **Windows Codex Desktop** 使用 `CODEX_APP_RUNTIME_CLI_PATH` 指向的桌面版 CLI。独立启动的 App Server 只负责核对会话归属。它看到的 `notLoaded` 是自身的加载状态。脚本通过 [`codex queue`](https://learn.chatgpt.com/docs/developer-commands?surface=cli#cli-codex-queue) 将消息投递到原会话，沿用其模型。保持桌面客户端运行、会话已加载。下面的 PowerShell 示例从该会话启动后台编译。

  ```powershell
  $script = Join-Path $HOME '.codex\scripts\project_event.py'
  $arguments = '-3.12 -B "{0}" --job out/build-03 --notify -- cmake --build build' -f $script
  Start-Process -FilePath (Get-Command py.exe).Source -ArgumentList $arguments -WorkingDirectory (Get-Location).Path -WindowStyle Hidden
  ```

- **Unix** 通过已有的 `codex app-server proxy` 连接，仅对空闲的原会话调用 [`turn/start`](https://learn.chatgpt.com/docs/app-server)。非默认控制套接字用 `--sock PATH` 指定。

`queued` 表示消息已入队，`turn accepted` 表示服务已接受请求。以原会话实际出现后续回复为准。连接不可用或送达状态不明时，保留 `event.json` 并先查看原会话，避免重复投递或重跑任务。

## Windows 独立运行

已有会话用原服务。需要独立运行时，在仅当前用户可访问的目录下选择一个新的套接字路径，前台运行 `py -3.12 "$HOME\.codex\scripts\project_event.py" --serve --sock "$privateDir\worker.sock"`。控制端连接这个套接字并创建会话，后续命令沿用同一个 `--sock`。结束时用 Ctrl+C 停止服务。

脚本只在启动独立服务子进程时去掉继承的 `CODEX_WINDOWS_REGISTERED_CORE` 身份标记，保留沙箱和审批设置。桌面会话优先使用自带 CLI。独立终端经 PATH 找到 npm 启动脚本时，解析对应安装中的原生 `codex.exe`。

## 继续同一个 Worker

优先使用客户端原生会话工具。Windows Desktop 中，可在 Worker 执行时向原会话追加要求，空闲后可在下一条消息中指定模型和推理档位。发送前核对项目、会话和当前轮次。需要严格绑定轮次时，用下方的 `--steer`。

`--probe` 只读取环境和会话。脚本优先使用 `CODEX_APP_RUNTIME_CLI_PATH`，未设置时才查找 `PATH`。Unix 非交互式 SSH 找不到命令时，再查 `~/.local/bin/codex`。探测结果包含路径、版本和命令支持情况。`proxy: true` 只表示 CLI 有代理命令。脚本控制 Worker 需要 `owner_connected: true`，即已连到加载该会话的 App Server。桌面队列只负责回传结果。

在 Worker 的工作目录运行。以下示例用临时依赖环境连接已有的私有 WebSocket 控制套接字。在 Unix 上使用默认套接字时可省略 `--sock`。

```bash
script=~/.codex/scripts/project_event.py
uv run --no-project --with 'wsproto>=1.2,<2' python "$script" --sock "$SOCK" --worker "$ID" --probe
uv run --no-project --with 'wsproto>=1.2,<2' python "$script" --sock "$SOCK" --worker "$ID" --model "$MODEL" --effort low --message '根据已有结果整理变更'
uv run --no-project --with 'wsproto>=1.2,<2' python "$script" --sock "$SOCK" --worker "$ID" --steer "$TURN_ID" --message '保留原接口兼容性'
```

空闲时，脚本用 `model/list` 核对模型和档位，再用 `turn/start` 开始下一轮。模型选择可能延续到后续轮次。执行中，将返回的 `turn` 作为 `TURN_ID`，由 `turn/steer` 核对轮次并追加指令。此时不能换模型。轮次失效时先查看结果，脚本不会自动补发或开启新一轮。
