"""Deliver a project job result or direct one existing project worker."""

import argparse
import json
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
import threading
from collections import deque
from pathlib import Path


class AppServer:
    def __init__(self, process, proxy=False):
        self.process = process
        self.socket = None
        if proxy:
            dependencies = Path(__file__).resolve().with_name("_project_event_deps")
            if dependencies.is_dir():
                sys.path.insert(0, str(dependencies))
            try:
                from wsproto import ConnectionType, WSConnection, events
            except ImportError:
                raise RuntimeError("proxy requires wsproto (use uv run --with wsproto)") from None
            self.events = events
            self.socket = WSConnection(ConnectionType.CLIENT)
            self.write_frame(events.Request(host="localhost", target="/"))
            self.frames = self.read_frames()
            if not isinstance(next(self.frames, None), events.AcceptConnection):
                raise RuntimeError("App Server WebSocket handshake rejected")

    def write_frame(self, frame):
        self.process.stdin.write(self.socket.send(frame))
        self.process.stdin.flush()

    def read_frames(self):
        while chunk := self.process.stdout.read1(65536):
            self.socket.receive_data(chunk)
            yield from self.socket.events()

    def send(self, message):
        body = json.dumps(message)
        if self.socket:
            self.write_frame(self.events.TextMessage(data=body))
        else:
            self.process.stdin.write((body + "\n").encode())
            self.process.stdin.flush()

    def __iter__(self):
        if not self.socket:
            yield from map(json.loads, self.process.stdout)
            return
        parts = []
        for frame in self.frames:
            if isinstance(frame, self.events.TextMessage):
                parts.append(frame.data)
                if frame.message_finished:
                    yield json.loads("".join(parts))
                    parts.clear()
            elif isinstance(frame, self.events.Ping):
                self.write_frame(frame.response())
            elif isinstance(frame, self.events.CloseConnection):
                break


def request(server, number, method, params):
    server.send({"id": number, "method": method, "params": params})
    for reply in server:
        if reply.get("id") == number and "method" not in reply:
            if "error" in reply:
                raise RuntimeError(method + " rejected")
            return reply["result"]
    raise RuntimeError("connection closed")


def initialize(server):
    request(server, 1, "initialize", {"clientInfo": {"name": "occd", "version": "1"}})
    server.send({"method": "initialized"})


def cli_output(cli, *args):
    result = subprocess.run([cli, *args], check=False, capture_output=True, timeout=10, encoding="utf-8", errors="replace")
    return result.stdout.strip() if result.returncode == 0 else ""


def resolve_cli():
    bundled = os.environ.get("CODEX_APP_RUNTIME_CLI_PATH")
    cli = bundled or shutil.which("codex")
    source = "runtime" if bundled else "PATH"
    if not bundled and cli and os.name == "nt" and Path(cli).suffix.lower() != ".exe":
        arm = platform.machine().lower() in ("arm64", "aarch64")
        arch, target = ("arm64", "aarch64") if arm else ("x64", "x86_64")
        package = Path(cli).parent / "node_modules/@openai/codex"
        native = package / f"node_modules/@openai/codex-win32-{arch}"
        for root in (native, package):
            binary = root / "vendor" / f"{target}-pc-windows-msvc" / "bin/codex.exe"
            if binary.is_file():
                return str(binary), "npm"
        raise RuntimeError("Windows requires the native Codex executable. Set CODEX_APP_RUNTIME_CLI_PATH to codex.exe")
    if not cli and os.name == "posix":
        cli = str(Path.home() / ".local/bin/codex")
        source = "user-bin"
    if not cli or not Path(cli).is_file():
        raise RuntimeError("origin CLI unavailable")
    return cli, source


def app_server_environment():
    env = os.environ.copy()
    if os.name == "nt":
        env.pop("CODEX_WINDOWS_REGISTERED_CORE", None)
    return env


def discover(sock, probe):
    cli, source = resolve_cli()
    route = "desktop" if source == "runtime" else "unavailable"
    if sock or os.name != "nt":
        route = "proxy"
    queue = cli_output(cli, "queue", "--help") if probe or route == "desktop" else ""
    proxy = cli_output(cli, "app-server", "proxy", "--help") if probe or route == "proxy" else ""
    return {
        "cli": cli,
        "source": source,
        "version": cli_output(cli, "--version") if probe else None,
        "queue": "--thread" in queue and "--message" in queue,
        "proxy": "--sock" in proxy,
        "route": route,
    }


def read_status(server, thread_id, project):
    thread = request(server, 2, "thread/read", {"threadId": thread_id})["thread"]
    if thread["id"] != thread_id or Path(thread["cwd"]).resolve() != project:
        raise RuntimeError("thread or project mismatch")
    return thread["status"]["type"]


def check_model(server, model, effort):
    cursor = None
    while True:
        page = request(server, 3, "model/list", {"limit": 100, "cursor": cursor})
        for entry in page["data"]:
            if model == entry["model"]:
                if effort and not any(item["reasoningEffort"] == effort for item in entry["supportedReasoningEfforts"]):
                    raise RuntimeError("unsupported reasoning effort")
                return
        cursor = page.get("nextCursor")
        if not cursor:
            raise RuntimeError("model unavailable")


def send_turn(server, thread_id, status, message, *, model=None, effort=None, steer=None):
    params = {"threadId": thread_id, "input": [{"type": "text", "text": message}]}
    if steer:
        if status != "active":
            raise RuntimeError("no active turn to steer")
        result = request(server, 4, "turn/steer", {**params, "expectedTurnId": steer})
        return {"delivery": "steer accepted", "turn": result["turnId"]}
    if status != "idle":
        raise RuntimeError("target must be idle on its owning server")
    if model:
        check_model(server, model, effort)
        params["model"] = model
        if effort:
            params["effort"] = effort
    result = request(server, 4, "turn/start", params)
    return {"delivery": "turn accepted", "turn": result["turn"]["id"]}


def dispatch(args, message=None):
    origin = os.environ.get("CODEX_THREAD_ID")
    thread_id = args.worker or origin
    runtime = {}
    try:
        runtime = discover(args.sock, args.probe)
        cli = runtime["cli"]
        if not thread_id:
            raise RuntimeError("missing origin thread")
        desktop = runtime["route"] == "desktop"
        if desktop:
            command = [cli, "app-server", "--stdio"]
        elif runtime["route"] == "proxy" and runtime["proxy"]:
            command = [cli, "app-server", "proxy"]
            if args.sock:
                command.extend(["--sock", args.sock])
        else:
            raise RuntimeError("no supported origin connection")
        with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=app_server_environment() if desktop else None) as process:
            timeout = threading.Timer(20, process.kill)
            timeout.start()
            try:
                server = AppServer(process, proxy=not desktop)
                initialize(server)
                status = read_status(server, thread_id, Path.cwd())
                if args.probe:
                    return {**runtime, "status": status, "owner_connected": not desktop and status in ("active", "idle")}
                if desktop:
                    if args.worker:
                        raise RuntimeError("worker control needs the owning App Server or native Desktop tools")
                    if not runtime["queue"]:
                        raise RuntimeError("queue unavailable")
                    result = subprocess.run([cli, "queue", "--thread", thread_id, "--message", message], check=False, timeout=15, capture_output=True)
                    if result.returncode:
                        raise RuntimeError("queue failed")
                    return {"delivery": "queued"}
                return send_turn(server, thread_id, status, message, model=args.model, effort=args.effort, steer=args.steer)
            finally:
                timeout.cancel()
                if process.poll() is None:
                    process.terminate()
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.TimeoutExpired) as error:
        return {**(runtime if args.probe else {}), "error": str(error)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--probe", action="store_true", help="Inspect the CLI and target thread without sending input")
    parser.add_argument("--serve", action="store_true", help="Run a standalone App Server in the foreground on a private --sock path")
    parser.add_argument("--sock", help="Existing owning App Server control socket")
    parser.add_argument("--worker", help="Existing worker thread ID in this project")
    parser.add_argument("--message", help="Worker instruction")
    parser.add_argument("--model", help="Worker model for a new turn")
    parser.add_argument("--effort", help="Reasoning effort for --model")
    parser.add_argument("--steer", help="Expected active worker turn ID")
    parser.add_argument("--job", help="Fresh relative output directory in the current project")
    parser.add_argument("--ssh", help="SSH alias for a POSIX execution host")
    parser.add_argument("--remote-cwd", help="Absolute directory for this project on the execution host")
    parser.add_argument("--notify", action="store_true", help="Send one completion event to the originating Codex thread")
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    for name in ("worker", "model", "effort", "steer", "sock"):
        value = getattr(args, name)
        if value is not None and not value.strip():
            parser.error(f"--{name} cannot be empty")
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if args.serve:
        if not args.sock or any(
            (args.probe, args.worker, args.message, args.model, args.effort, args.steer, args.job, args.notify, args.ssh, args.remote_cwd, command)
        ):
            parser.error("use --serve with only --sock PATH")
        sock = Path(args.sock).absolute()
        if not sock.parent.is_dir() or os.path.lexists(sock):
            parser.error("use a new socket path inside an existing private directory")
        try:
            cli, _ = resolve_cli()
            return subprocess.run([cli, "app-server", "--listen", f"unix://{sock}"], env=app_server_environment(), check=False).returncode
        except (OSError, RuntimeError) as error:
            parser.error(str(error))
    if args.probe or args.worker:
        if command or args.job or args.notify or args.ssh or args.remote_cwd:
            parser.error("use probe or worker control separately from jobs")
        if args.probe:
            if args.message or args.model or args.effort or args.steer:
                parser.error("--probe takes only --worker and --sock")
        elif not args.message or not args.message.strip() or args.worker == os.environ.get("CODEX_THREAD_ID"):
            parser.error("supply --message and a worker distinct from the originating thread")
        if args.steer and (args.model or args.effort):
            parser.error("--steer cannot change the model or effort")
        if args.effort and not args.model:
            parser.error("--effort requires --model")
        result = dispatch(args, args.message)
        print(json.dumps(result))
        return int("error" in result)
    if args.message or args.model or args.effort or args.steer or (args.sock and not args.notify):
        parser.error("worker controls require --worker and socket delivery requires --notify")
    if not args.job or not command:
        parser.error("supply --job and a command after --")
    if args.ssh is not None or args.remote_cwd is not None:
        if not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.@-]*", args.ssh or "") or not (args.remote_cwd or "").startswith("/"):
            parser.error("use --ssh HOST with --remote-cwd /absolute/path")
        remote = f"cd {shlex.quote(args.remote_cwd)} && exec {shlex.join(command)}"
        command = ["ssh", "-T", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes", args.ssh, remote]

    job = Path(args.job)
    if not re.fullmatch(r"[a-zA-Z0-9_./-]+", args.job) or ".." in job.parts or Path.cwd() not in job.resolve().parents or job.is_absolute():
        parser.error("use a project-relative job path with letters, numbers, dots, underscores, hyphens or slashes")
    try:
        job.mkdir(mode=0o700, parents=True)
    except FileExistsError:
        parser.error("job directory already exists")
    try:
        process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    except OSError as error:
        output = [str(error).encode()]
        state, code = "launch_failed", 127
    else:
        with process:
            output = deque(iter(lambda: process.stdout.read(65536), b""), maxlen=32)
            code = process.wait()
        state = "completed" if code == 0 else "failed"
        if args.ssh and code == 255:
            state = "unknown"
    (job / "output.log").write_bytes(b"".join(output))

    event = {"job": job.as_posix(), "state": state, "exit_code": code}
    record = job / "event.json"
    record.with_suffix(".tmp").write_text(json.dumps(event) + "\n", encoding="utf-8")
    record.with_suffix(".tmp").replace(record)
    if args.notify:
        message = f"Job status: {json.dumps(event)}. See {event['job']}/output.log. Continue within the original scope."
        result = dispatch(args, message)
        event["delivery"] = result.get("delivery") or f"delivery unconfirmed ({result['error']})"
    print(json.dumps(event))
    return code if code >= 0 else 128 - code


if __name__ == "__main__":
    raise SystemExit(main())
