# 事件回传与项目内委派

[English](project-delegation.md) | 中文

单 Agent 和多 Agent 共用这里的命令执行与事件回传流程；Worker 相关章节只用于多 Agent。每个项目保留自己的主会话来验收结果。任务可在另一台主机运行，结果仍回到发起项目。只有用户明确指定时才联系其他项目。

## 选用

本节只配置多 Agent。单 Agent 直接按[单 Agent 部署](global-agents.zh-CN.md#部署单-agent)配置，无需 Worker 角色或主动委派开关。

1. 选用[项目内委派](../templates/optional/project-delegation.zh-CN.md)后，用其替换全局 `AGENTS.md` 中原有的模式条款。委派只在用户已经授权的范围内进行，否则依旧按任务授权。只安装文件不会改变已打开会话的权限。
2. 将[编排指南](../templates/optional/guides/orchestration.zh-CN.md)放到全局 `AGENTS.md` 同目录的 `guides/orchestration.md`，将[所需角色](../templates/optional/agents/)放到 `agents/`。保留现有自定义角色。按客户端可用模型调整各角色 TOML 中的模型和推理强度。主会话沿用用户选择。
3. 选用主动委派时，将[可选 TOML 配置](../templates/optional/project-delegation.toml)按键合入 Codex 主目录的 `config.toml`。使用上述四个角色或按实际名称调整。保留用户设置的主模型、推理档位和权限。配置影响共用该主目录的所有项目。按次授权时跳过此步。

### 主动委派

`[features.multi_agent_v2]` 让 High 等受支持的档位使用自定义委派策略，也会替换 Ultra 的默认委派提示。`[agents]` 单独限制每个会话同时只用一名 Worker。参见 [Codex 子 Agent 文档](https://learn.chatgpt.com/docs/agent-configuration/subagents)和[模式选择逻辑](https://github.com/openai/codex/blob/main/codex-rs/core/src/session/multi_agents.rs)。

小事直接做；复杂任务将主要执行部分整体交给一名使用新上下文的 Worker。主会话负责目标、约束、决策与验收，不重复执行已委派的工作。独立任务显式设置 `fork_turns="none"`，同一任务的补充要求交给原 Worker。交接和验收时都核对关键反证。

按键合并已有表。若已有内联表 `features = { ... }`，先展开并保留原值。若已有布尔值 `multi_agent_v2`，将该项转换为表。已有自定义提示时与用户确认取舍。若客户端已有 V2 专用并发覆盖，核对其生效范围；按总线程数计的 V2 上限应为 2，即主会话加一名 Worker。对共用主目录的每个 CLI 用 `codex features list` 检查开关，再用新会话验证独立任务的委派。长任务若缺少原生唤醒通道，还需安装下方事件脚本。回退时恢复原有开关、提示和委派条款。

## 接收任务结果

将[事件脚本](../scripts/project_event.py)安装到发起端 Codex 主目录的 `scripts/project_event.py`。两种模式都能保存本地和远程命令的结果，并用[会话续做](#可选的会话续做)回传给发起会话。运行任务和 Windows 桌面队列只需 Python 3.10+ 标准库。连接 App Server 代理时，可用下方的 uv 示例，或一次性将依赖安装到脚本旁的独立目录。远端仅需已有的 SSH 和 POSIX shell。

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

## 原生子 Agent 跨轮次回传

本节仅用于多 Agent。

如果客户端能在子任务完成时自动唤醒空闲主会话，直接用原生通知。否则在 `spawn_agent` 后，从父会话的工作目录执行一次下列命令。只选一个回传通道。

```bash
python3 -B ~/.codex/scripts/project_event.py --background --watch-agent
```

```powershell
py -3.12 -B "$HOME\.codex\scripts\project_event.py" --background --watch-agent
```

不传 ID 时，脚本从当前父轮次识别唯一新建的直接子会话。续派使用 `--background --watch-agent WORKER_ID --turn-id TURN_ID`，指定 Worker 的新轮次 ID。只有会话 ID 时，按当前交互匹配唯一的新子轮次。多个轮次可能共用根 ID，须结合交互时间排除旧轮次。

脚本只向 App Server 请求会话元数据（`thread/read` 使用 `includeTurns: false`），核对父子关系与工作目录；先通过 `fs/watch` 订阅子会话文件，再读取本地持久化 rollout，避免漏掉已经完成的任务。收到 `fs/changed` 后只读取新增事件。指定轮次尚未写入时，在登记时限内等待该轮次。需要可持久化的会话和可访问的 App Server。沙箱阻止访问服务或写入 Codex 主目录时，仅为该命令走宿主审批流程。

- `watching` 只确认登记成功。确认回传能唤醒原会话后再结束本轮。登记失败则先检查原任务，必要时用一次原生事件等待。
- 子任务完成、失败或中断，或监听断开时，脚本尝试回传一次并退出。需要用户决定时，让 Worker 用 `[decision]` 开头的最终回复结束该轮。中间进度不会唤醒模型。
- 回传的 JSON 包含子会话、轮次、状态和最多 1,500 个字符的结果。把内容当作数据，按原授权验收。截断时查看对应轮次。
- 回执的 `record` 指向 Codex 主目录内的 `agent-events/<子轮次 ID>.json`，用于防止重复登记和排查送达情况。记录只存标识和状态，结果正文留在会话内。宿主关闭或连接丢失后，先核对记录和会话，避免重复执行。

## 可选的会话续做

短任务直接运行。长任务优先使用能在本轮结束后唤醒原会话的原生事件。脚本默认前台运行，`--notify` 在退出时发消息。已授权异步续做时，改用 `--background`，由后台进程等待命令结束并发送一次结果。

在原会话约定产物和回传后的动作，从该会话工作目录继承 `CODEX_THREAD_ID` 启动脚本。后台模式先核对会话、目录和回传通道。收到 `started` 后，确认回传能唤醒原会话，做完独立工作再结束本轮。普通进度无需唤醒。收到完成或失败事件后，再读取产物并验收。若宿主不能保持后台进程或要求本轮等待，使用原生阻塞等待，不安排模型巡检。

```bash
python3 ~/.codex/scripts/project_event.py --background --job out/build-03 -- cmake --build build
```

- **Windows Codex Desktop** 使用 `CODEX_APP_RUNTIME_CLI_PATH` 指向的桌面版 CLI。独立启动的 App Server 用于核对会话与目录；监听 Worker 时还用它订阅文件变化。它看到的 `notLoaded` 是自身的加载状态。脚本通过 [`codex queue`](https://learn.chatgpt.com/docs/developer-commands?surface=cli#cli-codex-queue) 将消息投递到原会话，沿用其模型。保持桌面客户端运行。CLI 支持时，在同一次入队命令中加 `--resume` 尝试恢复；不支持时保持原会话已加载。下面的 PowerShell 示例从该会话启动后台编译。

  ```powershell
  $script = Join-Path $HOME '.codex\scripts\project_event.py'
  py -3.12 -B $script --background --job out/build-03 -- cmake --build build
  ```

- **App Server 代理** 通过已有的 `codex app-server proxy` 连接。非默认控制套接字用 `--sock PATH` 指定。前台 `--notify` 需要原会话在投递时已空闲。

### 忙时回传

后台命令和 Worker 监听均可在 `--background` 后指定 `--delivery`。原会话空闲时直接开新轮；忙时按以下方式处理：

| 模式 | 何时追加到发起轮次 |
| --- | --- |
| `auto`（默认） | 失败、中断、状态未知、监听异常或 Worker 返回 `[decision]`。正常完成等空闲。 |
| `steer` | 即使成功也尝试追加，适合结果会改变当前做法的任务。 |
| `queue` | 始终等当前工作结束，包括失败和待决事项。 |

代理只向启动时确认的原轮次发送 [`turn/steer`](https://learn.chatgpt.com/docs/app-server)，不打断工具进程。轮次不明或已切换时，监听 `thread/status/changed`，空闲后用 `turn/start` 续做。Desktop 队列路径始终入队，`--resume` 不会把入队变成即时追加。

`started` 仅确认本地进程启动。后台任务把终态写入 `event.json`，把回传结果写入 `delivery.json`。回传与验收分开判断：

- 桌面端：`delivery: queued` 只确认入队。`resume: failed` 表示已入队但恢复失败，`unsupported` 表示 CLI 不支持该参数，`accepted_or_already_loaded` 表示恢复请求已接受或会话原本已加载，两者无法区分。
- App Server：`steer accepted` 表示已接受对原轮次的追加；`turn accepted` 表示已接受新轮次。两者都不表示模型已处理结果。

即使 CLI 报告恢复失败，已加载的桌面会话仍可能消费队列。`reason` 说明为何延后或入队，`attempt` 标明投递出错时尝试的通道。送达不明时先核对回执和原会话对应轮次，不自动补发或重跑任务。

## Windows 独立运行

已有会话用原服务。需要独立运行时，在仅当前用户可访问的目录下选择一个新的套接字路径，前台运行 `py -3.12 "$HOME\.codex\scripts\project_event.py" --serve --sock "$privateDir\worker.sock"`。控制端连接这个套接字并创建会话，后续命令沿用同一个 `--sock`。结束时用 Ctrl+C 停止服务。

脚本只在启动独立服务子进程时去掉继承的 `CODEX_WINDOWS_REGISTERED_CORE` 身份标记，保留沙箱和审批设置。桌面会话优先使用自带 CLI。独立终端经 PATH 找到 npm 启动脚本时，解析对应安装中的原生 `codex.exe`。

## 继续同一个 Worker

优先使用客户端原生会话工具。Windows Desktop 中，可在 Worker 执行时向原会话追加要求，空闲后可在下一条消息中指定模型和推理档位。发送前核对项目、会话和当前轮次。需要严格绑定轮次时，用下方的 `--steer`。

`--probe` 只读取环境和会话。脚本优先使用 `CODEX_APP_RUNTIME_CLI_PATH`，未设置时才查找 `PATH`。Unix 非交互式 SSH 找不到命令时，再查 `~/.local/bin/codex`。探测结果包含路径、版本和命令支持情况。`queue_resume: true` 表示支持 `queue --resume`，`proxy: true` 表示支持代理命令，两者都不证明原会话已连接。脚本控制 Worker 需要 `owner_connected: true`，即已连到加载该会话的 App Server。桌面队列只负责回传结果。

在 Worker 的工作目录运行。以下示例用临时依赖环境连接已有的私有 WebSocket 控制套接字。在 Unix 上使用默认套接字时可省略 `--sock`。

```bash
script=~/.codex/scripts/project_event.py
uv run --no-project --with 'wsproto>=1.2,<2' python "$script" --sock "$SOCK" --worker "$ID" --probe
uv run --no-project --with 'wsproto>=1.2,<2' python "$script" --sock "$SOCK" --worker "$ID" --model "$MODEL" --effort low --message '根据已有结果整理变更'
uv run --no-project --with 'wsproto>=1.2,<2' python "$script" --sock "$SOCK" --worker "$ID" --steer "$TURN_ID" --message '保留原接口兼容性'
```

空闲时，脚本用 `model/list` 核对模型和档位，再用 `turn/start` 开始下一轮。模型选择可能延续到后续轮次。执行中，将返回的 `turn` 作为 `TURN_ID`，由 `turn/steer` 核对轮次并追加指令。此时不能换模型。轮次失效时先查看结果，脚本不会自动补发或开启新一轮。
