"""Isolated Windows Antigravity Desktop using an authenticated local gateway."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid
import urllib.error
import urllib.request

from apiagy import AgyError, TOKEN_FILE, encrypted_directory, local_path, process_running, profile_environment
from apiagy_api import ApiProfiles, MODEL
from apiagy_gateway import GATEWAY_MODELS, Gateway
from apiagent import write_json_atomic
from codex_accounts import operation_lock


def require_desktop_executable() -> Path:
    executable = Path.home() / "AppData/Local/Programs/antigravity/Antigravity.exe"
    if not executable.is_file():
        raise AgyError(f"Official Antigravity Desktop was not found at {executable}.")
    policy = Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData")) / "Antigravity/admin_settings.json"
    if policy.exists():
        raise AgyError("A managed Antigravity policy exists. Verify its gateway settings before using apiagy Desktop.")
    return executable


def read_object(path: Path) -> dict:
    local_path(path)
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError
        return data
    except (UnicodeError, ValueError):
        raise AgyError(f"Invalid Desktop state was retained: {path}") from None


class Desktop:
    label = "AnyRouter"
    def __init__(self, root: Path):
        self.root = root
        self.profiles = ApiProfiles(root)
        self.directory = root / "desktop/anyrouter"
        self.home = self.directory / "home"
        self.native = self.home / ".gemini/antigravity"
        self.electron = self.directory / "electron"
        self.runtime = self.directory / "runtime.json"
        self.selection = self.directory / "selection.json"

    def ensure_stopped(self) -> None:
        state = read_object(self.runtime)
        if not state:
            return
        native_pids = state.get("nativePids", [])
        if not isinstance(native_pids, list):
            raise AgyError("Invalid Desktop process state was retained.")
        pids = [state.get("workerPid"), state.get("desktopPid"), *native_pids]
        if (state.get("phase") not in {"starting", "running", "stopped", "error"}
                or any(pid is not None and (type(pid) is not int or pid <= 0 or process_running(pid)) for pid in pids)):
            raise AgyError(f"{self.label} Desktop may still be running. Close only that instance before switching accounts or keys.")

    def prepare(self) -> dict[str, str]:
        for path in (self.directory, self.home, self.electron, self.home / ".gemini",
                     self.home / ".gemini/antigravity", self.home / ".gemini/config"):
            encrypted_directory(path)
        for folder in ("antigravity", "antigravity-cli", "config"):
            token = self.home / ".gemini" / folder / TOKEN_FILE
            local_path(token)
            if token.exists():
                raise AgyError("Unexpected Google login in the Desktop profile. Its data was retained.")
        settings = self.home / ".gemini/config/config.json"
        data = read_object(settings)
        if data.get("gateway"):
            raise AgyError("Desktop has its own gateway override. Settings were retained; remove that override before using apiagy.")
        models = data.get("models", {})
        if not isinstance(models, dict):
            raise AgyError("Invalid Desktop model settings were retained.")
        updated = {**data, "models": {**models, "defaultModelId": models.get("defaultModelId") or MODEL}}
        if updated != data:
            write_json_atomic(settings, updated)
        return self.environment()

    def environment(self) -> dict[str, str]:
        """Isolate process paths and Electron preferences without choosing authentication."""
        storage = self.electron / "app_storage.json"
        data = read_object(storage)
        # Avoid modifying the shared official installation or migrating another IDE.
        updated = {**data, "autoCheckForUpdates": "false", "runInBackground": "false",
                   "ide-install-wizard-shown": "true"}
        if updated != data:
            write_json_atomic(storage, updated)
        env = profile_environment(self.home)
        for key in list(env):
            name = key.upper()
            if (name.startswith(("AGY_", "ANTIGRAVITY_", "JETSKI_", "CODEIUM_", "ELECTRON_"))
                    or name in {"DEV_URL", "NODE_OPTIONS", "NODE_PATH", "SSLKEYLOGFILE", "ANTHROPIC_API_KEY",
                                "ANTHROPIC_AUTH_TOKEN", "OPENAI_API_KEY", "CODEX_API_KEY", "APICODEX_API_KEY"}):
                del env[key]
        directories = {"HOME": self.home, "APPDATA": self.home / "AppData/Roaming",
                       "LOCALAPPDATA": self.home / "AppData/Local", "XDG_CONFIG_HOME": self.home / ".config",
                       "XDG_CACHE_HOME": self.home / ".cache", "XDG_DATA_HOME": self.home / ".local/share",
                       "CLOUDSDK_CONFIG": self.home / ".config/gcloud"}
        for name, path in directories.items():
            encrypted_directory(path)
            env[name] = str(path)
        env.update(HOMEDRIVE=self.home.drive, HOMEPATH=str(self.home)[len(self.home.drive):])
        bypass = env.get("NO_PROXY", env.get("no_proxy", ""))
        env["NO_PROXY"] = env["no_proxy"] = ",".join(filter(None, [bypass, "localhost", "127.0.0.1", "::1"]))
        return env

    def backend(self, since: float) -> int | None:
        """Only inspect this launch's native discovery file and authenticated loopback RPC."""
        for path in (self.native / "daemon").glob("hub_*.json"):
            local_path(path)
            if path.stat().st_mtime < since:
                continue
            data = read_object(path)
            pid, port, csrf = data.get("pid"), data.get("httpPort"), data.get("csrfToken")
            if (type(pid) is not int or not process_running(pid) or type(port) is not int
                    or not 0 < port < 65536 or not isinstance(csrf, str) or not csrf):
                continue
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            base = f"http://127.0.0.1:{port}/exa.language_server_pb.LanguageServerService/"
            def rpc(method: str) -> dict:
                request = urllib.request.Request(base + method, data=b"{}",
                    headers={"Content-Type": "application/json", "x-codeium-csrf-token": csrf})
                with opener.open(request, timeout=2) as response:
                    return json.load(response)
            try:
                if self.validate_backend(rpc):
                    return pid
            except (OSError, urllib.error.URLError, ValueError) as exc:
                if isinstance(exc, AgyError):
                    raise
        return None

    def validate_backend(self, rpc) -> bool:
        auth = rpc("GetAuthStatus").get("authResult", {})
        if not auth.get("hasValidAuth") or auth.get("authMode") != "AUTH_MODE_ENTERPRISE_GATEWAY":
            raise AgyError("The isolated Desktop did not activate gateway authentication. Close only its window.")
        models = rpc("GetAvailableModels").get("response", {}).get("models", {})
        if set(models) != set(GATEWAY_MODELS):
            raise AgyError("The isolated Desktop loaded an unexpected model configuration. Close only its window.")
        return True

    def launch(self, key: str | None = None) -> int:
        require_desktop_executable()
        with operation_lock(self.root / "locks/desktop-anyrouter-start.lock"):
            self.ensure_stopped()
            data = self.profiles.read()
            if data is None:
                raise AgyError("Run 'apiagy api import-codex anyrouter' first.")
            selected = read_object(self.selection).get("key")
            if selected:
                data = {**data, "credentialId": self.profiles.choose(data, selected)["credentialId"]}
            entry = self.profiles.choose(data, key)
            if entry is None:
                return 0
            # Validate the selected encrypted key before starting a background worker.
            self.profiles.secret(entry["credentialId"])
            encrypted_directory(self.directory)
            run_id = uuid.uuid4().hex
            command = [sys.executable, str(Path(__file__).resolve()), "--worker", str(self.root),
                       entry["name"], run_id]
            worker = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, close_fds=True, creationflags=subprocess.CREATE_NO_WINDOW,
                cwd=str(self.directory))
            for _ in range(120):
                state = read_object(self.runtime)
                if state.get("runId") == run_id:
                    if state.get("phase") == "running":
                        print(f"Opened isolated AnyRouter Desktop with {entry['name']}.")
                        print(f"Shared Desktop history: {self.home}")
                        return 0
                    if state.get("phase") == "error":
                        raise AgyError(state.get("error", "Desktop startup failed. Its data was retained."))
                if worker.poll() is not None:
                    raise AgyError("Desktop worker exited before startup completed. Its data was retained.")
                time.sleep(.5)
            raise AgyError("Desktop is still starting. Check the isolated window; do not restart an existing instance.")

    def run(self, key: str, run_id: str) -> int:
        with operation_lock(self.root / "locks/desktop-anyrouter-worker.lock"):
            self.ensure_stopped()
            state = {"runId": run_id, "workerPid": os.getpid(), "desktopPid": None,
                     "nativePids": [], "key": key, "phase": "starting"}
            encrypted_directory(self.directory)
            write_json_atomic(self.runtime, state)
            child = None
            try:
                executable = require_desktop_executable()
                data = self.profiles.read()
                if data is None:
                    raise AgyError("The AnyRouter profile is unavailable.")
                entry = self.profiles.choose(data, key)
                env = self.prepare()
                with Gateway(self.profiles.secret(entry["credentialId"])) as gateway:
                    env.update(AGY_LLM_GATEWAY_URL=gateway.url, AGY_LLM_GATEWAY_API_KEY=gateway.token,
                               AGY_LLM_GATEWAY_WIRE_PROTOCOL="genai", AGY_LLM_GATEWAY_MODELS=",".join(GATEWAY_MODELS))
                    started = time.time()
                    startup = subprocess.STARTUPINFO()
                    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                    startup.wShowWindow = 4  # SW_SHOWNOACTIVATE: leave the user's foreground app alone.
                    child = subprocess.Popen([str(executable), "--user-data-dir=" + str(self.electron)],
                        env=env, cwd=str(self.home), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL, close_fds=True, creationflags=subprocess.CREATE_NO_WINDOW,
                        startupinfo=startup)
                    try:
                        state["desktopPid"] = child.pid
                        write_json_atomic(self.runtime, state)
                        for _ in range(110):
                            if child.poll() is not None:
                                raise AgyError("The isolated Desktop exited during startup; original windows were not changed.")
                            pid = self.backend(started)
                            if pid:
                                state.update(phase="running", nativePids=[pid])
                                write_json_atomic(self.selection, {"key": entry["name"]})
                                write_json_atomic(self.runtime, state)
                                break
                            time.sleep(.5)
                        else:
                            raise AgyError("The isolated Desktop backend did not become ready. Close its window and retry.")
                    except Exception as exc:
                        message = str(exc) if isinstance(exc, AgyError) else "Desktop startup verification failed. Close only its window."
                        state.update(phase="error", error=message)
                        write_json_atomic(self.runtime, state)
                    finally:
                        # The worker outlives the terminal, including startup error cases.
                        status = child.wait()
                state.update(phase="stopped", exitCode=status)
                write_json_atomic(self.runtime, state)
                return status
            except Exception as exc:
                message = str(exc) if isinstance(exc, AgyError) else "Desktop startup failed. Original accounts and profile data were retained."
                state.update(phase="error", error=message)
                write_json_atomic(self.runtime, state)
                return 1


def command(root: Path, args: list[str]) -> int:
    from apiagy_account_desktop import account_command
    return account_command(root, args)


def api_command(root: Path, args: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="apiagy --desktop")
    parser.add_argument("provider", nargs="?", choices=["anyrouter", "any"], default="anyrouter")
    parser.add_argument("--key", help="Saved AnyRouter key name or number; otherwise prompt")
    options = parser.parse_args(args)
    return Desktop(root).launch(options.key)


if __name__ == "__main__":
    if len(sys.argv) != 5 or sys.argv[1] != "--worker":
        raise SystemExit("Use apiagy --desktop to launch an isolated Desktop.")
    raise SystemExit(Desktop(Path(sys.argv[2])).run(sys.argv[3], sys.argv[4]))
