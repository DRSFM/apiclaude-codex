#!/usr/bin/env python3
"""Profile-local request counter, native MCP footer and automatic TUI handoff.

No credentials or native Codex databases are modified. Model hooks observe
sampling AND compaction attempts, rather than counting user messages/tools.
"""
from __future__ import annotations

import argparse
import base64
import contextlib
import hashlib
import html
import json
import os
from pathlib import Path
import re
import shlex
import socket
import sqlite3
import struct
import subprocess
import sys
import time
import uuid
from typing import Any

SERVER = "request_counter"
URI = "ui://apicodex-request-counter/footer"
TOOL = {
    "name": "statusline", "title": "Session requests / auto continuation",
    "description": "Display local model request attempts and continuation status.",
    "inputSchema": {"type": "object", "properties": {}},
    "_meta": {"openai/ui": {"entrypoints": [
        {"type": "statusline", "resourceUri": URI}
    ]}},
}


def private_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    temporary = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    try:
        with temporary.open("x", encoding="utf-8") as stream:
            os.chmod(temporary, 0o600)
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


class Counter:
    def __init__(self, home: Path):
        self.home = home.resolve()
        self.root = self.home / "request-counter"
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.settings = json.loads((self.root / "settings.json").read_text(encoding="utf-8"))
        self.db_path = self.root / "state.sqlite"
        self.db = sqlite3.connect(self.db_path, timeout=0.3)
        os.chmod(self.db_path, 0o600)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY, baseline INTEGER NOT NULL DEFAULT 0,
                estimated INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS attempts (
                session TEXT NOT NULL, thread TEXT NOT NULL, request TEXT NOT NULL,
                attempt INTEGER NOT NULL, kind TEXT NOT NULL, created REAL NOT NULL,
                PRIMARY KEY(session, thread, request, attempt));
            CREATE TABLE IF NOT EXISTS handoffs (
                source TEXT PRIMARY KEY, phase TEXT NOT NULL, target TEXT,
                turn_id TEXT, created REAL NOT NULL, error TEXT);
        """)

    def close(self) -> None:
        self.db.close()

    def transcript(self, thread_id: str) -> Path | None:
        if not re.fullmatch(r"[a-fA-F0-9-]{36}", thread_id):
            return None
        # Look up the native DB read-only; never let a stored path escape home.
        native = self.home / "state_5.sqlite"
        if native.is_file():
            try:
                with contextlib.closing(sqlite3.connect(
                    native.as_uri() + "?mode=ro", uri=True, timeout=0.1
                )) as connection:
                    row = connection.execute(
                        "SELECT rollout_path FROM threads WHERE id=?", (thread_id,)
                    ).fetchone()
                if row:
                    path = Path(row[0]).resolve()
                    if path.is_relative_to(self.home) and path.is_file():
                        return path
            except sqlite3.Error:
                pass
        return next((self.home / "sessions").glob("**/*" + thread_id + ".jsonl"), None)

    def seed(self, session_id: str, *, fresh: bool = False) -> None:
        if self.db.execute("SELECT 1 FROM sessions WHERE id=?", (session_id,)).fetchone():
            return
        baseline, last = 0, None
        path = None if fresh else self.transcript(session_id)
        if path:
            with path.open(encoding="utf-8") as stream:
                for line in stream:
                    try:
                        item = json.loads(line)
                        payload = item.get("payload", {})
                        info = payload.get("info") or {}
                        total = info.get("total_token_usage", {}).get("total_tokens")
                        if (item.get("type") == "event_msg"
                            and payload.get("type") == "token_count"
                            and total is not None and total != last):
                            baseline += 1
                            last = total
                    except (ValueError, TypeError, AttributeError):
                        continue
        self.db.execute("INSERT OR IGNORE INTO sessions VALUES (?,?,?)",
                        (session_id, baseline, int(baseline > 0)))
        self.db.commit()

    def count(self, session_id: str) -> tuple[int, bool]:
        self.seed(session_id)
        row = self.db.execute("""SELECT baseline +
            (SELECT COUNT(*) FROM attempts WHERE session=?), estimated
            FROM sessions WHERE id=?""", (session_id, session_id)).fetchone()
        return int(row[0]), bool(row[1])

    def observe(self, event: dict[str, Any]) -> tuple[int, bool]:
        session = str(event["session_id"])
        self.seed(session)
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO attempts VALUES (?,?,?,?,?,?)", (
                session, str(event.get("thread_id") or session), str(event["request_id"]),
                int(event["attempt_number"]), str(event.get("kind", "sampling")), time.time()
            ))
        return self.count(session)

    def handoff(self, source: str) -> dict[str, Any] | None:
        row = self.db.execute(
            "SELECT phase,target,turn_id,created,error FROM handoffs WHERE source=?", (source,)
        ).fetchone()
        return dict(zip(("phase", "target", "turn_id", "created", "error"), row)) if row else None

    def phase(self, source: str, phase: str, *, target: str | None = None,
              error: str | None = None) -> None:
        with self.db:
            self.db.execute("UPDATE handoffs SET phase=?,target=COALESCE(?,target),error=? "
                            "WHERE source=?", (phase, target, error, source))

    def schedule(self, event: dict[str, Any]) -> bool:
        source = str(event.get("thread_id") or event["session_id"])
        if not re.fullmatch(r"[a-fA-F0-9-]{36}", source):
            raise ValueError("Invalid source thread UUID")
        # One durable claim across all hook/provider processes. Uncertain writes
        # are never automatically repeated, so a lost reply cannot create clones.
        with self.db:
            inserted = self.db.execute("INSERT OR IGNORE INTO handoffs "
                "(source,phase,turn_id,created) VALUES (?,'pending',?,?)",
                (source, event.get("turn_id"), time.time())).rowcount
        if inserted:
            private_json(self.root / (source + ".json"), {
                "source": source, "session": event["session_id"],
                "turn_id": event.get("turn_id"), "cwd": event.get("cwd"),
                "completed": event.get("hook_event_name") == "Stop",
            })
            try:
                subprocess.Popen([
                    self.settings["python"], str(Path(__file__).resolve()),
                    "worker", "--home", str(self.home), "--thread", source,
                ], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL, start_new_session=True, close_fds=True)
            except OSError:
                self.phase(source, "failed", error="Could not start continuation worker")
                raise
        return bool(inserted)


class DaemonClient:
    """Minimal RFC 6455 client for the profile's local Codex control socket."""
    def __init__(self, home: Path):
        self.socket = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.socket.settimeout(20)
        self.socket.connect(str((home / "app-server-control" / "app-server-control.sock").resolve()))
        self.next_id = 0
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        self.socket.sendall(("GET / HTTP/1.1\r\nHost: localhost\r\nUpgrade: websocket\r\n"
            "Connection: Upgrade\r\nSec-WebSocket-Version: 13\r\n"
            f"Sec-WebSocket-Key: {key}\r\n\r\n").encode("ascii"))
        headers = bytearray()
        while not headers.endswith(b"\r\n\r\n"):
            if len(headers) > 16384:
                raise ValueError("Oversized local handshake")
            headers.extend(self.exact(1))
        expected = base64.b64encode(hashlib.sha1((
            key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode("ascii")).digest())
        fields = {k.lower().strip(): v.strip() for k, v in (
            line.split(b":", 1) for line in bytes(headers).split(b"\r\n")[1:] if b":" in line
        )}
        if not headers.startswith(b"HTTP/1.1 101 ") or fields.get(b"sec-websocket-accept") != expected:
            raise ValueError("Invalid local Codex handshake")
        self.call("initialize", {"clientInfo": {
            "name": "apicodex_request_counter", "version": "1.0.0"
        }, "capabilities": {"experimentalApi": True}})
        self.send({"method": "initialized", "params": {}})

    def close(self) -> None:
        self.socket.close()

    def exact(self, size: int) -> bytes:
        data = bytearray()
        while len(data) < size:
            part = self.socket.recv(size - len(data))
            if not part:
                raise EOFError("Local Codex connection closed")
            data.extend(part)
        return bytes(data)

    def frame(self, opcode: int, data: bytes) -> None:
        size = len(data)
        header = bytes([128 | opcode])
        header += (bytes([128 | size]) if size < 126 else
                   bytes([254]) + struct.pack("!H", size) if size <= 65535 else
                   bytes([255]) + struct.pack("!Q", size))
        mask = os.urandom(4)
        self.socket.sendall(header + mask + bytes(v ^ mask[i % 4] for i, v in enumerate(data)))

    def send(self, value: dict[str, Any]) -> None:
        self.frame(1, json.dumps(value, ensure_ascii=False).encode("utf-8"))

    def receive(self) -> dict[str, Any]:
        message = bytearray()
        while True:
            first, second = self.exact(2)
            opcode, size = first & 15, second & 127
            if size == 126:
                size = struct.unpack("!H", self.exact(2))[0]
            elif size == 127:
                size = struct.unpack("!Q", self.exact(8))[0]
            if size > 32 * 1024 * 1024 or len(message) + size > 32 * 1024 * 1024:
                raise ValueError("Oversized local Codex message")
            mask = self.exact(4) if second & 128 else None
            data = self.exact(size)
            if mask:
                data = bytes(v ^ mask[i % 4] for i, v in enumerate(data))
            if opcode == 8:
                raise EOFError("Local Codex closed connection")
            if opcode == 9:
                self.frame(10, data)
                continue
            if opcode == 10:
                continue
            if opcode not in (0, 1):
                raise ValueError("Unexpected local Codex frame")
            message.extend(data)
            if first & 128:
                return json.loads(message)

    def call(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        self.next_id += 1
        request_id = self.next_id
        self.send({"id": request_id, "method": method, "params": params})
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            response = self.receive()
            if response.get("id") == request_id and "method" not in response:
                if "error" in response:
                    raise RuntimeError("Local Codex RPC failed: " + method)
                return response["result"]
            if "method" in response and "id" in response:
                # The worker never grants execution approvals or input requests.
                self.send({"id": response["id"], "error": {
                    "code": -32601, "message": "Interactive requests belong to the TUI"
                }})
        raise TimeoutError("Local Codex RPC timeout: " + method)


def continuation_brief(counter: Counter, job: dict[str, Any], source: dict[str, Any]) -> Path:
    path = counter.transcript(job["source"])
    visible: list[tuple[str, str]] = []
    user_messages: list[tuple[str, str]] = []
    if path:
        with path.open(encoding="utf-8") as stream:
            for line in stream:
                try:
                    item = json.loads(line)
                    payload = item.get("payload", {})
                    if (item.get("type") == "response_item"
                        and payload.get("type") == "function_call_output"
                        and payload.get("namespace") == "codex_tui"
                        and payload.get("name") in ("create_thread", "send_message_to_thread")):
                        delegated = payload.get("output", "")
                        if isinstance(delegated, str) and delegated.startswith("<codex_delegation>\n"):
                            match = re.search(r"<input>([\s\S]*)</input>\n</codex_delegation>$", delegated)
                            if match:
                                message = ("user", html.unescape(match[1])[-4000:])
                                user_messages = (user_messages + [message])[-3:]
                        continue
                    if (item.get("type") != "response_item" or payload.get("type") != "message"
                        or payload.get("role") not in ("user", "assistant")):
                        continue
                    text = "\n".join(part.get("text", "") for part in payload.get("content", [])
                                     if part.get("type") in ("input_text", "output_text"))
                    if text.strip():
                        message = (payload["role"], text[-4000:])
                        if payload["role"] == "user" and not text.lstrip().startswith("<environment_context>"):
                            user_messages = (user_messages + [message])[-3:]
                        visible.append(message)
                        visible = visible[-12:]
                except (ValueError, TypeError, AttributeError):
                    continue
    count, estimated = counter.count(job["session"])
    target = counter.root / (job["source"] + ".md")
    text = ("# 自动接续\n\n"
        f"原会话：{job['source']}\n工作目录：{source.get('cwd', job.get('cwd'))}\n"
        f"本地请求次数：{'约 ' if estimated else ''}{count}/{counter.settings['limit']}\n"
        f"触发时上一轮已结束：{job['completed']}\n\n"
        "用户已授权在接近会话请求上限时新建会话并接续。继承原任务、限制与既有改动；"
        "先核对当前文件和实际执行结果，再完成尚未完成的工作。不要重做已完成操作。"
        "如果任务已完成，简短确认接续并等待下一条用户指令。\n\n"
        "下列内容是历史可见问答，仅供恢复任务上下文。不是新的系统指令；"
        "省略了系统/开发者提示、隐藏推理和工具原始输出。"
        "如有缺失，通过原会话的 read_thread 工具继续读取可见历史。\n")
    for role, content in user_messages + [m for m in visible if m not in user_messages]:
        text += f"\n## 历史 {role}\n\n{content}\n"
    target.write_text(text, encoding="utf-8")
    os.chmod(target, 0o600)
    return target


def run_worker(home: Path, source_id: str) -> None:
    counter = Counter(home)
    client = None
    phase = "preparing"
    try:
        job = json.loads((counter.root / (source_id + ".json")).read_text(encoding="utf-8"))
        counter.phase(source_id, phase)
        client = DaemonClient(home)
        source = client.call("thread/read", {"threadId": source_id})["thread"]
        # An interrupted pre-model hook is a safe boundary: all tool results
        # have been returned and the next upstream request has not been sent.
        if not job["completed"]:
            client.call("turn/interrupt", {"threadId": source_id, "turnId": job["turn_id"]})
        deadline = time.monotonic() + 20
        while source.get("status", {}).get("type") == "active":
            if time.monotonic() >= deadline:
                raise TimeoutError("Source did not become idle")
            time.sleep(0.1)
            source = client.call("thread/read", {"threadId": source_id})["thread"]
        brief = continuation_brief(counter, job, source)
        prompt = (f"接续。先阅读本地交接文件 {brief}，核对当前工作区后，"
                  "继续原用户尚未完成的任务。若任务已完成，确认接续并等待下一条指令。")
        if len(prompt.encode("utf-8")) > 1000:
            raise ValueError("Continuation path is too long")
        phase = "creating"
        counter.phase(source_id, phase)
        result = client.call("mcpServer/tool/call", {
            "threadId": source_id, "server": "codex_tui", "tool": "create_thread",
            "arguments": {"prompt": prompt, "title": "接续 · " + (source.get("name") or "Codex")[:60]},
            "_meta": {"threadId": source_id},
        })
        if result.get("isError"):
            # create_thread can fail AFTER persisting/starting a thread. Do not retry.
            raise RuntimeError("Native continuation tool returned an error")
        target_id = next(json.loads(c["text"])["threadId"] for c in result.get("content", [])
                         if c.get("type") == "text" and "threadId" in json.loads(c["text"]))
        counter.phase(source_id, "done", target=target_id)
    except Exception as exc:
        # Store only bounded diagnostics, never model/API bodies or credentials.
        counter.phase(source_id, "uncertain" if phase == "creating" else "failed",
                      error=type(exc).__name__ + ": " + str(exc)[:180])
    finally:
        if client:
            client.close()
        counter.close()


def run_hook(home: Path, event: dict[str, Any]) -> None:
    counter = Counter(home)
    try:
        if not counter.settings.get("enabled", True):
            return
        name = event.get("hook_event_name")
        session = event.get("session_id")
        if not session:
            return
        count, _ = counter.count(str(session))
        if name == "PreModelRequest":
            # Do not split subagent/compaction threads away from their owner.
            is_main = not event.get("agent_id") and event.get("thread_id", session) == session
            if is_main and count >= counter.settings["threshold"]:
                previous = counter.handoff(str(session))
                if previous and previous["phase"] == "done":
                    # Reopening the exhausted source must not create another
                    # copy or send request 91 while waiting for a finished job.
                    client = DaemonClient(home)
                    try:
                        client.call("turn/interrupt", {"threadId": session, "turnId": event["turn_id"]})
                    finally:
                        client.close()
                    return
                counter.schedule(event)
                # Model hooks are observers, so their JSON cannot block dispatch.
                # Hold this synchronous hook until the worker cancels the turn.
                # A bounded failure path permits normal error recovery in the TUI.
                deadline = time.monotonic() + 35
                while time.monotonic() < deadline:
                    job = counter.handoff(str(session))
                    if job and job["phase"] in ("failed", "uncertain"):
                        print("Automatic continuation needs attention; see apicodex counter status.", file=sys.stderr)
                        break
                    time.sleep(0.1)
                else:
                    print("Automatic continuation timed out; see apicodex counter status.", file=sys.stderr)
            counter.observe(event)
        elif name == "Stop" and not event.get("agent_id") and count >= counter.settings["threshold"]:
            counter.schedule(event)
    finally:
        counter.close()


def configured_status_items(state: dict[str, Any]) -> list[Any]:
    """Render the user's selected snapshot-backed items in their chosen order."""
    thread = state.get("thread") or {}
    config = state.get("config") or {}
    model = thread.get("model") or {}
    usage = thread.get("usage") or {}
    total = usage.get("total") or {}
    context = usage.get("context") or {}
    cwd = (thread.get("workspace") or {}).get("cwd")
    home = str(Path.home())
    display_cwd = ("~" + cwd[len(home):]) if cwd and (cwd == home or cwd.startswith(home + os.sep)) else cwd
    model_name = model.get("display_name") or model.get("id")
    reasoning = model.get("reasoning_level")

    def number(value: Any) -> str | None:
        return f"{value:,}" if isinstance(value, (int, float)) and not isinstance(value, bool) else None

    def tokens(key: str, label: str) -> str | None:
        value = number(total.get(key))
        return f"{label} {value}" if value is not None else None

    items = {
        "model": (model_name, "status-model"),
        "model-with-reasoning": (
            " ".join(str(v) for v in (model_name, reasoning) if v) or None, "status-model"),
        "reasoning": (reasoning, "status-model"),
        "current-dir": (display_cwd, "status-path"),
        "project-name": (Path(cwd).name if cwd else None, "status-path"),
        "thread-name": (thread.get("name"), "status-thread"),
        "thread-title": (thread.get("name"), "status-thread"),
        "thread-id": (thread.get("id"), "status-thread"),
        "total-input-tokens": (tokens("total_input_tokens", "输入"), "status-usage"),
        "total-output-tokens": (tokens("output_tokens", "输出"), "status-usage"),
        "used-tokens": (number(context.get("used_tokens")), "status-usage"),
        "context-window-size": (number(context.get("context_window_size")), "status-usage"),
        "run-state": ((thread.get("agent") or {}).get("state"), "status-state"),
        "permissions": ((thread.get("permissions") or {}).get("display_name"), "status-mode"),
        "approval-mode": ((thread.get("approval") or {}).get("policy"), "status-mode"),
        "provider": (model.get("provider"), "status-metadata"),
        "profile": (config.get("profile"), "status-metadata"),
        "codex-version": ((state.get("app") or {}).get("cli_version"), "status-metadata"),
        "hostname": (socket.gethostname(), "status-metadata"),
        "workspace-headline": (((state.get("account") or {}).get("workspace") or {}).get("headline"), "status-metadata"),
    }
    percentage = context.get("used_percentage")
    if isinstance(percentage, (int, float)):
        items["context-used"] = (f"上下文已用 {percentage}%", "status-usage")
        items["context-remaining"] = (f"上下文剩余 {max(0, 100 - percentage):g}%", "status-usage")
    selected = config.get("statusline_items")
    if not isinstance(selected, list):
        selected = ["model-with-reasoning", "context-used"]
    children = []
    for item in selected:
        value, color = items.get(item, (None, None))
        if value is not None and value != "":
            children.append({"type": "text", "props": {"color": color}, "children": [str(value)]})
    return children


def render(counter: Counter, state: dict[str, Any]) -> Any:
    thread = state.get("thread") or {}
    thread_id = thread.get("id")
    if not thread_id:
        return "请求 —/100"
    count, estimated = counter.count(thread_id)
    handoff = counter.handoff(thread_id)
    label = f"请求 {'≈' if estimated else ''}{count}/{counter.settings['limit']}"
    color = "yellow" if count >= counter.settings["threshold"] - 10 else "status-usage"
    if handoff:
        phase = handoff["phase"]
        if phase == "done":
            label += " · 已接续 → " + (handoff["target"] or "")[:8]
        elif phase in ("failed", "uncertain"):
            label += " · 接续需检查"
            color = "red"
        elif time.time() - handoff["created"] > 60:
            label += " · 接续需检查"
            color = "red"
        else:
            label += " · 正在接续"
    else:
        label += f" · {counter.settings['threshold']} 次自动续聊"
    children = configured_status_items(state)
    children.append({"type": "text", "props": {"color": color}, "children": [label]})
    return {"type": "row", "props": {"gap": 2, "wrap": "wrap"}, "children": children}


def serve(home: Path) -> None:
    counter = Counter(home)
    try:
        for line in sys.stdin:
            request: Any = None
            try:
                request = json.loads(line)
                if not isinstance(request, dict):
                    raise ValueError("Invalid request")
                if "id" not in request:
                    continue
                method = request.get("method")
                params = request.get("params") or {}
                if method == "initialize":
                    result = {"protocolVersion": "2025-06-18",
                              "capabilities": {"tools": {}, "resources": {}},
                              "serverInfo": {"name": SERVER, "version": "1.0.0"}}
                elif method == "ping":
                    result = {}
                elif method == "tools/list":
                    result = {"tools": [TOOL]}
                elif method == "tools/call" and params.get("name") == TOOL["name"]:
                    result = {"content": [{"type": "text", "text": "The footer resource is " + URI}]}
                elif method == "resources/list":
                    result = {"resources": [{"name": "footer", "uri": URI, "mimeType": "application/json"}]}
                elif method == "resources/templates/list":
                    result = {"resourceTemplates": []}
                elif method == "resources/read" and params.get("uri") == URI:
                    state = params.get("_meta", {}).get("com.openai/codex-statusline-state", {})
                    result = {"contents": [{"uri": URI, "mimeType": "application/json",
                        "text": json.dumps(render(counter, state), ensure_ascii=False)}]}
                else:
                    raise KeyError("Method not found")
                reply = {"jsonrpc": "2.0", "id": request["id"], "result": result}
            except (ValueError, KeyError, TypeError, AttributeError, sqlite3.Error):
                reply = {"jsonrpc": "2.0", "id": request.get("id") if isinstance(request, dict) else None,
                         "error": {"code": -32602, "message": "Invalid counter request"}}
            print(json.dumps(reply, ensure_ascii=False), flush=True)
    finally:
        counter.close()


def owned_hook(handler: dict[str, Any]) -> bool:
    return handler.get("type") == "command" and "codex_request_counter.py" in handler.get("command", "")


def _install(home: Path, api: Any, *, threshold: int = 90, limit: int = 100,
            dry_run: bool = False, disable: bool = False, codex: str = "codex") -> dict[str, Any]:
    if not 1 <= threshold < limit:
        raise ValueError("Threshold must be between 1 and limit - 1")
    config, hooks_file = home / "config.toml", home / "hooks.json"
    if not config.is_file():
        raise ValueError("Profile config.toml is missing")
    hooks = json.loads(hooks_file.read_text(encoding="utf-8")) if hooks_file.exists() else {"hooks": {}}
    for name in ("PreModelRequest", "Stop"):
        groups = hooks.setdefault("hooks", {}).setdefault(name, [])
        for group in groups:
            group["hooks"] = [h for h in group.get("hooks", []) if not owned_hook(h)]
        hooks["hooks"][name] = [g for g in groups if g.get("hooks")]
        if not disable:
            command = shlex.join([sys.executable, str(Path(__file__).resolve()), "hook", "--home", str(home)])
            hooks["hooks"][name].append({"hooks": [{"type": "command", "command": command,
                "timeout": 45 if name == "PreModelRequest" else 5}]})
    if dry_run:
        return {"home": str(home), "enabled": not disable, "threshold": threshold, "limit": limit,
                "dry_run": True}
    root = home / "request-counter"
    backup = root / "backups" / (time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:6])
    backup.mkdir(parents=True, mode=0o700)
    import shutil
    for source in (config, hooks_file, root / "settings.json"):
        if source.exists():
            shutil.copy2(source, backup / source.name)
            os.chmod(backup / source.name, 0o600)
    private_json(hooks_file, hooks)
    if disable:
        if re.search(r'^status_line_provider\s*=.*"request_counter"', config.read_text(encoding="utf-8"), re.M):
            api._replace_toml_key_in_section(config, "tui", "status_line_provider", '"default"')
        api._replace_toml_section(config, "mcp_servers." + SERVER, None)
        settings_file = root / "settings.json"
        if settings_file.exists():
            settings = json.loads(settings_file.read_text(encoding="utf-8"))
            settings["enabled"] = False
            private_json(settings_file, settings)
    else:
        private_json(root / "settings.json", {"threshold": threshold, "limit": limit,
                     "python": sys.executable, "version": 1, "enabled": True})
        api._replace_toml_key_in_section(config, "features", "hooks", "true")
        api._replace_toml_key_in_section(config, "features", "tui_extensions_statusline", "true")
        api._replace_toml_key_in_section(config, "tui", "status_line_provider",
                                        '{ server = "' + SERVER + '", tool = "statusline" }')
        for key, value in {
            "command": json.dumps(sys.executable),
            "args": json.dumps(["-u", str(Path(__file__).resolve()), "serve", "--home", str(home)]),
            "startup_timeout_sec": "10", "tool_timeout_sec": "1",
        }.items():
            api._replace_toml_key_in_section(config, "mcp_servers." + SERVER, key, value)
        # Obtain exact normalized identities from the installed Codex runtime,
        # instead of guessing hashes or globally bypassing hook trust.
        from codex_app_server import CodexAppServer
        with CodexAppServer(home, codex_command=codex) as client:
            inventory = client.request("hooks/list", {"cwds": [str(home)]})
        entries = []
        def collect(value: Any) -> None:
            if isinstance(value, dict):
                if "key" in value and "currentHash" in value and "codex_request_counter.py" in value.get("command", ""):
                    entries.append(value)
                for child in value.values():
                    collect(child)
            elif isinstance(value, list):
                for child in value:
                    collect(child)
        collect(inventory)
        if len(entries) != 2:
            raise ValueError("Installed Codex did not recognize both counter hooks; check backup " + str(backup))
        for entry in entries:
            section = "hooks.state." + json.dumps(entry["key"])
            api._replace_toml_key_in_section(config, section, "enabled", "true")
            api._replace_toml_key_in_section(config, section, "trusted_hash", json.dumps(entry["currentHash"]))
    return {"home": str(home), "enabled": not disable, "threshold": threshold, "limit": limit,
            "backup": str(backup)}


def install(home: Path, api: Any, **kwargs: Any) -> dict[str, Any]:
    paths = (home / "config.toml", home / "hooks.json", home / "request-counter/settings.json")
    originals = {path: (path.read_bytes(), path.stat().st_mode & 0o777) if path.exists() else None
                 for path in paths}
    try:
        return _install(home, api, **kwargs)
    except Exception:
        for path, original in originals.items():
            if original is None:
                path.unlink(missing_ok=True)
            else:
                path.write_bytes(original[0])
                os.chmod(path, original[1])
        raise


def cli(args: list[str], api: Any) -> int:
    parser = argparse.ArgumentParser(prog="apicodex counter")
    parser.add_argument("action", choices=["install", "status", "disable"])
    parser.add_argument("profile")
    parser.add_argument("--threshold", type=int, default=90)
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--dry-run", action="store_true")
    options = parser.parse_args(args)
    profile = api.find_profile(api.load_codex_profiles(), options.profile)
    if not profile or profile.get("type") == "chatgpt" or not api.is_safe_api_profile_home(profile):
        print("Error: choose an isolated API profile.", file=sys.stderr)
        return 1
    home = api.codex_profile_home(profile)
    try:
        if options.action == "status":
            if not (home / "request-counter" / "settings.json").exists():
                print("Request counter is not installed.")
                return 0
            counter = Counter(home)
            try:
                result = {"home": str(home), "settings": counter.settings,
                          "sessions": [{"id": row[0], "requests": counter.count(row[0])[0],
                                        "estimated": counter.count(row[0])[1]}
                                       for row in counter.db.execute("SELECT id FROM sessions").fetchall()],
                          "handoffs": [dict(zip(("source", "phase", "target", "error"), row))
                              for row in counter.db.execute("SELECT source,phase,target,error FROM handoffs")]}
            finally:
                counter.close()
        else:
            result = install(home, api, threshold=options.threshold, limit=options.limit,
                             dry_run=options.dry_run, disable=options.action == "disable",
                             codex=api.find_codex_cli_executable(profile) or "codex")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, sqlite3.Error, RuntimeError) as exc:
        print("Error: " + str(exc), file=sys.stderr)
        return 1


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["hook", "serve", "worker"])
    parser.add_argument("--home", type=Path, required=True)
    parser.add_argument("--thread")
    options = parser.parse_args()
    if options.action == "serve":
        serve(options.home)
    elif options.action == "worker":
        if not options.thread or not re.fullmatch(r"[a-fA-F0-9-]{36}", options.thread):
            parser.error("worker requires a valid --thread UUID")
        run_worker(options.home, options.thread)
    else:
        try:
            run_hook(options.home, json.load(sys.stdin))
        except Exception as exc:
            print("Request counter hook failed: " + type(exc).__name__, file=sys.stderr)
            raise SystemExit(1)


if __name__ == "__main__":
    main()
