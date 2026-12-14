"""Isolated Windows Antigravity Desktop using an authenticated local gateway."""
from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid

from apiagy import AgyError, TOKEN_FILE, encrypted_directory, local_path, process_running, profile_environment
from apiagy_api import ApiProfiles, MODEL
from apiagy_gateway import GATEWAY_MODELS, Gateway
from apiagy_shared import sync_anyrouter_tools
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


def _is_reparse_or_symlink(path: Path) -> bool:
    if path.is_symlink():
        return True
    try:
        return bool(getattr(path.lstat(), "st_reparse_tag", 0))
    except OSError:
        return False


def _readlink_normalized(path: Path) -> Path | None:
    try:
        raw = os.readlink(path)
    except OSError:
        return None
    if raw.startswith("\\\\?\\"):
        raw = raw[4:]
    return Path(os.path.abspath(path.parent / raw))


def _remove_junction_or_symlink(path: Path) -> None:
    if not path.is_symlink() and _is_reparse_or_symlink(path):
        os.rmdir(path)
    else:
        path.unlink()


def _sync_optional_components(official_root: Path, native_data: Path) -> None:
    src_opt = official_root / ".gemini/antigravity/plugin_data/agy-powertools/optional-components"
    if not src_opt.is_dir():
        return
    dst_opt = native_data / "plugin_data/agy-powertools/optional-components"
    encrypted_directory(dst_opt.parent.parent)
    encrypted_directory(dst_opt.parent)
    encrypted_directory(dst_opt)
    for item in src_opt.iterdir():
        if not item.is_file() or _is_reparse_or_symlink(item):
            continue
        dst_item = dst_opt / item.name
        local_path(dst_item)
        if not dst_item.exists() or dst_item.read_bytes() != item.read_bytes():
            shutil.copyfile(item, dst_item)


def _handle_readonly(func, path, _exc):
    os.chmod(path, stat.S_IWRITE)
    func(path)


def _remove_managed_dir(path: Path) -> None:
    local_path(path)
    if sys.version_info >= (3, 12):
        shutil.rmtree(path, onexc=_handle_readonly)
    else:
        shutil.rmtree(path, onerror=_handle_readonly)


def _sync_plugin_dir(src: Path, dst: Path) -> None:
    """Incrementally mirror src into real directory dst, preserving EFS inheritance."""
    if dst.exists():
        for item in list(dst.iterdir()):
            s_item = src / item.name
            if not s_item.exists():
                if item.is_dir() and not _is_reparse_or_symlink(item):
                    _remove_managed_dir(item)
                elif _is_reparse_or_symlink(item):
                    _remove_junction_or_symlink(item)
                else:
                    os.chmod(item, stat.S_IWRITE)
                    item.unlink()
    dst.mkdir(parents=True, exist_ok=True)
    for item in src.iterdir():
        if _is_reparse_or_symlink(item):
            continue
        d_item = dst / item.name
        if item.is_dir():
            if os.path.lexists(d_item) and (_is_reparse_or_symlink(d_item) or not d_item.is_dir()):
                if _is_reparse_or_symlink(d_item):
                    _remove_junction_or_symlink(d_item)
                else:
                    os.chmod(d_item, stat.S_IWRITE)
                    d_item.unlink()
            _sync_plugin_dir(item, d_item)
        else:
            if os.path.lexists(d_item) and (d_item.is_dir() or _is_reparse_or_symlink(d_item)):
                if _is_reparse_or_symlink(d_item):
                    _remove_junction_or_symlink(d_item)
                else:
                    _remove_managed_dir(d_item)
            s_st = item.stat()
            if d_item.exists():
                d_st = d_item.stat()
                if d_st.st_size == s_st.st_size and d_st.st_mtime_ns == s_st.st_mtime_ns:
                    continue
                os.chmod(d_item, stat.S_IWRITE)
            shutil.copy2(item, d_item)


def _sync_agents_md(official_root: Path, target_config_dir: Path) -> None:
    """Sync global AGENTS.md unless the target copy was modified locally."""
    src_agents = official_root / ".gemini/config/AGENTS.md"
    if not src_agents.is_file():
        return
    src_bytes = src_agents.read_bytes()
    src_hash = hashlib.sha256(src_bytes).hexdigest()

    dst_agents = target_config_dir / "AGENTS.md"
    local_path(dst_agents)
    state_path = target_config_dir / ".apiagy-synced-agents.json"
    local_path(state_path)
    last_hash = ""
    if state_path.exists():
        try:
            state = json.loads(state_path.read_text(encoding="utf-8"))
            if isinstance(state, dict) and isinstance(state.get("sha256"), str):
                last_hash = state["sha256"]
        except (UnicodeError, ValueError):
            last_hash = ""

    if dst_agents.exists():
        dst_hash = hashlib.sha256(dst_agents.read_bytes()).hexdigest()
        if dst_hash == src_hash:
            if last_hash != src_hash:
                write_json_atomic(state_path, {"sha256": src_hash})
            return
        if not last_hash or dst_hash != last_hash:
            # Target AGENTS.md was customized locally; keep it untouched.
            return

    tmp = dst_agents.parent / f".tmp-{uuid.uuid4().hex}"
    try:
        tmp.write_bytes(src_bytes)
        os.replace(tmp, dst_agents)
    finally:
        if tmp.exists():
            tmp.unlink()
    write_json_atomic(state_path, {"sha256": src_hash})


def _rewrite_quick_open_mcp(plugin_dir: Path) -> None:
    mcp_cfg_path = plugin_dir / "mcp_config.json"
    server_js = plugin_dir / "mcp" / "server.mjs"
    if not mcp_cfg_path.is_file() or not server_js.is_file():
        return
    try:
        mcp_cfg = json.loads(mcp_cfg_path.read_text(encoding="utf-8"))
        entry = mcp_cfg.get("mcpServers", {}).get("quick-open-opener")
        if isinstance(entry, dict):
            target_arg = str(server_js)
            if entry.get("args") != [target_arg]:
                entry["args"] = [target_arg]
                write_json_atomic(mcp_cfg_path, mcp_cfg)
    except (UnicodeError, ValueError, OSError):
        pass


def sync_official_plugins(
    target_home: Path,
    *,
    official_home: Path | None = None,
    native_data: Path | None = None,
) -> None:
    """Mirror shared official plugins into an isolated Desktop home as real directories.

    Desktop's language_server skips Windows Junctions when scanning plugins/, so
    shared plugins are mirrored incrementally as real directories and tracked via
    .apiagy-synced-plugins.json. Any unmanaged real directory (or <name>.standalone)
    is preserved untouched as a per-profile standalone plugin.
    """
    official_root = (official_home or Path.home()).resolve()
    if target_home.resolve() == official_root:
        return
    official_plugins = official_root / ".gemini/config/plugins"
    if not official_plugins.is_dir():
        return
    target_config_dir = target_home / ".gemini/config"
    encrypted_directory(target_config_dir)
    target_plugins = target_config_dir / "plugins"
    encrypted_directory(target_plugins)

    official_cfg = read_object(official_root / ".gemini/config/config.json")
    official_plugins_cfg = official_cfg.get("plugins") if isinstance(official_cfg.get("plugins"), dict) else {}
    official_sidecars_cfg = official_cfg.get("sidecars") if isinstance(official_cfg.get("sidecars"), dict) else {}

    managed_path = target_config_dir / ".apiagy-synced-plugins.json"
    local_path(managed_path)
    if managed_path.exists():
        try:
            raw_managed = json.loads(managed_path.read_text(encoding="utf-8"))
            # A manifest entry names exactly one child, never a path or parent directory.
            managed_list = [
                n for n in raw_managed if isinstance(n, str) and n and n == Path(n).name
                and n.rstrip(" .") == n and ":" not in n
            ] if isinstance(raw_managed, list) else []
        except (UnicodeError, ValueError):
            managed_list = []
    else:
        managed_list = []
    managed_set = set(managed_list)

    target_cfg_path = target_config_dir / "config.json"
    target_cfg = read_object(target_cfg_path)
    updated_cfg = json.loads(json.dumps(target_cfg))

    official_sources = {
        src.name: src
        for src in sorted(official_plugins.iterdir(), key=lambda entry: entry.name)
        if src.is_dir() and not _is_reparse_or_symlink(src) and (src / "plugin.json").is_file()
    }

    removed_names: set[str] = set()
    official_norm = os.path.normcase(str(official_plugins.resolve()))
    for item in list(target_plugins.iterdir()):
        if not _is_reparse_or_symlink(item):
            continue
        link_target = _readlink_normalized(item)
        if link_target is None:
            continue
        if os.path.normcase(str(link_target.parent)) == official_norm:
            _remove_junction_or_symlink(item)
            if item.name in official_sources:
                managed_set.add(item.name)
            else:
                managed_set.discard(item.name)
                removed_names.add(item.name)

    for name in list(managed_set):
        if (target_plugins / f"{name}.standalone").exists():
            managed_set.discard(name)
            continue
        if name not in official_sources:
            dst = target_plugins / name
            if os.path.lexists(dst):
                if _is_reparse_or_symlink(dst):
                    # An external link not recognized above belongs to this profile.
                    managed_set.discard(name)
                    continue
                elif dst.is_dir():
                    _remove_managed_dir(dst)
                else:
                    os.chmod(dst, stat.S_IWRITE)
                    dst.unlink()
            managed_set.discard(name)
            removed_names.add(name)

    synced: set[str] = set()
    for name, src in official_sources.items():
        if (target_plugins / f"{name}.standalone").exists():
            managed_set.discard(name)
            continue
        dst = target_plugins / name
        if os.path.lexists(dst) and (_is_reparse_or_symlink(dst) or not dst.is_dir() or name not in managed_set):
            # Real directory not managed by apiagy: treat as standalone plugin.
            continue
        _sync_plugin_dir(src, dst)
        if name == "quick-open":
            _rewrite_quick_open_mcp(dst)
        managed_set.add(name)
        synced.add(name)

    sorted_managed = sorted(managed_set)
    if sorted_managed != managed_list or not managed_path.exists():
        write_json_atomic(managed_path, sorted_managed)

    if removed_names:
        if isinstance(updated_cfg.get("plugins"), dict):
            for name in removed_names:
                updated_cfg["plugins"].pop(name, None)
        if isinstance(updated_cfg.get("sidecars"), dict):
            for skey in list(updated_cfg["sidecars"]):
                if any(skey == name or skey.startswith(name + "/") for name in removed_names):
                    del updated_cfg["sidecars"][skey]

    for name in sorted(synced):
        official_entry = official_plugins_cfg.get(name)
        if isinstance(official_entry, dict):
            plugins_map = updated_cfg.setdefault("plugins", {})
            if isinstance(plugins_map, dict) and name not in plugins_map:
                plugins_map[name] = dict(official_entry)
        for skey, sval in official_sidecars_cfg.items():
            if (skey == name or skey.startswith(name + "/")) and isinstance(sval, dict) and sval.get("enabled") is True:
                sidecars_map = updated_cfg.setdefault("sidecars", {})
                if isinstance(sidecars_map, dict):
                    existing = sidecars_map.get(skey)
                    if not isinstance(existing, dict):
                        sidecars_map[skey] = {"enabled": True}
                    elif "enabled" not in existing:
                        existing["enabled"] = True

    if updated_cfg != target_cfg:
        write_json_atomic(target_cfg_path, updated_cfg)

    if "agy-powertools" in synced and native_data is not None:
        _sync_optional_components(official_root, native_data)
    _sync_agents_md(official_root, target_config_dir)


_ENUM_WINDOWS_CALLBACK = (
    ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM) if os.name == "nt" else None
)
_USER32_CACHE = None


def _get_user32():
    global _USER32_CACHE
    if _USER32_CACHE is not None:
        return _USER32_CACHE
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.EnumWindows.argtypes = [_ENUM_WINDOWS_CALLBACK, wintypes.LPARAM]
    user32.EnumWindows.restype = wintypes.BOOL
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.IsWindowVisible.restype = wintypes.BOOL
    user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetClassNameW.restype = ctypes.c_int
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowTextW.restype = ctypes.c_int
    user32.SetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPCWSTR]
    user32.SetWindowTextW.restype = wintypes.BOOL
    _USER32_CACHE = user32
    return user32


def format_desktop_window_title(label: str) -> str | None:
    collapsed = " ".join(str(label or "").split())
    collapsed = re.sub(r"[\x00-\x1f\x7f]", "", collapsed).strip()[:80]
    return f"Antigravity ({collapsed})" if collapsed else None


def label_desktop_windows(pid: int, window_title: str, *, _user32=None) -> int:
    """Update visible Antigravity main window titles for one Electron PID."""
    if os.name != "nt" or not window_title or pid <= 0:
        return 0
    user32 = _user32 or _get_user32()
    labeled = 0
    cls_buf = ctypes.create_unicode_buffer(64)
    title_buf = ctypes.create_unicode_buffer(256)
    owner_pid = wintypes.DWORD()

    def enum_proc(hwnd: int, _lparam: int) -> bool:
        nonlocal labeled
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner_pid))
        if owner_pid.value != pid or not user32.IsWindowVisible(hwnd):
            return True
        user32.GetClassNameW(hwnd, cls_buf, len(cls_buf))
        if cls_buf.value != "Chrome_WidgetWin_1":
            return True
        user32.GetWindowTextW(hwnd, title_buf, len(title_buf))
        current = title_buf.value
        if (
            current != window_title
            and current.casefold().startswith("antigravity")
            and not current.startswith("Antigravity (")
        ):
            if user32.SetWindowTextW(hwnd, window_title):
                labeled += 1
        return True

    callback = _ENUM_WINDOWS_CALLBACK(enum_proc) if _user32 is None else enum_proc
    user32.EnumWindows(callback, 0)
    return labeled


def wait_with_window_label(child: subprocess.Popen, window_title: str | None) -> int:
    """Wait for the Electron process while keeping its isolated taskbar/window title applied."""
    if not window_title or os.name != "nt":
        return child.wait()
    deadline = time.monotonic() + 15.0
    labeled_once = False
    while True:
        try:
            if label_desktop_windows(child.pid, window_title) > 0:
                labeled_once = True
        except OSError:
            pass
        interval = 0.25 if (not labeled_once and time.monotonic() < deadline) else 2.0
        try:
            return child.wait(timeout=interval)
        except subprocess.TimeoutExpired:
            continue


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
        sync_official_plugins(self.home, native_data=self.native)
        sync_anyrouter_tools(self.home)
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
        if not getattr(self, "official", False):
            env["ANTIGRAVITY_USER_DATA_DIR"] = str(self.electron)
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
                    child = subprocess.Popen(
                        [str(executable), "--user-data-dir=" + str(self.electron), "--remote-debugging-port=0"],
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
                        status = wait_with_window_label(child, format_desktop_window_title("AnyRouter"))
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
