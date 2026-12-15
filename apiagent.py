#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Cross-platform API profile launcher for Codex CLI and Claude Code.

The script intentionally keeps Codex and Claude storage compatible with the
older local tools:
- Codex API profiles live under ~/.codex-api
- Claude API nodes live in ~/.apiclaude_config.json
"""

from __future__ import annotations

import ast
import copy
import json
import hashlib
import os
import re
import secrets
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import time
from contextlib import ExitStack, contextmanager, suppress
from datetime import datetime, timezone
from getpass import getpass
from pathlib import Path
from typing import Any, Callable, Iterator
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

import profile_archive
from codex_history_images import (
    RepairReport,
    default_state_root,
    repair_codex_history_images,
)
from codex_desktop_windows import (
    label_codex_desktop_window, needs_package_identity, start_packaged_codex_desktop,
)
from codex_desktop_macos import (
    activate_process as activate_macos_codex_desktop,
    bundle_executable as macos_codex_bundle_executable,
    environment_remove as macos_codex_desktop_environment_remove,
    find_executable as find_macos_codex_desktop_executable,
)
from codex_desktop_menubar import register_instance as register_macos_codex_desktop
from codex_native_audit import desktop_environment, exec_environment, environment_remove as audit_environment_remove
from codex_vision_proxy import (
    VisionImage,
    VisionProxyError,
    request_gemini_vision,
    vision_proxy,
)
from codex_vision_mcp import run_vision_mcp
from claude_shared_config import merge_shared_mcp_servers as merge_claude_shared_mcp
from claude_shared_files import (
    INSTRUCTIONS_FILE_NAME as CLAUDE_SHARED_INSTRUCTIONS_FILE_NAME,
    apply_shared_instructions as apply_claude_shared_instructions,
    apply_shared_skills as apply_claude_shared_skills,
    discover_shared_skills as discover_claude_shared_skills,
    path_key as claude_shared_path_key,
    plan_shared_instructions as plan_claude_shared_instructions,
    plan_shared_skills as plan_claude_shared_skills,
)
import codex_defaults
from codex_shared_config import (
    merge_shared_mcp_servers as merge_codex_shared_mcp,
    preserve_mcp_server_sections,
)
from claude_codex_bridge import (
    BridgeEndpoint,
    BridgeStartupError,
    anthropic_passthrough_bridge,
    cpa_bridge,
    discover_anthropic_models,
    litellm_bridge,
)
from claude_desktop_windows import (
    CLAUDE_DESKTOP_ROUTE_MODEL,
    ClaudeDesktopAlreadyRunning,
    ClaudeDesktopError,
    clear_desktop_stop_request,
    clear_runtime_state,
    clear_startup_error,
    claude_desktop_effective_user_data_dir,
    close_claude_desktop_process,
    desktop_instance_lock,
    ensure_private_desktop_directory,
    find_claude_desktop_executable,
    launch_claude_desktop_process,
    migrate_claude_desktop_sessions,
    monitor_claude_desktop_process,
    prepare_claude_gateway_mcp_config,
    prepare_claude_desktop_profile,
    process_is_running,
    read_runtime_state,
    request_desktop_stop,
    runtime_is_active,
    wait_for_worker_start,
    wait_for_claude_desktop_start,
    worker_log_path,
    write_runtime_state,
    write_startup_error,
)
from secure_store import SecureStore, SecureStoreError


HOME = Path.home()
CODEX_HOME = HOME / ".codex-api"
CODEX_PROFILES_PATH = CODEX_HOME / "profiles.json"
CODEX_ARCHIVE_ROOT = CODEX_HOME / "archived-profiles"
CODEX_VSCODE_DATA_ROOT = HOME / ".apicodex-vscode"
CODEX_DESKTOP_DATA_ROOT = HOME / ".apicodex-desktop"
CLAUDE_CONFIG_PATH = HOME / ".apiclaude_config.json"
CLAUDE_NODES_ROOT = HOME / ".apiclaude"
CLAUDE_ARCHIVE_ROOT = CLAUDE_NODES_ROOT / "archived-nodes"
CLAUDE_VSCODE_DATA_ROOT = HOME / ".apiclaude-vscode"
CLAUDE_DESKTOP_DATA_ROOT = HOME / ".apiclaude-desktop" / "nodes"
CLAUDE_DESKTOP_GATEWAY_MODEL = CLAUDE_DESKTOP_ROUTE_MODEL
CLAUDE_DESKTOP_MODEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/@-]{0,191}$")
CLAUDE_1M_MODEL_SUFFIX = "[1m]"
SECRET_STORE = SecureStore(HOME / ".apiagent-secrets")
DEFAULT_CODEX_BASE_URL = "https://api.openai.com/v1"
DEFAULT_CODEX_MODEL = "gpt-5.6-sol"
DEFAULT_CODEX_REASONING_EFFORT = "high"
DEFAULT_CLAUDE_PROXY_URL = "http://127.0.0.1:7897"
DEFAULT_GEMINI_VISION_MODEL = "gemini-3.5-flash-lite"
CODEX_VISION_TOOL_NAMESPACE = "mcp__apicodex_vision"
GEMINI_VISION_CREDENTIAL_ID = "vision:gemini"
CODEX_API_AUTH_MARKER = "apicodex-managed-key-in-child-environment"
CODEX_AUTH_STORE = "keyring"
CODEX_EPHEMERAL_AUTH_OVERRIDE = 'cli_auth_credentials_store="ephemeral"'
CODEX_INSTALL_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$env:CODEX_NON_INTERACTIVE = '1'
$installerPath = Join-Path ([IO.Path]::GetTempPath()) ("apicodex-install-$([guid]::NewGuid().ToString('N')).ps1")
try {
    $downloaded = $false
    foreach ($uri in @(
        'https://releases.openai.com/codex/install.ps1',
        'https://raw.githubusercontent.com/openai/codex/main/scripts/install/install.ps1'
    )) {
        try {
            Invoke-WebRequest -Uri $uri -OutFile $installerPath -TimeoutSec 60
            $downloaded = $true
            break
        } catch {
            Write-Warning "Could not download the Codex installer from ${uri}: $($_.Exception.Message)"
        }
    }
    if (-not $downloaded) {
        throw 'Could not download the official Codex installer from either source.'
    }
    & $installerPath -Release latest
    if (-not $?) {
        throw 'The official Codex installer failed.'
    }
} catch {
    [Console]::Error.WriteLine("Error: Codex update failed: $($_.Exception.Message)")
    exit 1
} finally {
    Remove-Item -LiteralPath $installerPath -Force -ErrorAction SilentlyContinue
}
""".strip()
APICODEX_CODEX_EXE_ENV = "APICODEX_CODEX_EXE"
CODEX_ACCOUNT_IMAGE_REPAIR_TASK = "ApiCodex Account History Image Repair"
CODEX_SHARED_MCP_STATE_NAME = "shared-mcp.json"
CODEX_SHARED_MCP_BACKUP_DIR = "shared-mcp-backups"
CLAUDE_SHARED_MCP_STATE_NAME = "shared-mcp.json"
CLAUDE_SHARED_MCP_BACKUP_DIR = "shared-mcp-backups"
CLAUDE_SHARED_FILES_STATE_NAME = "shared-files.json"
CLAUDE_SHARED_FILES_BACKUP_DIR = "shared-files-backups"
CLAUDE_SHARED_COMPONENT_FLAGS = {
    "--mcp": "mcp",
    "--instructions": "instructions",
    "--skills": "skills",
}
CLAUDE_DESKTOP_CODE_CONFIG_DIR_NAME = "claude-code-config"
HIDDEN_PREFIX_CHARS = "\ufeff\u200b\u200c\u200d\u2060\ufffd"
VISION_TEST_IMAGE = (
    "data:image/png;base64,"
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUB"
    "AScY42YAAAAASUVORK5CYII="
)
CODEX_PARENT_CONTEXT_ENV = (
    "CODEX_INTERNAL_ORIGINATOR_OVERRIDE",
    "CODEX_PERMISSION_PROFILE",
    "CODEX_SHELL",
    "CODEX_THREAD_ID",
)
CODEX_DESKTOP_ENV_REMOVE = CODEX_PARENT_CONTEXT_ENV + audit_environment_remove() + (
    "CODEX_HOME",
    "APICODEX_DREAM_SKIN_SCRIPT",
    "APICODEX_DREAM_SKIN_PORT",
    "OPENAI_API_KEY",
    "OPENAI_BASE_URL",
    "OPENAI_ORG_ID",
    "OPENAI_PROJECT_ID",
)
CODEX_API_ENV_REMOVE = CODEX_PARENT_CONTEXT_ENV + audit_environment_remove() + (
    "CODEX_HOME",
    "CODEX_API_KEY",
    "CODEX_ACCESS_TOKEN",
    "OPENAI_API_KEY",
    "OPENAI_BASE_URL",
    "OPENAI_ORG_ID",
    "OPENAI_PROJECT_ID",
)
CLAUDE_PROFILE_ENV = (
    "ANTHROPIC_API_KEY",
    "ANTHROPIC_AUTH_TOKEN",
    "ANTHROPIC_BASE_URL",
    "ANTHROPIC_MODEL",
    "ANTHROPIC_DEFAULT_OPUS_MODEL",
    "ANTHROPIC_DEFAULT_FABLE_MODEL",
    "ANTHROPIC_DEFAULT_SONNET_MODEL",
    "ANTHROPIC_DEFAULT_HAIKU_MODEL",
    "CLAUDE_CODE_SUBAGENT_MODEL",
    "CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS",
    "CLAUDE_CODE_DISABLE_ADAPTIVE_THINKING",
    "CLAUDE_CODE_ATTRIBUTION_HEADER",
    "CLAUDE_CONFIG_DIR",
    "APICLAUDE_WEB_SEARCH_BASE_URL",
    "APICLAUDE_WEB_SEARCH_TOKEN",
    "APICLAUDE_WEB_SEARCH_MODEL",
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "http_proxy",
    "https_proxy",
)
CLAUDE_UPDATE_ENV_REMOVE = tuple(
    key for key in CLAUDE_PROFILE_ENV if key.lower() not in {"http_proxy", "https_proxy"}
) + ("CLAUDE_CODE_OAUTH_TOKEN",)
CLAUDE_NPM_PACKAGE = "@anthropic-ai/claude-code"


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat()


def clean_hidden_prefix(value: str) -> str:
    return value.lstrip(HIDDEN_PREFIX_CHARS).strip()


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9._-]+", "-", value.strip().lower()).strip(".-")
    return slug or "profile"


def dream_skin_instance_id(profile: dict[str, Any]) -> str:
    raw = slugify(str(profile.get("id") or profile.get("name") or "profile"))
    if re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", raw):
        return raw
    normalized = re.sub(r"[^a-z0-9-]+", "-", raw).strip("-") or "profile"
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:8]
    return f"{normalized[:54].rstrip('-')}-{digest}"


def mask_secret(value: str, head: int = 8, tail: int = 5) -> str:
    if not value:
        return "<empty>"
    if len(value) <= head + tail:
        return "*" * len(value)
    return f"{value[:head]}***{value[-tail:]}"


def read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception as exc:
        print(f"Error: failed to read {path}: {exc}", file=sys.stderr)
        return default


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def write_text_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            prefix=f".{path.name}.",
            suffix=".tmp",
            dir=path.parent,
            delete=False,
        ) as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
            temp_path = Path(handle.name)
        os.replace(temp_path, path)
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()


def write_json_atomic(path: Path, data: Any) -> None:
    write_text_atomic(path, json.dumps(data, indent=2, ensure_ascii=False))


def _claude_npm_shim_text(executable: str) -> str:
    shim = Path(executable)
    if shim.name.lower() not in {"claude.cmd", "claude.bat"}:
        return ""
    try:
        with shim.open(encoding="utf-8-sig") as stream:
            return stream.read(65536).replace("/", "\\").lower()
    except (OSError, UnicodeError):
        return ""


def _claude_npm_command(executable: str, environment: dict[str, str]) -> list[str] | None:
    """Use the installed npm target directly, so prompts never pass through cmd."""
    shim = Path(executable)
    text = _claude_npm_shim_text(executable)
    for relative in (
        "node_modules/@anthropic-ai/claude-code/bin/claude.exe",
        "node_modules/@anthropic-ai/claude-code/cli.js",
    ):
        if relative.replace("/", "\\").lower() not in text:
            continue
        target = shim.parent / relative
        if not target.is_file():
            continue
        if target.suffix == ".exe":
            return [str(target)]
        node = shim.parent / "node.exe"
        runtime = str(node) if node.is_file() else shutil.which("node", path=environment.get("PATH"))
        if runtime and Path(runtime).suffix.lower() == ".exe":
            return [runtime, str(target)]
    return None


def _claude_npm_placeholder(path: str) -> bool:
    with suppress(OSError):
        with Path(path).open("rb") as stream:
            return stream.read(64).startswith(b'echo "Error: claude native binary not installed."')
    return False


def _claude_npm_install(command: list[str]) -> tuple[Path, Path] | None:
    executable = Path(command[-1]).resolve()
    package = executable.parent.parent if executable.parent.name == "bin" else executable.parent
    if (package.parent.name, package.name) != ("@anthropic-ai", "claude-code"):
        return None
    modules = package.parent.parent
    if modules.name != "node_modules" or (os.name != "nt" and modules.parent.name != "lib"):
        return None
    prefix = modules.parent if os.name == "nt" else modules.parent.parent
    return prefix, package.relative_to(prefix)


def find_claude_cli_command(environment: dict[str, str]) -> list[str] | None:
    """Keep PATH precedence, then recover native/npm installs with missing shims."""
    search_path = environment.get("PATH")
    local_data = environment.get("LOCALAPPDATA")
    managed = Path(local_data) / "ApiAgent" / "claude-bin" if os.name == "nt" and local_data else None
    if managed and search_path is not None:
        search_path = os.pathsep.join(part for part in search_path.split(os.pathsep) if Path(part.strip('"')) != managed)
    executable = shutil.which("claude", path=search_path)
    if executable and managed and Path(executable).absolute().parent == managed:
        # Windows can search the current directory before the supplied PATH.
        executable = next((
            candidate for part in (search_path or "").split(os.pathsep) if part
            if (candidate := shutil.which(str(Path(part.strip('"')).absolute() / "claude")))
        ), None)
    prefixes: list[Path] = []
    broken_npm: list[str] | None = None
    if executable:
        command: list[str] | None = [executable]
        if os.name == "nt" and Path(executable).suffix.lower() in {".cmd", ".bat"}:
            command = _claude_npm_command(executable, environment)
            if not command and "node_modules\\@anthropic-ai\\claude-code\\" not in _claude_npm_shim_text(executable):
                return [executable]
            prefixes.append(Path(executable).parent)
        if command:
            if not _claude_npm_placeholder(command[-1]):
                return command
            broken_npm = command

    native = HOME / ".local" / "bin" / ("claude.exe" if os.name == "nt" else "claude")
    if native.is_file() and (os.name == "nt" or os.access(native, os.X_OK)):
        return [str(native)]

    for key in ("NPM_CONFIG_PREFIX", "npm_config_prefix"):
        if environment.get(key):
            prefixes.append(Path(environment[key]).expanduser())
    prefixes.extend(
        Path(entry.strip('"')).expanduser()
        for entry in (search_path or "").split(os.pathsep)
        if entry.strip('"')
    )
    if os.name == "nt":
        appdata = Path(environment["APPDATA"]) if environment.get("APPDATA") else HOME / "AppData" / "Roaming"
        prefixes.append(appdata / "npm")

    for prefix in dict.fromkeys(prefixes):
        packages = [prefix / "node_modules" / "@anthropic-ai" / "claude-code"]
        if os.name != "nt":
            packages.append(prefix / "lib" / "node_modules" / "@anthropic-ai" / "claude-code")
            if prefix.name == "bin":
                packages.append(prefix.parent / "lib" / "node_modules" / "@anthropic-ai" / "claude-code")
        for package in packages:
            binaries = ("claude.exe",) if os.name == "nt" else ("claude", "claude.exe")
            for name in binaries:
                binary = package / "bin" / name
                if binary.is_file() and (os.name == "nt" or os.access(binary, os.X_OK)):
                    if not _claude_npm_placeholder(str(binary)):
                        return [str(binary)]
                    broken_npm = broken_npm or [str(binary)]
            script = package / "cli.js"
            if script.is_file():
                local_node = prefix / ("node.exe" if os.name == "nt" else "node")
                runtime = str(local_node) if local_node.is_file() else shutil.which("node", path=environment.get("PATH"))
                if runtime and (os.name != "nt" or Path(runtime).suffix.lower() == ".exe"):
                    return [runtime, str(script)]
            if broken_npm is None:
                with suppress(OSError, ValueError):
                    _, entry = _npm_claude_manifest(package)
                    if entry != "cli.js":
                        broken_npm = [str(package / entry)]
    return broken_npm


def _cli_command_line(prefix: list[str], args: list[str]) -> list[str] | str:
    executable = prefix[0]
    if os.name != "nt" or Path(executable).suffix.lower() not in {".bat", ".cmd"}:
        return [*prefix, *args]
    # list2cmdline does not account for cmd expansion or CALL's second parsing pass.
    if any(re.search(r'[&|<>^%!"()\r\n]', value) for value in args) or re.search(r'[%!^"\r\n]', executable):
        raise ValueError("shell-sensitive arguments require a native executable; refusing an unsafe batch launch.")
    comspec = os.environ.get("ComSpec", "cmd.exe")
    command_line = f'"{executable}"'
    if args:
        command_line += " " + subprocess.list2cmdline(args)
    return f"{subprocess.list2cmdline([comspec])} /v:off /d /s /c call {command_line}"


def run_command(
    command: str,
    args: list[str],
    env: dict[str, str] | None = None,
    input_text: str | None = None,
    env_remove: tuple[str, ...] | list[str] = (),
    *,
    guard_claude_settings: bool = True,
) -> int:
    proc_env = os.environ.copy()
    for key in env_remove:
        proc_env.pop(key, None)
    if env:
        proc_env.update(env)

    if command == "claude":
        command_prefix = find_claude_cli_command(proc_env)
    else:
        executable = shutil.which(command)
        command_prefix = [executable] if executable else None
    if not command_prefix:
        print(f"Error: command not found: {command}", file=sys.stderr)
        return 1
    if command == "claude":
        if _claude_npm_placeholder(command_prefix[-1]):
            print("Error: Claude Code's npm executable is missing. Run apiclaude update to repair it.", file=sys.stderr)
            return 1
        if _claude_npm_install(command_prefix):
            proc_env["DISABLE_AUTOUPDATER"] = "1"

    # At the OS home, Claude also treats ~/.claude/settings.json as project
    # settings, overriding an isolated CLAUDE_CONFIG_DIR's saved /model choice.
    # Keep normal project settings everywhere else and honor explicit sources.
    config_dir = proc_env.get("CLAUDE_CONFIG_DIR")
    if (
        command == "claude"
        and guard_claude_settings
        and config_dir
        and Path.cwd().resolve() == HOME.resolve()
        and Path(config_dir).expanduser().resolve() != (HOME / ".claude").resolve()
    ):
        option_end = args.index("--") if "--" in args else len(args)
        if not any(
            value == "--setting-sources" or value.startswith("--setting-sources=")
            for value in args[:option_end]
        ):
            args = ["--setting-sources", "user", *args]

    try:
        cmd = _cli_command_line(command_prefix, args)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    try:
        completed = subprocess.run(
            cmd,
            input=input_text,
            text=True,
            encoding="utf-8",
            env=proc_env,
        )
        return completed.returncode
    except KeyboardInterrupt:
        return 130
    except OSError as exc:
        if command != "claude":
            raise
        print(f"Error: Claude Code could not start: {exc}. Run apiclaude update --check to verify the installation.", file=sys.stderr)
        return 1


def custom_codex_cli_path() -> Path:
    executable = "codex.exe" if os.name == "nt" else "codex"
    return HOME / ".codex-local" / "bin" / executable


def find_official_codex_cli_executable() -> str | None:
    """Resolve an official Codex CLI without selecting the ApiCodex local build."""
    custom_path = custom_codex_cli_path()
    if os.name == "nt":
        local_app_data = clean_hidden_prefix(os.environ.get("LOCALAPPDATA", ""))
        if local_app_data:
            standalone = (
                Path(local_app_data)
                / "Programs"
                / "OpenAI"
                / "Codex"
                / "bin"
                / "codex.exe"
            )
            if standalone.is_file():
                return str(standalone)

    try:
        custom_parent = custom_path.parent.resolve()
        filtered_path = os.pathsep.join(
            entry
            for entry in os.get_exec_path()
            if Path(entry).expanduser().resolve() != custom_parent
        )
    except (OSError, RuntimeError, ValueError):
        filtered_path = os.environ.get("PATH", "")
    return shutil.which("codex", path=filtered_path)


def find_codex_cli_executable(
    profile: dict[str, Any] | None = None,
) -> str | None:
    """Resolve the official CLI by default, with per-Profile custom opt-in."""
    override = clean_hidden_prefix(os.environ.get(APICODEX_CODEX_EXE_ENV, ""))
    if override:
        candidate = Path(override).expanduser()
        if candidate.is_file():
            return str(candidate)
        print(
            f"Error: {APICODEX_CODEX_EXE_ENV} does not point to a file: {candidate}",
            file=sys.stderr,
        )
        return None

    if bool((profile or {}).get("useCustomCodexCli", False)):
        local_cli = custom_codex_cli_path()
        return str(local_cli) if local_cli.is_file() else None

    return find_official_codex_cli_executable()


def start_detached_process(
    command: str,
    args: list[str],
    env: dict[str, str] | None = None,
    env_remove: tuple[str, ...] | list[str] = (),
) -> int:
    command_path = Path(command)
    exe = str(command_path) if command_path.is_file() else shutil.which(command)
    if not exe:
        print(f"Error: command not found: {command}", file=sys.stderr)
        return 1

    proc_env = os.environ.copy()
    for key in env_remove:
        proc_env.pop(key, None)
    if env:
        proc_env.update(env)

    if needs_package_identity(Path(exe)):
        return start_packaged_codex_desktop(Path(exe), args, proc_env)

    macos_desktop = (
        sys.platform == "darwin"
        and macos_codex_bundle_executable(Path(exe).parent.parent.parent) == Path(exe)
    )
    creationflags = 0
    if os.name == "nt":
        creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        creationflags |= getattr(subprocess, "DETACHED_PROCESS", 0)

    try:
        if macos_desktop and not args and not proc_env.get("CODEX_ELECTRON_USER_DATA_PATH"):
            # Let LaunchServices activate the ordinary account app. Packaged
            # macOS builds only acquire a process lock for explicit data paths.
            command_args = ["/usr/bin/open", "-a", str(Path(exe).parent.parent.parent)]
            if proc_env.get("CODEX_HOME"):
                command_args += ["--env", f"CODEX_HOME={proc_env['CODEX_HOME']}"]
            completed = subprocess.run(
                command_args, env=proc_env, stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20,
            )
            if completed.returncode:
                print("Error: could not activate Codex Desktop.", file=sys.stderr)
                return 1
            return 0
        process = subprocess.Popen(
            [exe, *args],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=proc_env,
            close_fds=True,
            creationflags=creationflags,
            **({"start_new_session": True} if macos_desktop else {}),
        )
        if macos_desktop:
            try:
                code = process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                if not activate_macos_codex_desktop(process.pid):
                    print("Warning: Desktop started, but its window could not be activated.", file=sys.stderr)
                return 0
            if code != 0:
                print("Error: Codex Desktop exited during startup.", file=sys.stderr)
                return 1
        return 0
    except (OSError, subprocess.TimeoutExpired) as exc:
        print(f"Error: failed to start {command}: {exc}", file=sys.stderr)
        return 1


def toml_basic_string(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def extract_base_url_from_config(home: Path) -> str:
    config_path = home / "config.toml"
    if not config_path.exists():
        return DEFAULT_CODEX_BASE_URL
    match = re.search(r'(?m)^\s*base_url\s*=\s*"([^"]+)"', config_path.read_text(encoding="utf-8-sig"))
    return match.group(1) if match else DEFAULT_CODEX_BASE_URL


def extract_model_from_config(home: Path) -> str:
    config_path = home / "config.toml"
    if not config_path.exists():
        return DEFAULT_CODEX_MODEL
    match = re.search(
        r'(?m)^\s*model\s*=\s*"([^"]+)"',
        config_path.read_text(encoding="utf-8-sig"),
    )
    return match.group(1) if match else DEFAULT_CODEX_MODEL


def codex_profile_home(profile: dict[str, Any]) -> Path:
    from codex_api_storage import profile_home
    return profile_home(CODEX_HOME, profile)


def is_safe_api_profile_home(profile: dict[str, Any]) -> bool:
    """Reject profile paths that could reach account or arbitrary state."""

    raw_home = profile.get("home", ".")
    if not isinstance(raw_home, str) or not raw_home:
        return False
    candidate = Path(raw_home)
    if candidate.is_absolute() or ".." in candidate.parts:
        return False
    try:
        from codex_api_storage import external_root
        home = codex_profile_home(profile)
        if external_root(CODEX_HOME, profile) is None and not is_isolated_codex_home(home):
            return False
        # Do not follow a profile directory link during credential migration.
        return home.resolve() == home.absolute()
    except (OSError, RuntimeError, ValueError):
        return False


def load_codex_profiles_for_image_repair() -> tuple[list[dict[str, Any]], int]:
    """Read only non-sensitive profile metadata; never migrate credentials."""

    if not CODEX_PROFILES_PATH.is_file():
        return [], 0
    try:
        data = json.loads(CODEX_PROFILES_PATH.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(f"Error: failed to read Codex profile metadata: {exc}", file=sys.stderr)
        return [], 1
    raw_profiles = data.get("profiles") if isinstance(data, dict) else None
    if not isinstance(raw_profiles, list):
        print("Error: Codex profile metadata has an invalid profiles list.", file=sys.stderr)
        return [], 1
    profiles: list[dict[str, Any]] = []
    invalid = 0
    allowed = {"id", "name", "home", "type", "baseUrl", "lastUsedAt"}
    for raw in raw_profiles:
        if not isinstance(raw, dict):
            invalid += 1
            continue
        profile = {key: raw[key] for key in allowed if key in raw}
        if not isinstance(profile.get("home", "."), str):
            invalid += 1
            continue
        profile["id"] = str(profile.get("id") or profile.get("name") or "")
        profile["name"] = str(profile.get("name") or profile["id"] or "profile")
        profiles.append(profile)
    return profiles, invalid


def select_codex_image_repair_profile(
    profiles: list[dict[str, Any]],
    requested: str | None,
) -> dict[str, Any] | None:
    """Select metadata without the normal add/migrate side effects."""

    if not profiles:
        print("No Codex API profiles saved; nothing to repair.", file=sys.stderr)
        return None
    if requested:
        profile = find_profile(profiles, requested)
        if not profile:
            print(f"Error: Codex profile '{requested}' was not found.", file=sys.stderr)
        return profile
    if len(profiles) == 1:
        return profiles[0]
    print("Choose Codex API profile for image repair")
    for index, profile in enumerate(profiles, 1):
        print(f"[{index}] {profile.get('name')}  {profile.get('baseUrl', '')}")
    last = sorted(profiles, key=lambda item: item.get("lastUsedAt") or "", reverse=True)[0]
    choice = input(f"Choose number or name [{last.get('name')}]: ").strip()
    if not choice:
        return last
    if choice.isdigit() and 1 <= int(choice) <= len(profiles):
        return profiles[int(choice) - 1]
    profile = find_profile(profiles, choice)
    if not profile:
        print(f"Error: Codex profile '{choice}' was not found.", file=sys.stderr)
    return profile


def codex_image_repair_state_root() -> Path:
    """Return the tool-owned image index location, outside every Codex home."""

    return default_state_root()


def repair_codex_home_images(
    home: Path,
    *,
    label: str,
    dry_run: bool = False,
    quiet: bool = False,
) -> RepairReport | None:
    """Run image repair without touching credentials or Codex configuration."""

    try:
        report = repair_codex_history_images(
            home,
            state_root=codex_image_repair_state_root(),
            protected_roots=(HOME / ".codex", CODEX_HOME),
            dry_run=dry_run,
        )
    except Exception as exc:  # auxiliary self-heal must never block Desktop
        print(
            f"Warning: Codex history image repair failed for {label}: {exc}",
            file=sys.stderr,
        )
        return None

    if not quiet:
        mode = "dry-run" if dry_run else "repair"
        print(
            f"Codex history images ({mode}, {label}): "
            f"indexed={report.indexed_images}, "
            f"restored={report.restored}, "
            f"recoverable={report.recoverable}, "
            f"present={report.already_present}, "
            f"skipped={report.skipped}, "
            f"conflicts={report.conflicts}, "
            f"rejected={report.rejected}, "
            f"stale={report.stale}, "
            f"errors={report.errors}"
        )
        for issue in report.issues[:8]:
            print(f"  - {issue}")
    elif report.errors or report.conflicts or report.stale:
        print(
            f"Warning: history image repair for {label} reported "
            f"conflicts={report.conflicts}, stale={report.stale}, "
            f"errors={report.errors}.",
            file=sys.stderr,
        )
    elif report.restored:
        print(
            f"Restored {report.restored} Codex history image(s) for {label}."
        )
    return report


def finish_explicit_image_repair(
    home: Path,
    *,
    label: str,
    dry_run: bool,
) -> int:
    report = repair_codex_home_images(home, label=label, dry_run=dry_run)
    if report is None:
        return 1
    return int(bool(report.errors or report.conflicts or report.stale or report.rejected))


def configure_account_image_repair_task(*, install: bool) -> int:
    """Install or remove the explicitly opted-in Windows logon repair task."""

    if os.name != "nt":
        print(
            "Error: the account image repair task is supported only on Windows.",
            file=sys.stderr,
        )
        return 1

    if not install:
        result = run_command(
            "schtasks",
            ["/Delete", "/TN", CODEX_ACCOUNT_IMAGE_REPAIR_TASK, "/F"],
        )
        if result == 0:
            print("Removed the account history image repair logon task.")
        return result

    task_command = subprocess.list2cmdline(
        [
            sys.executable,
            str(Path(__file__).resolve()),
            "codex",
            "--repair-images",
            "--account",
        ]
    )
    result = run_command(
        "schtasks",
        [
            "/Create",
            "/TN",
            CODEX_ACCOUNT_IMAGE_REPAIR_TASK,
            "/SC",
            "ONLOGON",
            "/TR",
            task_command,
            "/RL",
            "LIMITED",
            "/IT",
            "/F",
        ],
    )
    if result == 0:
        print(
            "Installed the account history image repair logon task. "
            "It can be removed with --repair-images --account --uninstall-task."
        )
    return result


def load_codex_profiles(*, read_only: bool = False) -> list[dict[str, Any]]:
    if read_only:
        from codex_accounts import registry_profiles
        return registry_profiles(sys.modules[__name__])
    initialize_codex_store()
    data = read_json(CODEX_PROFILES_PATH, {"version": 1, "profiles": []})
    profiles = list(data.get("profiles") or [])
    migrated_secrets = migrate_codex_secrets(profiles, SECRET_STORE)
    migrated_cli_preferences = False
    for profile in profiles:
        if not isinstance(profile.get("useCustomCodexCli"), bool):
            profile["useCustomCodexCli"] = False
            migrated_cli_preferences = True
    if migrated_secrets or migrated_cli_preferences:
        save_codex_profiles(profiles)
    if migrated_secrets:
        finalize_codex_migration(profiles, SECRET_STORE)
    return profiles


def save_codex_profiles(profiles: list[dict[str, Any]]) -> None:
    write_json_atomic(CODEX_PROFILES_PATH, {"version": 1, "profiles": profiles})


def codex_credential_id(profile: dict[str, Any]) -> str:
    identity = profile.get("id") or profile.get("name") or "default"
    return f"codex:{identity}"


def get_codex_secret(profile: dict[str, Any]) -> str:
    if profile.get("type", "api_key") != "api_key":
        raise SecureStoreError("ChatGPT profiles do not contain an API key.")
    credential_id = profile.get("credentialId") or codex_credential_id(profile)
    value = clean_hidden_prefix(SECRET_STORE.get(credential_id))
    if not value or value == CODEX_API_AUTH_MARKER:
        raise SecureStoreError(
            f"Credential '{credential_id}' does not contain a valid API key; "
            "use --api-add to replace it explicitly"
        )
    return value


def _saved_api_key(auth_path: Path) -> str:
    if not auth_path.exists():
        return ""
    data = read_json(auth_path, {})
    key_name = next(
        (
            name
            for name in data
            if "API_KEY" in name.upper() or name.upper() == "OPENAI_API_KEY"
        ),
        None,
    )
    value = data.get(key_name, "") if key_name else ""
    if not isinstance(value, str):
        return ""
    value = clean_hidden_prefix(value)
    return "" if value == CODEX_API_AUTH_MARKER else value


def migrate_codex_secrets(
    profiles: list[dict[str, Any]],
    store: SecureStore,
) -> bool:
    changed = False
    for profile in profiles:
        if profile.get("type", "api_key") != "api_key":
            continue
        credential_id = profile.get("credentialId") or codex_credential_id(profile)
        if not is_safe_api_profile_home(profile):
            print(
                f"Warning: skipping Codex profile with unsafe home '{profile.get('home')}'.",
                file=sys.stderr,
            )
            continue
        home = codex_profile_home(profile)
        auth_path = home / "auth.json"
        embedded = profile.get("api_key") or profile.get("apiKey") or ""
        saved = _saved_api_key(auth_path)
        secret = clean_hidden_prefix(embedded) if isinstance(embedded, str) else ""
        secret = secret or saved

        if secret:
            store.set(credential_id, secret)
            if store.get(credential_id) != secret:
                raise SecureStoreError(
                    f"Failed to verify migrated credential '{credential_id}'"
                )
            profile["credentialId"] = credential_id
            profile.pop("api_key", None)
            profile.pop("apiKey", None)
            base_url = (
                profile.get("baseUrl")
                or profile.get("base_url")
                or DEFAULT_CODEX_BASE_URL
            )
            model = profile.get("model") or DEFAULT_CODEX_MODEL
            reasoning_effort = (
                profile.get("reasoningEffort") or DEFAULT_CODEX_REASONING_EFFORT
            )
            write_codex_config(home, base_url, model, reasoning_effort)
            changed = True
    return changed


def finalize_codex_migration(
    profiles: list[dict[str, Any]],
    store: SecureStore,
) -> None:
    for profile in profiles:
        if profile.get("type", "api_key") != "api_key":
            continue
        credential_id = profile.get("credentialId")
        if not credential_id:
            continue
        if not is_safe_api_profile_home(profile):
            continue
        auth_path = codex_profile_home(profile) / "auth.json"
        saved = _saved_api_key(auth_path)
        if not saved:
            continue
        if store.get(credential_id) != saved:
            raise SecureStoreError(
                f"Refusing to sanitize unverified credential '{credential_id}'"
            )
        write_json(
            auth_path,
            {
                "credential_store": "windows-dpapi",
                "credential_id": credential_id,
            },
        )


def initialize_codex_store() -> None:
    CODEX_HOME.mkdir(parents=True, exist_ok=True)
    if CODEX_PROFILES_PATH.exists():
        return

    root_config = CODEX_HOME / "config.toml"
    root_auth = CODEX_HOME / "auth.json"
    profiles: list[dict[str, Any]] = []
    if root_config.exists() and root_auth.exists():
        profiles.append(
            {
                "id": "default",
                "name": "default",
                "baseUrl": extract_base_url_from_config(CODEX_HOME),
                "home": ".",
                "createdAt": now_iso(),
                "lastUsedAt": now_iso(),
            }
        )
    save_codex_profiles(profiles)


def write_codex_config(
    home: Path,
    base_url: str,
    model: str = DEFAULT_CODEX_MODEL,
    reasoning_effort: str = DEFAULT_CODEX_REASONING_EFFORT,
) -> None:
    home.mkdir(parents=True, exist_ok=True)
    config_path = home / "config.toml"
    existing = (
        config_path.read_text(encoding="utf-8-sig") if config_path.is_file() else ""
    )
    catalog_path = home / "models.json"
    catalog_line = ""
    if catalog_path.is_file():
        catalog_line = (
            f"model_catalog_json = {toml_basic_string(catalog_path.resolve().as_posix())}\n"
        )
    config = f'''model = {toml_basic_string(model)}
model_provider = "apicodex"
model_reasoning_effort = {toml_basic_string(reasoning_effort)}
{catalog_line}cli_auth_credentials_store = "keyring"

[windows]
sandbox = "unelevated"

[shell_environment_policy]
exclude = ["APICODEX_API_KEY"]

[features]
apps = false
plugins = false

[model_providers.apicodex]
name = "API Codex"
base_url = {toml_basic_string(base_url)}
wire_api = "responses"
env_key = "APICODEX_API_KEY"
requires_openai_auth = false

[desktop]
conversationDetailMode = "STEPS_COMMANDS"
'''
    if existing:
        config = preserve_mcp_server_sections(config, existing)
        if codex_defaults.enabled(sys.modules[__name__]):
            config = codex_defaults.preserve_desktop(config, existing)
    write_text_atomic(config_path, config)


def codex_account_config_path() -> Path:
    return HOME / ".codex" / "config.toml"


def codex_shared_mcp_state_path() -> Path:
    return CODEX_HOME / CODEX_SHARED_MCP_STATE_NAME


def load_codex_shared_mcp_state() -> dict[str, Any]:
    raw = read_json(
        codex_shared_mcp_state_path(),
        {"version": 1, "accountMcpEnabled": False, "managedServers": {}},
    )
    if not isinstance(raw, dict):
        return {"version": 1, "accountMcpEnabled": False, "managedServers": {}}
    managed = raw.get("managedServers")
    raw["managedServers"] = (
        {
            str(name): str(fingerprint)
            for name, fingerprint in managed.items()
            if isinstance(name, str) and isinstance(fingerprint, str)
        }
        if isinstance(managed, dict)
        else {}
    )
    return raw


def _shared_mcp_backup_root() -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    return CODEX_HOME / CODEX_SHARED_MCP_BACKUP_DIR / stamp


def _backup_shared_mcp_configs(
    changes: list[tuple[dict[str, Any], Path, str, str]],
) -> Path | None:
    if not changes:
        return None
    backup_root = _shared_mcp_backup_root()
    backup_root.mkdir(parents=True, exist_ok=False)
    manifest: list[dict[str, str]] = []
    for profile, config_path, existing, _updated in changes:
        profile_id = slugify(str(profile.get("id") or profile.get("name") or "profile"))
        backup_path = backup_root / f"{profile_id}.config.toml"
        write_text_atomic(backup_path, existing)
        manifest.append(
            {
                "profile": str(profile.get("name") or profile_id),
                "source": str(config_path),
                "backup": str(backup_path),
            }
        )
    write_json_atomic(
        backup_root / "manifest.json",
        {"version": 1, "createdAt": now_iso(), "files": manifest},
    )
    return backup_root


def sync_codex_shared_mcp(
    profiles: list[dict[str, Any]],
    *,
    enabled: bool | None = None,
    dry_run: bool = False,
    quiet: bool = False,
) -> tuple[bool, dict[str, Any]]:
    state = load_codex_shared_mcp_state()
    was_enabled = state.get("accountMcpEnabled") is True
    desired_enabled = was_enabled if enabled is None else enabled
    report: dict[str, Any] = {
        "enabled": desired_enabled,
        "changedProfiles": [],
        "conflicts": {},
        "skippedProfiles": [],
        "servers": [],
        "excludedServers": [],
        "backup": None,
        "dryRun": dry_run,
    }
    if enabled is None and not was_enabled:
        return True, report

    source_path = codex_account_config_path()
    if desired_enabled:
        if not source_path.is_file():
            if not quiet:
                print(
                    f"Error: account Codex config was not found at {source_path}.",
                    file=sys.stderr,
                )
            return False, report
        try:
            source_text = source_path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError) as exc:
            if not quiet:
                print(f"Error: failed to read {source_path}: {exc}", file=sys.stderr)
            return False, report
    else:
        source_text = ""

    previous_hashes = state.get("managedServers") or {}
    changes: list[tuple[dict[str, Any], Path, str, str]] = []
    source_summary = merge_codex_shared_mcp("", source_text, previous_hashes)
    source_hashes = source_summary.source_hashes
    excluded = source_summary.excluded
    for profile in profiles:
        if not is_safe_api_profile_home(profile):
            if not quiet:
                print(
                    f"Error: refusing to sync MCP into unsafe profile "
                    f"'{profile.get('name')}'.",
                    file=sys.stderr,
                )
            return False, report
        config_path = codex_profile_home(profile) / "config.toml"
        if not config_path.is_file():
            report["skippedProfiles"].append(str(profile.get("name") or "profile"))
            continue
        try:
            existing = config_path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError) as exc:
            if not quiet:
                print(f"Error: failed to read {config_path}: {exc}", file=sys.stderr)
            return False, report
        result = merge_codex_shared_mcp(existing, source_text, previous_hashes)
        profile_name = str(profile.get("name") or profile.get("id") or "profile")
        if result.conflicts:
            report["conflicts"][profile_name] = list(result.conflicts)
        if result.changed:
            changes.append((profile, config_path, existing, result.text))
            report["changedProfiles"].append(profile_name)

    report["servers"] = list(source_hashes)
    report["excludedServers"] = list(excluded)
    next_state = {
        "version": 1,
        "accountMcpEnabled": desired_enabled,
        "source": str(source_path),
        "managedServers": source_hashes,
        "updatedAt": now_iso(),
    }
    if dry_run:
        return True, report

    backup_root: Path | None = None
    written: list[tuple[Path, str]] = []
    try:
        backup_root = _backup_shared_mcp_configs(changes)
        for _profile, config_path, existing, updated in changes:
            write_text_atomic(config_path, updated)
            written.append((config_path, existing))
        write_json_atomic(codex_shared_mcp_state_path(), next_state)
    except OSError as exc:
        for config_path, existing in reversed(written):
            try:
                write_text_atomic(config_path, existing)
            except OSError:
                pass
        if not quiet:
            print(f"Error: shared MCP sync failed: {exc}", file=sys.stderr)
        return False, report
    report["backup"] = str(backup_root) if backup_root else None
    return True, report


def _print_codex_shared_mcp_report(report: dict[str, Any]) -> None:
    status = "enabled" if report.get("enabled") else "disabled"
    print(f"Account MCP sharing: {status}")
    servers = report.get("servers") or []
    print(f"Shared servers: {', '.join(servers) if servers else '(none)'}")
    excluded = report.get("excludedServers") or []
    if excluded:
        print(f"Profile-owned servers not copied: {', '.join(excluded)}")
    changed = report.get("changedProfiles") or []
    action = "Would update" if report.get("dryRun") else "Updated"
    print(f"{action} profiles: {', '.join(changed) if changed else '(none)'}")
    skipped = report.get("skippedProfiles") or []
    if skipped:
        print(f"Profiles without config.toml: {', '.join(skipped)}")
    conflicts = report.get("conflicts") or {}
    for profile, names in conflicts.items():
        print(
            f"Conflict in '{profile}' (kept profile-local): {', '.join(names)}",
            file=sys.stderr,
        )
    if report.get("backup"):
        print(f"Backup: {report['backup']}")


def codex_shared_main(args: list[str]) -> int:
    action = args[0] if args else "status"
    flags = set(args[1:])
    allowed_flags = {"--account", "--dry-run"}
    if action not in {"enable", "sync", "status", "disable"} or not flags.issubset(
        allowed_flags
    ):
        print(
            "Usage: apicodex shared <enable|sync|status|disable> "
            "[--account] [--dry-run]",
            file=sys.stderr,
        )
        return 1
    if action == "enable" and "--account" not in flags:
        print(
            "Error: shared enable requires --account to authorize reading "
            "~/.codex/config.toml.",
            file=sys.stderr,
        )
        return 1

    state = load_codex_shared_mcp_state()
    if action == "status":
        report = {
            "enabled": state.get("accountMcpEnabled") is True,
            "servers": list((state.get("managedServers") or {}).keys()),
            "changedProfiles": [],
            "conflicts": {},
            "skippedProfiles": [],
            "excludedServers": [],
            "dryRun": False,
        }
        _print_codex_shared_mcp_report(report)
        print(f"Source: {state.get('source') or codex_account_config_path()}")
        return 0
    if action == "sync" and state.get("accountMcpEnabled") is not True:
        print(
            "Error: account MCP sharing is disabled. Run "
            "'apicodex shared enable --account' first.",
            file=sys.stderr,
        )
        return 1

    profiles = load_codex_profiles()
    requested_enabled = True if action == "enable" else False if action == "disable" else None
    ok, report = sync_codex_shared_mcp(
        profiles,
        enabled=requested_enabled,
        dry_run="--dry-run" in flags,
    )
    if ok:
        _print_codex_shared_mcp_report(report)
        if action == "enable" and not report.get("dryRun"):
            print(
                "Future ApiCodex launches will refresh shared MCP servers from "
                "the account config."
            )
    return 0 if ok else 1


def read_codex_model_catalog(source: Path, model: str) -> dict[str, Any]:
    try:
        if not source.is_file():
            raise ValueError("the path is not a file")
        payload = json.loads(source.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        raise ValueError(f"invalid model catalog '{source}': {exc}") from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("models"), list):
        raise ValueError("model catalog must be a JSON object with a 'models' list")
    slugs = {
        item.get("slug")
        for item in payload["models"]
        if isinstance(item, dict) and isinstance(item.get("slug"), str)
    }
    if model not in slugs:
        raise ValueError(f"model catalog does not contain selected model slug '{model}'")
    return payload


def install_codex_model_catalog(home: Path, payload: dict[str, Any]) -> Path:
    home.mkdir(parents=True, exist_ok=True)
    target = home / "models.json"
    temporary = home / f".models-{secrets.token_hex(8)}.tmp"
    try:
        temporary.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)
    return target


def merge_codex_builtin_model_metadata(
    payload: dict[str, Any],
    builtin_payload: dict[str, Any] | None,
) -> dict[str, Any]:
    if not builtin_payload or not isinstance(builtin_payload.get("models"), list):
        return payload
    builtin_models = {
        item.get("slug").casefold(): item
        for item in builtin_payload["models"]
        if isinstance(item, dict) and isinstance(item.get("slug"), str)
    }
    merged_models: list[Any] = []
    for item in payload.get("models", []):
        if not isinstance(item, dict) or not isinstance(item.get("slug"), str):
            merged_models.append(item)
            continue
        builtin = builtin_models.get(item["slug"].casefold())
        if builtin is None:
            merged_models.append(item)
            continue
        merged = dict(builtin)
        merged.update(
            {
                "slug": item["slug"],
                "display_name": builtin.get("display_name") or item.get("display_name"),
                "description": builtin.get("description") or item.get("description"),
                "visibility": "list",
                "supported_in_api": True,
                "priority": item.get("priority", builtin.get("priority")),
            }
        )
        merged_models.append(merged)
    return {**payload, "models": merged_models}


def fetch_codex_builtin_model_catalog(
    profile: dict[str, Any] | None = None,
    *, timeout: float = 20,
) -> dict[str, Any] | None:
    exe = find_codex_cli_executable(profile)
    if not exe:
        return None
    if os.name == "nt" and Path(exe).suffix.lower() in {".bat", ".cmd"}:
        comspec = os.environ.get("ComSpec", "cmd.exe")
        command_line = subprocess.list2cmdline([exe, "debug", "models"])
        command: list[str] | str = (
            f"{subprocess.list2cmdline([comspec])} /d /s /c call {command_line}"
        )
    else:
        command = [exe, "debug", "models"]

    probe_env = os.environ.copy()
    for key in (*CODEX_PARENT_CONTEXT_ENV, "APICODEX_API_KEY", "OPENAI_API_KEY"):
        probe_env.pop(key, None)
    try:
        with tempfile.TemporaryDirectory(prefix="apicodex-model-catalog-") as probe_home:
            probe_env.update(
                {
                    "CODEX_HOME": probe_home,
                    "CODEX_NON_INTERACTIVE": "1",
                }
            )
            completed = subprocess.run(
                command,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                env=probe_env,
                timeout=timeout,
            )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if completed.returncode != 0 or len(completed.stdout) > 16 * 1024 * 1024:
        return None
    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict) or not isinstance(payload.get("models"), list):
        return None
    return payload


def codex_vision_config(profile: dict[str, Any]) -> dict[str, Any] | None:
    value = profile.get("vision")
    if not isinstance(value, dict) or value.get("enabled") is not True:
        return None
    try:
        port = int(value.get("proxyPort"))
    except (TypeError, ValueError):
        return None
    if not 1024 <= port <= 65535:
        return None
    return value


def codex_vision_control_credential_id(profile: dict[str, Any]) -> str:
    profile_id = slugify(str(profile.get("id") or profile.get("name") or "profile"))
    return f"vision-control:{profile_id}"


def codex_vision_proxy_base_url(
    profile: dict[str, Any],
    *,
    upstream_base_url: str | None = None,
    on_demand: bool = False,
) -> str:
    vision = codex_vision_config(profile)
    if vision is None:
        return str(upstream_base_url or profile.get("baseUrl") or DEFAULT_CODEX_BASE_URL)
    base_url = str(
        upstream_base_url or profile.get("baseUrl") or DEFAULT_CODEX_BASE_URL
    )
    parsed = urlparse(base_url)
    path = parsed.path.rstrip("/")
    mode_path = "/__apicodex_vision__/on-demand" if on_demand else ""
    return f"http://127.0.0.1:{int(vision['proxyPort'])}{mode_path}{path}"


def choose_codex_vision_port(
    profile_id: str,
    profiles: list[dict[str, Any]],
) -> int:
    used = {
        int(vision["proxyPort"])
        for profile in profiles
        if (vision := codex_vision_config(profile)) is not None
        and str(profile.get("id")) != str(profile_id)
    }
    start = 19000 + int(
        hashlib.sha256(str(profile_id).encode("utf-8")).hexdigest()[:8], 16
    ) % 1000
    for offset in range(1000):
        port = 19000 + ((start - 19000 + offset) % 1000)
        if port in used:
            continue
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
            try:
                listener.bind(("127.0.0.1", port))
            except OSError:
                continue
        return port
    raise ValueError("no free loopback port is available for the vision worker")


def _replace_toml_key_in_section(
    path: Path,
    section: str,
    key: str,
    value: str | None,
) -> None:
    raw = path.read_text(encoding="utf-8-sig")
    newline = "\r\n" if "\r\n" in raw else "\n"
    lines = raw.splitlines(keepends=True)
    header = f"[{section}]"
    section_index: int | None = None
    end_index = len(lines)
    key_index: int | None = None
    for index, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            if section_index is not None:
                end_index = index
                break
            if stripped == header:
                section_index = index
                continue
        if section_index is not None and re.match(rf"^{re.escape(key)}\s*=", stripped):
            key_index = index
    if section_index is None:
        if value is None:
            return
        suffix = "" if not raw or raw.endswith(("\n", "\r")) else newline
        lines.append(f"{suffix}{header}{newline}{key} = {value}{newline}")
    elif key_index is not None:
        if value is None:
            del lines[key_index]
        else:
            lines[key_index] = f"{key} = {value}{newline}"
    elif value is not None:
        lines.insert(end_index, f"{key} = {value}{newline}")
    updated = "".join(lines)
    if updated != raw:
        path.write_text(updated, encoding="utf-8")


def _update_toml_string_array_key_in_section(
    path: Path,
    section: str,
    key: str,
    value: str,
    *,
    enabled: bool,
) -> None:
    raw = path.read_text(encoding="utf-8-sig")
    newline = "\r\n" if "\r\n" in raw else "\n"
    lines = raw.splitlines(keepends=True)
    header = f"[{section}]"
    section_index: int | None = None
    end_index = len(lines)
    key_index: int | None = None
    values: list[str] = []
    for index, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            if section_index is not None:
                end_index = index
                break
            if stripped == header:
                section_index = index
                continue
        if section_index is not None and re.match(rf"^{re.escape(key)}\s*=", stripped):
            key_index = index
            literal = stripped.split("=", 1)[1].strip()
            try:
                parsed = ast.literal_eval(literal)
            except (SyntaxError, ValueError) as exc:
                raise ValueError(
                    f"unsupported TOML array syntax for [{section}] {key}"
                ) from exc
            if not isinstance(parsed, list) or not all(
                isinstance(item, str) for item in parsed
            ):
                raise ValueError(f"[{section}] {key} must be an array of strings")
            values = list(dict.fromkeys(parsed))

    if enabled:
        if value not in values:
            values.append(value)
    else:
        values = [item for item in values if item != value]

    if section_index is None:
        if not enabled:
            return
        suffix = "" if not raw or raw.endswith(("\n", "\r")) else newline
        rendered = ", ".join(toml_basic_string(item) for item in values)
        lines.append(f"{suffix}{header}{newline}{key} = [{rendered}]{newline}")
    elif key_index is not None:
        if not values:
            del lines[key_index]
        else:
            rendered = ", ".join(toml_basic_string(item) for item in values)
            lines[key_index] = f"{key} = [{rendered}]{newline}"
    elif enabled:
        rendered = ", ".join(toml_basic_string(item) for item in values)
        lines.insert(end_index, f"{key} = [{rendered}]{newline}")

    updated = "".join(lines)
    if updated != raw:
        path.write_text(updated, encoding="utf-8")


def _replace_toml_section(
    path: Path,
    section: str,
    body: list[str] | None,
) -> None:
    raw = path.read_text(encoding="utf-8-sig")
    newline = "\r\n" if "\r\n" in raw else "\n"
    lines = raw.splitlines(keepends=True)
    start: int | None = None
    end: int | None = None
    for index, line in enumerate(lines):
        stripped = line.strip()
        if not (stripped.startswith("[") and stripped.endswith("]")):
            continue
        current = stripped[1:-1]
        if start is None and (current == section or current.startswith(section + ".")):
            start = index
            continue
        if start is not None and not (
            current == section or current.startswith(section + ".")
        ):
            end = index
            break
    if start is not None:
        del lines[start : end if end is not None else len(lines)]
    updated = "".join(lines).rstrip("\r\n")
    if body is not None:
        if updated:
            updated += newline + newline
        updated += newline.join([f"[{section}]", *body])
    if updated:
        updated += newline
    if updated != raw:
        path.write_text(updated, encoding="utf-8")


def configure_codex_vision_files(
    profile: dict[str, Any],
    *,
    enabled: bool,
    upstream_base_url: str | None = None,
) -> None:
    home = codex_profile_home(profile)
    config_path = home / "config.toml"
    if not config_path.is_file():
        write_codex_config(
            home,
            str(profile.get("baseUrl") or DEFAULT_CODEX_BASE_URL),
            str(profile.get("model") or DEFAULT_CODEX_MODEL),
            str(profile.get("reasoningEffort") or DEFAULT_CODEX_REASONING_EFFORT),
        )
    base_url = (
        codex_vision_proxy_base_url(
            profile,
            upstream_base_url=upstream_base_url,
            on_demand=True,
        )
        if enabled
        else str(upstream_base_url or profile.get("baseUrl") or DEFAULT_CODEX_BASE_URL)
    )
    _replace_toml_key_in_section(
        config_path,
        "model_providers.apicodex",
        "base_url",
        toml_basic_string(base_url),
    )
    _replace_toml_key_in_section(
        config_path,
        "features",
        "enable_request_compression",
        "false" if enabled else None,
    )
    _update_toml_string_array_key_in_section(
        config_path,
        "features.code_mode",
        "direct_only_tool_namespaces",
        "mcp__apicodex_vision__",
        enabled=False,
    )
    _update_toml_string_array_key_in_section(
        config_path,
        "features.code_mode",
        "direct_only_tool_namespaces",
        CODEX_VISION_TOOL_NAMESPACE,
        enabled=enabled,
    )
    profile_id = str(profile.get("id") or profile.get("name") or "profile")
    if enabled:
        args = [
            str(Path(__file__).resolve()),
            "codex",
            "--vision-mcp",
            "--api-profile",
            profile_id,
        ]
        _replace_toml_section(
            config_path,
            "mcp_servers.apicodex_vision",
            [
                f"command = {toml_basic_string(sys.executable)}",
                "args = [" + ", ".join(toml_basic_string(value) for value in args) + "]",
                'env = { PYTHONIOENCODING = "utf-8", PYTHONUTF8 = "1" }',
                "enabled = true",
                "required = true",
                'enabled_tools = ["inspect_images"]',
                'default_tools_approval_mode = "auto"',
                "startup_timeout_sec = 10",
                "tool_timeout_sec = 60",
            ],
        )
    else:
        _replace_toml_section(config_path, "mcp_servers.apicodex_vision", None)

    catalog_path = home / "models.json"
    if catalog_path.is_file():
        payload = read_json(catalog_path, {})
        if not isinstance(payload, dict) or not isinstance(payload.get("models"), list):
            raise ValueError(f"invalid model catalog: {catalog_path}")
        changed = False
        modalities = ["text", "image"] if enabled else ["text"]
        for item in payload["models"]:
            if isinstance(item, dict) and item.get("input_modalities") != modalities:
                item["input_modalities"] = modalities
                changed = True
        if changed:
            install_codex_model_catalog(home, payload)


def validate_gemini_vision(api_key: str, model: str) -> None:
    description = request_gemini_vision(
        api_key=api_key,
        model=model,
        user_prompt="Return the single word OK if this one-pixel image is readable.",
        images=[VisionImage("image/png", VISION_TEST_IMAGE)],
    )
    if not description.strip():
        raise ValueError("Gemini vision validation returned an empty response")


def codex_vision_worker_is_healthy(
    profile: dict[str, Any],
    control_token: str,
) -> bool:
    vision = codex_vision_config(profile)
    if vision is None:
        return False
    parsed = urlparse(codex_vision_proxy_base_url(profile))
    request = Request(
        f"{parsed.scheme}://{parsed.netloc}/__apicodex_vision__/health",
        headers={"X-ApiCodex-Vision-Control": control_token},
    )
    try:
        with urlopen(request, timeout=1) as response:
            raw = response.read(64 * 1024 + 1)
        if len(raw) > 64 * 1024:
            return False
        payload = json.loads(raw.decode("utf-8-sig"))
    except (HTTPError, URLError, OSError, UnicodeError, json.JSONDecodeError):
        return False
    expected = str(profile.get("id") or profile.get("name") or "profile")
    return payload.get("status") == "ok" and payload.get("profile") == expected


def ensure_codex_vision_worker(profile: dict[str, Any]) -> bool:
    vision = codex_vision_config(profile)
    if vision is None:
        return True
    credential_id = str(
        vision.get("controlCredentialId")
        or codex_vision_control_credential_id(profile)
    )
    try:
        control_token = clean_hidden_prefix(SECRET_STORE.get(credential_id))
    except (KeyError, SecureStoreError):
        print(
            f"Error: profile '{profile.get('name')}' has no vision worker control token.",
            file=sys.stderr,
        )
        return False
    if codex_vision_worker_is_healthy(profile, control_token):
        return True

    profile_name = str(profile.get("id") or profile.get("name") or "")
    if not profile_name:
        return False
    code = start_detached_process(
        sys.executable,
        [
            str(Path(__file__).resolve()),
            "codex",
            "--vision-worker",
            "--api-profile",
            profile_name,
        ],
        env_remove=CODEX_DESKTOP_ENV_REMOVE
        + ("APICODEX_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY"),
    )
    if code != 0:
        return False
    for _ in range(40):
        time.sleep(0.25)
        if codex_vision_worker_is_healthy(profile, control_token):
            return True
    print(
        f"Error: vision worker for '{profile.get('name')}' did not become ready.",
        file=sys.stderr,
    )
    return False


def preserve_codex_tps_capture(profile: dict[str, Any]) -> bool:
    """Retire a legacy TPS override using the registered API/vision route."""
    try:
        home = codex_profile_home(profile).resolve()
        config_path = home / "config.toml"
        raw = config_path.read_text(encoding="utf-8-sig")
        if not raw.startswith("# CODEX TPS PROFILES AUDIT "):
            return True
        marker = re.match(
            r'\A# CODEX TPS PROFILES AUDIT ([a-f0-9]{32})\r?\n# CODEX TPS STATE ([^\r\n]+)\r?\n', raw
        )
        if marker is None:
            raise ValueError
        upstream = codex_vision_proxy_base_url(profile, on_demand=True)
        in_provider = False
        values = []
        for line in raw.splitlines():
            stripped = line.strip()
            if stripped.startswith("["):
                in_provider = stripped == "[model_providers.apicodex]"
            elif in_provider and re.match(r"^base_url\s*=", stripped):
                values.append(ast.literal_eval(stripped.split("=", 1)[1].strip()))
        if len(values) != 1 or not isinstance(values[0], str):
            raise ValueError
        legacy_endpoint = None
        # A valid old journal helps distinguish a user-edited loopback URL.
        # Missing/corrupt journals never block cleanup or supply an upstream.
        try:
            locator = json.loads(marker.group(2))
            journal = Path(locator) if isinstance(locator, str) else None
            if (journal and journal.is_absolute() and not journal.is_symlink()
                    and journal.stat().st_size <= 2 * 1024 * 1024):
                saved = json.loads(journal.read_bytes())
                entries = saved.get('entries') if isinstance(saved, dict) else None
                if saved.get('schema_version') == 1 and saved.get('token') == marker.group(1) and isinstance(entries, list):
                    matches = [e for e in entries if isinstance(e, dict) and isinstance(e.get('home'), str)
                               and Path(e['home']).resolve() == home
                               and e.get('key_path') == ['model_providers', 'apicodex', 'base_url']]
                    if len(matches) == 1 and isinstance(matches[0].get('endpoint'), str):
                        candidate = matches[0]['endpoint']
                        if re.fullmatch(r'http://127\.0\.0\.1:[0-9]{1,5}/v1', candidate):
                            legacy_endpoint = candidate
        except (OSError, ValueError, UnicodeError, TypeError, AttributeError):
            pass
        if config_path.read_text(encoding="utf-8-sig") != raw:
            raise ValueError
        # TPS endpoints used this exact route shape. Keep user-edited direct URLs
        # and the vision runtime's own route; no TPS listener is ever contacted.
        if (re.fullmatch(r"http://127\.0\.0\.1:[0-9]{1,5}/v1", values[0])
                and (legacy_endpoint is None or values[0] == legacy_endpoint)):
            _replace_toml_key_in_section(config_path, "model_providers.apicodex", "base_url", toml_basic_string(upstream))
        updated = config_path.read_text(encoding="utf-8-sig")
        if not updated.startswith(marker.group(0)):
            raise ValueError
        write_text_atomic(config_path, updated[len(marker.group(0)):])
        print("Warning: removed legacy TPS capture override; using normal API routing.", file=sys.stderr)
        return True
    except (OSError, ValueError, UnicodeError, TypeError, SyntaxError):
        print("Error: legacy TPS override could not be restored; check the API config before launching.", file=sys.stderr)
        return False


def prepare_codex_vision_runtime(profile: dict[str, Any]) -> bool:
    if codex_vision_config(profile) is None:
        return preserve_codex_tps_capture(profile)
    try:
        configure_codex_vision_files(profile, enabled=True)
    except (OSError, UnicodeError, ValueError) as exc:
        print(
            f"Error: failed to prepare vision tools for '{profile.get('name')}': {exc}",
            file=sys.stderr,
        )
        return False
    if not ensure_codex_vision_worker(profile):
        return False
    return preserve_codex_tps_capture(profile)


def run_codex_vision_worker(requested: str) -> int:
    profiles = load_codex_profiles()
    profile = find_profile(profiles, requested)
    if not profile or not is_safe_api_profile_home(profile):
        return 1
    vision = codex_vision_config(profile)
    if vision is None:
        return 1
    try:
        upstream_key = get_codex_secret(profile)
        gemini_key = clean_hidden_prefix(
            SECRET_STORE.get(str(vision.get("credentialId") or GEMINI_VISION_CREDENTIAL_ID))
        )
        control_token = clean_hidden_prefix(
            SECRET_STORE.get(
                str(
                    vision.get("controlCredentialId")
                    or codex_vision_control_credential_id(profile)
                )
            )
        )
    except (KeyError, SecureStoreError):
        return 1

    profile_id = str(profile.get("id") or profile.get("name") or "profile")
    try:
        with vision_proxy(
            upstream_base_url=str(profile.get("baseUrl") or DEFAULT_CODEX_BASE_URL),
            upstream_api_key=upstream_key,
            gemini_api_key=gemini_key,
            gemini_model=str(vision.get("model") or DEFAULT_GEMINI_VISION_MODEL),
            control_token=control_token,
            profile_id=profile_id,
            observation_cache_path=(
                codex_profile_home(profile) / "vision-observations.json"
            ),
            port=int(vision["proxyPort"]),
        ):
            while True:
                time.sleep(5)
                data = read_json(CODEX_PROFILES_PATH, {"profiles": []})
                current = find_profile(data.get("profiles") or [], profile_id)
                current_vision = codex_vision_config(current or {})
                if (
                    current_vision is None
                    or int(current_vision["proxyPort"]) != int(vision["proxyPort"])
                ):
                    return 0
    except (OSError, VisionProxyError):
        return 1
    except KeyboardInterrupt:
        return 130


def run_codex_vision_mcp(requested: str) -> int:
    profiles = load_codex_profiles()
    profile = find_profile(profiles, requested)
    if not profile or not is_safe_api_profile_home(profile):
        return 1
    vision = codex_vision_config(profile)
    if vision is None:
        return 1
    credential_id = str(
        vision.get("controlCredentialId")
        or codex_vision_control_credential_id(profile)
    )
    try:
        control_token = clean_hidden_prefix(SECRET_STORE.get(credential_id))
    except (KeyError, SecureStoreError):
        return 1
    parsed = urlparse(codex_vision_proxy_base_url(profile))
    endpoint_origin = f"{parsed.scheme}://{parsed.netloc}"
    return run_vision_mcp(endpoint_origin, control_token)


def setup_codex_vision(profiles: list[dict[str, Any]], names: list[str]) -> int:
    if not names:
        print(
            "Error: usage: apicodex vision setup PROFILE [PROFILE ...]",
            file=sys.stderr,
        )
        return 1
    selected: list[dict[str, Any]] = []
    seen: set[str] = set()
    for name in names:
        profile = find_profile(profiles, name)
        if not profile:
            print(f"Error: Codex profile '{name}' was not found.", file=sys.stderr)
            return 1
        if profile.get("type", "api_key") != "api_key":
            print("Error: Gemini vision fallback is only available for API profiles.", file=sys.stderr)
            return 1
        if not is_safe_api_profile_home(profile):
            print(
                f"Error: refusing to configure vision outside ~/.codex-api: {name}",
                file=sys.stderr,
            )
            return 1
        identity = str(profile.get("id") or profile.get("name"))
        if identity not in seen:
            selected.append(profile)
            seen.add(identity)

    api_key = clean_hidden_prefix(getpass("Gemini API key: "))
    if not api_key:
        print("Error: Gemini API key cannot be empty.", file=sys.stderr)
        return 1
    try:
        validate_gemini_vision(api_key, DEFAULT_GEMINI_VISION_MODEL)
    except (ValueError, VisionProxyError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    missing = object()
    previous_visions = {
        id(profile): json.loads(json.dumps(profile["vision"]))
        if "vision" in profile
        else missing
        for profile in selected
    }
    file_snapshots: dict[Path, bytes | None] = {}
    for profile in selected:
        home = codex_profile_home(profile)
        for path in (home / "config.toml", home / "models.json"):
            file_snapshots[path] = path.read_bytes() if path.is_file() else None
    try:
        previous_gemini_key: str | None = SECRET_STORE.get(
            GEMINI_VISION_CREDENTIAL_ID
        )
    except KeyError:
        previous_gemini_key = None
    except SecureStoreError as exc:
        print(f"Error: failed to read the saved Gemini credential: {exc}", file=sys.stderr)
        return 1

    created_control_credentials: list[str] = []
    try:
        SECRET_STORE.set(GEMINI_VISION_CREDENTIAL_ID, api_key)
        for profile in selected:
            profile_id = str(profile.get("id") or profile.get("name") or "profile")
            existing = codex_vision_config(profile)
            port = (
                int(existing["proxyPort"])
                if existing is not None
                else choose_codex_vision_port(profile_id, profiles)
            )
            control_credential_id = codex_vision_control_credential_id(profile)
            try:
                SECRET_STORE.get(control_credential_id)
            except KeyError:
                SECRET_STORE.set(control_credential_id, secrets.token_urlsafe(32))
                created_control_credentials.append(control_credential_id)
            profile["vision"] = {
                "enabled": True,
                "provider": "gemini",
                "model": DEFAULT_GEMINI_VISION_MODEL,
                "credentialId": GEMINI_VISION_CREDENTIAL_ID,
                "controlCredentialId": control_credential_id,
                "proxyPort": port,
            }
            configure_codex_vision_files(profile, enabled=True)
        save_codex_profiles(profiles)
    except (OSError, UnicodeError, ValueError, SecureStoreError) as exc:
        for profile in selected:
            previous = previous_visions[id(profile)]
            if previous is missing:
                profile.pop("vision", None)
            else:
                profile["vision"] = previous
        for path, content in file_snapshots.items():
            try:
                if content is None:
                    path.unlink(missing_ok=True)
                else:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(content)
            except OSError as restore_exc:
                print(
                    f"Warning: failed to restore {path}: {restore_exc}",
                    file=sys.stderr,
                )
        if previous_gemini_key is None:
            SECRET_STORE.clear(GEMINI_VISION_CREDENTIAL_ID)
        else:
            SECRET_STORE.set(GEMINI_VISION_CREDENTIAL_ID, previous_gemini_key)
        for credential_id in created_control_credentials:
            SECRET_STORE.clear(credential_id)
        print(f"Error: failed to configure vision fallback: {exc}", file=sys.stderr)
        return 1

    ready = True
    for profile in selected:
        profile_ready = ensure_codex_vision_worker(profile)
        ready = profile_ready and ready
        if profile_ready:
            print(
                f"Enabled Gemini vision fallback for '{profile.get('name')}' "
                f"with {DEFAULT_GEMINI_VISION_MODEL}."
            )
    return 0 if ready else 1


def disable_codex_vision(profiles: list[dict[str, Any]], names: list[str]) -> int:
    if not names:
        print(
            "Error: usage: apicodex vision disable PROFILE [PROFILE ...]",
            file=sys.stderr,
        )
        return 1
    selected: list[dict[str, Any]] = []
    for name in names:
        profile = find_profile(profiles, name)
        if not profile:
            print(f"Error: Codex profile '{name}' was not found.", file=sys.stderr)
            return 1
        selected.append(profile)
    for profile in selected:
        vision = codex_vision_config(profile)
        if vision is None:
            continue
        configure_codex_vision_files(profile, enabled=False)
        credential_id = str(
            vision.get("controlCredentialId")
            or codex_vision_control_credential_id(profile)
        )
        SECRET_STORE.clear(credential_id)
        profile.pop("vision", None)
        print(f"Disabled vision fallback for '{profile.get('name')}'.")
    save_codex_profiles(profiles)
    if not any(codex_vision_config(profile) for profile in profiles):
        SECRET_STORE.clear(GEMINI_VISION_CREDENTIAL_ID)
    return 0


def show_codex_vision_status(profiles: list[dict[str, Any]]) -> int:
    configured = 0
    for profile in profiles:
        vision = codex_vision_config(profile)
        if vision is None:
            continue
        configured += 1
        print(
            f"{profile.get('name')}: {vision.get('provider')} / "
            f"{vision.get('model')} on 127.0.0.1:{vision.get('proxyPort')}"
        )
    if not configured:
        print("No Codex API profiles have a vision fallback configured.")
    return 0


def codex_vision_main(args: list[str]) -> int:
    if not args or args[0] in {"-h", "--help"}:
        print(
            "Usage:\n"
            "  apicodex vision setup PROFILE [PROFILE ...]\n"
            "  apicodex vision status\n"
            "  apicodex vision disable PROFILE [PROFILE ...]"
        )
        return 0 if args else 1
    command = args[0]
    profiles = load_codex_profiles()
    if command == "setup":
        return setup_codex_vision(profiles, args[1:])
    if command == "status" and len(args) == 1:
        return show_codex_vision_status(profiles)
    if command == "disable":
        return disable_codex_vision(profiles, args[1:])
    print(f"Error: unknown vision command: {command}", file=sys.stderr)
    return 1


def fetch_codex_provider_models(
    base_url: str, api_key: str, *, timeout: float = 20,
    retry_timeouts: bool = False,
    retry_ssl_eof: bool = False,
) -> list[str]:
    parsed = urlparse(base_url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("API base URL must be an absolute HTTP or HTTPS URL")
    request = Request(
        base_url.rstrip("/") + "/models",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Accept": "application/json",
            # Some provider firewalls reject urllib's default User-Agent.
            "User-Agent": "apicodex/1.0",
        },
    )
    attempts = 2 if retry_timeouts or retry_ssl_eof else 1
    for attempt in range(attempts):
        try:
            with urlopen(request, timeout=timeout) as response:
                raw = response.read(4 * 1024 * 1024 + 1)
            break
        except HTTPError as exc:
            raise ValueError(f"model discovery returned HTTP {exc.code}") from exc
        except (URLError, OSError) as exc:
            reason = exc.reason if isinstance(exc, URLError) else exc
            if isinstance(reason, TimeoutError):
                if retry_timeouts and attempt + 1 < attempts:
                    print("Model discovery timed out; retrying once with the same API key...", file=sys.stderr)
                    continue
                raise ValueError(
                    f"model discovery timed out after {attempt + 1} attempt(s) "
                    f"(socket timeout: {timeout:g}s)"
                ) from exc
            if isinstance(reason, ssl.SSLEOFError):
                if retry_ssl_eof and attempt + 1 < attempts:
                    print(
                        "Model discovery TLS connection closed unexpectedly; "
                        "retrying once with the same API key...",
                        file=sys.stderr,
                    )
                    continue
                raise ValueError(
                    "model discovery TLS connection closed unexpectedly "
                    f"after {attempt + 1} attempt(s)"
                ) from exc
            raise ValueError(f"model discovery failed: {reason}") from exc
    if len(raw) > 4 * 1024 * 1024:
        raise ValueError("model discovery response exceeded 4 MiB")
    try:
        payload = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("model discovery returned invalid JSON") from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
        raise ValueError("model discovery response must contain a 'data' list")
    models: list[str] = []
    seen: set[str] = set()
    for item in payload["data"]:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str):
            continue
        model_id = clean_hidden_prefix(item["id"])
        if (
            not model_id
            or len(model_id) > 512
            or any(ord(char) < 32 for char in model_id)
            or model_id.casefold() in seen
        ):
            continue
        seen.add(model_id.casefold())
        models.append(model_id)
    if not models:
        raise ValueError("model discovery returned no usable model IDs")
    return models


def is_codex_text_model(model: str) -> bool:
    normalized = model.casefold()
    non_agent_markers = (
        "embedding",
        "rerank",
        "whisper",
        "text-to-speech",
        "dall-e",
        "gpt-image",
        "flux",
        "sora",
    )
    return not any(marker in normalized for marker in non_agent_markers)


def build_codex_provider_catalog(
    models: list[str],
    default_model: str,
) -> dict[str, Any]:
    reasoning_markers = (
        "deepseek",
        "think",
        "reason",
        "glm-5",
        "kimi",
        "minimax",
        "qwen",
        "gpt-oss",
    )
    openai_reasoning_markers = (
        "codex",
        "gpt-5",
        "gpt-6",
        "o1",
        "o3",
        "o4",
    )
    selected = next(
        (model for model in models if model.casefold() == default_model.casefold()),
        None,
    )
    if selected is None:
        raise ValueError(f"default model '{default_model}' was not discovered")
    ordered_models = [selected, *(model for model in models if model != selected)]
    catalog: list[dict[str, Any]] = []
    for priority, model in enumerate(ordered_models, start=1):
        normalized_model = model.casefold()
        is_openai_reasoning_model = any(
            marker in normalized_model for marker in openai_reasoning_markers
        )
        supports_reasoning = is_openai_reasoning_model or any(
            marker in normalized_model for marker in reasoning_markers
        )
        if is_openai_reasoning_model:
            reasoning_levels = [
                {
                    "effort": effort,
                    "description": description,
                }
                for effort, description in (
                    ("low", "Fast responses with lighter reasoning"),
                    ("medium", "Balances speed and reasoning depth"),
                    ("high", "Greater reasoning depth for complex tasks"),
                    ("xhigh", "Extra high reasoning depth for complex tasks"),
                )
            ]
        elif supports_reasoning:
            reasoning_levels = [
                {
                    "effort": "high",
                    "description": "Use the provider's high reasoning mode",
                }
            ]
        else:
            reasoning_levels = []
        catalog.append(
            {
                "slug": model,
                "display_name": model,
                "description": "Imported from the configured OpenAI-compatible provider.",
                "default_reasoning_level": "high" if supports_reasoning else None,
                "supported_reasoning_levels": reasoning_levels,
                "shell_type": "shell_command",
                "visibility": "list",
                "supported_in_api": True,
                "priority": priority,
                "availability_nux": None,
                "upgrade": None,
                "base_instructions": (
                    "You are Codex, a coding agent. You and the user share a workspace. "
                    "Work carefully, use the available tools when appropriate, and complete "
                    "the user's software task with clear verification."
                ),
                "supports_reasoning_summary_parameter": supports_reasoning,
                "default_reasoning_summary": "none",
                "support_verbosity": False,
                "default_verbosity": None,
                "apply_patch_tool_type": "freeform",
                "truncation_policy": {"mode": "tokens", "limit": 10000},
                "supports_parallel_tool_calls": True,
                "context_window": 128000,
                "max_context_window": 128000,
                "effective_context_window_percent": 95,
                "experimental_supported_tools": [],
                "input_modalities": ["text"],
                "supports_search_tool": False,
            }
        )
    return {"models": catalog}


CODEX_MODEL_REFRESH_INTERVAL = 6 * 60 * 60


@contextmanager
def codex_model_refresh_lock(home: Path) -> Iterator[None]:
    """Nonblocking OS lock, released even when a refresh process exits."""
    path = home / ".models-refresh.lock"
    if path.resolve() != path.absolute():
        raise ValueError("linked model refresh lock")
    with path.open("a+b") as handle:
        if os.name == "nt":
            import msvcrt

            if handle.tell() == 0:
                handle.write(b"0")
                handle.flush()
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            yield
        finally:
            with suppress(OSError):
                if os.name == "nt":
                    handle.seek(0)
                    msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def refresh_codex_models(
    profile: dict[str, Any], *, force: bool = False, dry_run: bool = False,
) -> dict[str, Any]:
    """Add discovered models to a profile-local override, preserving existing entries.

    Never rewrite config.toml or change the selected model. Profiles using the
    built-in catalog or an external override keep that source. A successful
    catalog hash is cached separately; failed attempts are not cached.
    """
    result: dict[str, Any] = {"status": "skipped", "added": 0}
    if profile.get("type", "api_key") != "api_key":
        return {**result, "reason": "ChatGPT uses the official account model catalog"}
    if not force and os.environ.get("APICODEX_AUTO_REFRESH_MODELS", "").lower() in {
        "0", "false", "off",
    }:
        return {**result, "reason": "automatic refresh disabled"}
    stack = ExitStack()
    try:
        if not is_safe_api_profile_home(profile):
            raise ValueError("unsafe profile path")
        home = codex_profile_home(profile)
        config_path = home / "config.toml"
        catalog_path = home / "models.json"
        state_path = home / "models-refresh.json"
        # Do not read or write through links, including a linked catalog file.
        for path in (config_path, catalog_path, state_path):
            if path.resolve() != path.absolute():
                raise ValueError("linked model refresh file")
        if not config_path.is_file():
            return {**result, "reason": "no local model catalog override"}
        config_bytes = config_path.read_bytes()
        top_level = re.split(r"(?m)^\s*\[", config_bytes.decode("utf-8-sig"), maxsplit=1)[0]
        matches = re.findall(r"(?m)^\s*model_catalog_json\s*=\s*(.+)$", top_level)
        if not matches:
            return {**result, "reason": "using the built-in model catalog"}
        if len(matches) != 1:
            raise ValueError("ambiguous model catalog override")
        # Generated configs use a single quoted string. Refuse unsupported forms
        # rather than guess a custom TOML expression or change its source.
        source = ast.literal_eval(matches[0])
        if not isinstance(source, str):
            raise ValueError("invalid model catalog override")
        source_path = Path(source).expanduser()
        if not source_path.is_absolute():
            source_path = home / source_path
        if source_path.resolve() != catalog_path.resolve():
            return {**result, "reason": "external model catalog preserved"}
        original = catalog_path.read_bytes()
        payload = json.loads(original.decode("utf-8-sig"))
        if not isinstance(payload, dict) or not isinstance(payload.get("models"), list):
            raise ValueError("invalid model catalog")
        existing = payload["models"]
        if not existing or any(
            not isinstance(item, dict) or not isinstance(item.get("slug"), str)
            or not item["slug"] for item in existing
        ):
            raise ValueError("invalid model catalog entries")
        known = {item["slug"].casefold() for item in existing}
        if len(known) != len(existing):
            raise ValueError("duplicate model catalog entries")
        base_url = str(profile.get("baseUrl") or DEFAULT_CODEX_BASE_URL)
        source_identity = base_url
        if profile.get('apiKeys'):
            source_identity += '\0' + str(profile.get('credentialId') or codex_credential_id(profile))
        source_hash = hashlib.sha256(source_identity.encode("utf-8")).hexdigest()
        catalog_hash = hashlib.sha256(original).hexdigest()
        if not force and not dry_run and state_path.is_file():
            try:
                state = json.loads(state_path.read_text(encoding="utf-8"))
                age = time.time() - float(state.get("checkedAt", 0))
                if (state.get("sourceSha256") == source_hash
                        and state.get("catalogSha256") == catalog_hash
                        and 0 <= age < CODEX_MODEL_REFRESH_INTERVAL):
                    return {**result, "reason": "model catalog checked within 6 hours"}
            except (ValueError, TypeError, AttributeError):
                pass  # Corrupt cache metadata must not prevent a fresh check.
        if not dry_run:
            stack.enter_context(codex_model_refresh_lock(home))
        api_key = get_codex_secret(profile)
        discovered = fetch_codex_provider_models(base_url, api_key, timeout=5)
        compatible = [item for item in discovered if is_codex_text_model(item)]
        if not compatible:
            raise ValueError("no compatible models discovered")
        added = [item for item in compatible if item.casefold() not in known]
        if added:
            generated = merge_codex_builtin_model_metadata(
                build_codex_provider_catalog(added, added[0]),
                fetch_codex_builtin_model_catalog(profile, timeout=5),
            )["models"]
            priority = max(
                (item.get("priority", 0) for item in existing
                 if isinstance(item.get("priority", 0), int)), default=0,
            )
            for index, item in enumerate(generated, start=1):
                item["priority"] = priority + index
                if codex_vision_config(profile) is not None:
                    item["input_modalities"] = ["text", "image"]
            payload = {**payload, "models": [*existing, *generated]}
        result = {"status": "preview" if dry_run else "unchanged", "added": len(added)}
        if dry_run:
            return result
        # Recheck after network/probe latency so a concurrent manual edit wins.
        if (config_path.read_bytes() != config_bytes
                or catalog_path.read_bytes() != original):
            raise ValueError("model configuration changed during refresh")
        if added:
            backup_path = home / (
                f"models.json.backup-{datetime.now().strftime('%Y%m%d-%H%M%S')}-"
                f"{secrets.token_hex(4)}"
            )
            with backup_path.open("xb") as backup:
                backup.write(original)
            if backup_path.read_bytes() != original:
                raise OSError("model catalog backup verification failed")
            install_codex_model_catalog(home, payload)
            result["status"] = "updated"
        current = catalog_path.read_bytes()
        expected = payload if added else json.loads(original.decode("utf-8-sig"))
        if json.loads(current.decode("utf-8-sig")) != expected:
            raise OSError("model catalog readback failed")
        try:
            write_json_atomic(state_path, {
                "schemaVersion": 1, "checkedAt": time.time(),
                "sourceSha256": source_hash,
                "catalogSha256": hashlib.sha256(current).hexdigest(),
            })
        except OSError:
            result["warning"] = "refresh cache could not be saved; next launch will retry"
        return result
    except (OSError, ValueError, SyntaxError, KeyError, RuntimeError, SecureStoreError) as exc:
        # Do not print upstream bodies, keys, URLs, or JSON parser excerpts.
        http_status = re.search(r"model discovery returned HTTP (\d{3})", str(exc))
        safe_reasons = {
            "model discovery returned invalid JSON",
            "model discovery returned no usable model IDs",
            "model discovery response must contain a 'data' list",
            "model discovery response exceeded 4 MiB",
            "no compatible models discovered",
            "model configuration changed during refresh",
            "invalid model catalog", "invalid model catalog entries",
            "duplicate model catalog entries", "unsafe profile path",
        }
        reason = str(exc) if str(exc) in safe_reasons else type(exc).__name__
        if http_status:
            reason = f"HTTP {http_status[1]}"
        return {"status": "failed", "added": 0, "reason": reason}
    finally:
        stack.close()


def auto_refresh_codex_models(profile: dict[str, Any]) -> None:
    if not profile_archive.codex_view(CODEX_PROFILES_PATH, [profile]):
        return
    result = refresh_codex_models(profile)
    if result["status"] == "updated":
        print(f"Model catalog refreshed: added {result['added']} model(s); default unchanged.", file=sys.stderr)
    elif result["status"] == "failed":
        print(f"Warning: model refresh failed ({result['reason']}); continuing with the existing catalog.", file=sys.stderr)
    if result.get("warning"):
        print(f"Warning: {result['warning']}.", file=sys.stderr)


def codex_models_main(args: list[str]) -> int:
    usage = "Usage: apicodex models refresh [--api-profile NAME | --all] [--dry-run]"
    if args in ([], ["--help"], ["refresh", "--help"]):
        print(usage)
        return 0
    requested = None
    all_profiles = dry_run = False
    if args[0] != "refresh":
        print(usage, file=sys.stderr)
        return 1
    index = 1
    while index < len(args):
        arg = args[index]
        if arg == "--api-profile" and index + 1 < len(args) and requested is None:
            index += 1
            requested = args[index]
        elif arg == "--all" and not all_profiles:
            all_profiles = True
        elif arg == "--dry-run" and not dry_run:
            dry_run = True
        else:
            print(usage, file=sys.stderr)
            return 1
        index += 1
    if all_profiles and requested:
        print(usage, file=sys.stderr)
        return 1
    # Read metadata without credential migration, especially for --dry-run.
    try:
        metadata = json.loads(CODEX_PROFILES_PATH.read_text(encoding="utf-8-sig"))
        profiles = metadata["profiles"]
        if not isinstance(profiles, list) or any(not isinstance(p, dict) for p in profiles):
            raise ValueError("invalid profiles")
    except (OSError, ValueError, KeyError, TypeError):
        print("Error: could not read Codex profile metadata.", file=sys.stderr)
        return 1
    if all_profiles:
        selected_profiles = [
            p for p in profile_archive.codex_view(CODEX_PROFILES_PATH, profiles)
            if p.get("type", "api_key") == "api_key"
        ]
    else:
        selected = select_codex_profile(profiles, requested)
        if not selected:
            return 1
        selected_profiles = [selected]
    code = 0
    for profile in selected_profiles:
        result = refresh_codex_models(profile, force=True, dry_run=dry_run)
        label = profile.get("name") or profile.get("id") or "profile"
        detail = result.get("reason") or f"{result['added']} new model(s); default unchanged"
        print(f"{label}: {result['status']} ({detail})")
        if result.get("warning"):
            print(f"Warning: {result['warning']}.", file=sys.stderr)
        code = max(code, int(result["status"] == "failed"))
    return code


def choose_codex_provider_model(models: list[str], default: str | None = None) -> str:
    print("Available Codex-compatible models")
    for index, model in enumerate(models, start=1):
        suffix = " (current)" if default and model.casefold() == default.casefold() else ""
        print(f"[{index}] {model}{suffix}")
    prompt = "Choose default model number or name"
    if default and any(model.casefold() == default.casefold() for model in models):
        prompt += f" [{default}]"
    choice = input(prompt + ": ").strip()
    if not choice and default:
        for model in models:
            if model.casefold() == default.casefold():
                return model
    if choice.isdigit() and 1 <= int(choice) <= len(models):
        return models[int(choice) - 1]
    for model in models:
        if model.casefold() == choice.casefold():
            return model
    raise ValueError(f"model selection '{choice}' was not found")


def ensure_codex_keyring_store(home: Path, *, store: str = CODEX_AUTH_STORE) -> None:
    config_path = home / "config.toml"
    raw = config_path.read_text(encoding="utf-8-sig")
    newline = "\r\n" if "\r\n" in raw else "\n"
    lines = raw.splitlines(keepends=True)
    first_table_index = next(
        (
            index
            for index, line in enumerate(lines)
            if line.strip().startswith("[") and line.strip().endswith("]")
        ),
        len(lines),
    )
    key_indices = [
        index
        for index, line in enumerate(lines[:first_table_index])
        if re.match(r"^\s*cli_auth_credentials_store\s*=", line)
    ]
    replacement = f'cli_auth_credentials_store = "{store}"{newline}'
    if key_indices:
        lines[key_indices[0]] = replacement
        for index in reversed(key_indices[1:]):
            del lines[index]
    else:
        lines.insert(first_table_index, replacement)
    updated = "".join(lines)
    if updated != raw:
        if sys.platform == "darwin" and store == "ephemeral":
            backup = home / "config.before-macos-cli.toml"
            try:
                with backup.open("x", encoding="utf-8") as handle:
                    handle.write(raw)
            except FileExistsError:
                pass
        write_text_atomic(config_path, updated)


def resolve_codex_api_key(
    profile: dict[str, Any], profiles: list[dict[str, Any]]
) -> str | None:
    """Ask for a missing key; never replace a credential after a storage error."""
    if 'apiKeys' in profile:
        from codex_api_keys import choose_for_launch
        if not choose_for_launch(profile, profiles, sys.modules[__name__]):
            return None
    try:
        return get_codex_secret(profile)
    except SecureStoreError as exc:
        print(
            f"Error: could not read the saved API key for '{profile.get('name')}': {exc}. "
            "The credential was retained; resolve the credential-store error and retry.",
            file=sys.stderr,
        )
        return None
    except KeyError:
        if 'apiKeys' in profile:
            print('Error: the selected saved API key is missing; no other key was used or replaced.', file=sys.stderr)
            return None
        print(f"Profile '{profile.get('name')}' has no saved API key yet.")
    api_key = clean_hidden_prefix(getpass("API key: "))
    if not api_key.strip():
        print("Error: API key cannot be empty.", file=sys.stderr)
        return None
    credential_id = codex_credential_id(profile)
    try:
        SECRET_STORE.set(credential_id, api_key)
    except SecureStoreError as exc:
        print(f"Error: failed to save the API key: {exc}.", file=sys.stderr)
        return None
    profile["credentialId"] = credential_id
    save_codex_profiles(profiles)
    return api_key


def ensure_codex_desktop_coding_mode(home: Path) -> None:
    config_path = home / "config.toml"
    raw = config_path.read_text(encoding="utf-8-sig")
    newline = "\r\n" if "\r\n" in raw else "\n"
    lines = raw.splitlines(keepends=True)
    desktop_header_index: int | None = None
    detail_index: int | None = None
    in_desktop = False

    for index, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            in_desktop = stripped == "[desktop]"
            if in_desktop:
                desktop_header_index = index
            continue
        if in_desktop and re.match(r"^conversationDetailMode\s*=", stripped):
            detail_index = index
            break

    if detail_index is not None:
        if codex_defaults.enabled(sys.modules[__name__]):
            return
        current = lines[detail_index]
        replacement = f'conversationDetailMode = "STEPS_COMMANDS"{newline}'
        if current != replacement:
            lines[detail_index] = replacement
    elif desktop_header_index is not None:
        lines.insert(
            desktop_header_index + 1,
            f'conversationDetailMode = "STEPS_COMMANDS"{newline}',
        )
    else:
        suffix = "" if not raw or raw.endswith(("\n", "\r")) else newline
        lines.append(
            f'{suffix}[desktop]{newline}'
            f'conversationDetailMode = "STEPS_COMMANDS"{newline}'
        )

    updated = "".join(lines)
    if updated != raw:
        config_path.write_text(updated, encoding="utf-8")


def prepare_codex_desktop_profile(home: Path, profile: dict[str, Any]) -> None:
    # Older versions wrote a marker here, but official Codex sends that field
    # as a real bearer token instead of falling back to the provider env key.
    auth_path = home / "auth.json"
    if auth_path.exists():
        auth_path.unlink()
    ensure_codex_keyring_store(home)
    ensure_codex_desktop_coding_mode(home)


def codex_auth_decryption_failed(home: Path, codex_exe: str) -> bool:
    """Return true only when Codex explicitly reports an unreadable secrets file."""
    probe_env = os.environ.copy()
    for key in CODEX_DESKTOP_ENV_REMOVE + (
        "APICODEX_API_KEY",
        "CODEX_ACCESS_TOKEN",
    ):
        probe_env.pop(key, None)
    probe_env["CODEX_HOME"] = str(home)
    try:
        completed = subprocess.run(
            [codex_exe, "login", "status"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=probe_env,
            timeout=20,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False
    output = f"{completed.stdout}\n{completed.stderr}".casefold()
    return "failed to decrypt secrets file" in output


def archive_unreadable_codex_auth(home: Path) -> Path | None:
    """Move an unreadable encrypted auth cache aside without deleting it."""
    source = home / "secrets" / "codex_auth.age"
    if not source.is_file():
        return None
    timestamp = datetime.now().astimezone().strftime("%Y%m%d-%H%M%S")
    target = source.with_name(f"codex_auth.age.unreadable-{timestamp}.bak")
    counter = 1
    while target.exists():
        target = source.with_name(
            f"codex_auth.age.unreadable-{timestamp}-{counter}.bak"
        )
        counter += 1
    source.replace(target)
    return target


def ensure_codex_keyring_auth(
    home: Path,
    api_key: str,
    profile: dict[str, Any] | None = None,
) -> bool:
    """Sync one API profile's key into the selected Codex CLI keyring."""
    if os.name != "nt" and sys.platform != "darwin":
        print("Error: Codex keyring authentication requires Windows or macOS.", file=sys.stderr)
        return False
    prepare_codex_desktop_profile(home, {})
    codex_exe = find_codex_cli_executable(profile)
    if not codex_exe:
        print("Error: Codex CLI was not found.", file=sys.stderr)
        return False
    if codex_auth_decryption_failed(home, codex_exe):
        try:
            archived = archive_unreadable_codex_auth(home)
        except OSError as exc:
            print(
                f"Error: failed to archive unreadable Codex auth for {home}: {exc}",
                file=sys.stderr,
            )
            return False
        if archived is not None:
            print(f"Archived unreadable Codex auth cache to {archived}")
    code = run_command(
        codex_exe,
        ["login", "--with-api-key"],
        env={"CODEX_HOME": str(home)},
        input_text=clean_hidden_prefix(api_key) + "\n",
        env_remove=CODEX_DESKTOP_ENV_REMOVE + (
            "APICODEX_API_KEY",
            "CODEX_ACCESS_TOKEN",
        ),
    )
    if code != 0:
        print(
            f"Error: failed to store the API key in Codex keyring for {home}.",
            file=sys.stderr,
        )
        return False
    # Do not retain a plaintext fallback if an older Codex build created one.
    auth_path = home / "auth.json"
    if auth_path.exists():
        auth_path.unlink()
    return True


def add_current_project_trust(home: Path) -> None:
    from codex_account_resources import config_parts
    from codex_shared_config import _split_toml_dotted_key

    cwd = str(Path.cwd())
    config_path = home / "config.toml"
    if not config_path.exists():
        return
    header = f"[projects.{toml_basic_string(cwd)}]"
    raw = config_path.read_text(encoding="utf-8-sig")
    # Official clients also write literal (single-quoted) path keys. Compare
    # decoded table keys so equivalent spellings never produce duplicate TOML.
    for root, block in config_parts(raw):
        if root != 'projects':
            continue
        match = re.fullmatch(r'\s*\[(?!\[)(.*?)\]\s*(?:#.*)?', block.splitlines()[0])
        if match and _split_toml_dotted_key(match[1]) == ('projects', cwd):
            return
    with config_path.open("a", encoding="utf-8") as handle:
        handle.write(f'\n{header}\ntrust_level = "trusted"\n')


def find_profile(profiles: list[dict[str, Any]], name: str | None) -> dict[str, Any] | None:
    if not name:
        return None
    for profile in profiles:
        if profile.get("id", "").lower() == name.lower() or profile.get("name", "").lower() == name.lower():
            return profile
    aliases = [p for p in profiles if p.get("type") == "chatgpt" and any(
        isinstance(alias, str) and alias.casefold() == name.casefold() for alias in p.get("aliases", []))]
    if len(aliases) == 1:
        return aliases[0]
    return None


def show_codex_profiles(profiles: list[dict[str, Any]]) -> None:
    if not profiles:
        print("No Codex API profiles saved. Use 'apicodex --api-add' to add one.")
        return
    for index, profile in enumerate(profiles, 1):
        print(
            f"[{index}] {profile.get('name')}  {profile.get('type', 'api_key')}  {profile.get('baseUrl') or 'ChatGPT'}  "
            f"cli={'custom' if profile.get('useCustomCodexCli') else 'official'}  "
            f"lastUsed={profile.get('lastUsedAt') or '-'}"
            f"{' [archived]' if profile.get('archivedAt') else ''}"
        )


def codex_profile_metadata(profile: dict[str, Any]) -> dict[str, Any]:
    from codex_api_storage import surface_home
    if not is_safe_api_profile_home(profile):
        raise ValueError(
            f"refusing to expose an unsafe Codex profile home: {profile.get('home')}"
        )
    profile_id = slugify(str(profile.get("id") or profile.get("name") or "profile"))
    return {
        "id": str(profile.get("id") or profile_id),
        "instanceId": dream_skin_instance_id(profile),
        "name": str(profile.get("name") or profile_id),
        "type": profile.get("type", "api_key"),
        "baseUrl": str(profile.get("baseUrl") or ""),
        "profileHome": str(codex_profile_home(profile).resolve()),
        "desktopData": str(surface_home(CODEX_HOME, profile, "desktop", CODEX_DESKTOP_DATA_ROOT, profile_id).resolve()),
        "useCustomCodexCli": bool(profile.get("useCustomCodexCli", False)),
        "createdAt": profile.get("createdAt"),
        "lastUsedAt": profile.get("lastUsedAt"),
        **({"archivedAt": profile["archivedAt"]} if profile.get("archivedAt") else {}),
    }


def show_codex_profiles_json(profiles: list[dict[str, Any]]) -> bool:
    try:
        metadata = [codex_profile_metadata(profile) for profile in profiles]
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return False
    payload = {"schemaVersion": 1, "profiles": metadata}
    print(json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    return True


def add_codex_profile(
    requested: str | None = None,
    *,
    name: str | None = None,
    base_url: str | None = None,
    model: str | None = None,
    reasoning_effort: str | None = None,
    model_catalog: Path | None = None,
) -> int:
    profiles = load_codex_profiles()
    print("Add or update a Codex API profile")
    selected = find_profile(profiles, requested) if requested else None
    if selected and selected.get("type", "api_key") != "api_key":
        print("Error: use 'apicodex account' to manage ChatGPT profiles.", file=sys.stderr)
        return 1
    if requested and not selected:
        print(f"Error: Codex profile '{requested}' was not found.", file=sys.stderr)
        return 1
    if selected and not is_safe_api_profile_home(selected):
        print(
            "Error: refusing to update a Codex profile outside ~/.codex-api.",
            file=sys.stderr,
        )
        return 1
    default_name = str(selected.get("name")) if selected else ""
    if name is None:
        prompt = f"Profile name [{default_name}]: " if default_name else "Profile name: "
        profile_name = input(prompt).strip() or default_name
        if not profile_name:
            profile_name = "default" if not profiles else ""
    else:
        profile_name = clean_hidden_prefix(name)
    if not profile_name:
        print("Error: profile name cannot be empty.", file=sys.stderr)
        return 1

    existing = selected or find_profile(profiles, profile_name)
    if existing and (existing.get("id") or existing.get("name")) in profile_archive.read(CODEX_PROFILES_PATH):
        print("Error: that profile is archived. Restore it before editing or use a new name.", file=sys.stderr)
        return 1
    if existing and existing.get("type", "api_key") != "api_key":
        print("Error: this name belongs to a ChatGPT profile; use 'apicodex account'.", file=sys.stderr)
        return 1
    conflict = find_profile(profiles, profile_name)
    if selected and conflict and conflict.get("id") != selected.get("id"):
        print(f"Error: profile name '{profile_name}' is already in use.", file=sys.stderr)
        return 1
    if existing and not is_safe_api_profile_home(existing):
        print(
            "Error: refusing to update a Codex profile outside ~/.codex-api.",
            file=sys.stderr,
        )
        return 1
    default_url = existing.get("baseUrl") if existing else DEFAULT_CODEX_BASE_URL
    if base_url is None:
        provider_url = clean_hidden_prefix(
            input(f"API base URL [{default_url}]: ") or default_url
        ).rstrip("/")
    else:
        provider_url = clean_hidden_prefix(base_url).rstrip("/")
    if not provider_url:
        print("Error: API base URL cannot be empty.", file=sys.stderr)
        return 1

    selected_model = clean_hidden_prefix(
        model or str((existing or {}).get("model") or DEFAULT_CODEX_MODEL)
    )
    selected_reasoning_effort = clean_hidden_prefix(
        reasoning_effort
        or str(
            (existing or {}).get("reasoningEffort")
            or DEFAULT_CODEX_REASONING_EFFORT
        )
    )
    if not selected_model:
        print("Error: model cannot be empty.", file=sys.stderr)
        return 1
    if not selected_reasoning_effort:
        print("Error: reasoning effort cannot be empty.", file=sys.stderr)
        return 1

    catalog_payload: dict[str, Any] | None = None
    if model_catalog is not None:
        try:
            catalog_payload = read_codex_model_catalog(
                Path(model_catalog).expanduser(), selected_model
            )
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1

    if existing:
        profile = existing
        home = codex_profile_home(profile)
    else:
        base_id = slugify(profile_name)
        profile_id = base_id
        n = 2
        while find_profile(profiles, profile_id):
            profile_id = f"{base_id}-{n}"
            n += 1
        home_rel = "." if not profiles and not (CODEX_HOME / "auth.json").exists() else str(Path("profiles") / profile_id)
        profile = {
            "id": profile_id,
            "name": profile_name,
            "baseUrl": provider_url,
            "home": home_rel,
            "createdAt": now_iso(),
            "lastUsedAt": None,
            "useCustomCodexCli": False,
        }
        home = codex_profile_home(profile)

    if not is_safe_api_profile_home(profile):
        print(
            "Error: refusing to create a Codex profile outside ~/.codex-api.",
            file=sys.stderr,
        )
        return 1

    api_key = getpass("API key: ")
    if not api_key.strip():
        print("Error: API key cannot be empty.", file=sys.stderr)
        return 1
    cleaned_api_key = clean_hidden_prefix(api_key)
    if model is None and model_catalog is None:
        print("Fetching provider models (60s network timeout; one retry on timeout or TLS disconnect)...")
        try:
            discovered_models = fetch_codex_provider_models(
                provider_url,
                cleaned_api_key,
                timeout=60,
                retry_timeouts=True,
                retry_ssl_eof=True,
            )
            compatible_models = [
                item for item in discovered_models if is_codex_text_model(item)
            ]
            excluded_count = len(discovered_models) - len(compatible_models)
            if not compatible_models:
                raise ValueError("model discovery found no Codex-compatible text models")
            if excluded_count:
                print(
                    f"Excluded {excluded_count} non-agent model(s) from the Codex picker."
                )
            selected_model = choose_codex_provider_model(
                compatible_models,
                str((existing or {}).get("model") or "") or None,
            )
            catalog_payload = build_codex_provider_catalog(
                compatible_models,
                selected_model,
            )
            catalog_payload = merge_codex_builtin_model_metadata(
                catalog_payload,
                fetch_codex_builtin_model_catalog(profile),
            )
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            print("Profile and API key were not saved.", file=sys.stderr)
            return 1
    credential_id = (profile.get('credentialId') if profile.get('apiKeys') else None) or codex_credential_id(profile)
    SECRET_STORE.set(credential_id, cleaned_api_key)
    if catalog_payload is not None:
        install_codex_model_catalog(home, catalog_payload)
    write_codex_config(
        home,
        codex_vision_proxy_base_url(profile, upstream_base_url=provider_url),
        selected_model,
        selected_reasoning_effort,
    )
    if codex_vision_config(profile) is not None:
        configure_codex_vision_files(
            profile,
            enabled=True,
            upstream_base_url=provider_url,
        )

    profile["name"] = profile_name
    profile["baseUrl"] = provider_url
    profile["model"] = selected_model
    profile["reasoningEffort"] = selected_reasoning_effort
    if (home / "models.json").is_file():
        profile["modelCatalog"] = "models.json"
    profile["credentialId"] = credential_id
    profile["lastUsedAt"] = now_iso()
    if not existing:
        codex_defaults.prepare(sys.modules[__name__], profile, new=True,
                               keep_effort=reasoning_effort is not None)
    updated = [profile if item.get("id") == profile.get("id") else item for item in profiles]
    if not any(item.get("id") == profile.get("id") for item in profiles):
        updated.append(profile)
    save_codex_profiles(updated)
    sync_codex_shared_mcp(updated)
    print(f"Saved Codex profile '{profile['name']}'.")
    return 0


def remove_codex_profile(requested: str | None = None) -> int:
    profiles = load_codex_profiles()
    visible = profile_archive.codex_view(CODEX_PROFILES_PATH, profiles)
    if not visible and not requested:
        print("No active profiles. Use 'apicodex list --archived' to see archived profiles.")
        return 0
    if requested:
        profile = find_profile(visible, requested)
    else:
        show_codex_profiles(visible)
        choice = input("Remove which profile number or name: ").strip()
        if choice.isdigit() and 1 <= int(choice) <= len(visible):
            profile = visible[int(choice) - 1]
        else:
            profile = find_profile(visible, choice)
    if not profile:
        print("Error: no active profile found. Restore archived profiles before removal.", file=sys.stderr)
        return 1
    if profile.get("type") == "chatgpt":
        from codex_accounts import main as account_main
        return account_main(["archive", profile["name"]], sys.modules[__name__])
    if not is_safe_api_profile_home(profile):
        print(
            "Error: refusing to remove a Codex profile outside ~/.codex-api.",
            file=sys.stderr,
        )
        return 1
    credential_ids = [profile['credentialId']] if profile.get('credentialId') else []
    if 'apiKeys' in profile:
        from codex_api_keys import ApiKeyError, saved_keys
        try:
            credential_ids.extend(item['credentialId'] for item in saved_keys(profile))
        except ApiKeyError as exc:
            print(f'Error: {exc}', file=sys.stderr)
            return 1
    if input(f"Unregister '{profile['name']}'? Type YES to confirm: ") != "YES":
        print("Cancelled.")
        return 0
    home = codex_profile_home(profile)
    archive_path: Path | None = None
    try:
        if home != CODEX_HOME and home.exists():
            from codex_api_storage import external_root
            data_root = external_root(CODEX_HOME, profile)
            archive_root = data_root / "archived-profiles" if data_root else CODEX_ARCHIVE_ROOT
            archive_root.mkdir(parents=True, exist_ok=True)
            archive_id = slugify(str(profile.get("id") or profile.get("name") or "profile"))
            archive_name = f"{archive_id}-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
            candidate = archive_root / archive_name
            suffix = 2
            while candidate.exists():
                candidate = archive_root / f"{archive_name}-{suffix}"
                suffix += 1
            shutil.move(str(home), str(candidate))
            archive_path = candidate
        save_codex_profiles([item for item in profiles if item.get("id") != profile.get("id")])
    except OSError as exc:
        if archive_path is not None:
            try:
                if home.exists():
                    raise OSError("The profile home was recreated by another process.")
                shutil.move(str(archive_path), str(home))
            except OSError:
                print(f"Error: unregister failed; restore the retained archive at {archive_path} to {home}.", file=sys.stderr)
                return 1
        print(f"Error: failed to unregister profile; credentials retained: {exc}", file=sys.stderr)
        return 1
    for credential_id in dict.fromkeys(credential_ids):
        try:
            SECRET_STORE.clear(credential_id)
        except (OSError, SecureStoreError) as exc:
            print(f"Error: profile unregistered, but credential cleanup failed: {exc}", file=sys.stderr)
            return 1
    if archive_path is not None:
        print(f"Archived profile directory to {archive_path}")
    elif profile.get("home") == ".":
        print(f"Root profile unregistered. Existing files under {CODEX_HOME} were left in place.")
    return 0


def select_codex_profile(profiles: list[dict[str, Any]], requested: str | None, *, account_menu: bool = False) -> dict[str, Any] | None:
    if account_menu and not requested:
        from codex_account_menu import choose, CANCEL
        try:
            return choose(profiles, sys.modules[__name__])
        except (EOFError, KeyboardInterrupt):
            print("\nCancelled.")
            return CANCEL
    if not profiles:
        if add_codex_profile() != 0:
            return None
        profiles = load_codex_profiles()
    if requested:
        profile = find_profile(profiles, requested)
        if not profile:
            print(f"Error: Codex profile '{requested}' was not found.", file=sys.stderr)
        return profile
    profiles = profile_archive.codex_view(CODEX_PROFILES_PATH, profiles)
    if not profiles:
        print("No active profiles. Use 'apicodex list --archived' to see archived profiles.")
        return None
    if len(profiles) == 1:
        return profiles[0]

    print("Choose Codex profile")
    show_codex_profiles(profiles)
    last = sorted(profiles, key=lambda item: item.get("lastUsedAt") or "", reverse=True)[0]
    choice = input(f"Choose number or name [{last['name']}]: ").strip()
    if not choice:
        return last
    if choice.isdigit() and 1 <= int(choice) <= len(profiles):
        return profiles[int(choice) - 1]
    profile = find_profile(profiles, choice)
    if not profile:
        print(f"Error: Codex profile '{choice}' was not found.", file=sys.stderr)
    return profile


def update_codex_last_used(selected: dict[str, Any]) -> None:
    profiles = load_codex_profiles()
    for profile in profiles:
        if profile.get("id") == selected.get("id"):
            profile["lastUsedAt"] = now_iso()
    save_codex_profiles(profiles)


def configure_codex_custom_cli(requested: str | None = None) -> int:
    profiles = load_codex_profiles()
    selected = select_codex_profile(profiles, requested)
    if not selected:
        return 1
    if selected.get("type") == "chatgpt":
        print("Error: ChatGPT account profiles use the official Codex CLI.", file=sys.stderr)
        return 1
    choice = input(
        f"Use custom Codex CLI for '{selected.get('name')}'? [y/N]: "
    ).strip().casefold()
    if choice not in {"", "n", "no", "y", "yes"}:
        print("Error: enter yes or no.", file=sys.stderr)
        return 1
    use_custom = choice in {"y", "yes"}
    if use_custom:
        custom_cli = custom_codex_cli_path()
        executable = str(custom_cli) if custom_cli.is_file() else None
    else:
        executable = find_official_codex_cli_executable()
    if not executable:
        label = "custom" if use_custom else "official"
        print(
            f"Error: the {label} Codex CLI was not found.",
            file=sys.stderr,
        )
        return 1
    selected["useCustomCodexCli"] = use_custom
    save_codex_profiles(profiles)
    saved = find_profile(load_codex_profiles(), str(selected.get("id") or ""))
    if saved is None or bool(saved.get("useCustomCodexCli")) != use_custom:
        print("Error: failed to verify the Codex CLI preference.", file=sys.stderr)
        return 1
    label = "custom" if use_custom else "official"
    print(
        f"Profile '{selected.get('name')}' now uses the {label} Codex CLI: "
        f"{executable}."
    )
    return 0


def upgrade_codex() -> int:
    """Update the standalone Codex CLI through the official installer."""
    if os.name != "nt":
        executable = find_official_codex_cli_executable()
        if not executable:
            print("Error: official Codex CLI was not found.", file=sys.stderr)
            return 1
        print("Updating Codex CLI...")
        return run_command(executable, ["update"], env_remove=CODEX_API_ENV_REMOVE)
    if shutil.which("pwsh"):
        powershell = "pwsh"
    elif shutil.which("powershell"):
        powershell = "powershell"
    else:
        print(
            "Error: PowerShell (pwsh or powershell) is required to update Codex.",
            file=sys.stderr,
        )
        return 1

    print("Updating Codex CLI...")
    return run_command(
        powershell,
        [
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-Command",
            CODEX_INSTALL_SCRIPT,
        ],
        env_remove=CODEX_API_ENV_REMOVE,
    )


def find_codex_desktop_executable() -> Path | None:
    override = clean_hidden_prefix(os.environ.get("APICODEX_DESKTOP_EXE", ""))
    if override:
        candidate = Path(override).expanduser()
        if sys.platform == "darwin" and candidate.is_dir():
            return macos_codex_bundle_executable(candidate)
        return candidate if candidate.is_file() else None

    if sys.platform == "darwin":
        return find_macos_codex_desktop_executable(HOME)

    if os.name != "nt":
        return None

    powershell = shutil.which("pwsh") or shutil.which("powershell")
    if not powershell:
        return None

    script = (
        "$package = Get-AppxPackage -Name OpenAI.Codex -ErrorAction "
        "SilentlyContinue | Sort-Object Version -Descending | "
        "Select-Object -First 1; "
        "if ($package) { Join-Path $package.InstallLocation "
        "'app\\ChatGPT.exe' }"
    )
    try:
        completed = subprocess.run(
            [powershell, "-NoProfile", "-Command", script],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except OSError:
        return None

    if completed.returncode != 0:
        return None
    output = completed.stdout.strip().splitlines()
    if not output:
        return None
    candidate = Path(output[-1].strip())
    return candidate if candidate.is_file() else None


def is_isolated_codex_home(home: Path) -> bool:
    resolved_home = home.resolve()
    api_root = CODEX_HOME.resolve()
    account_home = (HOME / ".codex").resolve()
    return resolved_home != account_home and resolved_home.is_relative_to(api_root)


def launch_codex_desktop(
    profiles: list[dict[str, Any]],
    selected: dict[str, Any],
) -> int:
    if selected.get("type") == "chatgpt":
        from codex_accounts import launch
        return launch(selected, [], sys.modules[__name__], desktop=True)
    if os.name != "nt" and sys.platform != "darwin":
        print("Error: --desktop is supported on Windows and macOS.", file=sys.stderr)
        return 1

    home = codex_profile_home(selected)
    if not is_safe_api_profile_home(selected):
        print(
            "Error: refusing to launch a desktop profile outside ~/.codex-api.",
            file=sys.stderr,
        )
        return 1

    desktop_exe = find_codex_desktop_executable()
    if not desktop_exe:
        print(
            "Error: the ChatGPT desktop app was not found. Install the official "
            "app or set APICODEX_DESKTOP_EXE.",
            file=sys.stderr,
        )
        return 1

    profile_id = slugify(str(selected.get("id") or selected.get("name") or "default"))
    from codex_api_storage import surface_home
    try:
        desktop_data = surface_home(CODEX_HOME, selected, "desktop", CODEX_DESKTOP_DATA_ROOT, profile_id)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    if desktop_data.resolve() != desktop_data.absolute():
        print("Error: refusing a redirected Desktop directory.", file=sys.stderr)
        return 1

    repair_codex_home_images(
        home,
        label=f"API profile '{selected.get('name') or selected.get('id')}'",
        quiet=True,
    )

    if not (home / "config.toml").exists():
        write_codex_config(
            home,
            codex_vision_proxy_base_url(selected),
            selected.get("model") or DEFAULT_CODEX_MODEL,
            selected.get("reasoningEffort") or DEFAULT_CODEX_REASONING_EFFORT,
        )

    api_key = resolve_codex_api_key(selected, profiles)
    if api_key is None:
        return 1

    auto_refresh_codex_models(selected)
    if not prepare_codex_vision_runtime(selected):
        return 1
    sync_codex_shared_mcp(profiles)

    codex_defaults.prepare(sys.modules[__name__], selected)
    dream_skin_id = dream_skin_instance_id(selected)
    desktop_data.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not ensure_codex_keyring_auth(home, api_key, selected):
        return 1
    add_current_project_trust(home)
    update_codex_last_used(selected)
    print(
        f"Opening ChatGPT desktop with isolated Codex profile "
        f"'{selected.get('name')}' ({selected.get('baseUrl')})"
    )
    command = str(desktop_exe)
    args = [f"--user-data-dir={desktop_data}"]
    launch_env = {
        "CODEX_HOME": str(home),
        "APICODEX_API_KEY": clean_hidden_prefix(api_key),
    }
    launch_env.update(desktop_environment(desktop_exe, home))
    env_remove = CODEX_DESKTOP_ENV_REMOVE
    if sys.platform == "darwin":
        # The app overrides --user-data-dir and reloads the login-shell env.
        # This variable both selects Electron storage and preserves CODEX_HOME.
        launch_env["CODEX_ELECTRON_USER_DATA_PATH"] = str(desktop_data)
        env_remove += macos_codex_desktop_environment_remove()

    def finish_launch(exit_code: int) -> int:
        if exit_code != 0:
            return exit_code
        if sys.platform == "darwin":
            if not register_macos_codex_desktop(
                CODEX_DESKTOP_DATA_ROOT, desktop_data,
                str(selected.get("name") or selected.get("id") or profile_id), desktop_exe,
            ):
                print("Warning: Desktop started, but its menu bar label could not be enabled.", file=sys.stderr)
            return exit_code
        if not label_codex_desktop_window(
            desktop_data,
            str(selected.get("name") or selected.get("id") or profile_id),
            desktop_exe,
        ):
            print(
                f"Warning: Desktop started, but the window title for "
                f"'{selected.get('name') or profile_id}' could not be labeled.",
                file=sys.stderr,
            )
        return exit_code

    dream_skin_script_value = clean_hidden_prefix(
        os.environ.get("APICODEX_DREAM_SKIN_SCRIPT", "")
    )
    if dream_skin_script_value and os.name == "nt":
        dream_skin_script = Path(dream_skin_script_value).expanduser().resolve()
        if not dream_skin_script.is_file():
            print(
                f"Error: Dream Skin launcher was not found: {dream_skin_script}",
                file=sys.stderr,
            )
            return 1
        powershell = shutil.which("pwsh") or shutil.which("powershell")
        if not powershell:
            print(
                "Error: PowerShell is required for Dream Skin desktop launch.",
                file=sys.stderr,
            )
            return 1
        port_value = clean_hidden_prefix(
            os.environ.get("APICODEX_DREAM_SKIN_PORT", "")
        )
        try:
            dream_skin_port = int(port_value)
        except ValueError:
            dream_skin_port = 0
        if dream_skin_port < 1024 or dream_skin_port > 65535:
            print(
                "Error: APICODEX_DREAM_SKIN_PORT must be between 1024 and 65535.",
                file=sys.stderr,
            )
            return 1
        command = powershell
        args = [
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(dream_skin_script),
            "-InstanceId",
            dream_skin_id,
            "-Port",
            str(dream_skin_port),
            "-ProfilePath",
            str(desktop_data),
            "-RestartExisting",
        ]
        print(
            f"Dream Skin instance '{dream_skin_id}' will use loopback port "
            f"{dream_skin_port}."
        )
        return finish_launch(
            run_command(
                command,
                args,
                env=launch_env,
                env_remove=CODEX_DESKTOP_ENV_REMOVE,
            )
        )
    return finish_launch(
        start_detached_process(
            command,
            args,
            env=launch_env,
            env_remove=env_remove,
        )
    )


def launch_codex_vscode(
    profiles: list[dict[str, Any]],
    selected: dict[str, Any],
) -> int:
    if selected.get("type") == "chatgpt":
        print("Error: ChatGPT profiles currently support CLI and --desktop; VS Code is not supported.", file=sys.stderr)
        return 1
    home = codex_profile_home(selected)
    if not is_safe_api_profile_home(selected):
        print(
            "Error: refusing to launch a VS Code profile outside ~/.codex-api.",
            file=sys.stderr,
        )
        return 1
    if not (home / "config.toml").exists():
        write_codex_config(
            home,
            codex_vision_proxy_base_url(selected),
            selected.get("model") or DEFAULT_CODEX_MODEL,
            selected.get("reasoningEffort") or DEFAULT_CODEX_REASONING_EFFORT,
        )

    if 'apiKeys' in selected:
        from codex_api_keys import choose_for_launch
        if not choose_for_launch(selected, profiles, sys.modules[__name__]):
            return 1
    try:
        api_key = get_codex_secret(selected)
    except (KeyError, SecureStoreError):
        if 'apiKeys' in selected:
            print('Error: could not read the selected saved API key; credentials were retained.', file=sys.stderr)
            return 1
        print(f"Profile '{selected.get('name')}' has no saved API key yet.")
        api_key = getpass("API key: ")
        if not api_key.strip():
            print("Error: API key cannot be empty.", file=sys.stderr)
            return 1
        credential_id = codex_credential_id(selected)
        SECRET_STORE.set(credential_id, clean_hidden_prefix(api_key))
        selected["credentialId"] = credential_id
        save_codex_profiles(profiles)

    auto_refresh_codex_models(selected)
    if not prepare_codex_vision_runtime(selected):
        return 1
    sync_codex_shared_mcp(profiles)

    codex_defaults.prepare(sys.modules[__name__], selected)
    profile_id = slugify(str(selected.get("id") or selected.get("name") or "default"))
    from codex_api_storage import surface_home
    try:
        vscode_data = surface_home(CODEX_HOME, selected, "vscode", CODEX_VSCODE_DATA_ROOT, profile_id)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    vscode_data.mkdir(parents=True, exist_ok=True)
    add_current_project_trust(home)
    update_codex_last_used(selected)
    print(
        f"Opening VS Code with Codex profile '{selected.get('name')}' "
        f"({selected.get('baseUrl')})"
    )
    return run_command(
        "code",
        [
            "--new-window",
            "--user-data-dir",
            str(vscode_data),
            str(Path.cwd()),
        ],
        env={
            "CODEX_HOME": str(home),
            "APICODEX_API_KEY": clean_hidden_prefix(api_key),
        },
        env_remove=CODEX_PARENT_CONTEXT_ENV,
    )


def codex_help() -> None:
    print(
        """apicodex commands
  apicodex                         Select a saved API profile, then start Codex
  apicodex --api-add               Add/update a profile and choose fetched models
  apicodex --setup                 Alias for --api-add
  apicodex --api-list              List saved API profiles
  apicodex --api-list --json       List non-sensitive profile metadata as JSON
  apicodex list [--all | --archived] [--json]
  apicodex archive NAME... [--dry-run]  Hide API profiles on this device
  apicodex restore NAME... [--dry-run]  Show archived profiles again
  apicodex --api-profile <name>    Start a specific API profile
  apicodex --api-remove            Unregister/archive a saved API profile
  apicodex keys add PROFILE NAME   Save another API key with the same chat history
  apicodex keys list PROFILE       List saved key names, never the key values
  apicodex keys use PROFILE NAME   Select a saved key for non-interactive launches
  apicodex counter install PROFILE Add a native request footer and automatic continuation
  apicodex counter status PROFILE  Inspect request counter settings and handoffs
  apicodex counter disable PROFILE Disable this profile's request counter
  apicodex sync                    Choose which API upstreams to sync between devices
  apicodex models refresh          Refresh local model catalogs with saved keys
  apicodex models refresh --all    Refresh active API profiles' local catalog overrides
  apicodex models refresh --api-profile NAME --dry-run
                                   Preview additions without changing profile files
  apicodex shared enable --account Share account MCP config with API profiles
  apicodex shared sync             Refresh shared MCP config now
  apicodex shared status           Show account MCP sharing status
  apicodex shared disable          Remove managed MCP copies from API profiles
  apicodex defaults enable --account  Seed new API profiles from official Desktop settings
  apicodex defaults apply NAME [--dry-run]  Apply initial preferences to one API profile
  apicodex defaults sync-agents [--dry-run]  Refresh global AGENTS.md for all profiles
  apicodex defaults status | disable  Check or stop automatic defaults and rule sync
  apicodex account --help          Manage isolated ChatGPT subscription accounts
  apicodex account add NAME        Create an account profile without opening login
  apicodex account import NAME --file PATH  Import selected OAuth JSON (Windows)
  apicodex account login NAME      Reuse/refresh auth; sign in only when needed
  apicodex --account-profile NAME  Run a named ChatGPT account (also with --desktop)
  apicodex --cus                   Choose a Profile and toggle custom Codex CLI use
  apicodex --vscode                Choose a profile and open VS Code here
  apicodex --desktop               Choose a profile and open an isolated desktop app
  apicodex --repair-images         Repair one API profile's missing history images
  apicodex --repair-images --all   Repair all API profiles (never the account home)
  apicodex --repair-images --account
                                   Repair the account home explicitly
  apicodex --repair-images --dry-run
                                   Scan and report without writing Temp or index files
  apicodex --repair-images --account --install-task
                                   Opt in to account repair at Windows logon
  apicodex --repair-images --account --uninstall-task
                                   Remove the opt-in Windows logon task
  apicodex vision setup PROFILE... Configure Gemini vision fallback per Profile
  apicodex vision status           Show configured vision fallbacks
  apicodex vision disable PROFILE... Disable a Profile's vision fallback
  apicodex share --help            Manage portable local conversation snapshots
  apicodex --up                    Update the Codex CLI
  apicodex --help, --api-help      Show this help

Any remaining arguments are passed to codex."""
    )


def codex_share_main(args: list[str]) -> int:
    """Route only the explicit share namespace to the conversation-pool CLI."""

    from codex_share_cli import ShareContext, default_local_state_root, main

    def load_profiles_read_only() -> list[dict[str, Any]]:
        profiles, invalid = load_codex_profiles_for_image_repair()
        if invalid:
            print(
                f"Warning: ignored {invalid} unsafe or invalid API Profile(s).",
                file=sys.stderr,
            )
        return profiles

    def load_claude_nodes_read_only() -> dict[str, Any]:
        nodes = load_claude_config().get("nodes") or {}
        return nodes if isinstance(nodes, dict) else {}

    context = ShareContext(
        account_home=(HOME / ".codex").resolve(),
        api_root=CODEX_HOME.resolve(),
        local_state_root=default_local_state_root(),
        load_api_profiles=load_profiles_read_only,
        claude_account_home=(HOME / ".claude").resolve(),
        claude_nodes_root=CLAUDE_NODES_ROOT.resolve(),
        load_claude_nodes=load_claude_nodes_read_only,
    )
    return main(args, context)


def codex_main(args: list[str]) -> int:
    if args == ["--help"]:
        codex_help()
        return 0
    if args and args[0] in ("archive", "restore"):
        return profile_archive.command(sys.modules[__name__], "codex", args)
    if args and args[0] == "list":
        return profile_archive.list_command(sys.modules[__name__], "codex", args[1:])
    if args and args[0] == "counter":
        from codex_request_counter import cli as counter_main
        return counter_main(args[1:], sys.modules[__name__])
    if args and args[0] == "sync":
        return upstream_sync_main(args[1:])
    if args and args[0] == 'keys':
        from codex_api_keys import main as keys_main
        return keys_main(args[1:], sys.modules[__name__])
    if args and args[0] == "delegate":
        from codex_delegate import main as delegate_main
        return delegate_main(args[1:], sys.modules[__name__])
    if args and args[0] == "share":
        return codex_share_main(args[1:])
    if args and args[0] == "account":
        from codex_accounts import main as account_main
        return account_main(args[1:], sys.modules[__name__])
    if "--account-profile" in args:
        index = args.index("--account-profile")
        if index + 1 >= len(args) or "--api-profile" in args or args.count("--account-profile") != 1:
            print("Error: --account-profile requires one account name and cannot be combined with --api-profile.", file=sys.stderr)
            return 1
        profiles = load_codex_profiles()
        selected = find_profile(profiles, args[index + 1])
        if not selected or selected.get("type") != "chatgpt":
            print("Error: --account-profile must select a ChatGPT account profile.", file=sys.stderr)
            return 1
        args = [*args[:index], "--api-profile", *args[index + 1:]]
    if args and args[0] == "models":
        return codex_models_main(args[1:])
    if args and args[0] == "vision":
        return codex_vision_main(args[1:])
    if args and args[0] == "--vision-worker":
        if len(args) != 3 or args[1] != "--api-profile":
            return 1
        return run_codex_vision_worker(args[2])
    if args and args[0] == "--vision-mcp":
        if len(args) != 3 or args[1] != "--api-profile":
            return 1
        return run_codex_vision_mcp(args[2])
    if args and args[0] == "share":
        return codex_share_main(args[1:])
    if args and args[0] == "shared":
        return codex_shared_main(args[1:])
    if args and args[0] == "defaults":
        return codex_defaults.main(args[1:], sys.modules[__name__])
    pass_through: list[str] = []
    requested: str | None = None
    add_name: str | None = None
    add_base_url: str | None = None
    add_model: str | None = None
    add_reasoning_effort: str | None = None
    add_model_catalog: Path | None = None
    do_add = do_list = do_remove = do_help = do_upgrade = do_vscode = False
    do_custom_cli = False
    do_desktop = do_json = False
    add_mode = any(arg in ("--api-add", "--setup") for arg in args)
    repair_mode = "--repair-images" in args
    do_repair = repair_all = repair_account = repair_dry_run = False
    repair_install_task = repair_uninstall_task = False
    i = 0
    while i < len(args):
        arg = args[i]
        if arg in ("--api-add", "--setup"):
            do_add = True
        elif arg == "--api-list":
            do_list = True
        elif arg == "--api-remove":
            do_remove = True
        elif arg == "--cus":
            do_custom_cli = True
        elif arg == "--up":
            do_upgrade = True
        elif arg == "--vscode":
            do_vscode = True
        elif arg == "--desktop":
            do_desktop = True
        elif arg == "--repair-images":
            do_repair = True
        elif repair_mode and arg == "--all":
            repair_all = True
        elif repair_mode and arg == "--account":
            repair_account = True
        elif repair_mode and arg == "--dry-run":
            repair_dry_run = True
        elif repair_mode and arg == "--install-task":
            repair_install_task = True
        elif repair_mode and arg == "--uninstall-task":
            repair_uninstall_task = True
        elif arg == "--json" and not (
            pass_through and pass_through[0] in {"exec", "e"}
        ):
            do_json = True
        elif arg == "--api-help":
            do_help = True
        elif arg == "--api-profile":
            if i + 1 >= len(args):
                print("Error: --api-profile requires a profile name.", file=sys.stderr)
                return 1
            requested = args[i + 1]
            i += 1
        elif add_mode and arg in {
            "--name",
            "--base-url",
            "--model",
            "--reasoning-effort",
            "--model-catalog",
        }:
            if i + 1 >= len(args):
                print(f"Error: {arg} requires a value.", file=sys.stderr)
                return 1
            value = args[i + 1]
            if arg == "--name":
                add_name = value
            elif arg == "--base-url":
                add_base_url = value
            elif arg == "--model":
                add_model = value
            elif arg == "--reasoning-effort":
                add_reasoning_effort = value
            else:
                add_model_catalog = Path(value)
            i += 1
        else:
            pass_through.append(arg)
        i += 1

    if do_repair:
        if (
            do_help
            or do_add
            or do_list
            or do_remove
            or do_upgrade
            or do_vscode
            or do_desktop
            or do_custom_cli
            or do_json
        ):
            print(
                "Error: --repair-images cannot be combined with another management command.",
                file=sys.stderr,
            )
            return 1
        if pass_through:
            print(
                f"Error: unexpected repair arguments: {' '.join(pass_through)}",
                file=sys.stderr,
            )
            return 1
        if repair_all and repair_account:
            print(
                "Error: --repair-images --all and --account are mutually exclusive.",
                file=sys.stderr,
            )
            return 1
        if repair_install_task and repair_uninstall_task:
            print(
                "Error: --install-task and --uninstall-task are mutually exclusive.",
                file=sys.stderr,
            )
            return 1
        if (repair_install_task or repair_uninstall_task) and not repair_account:
            print(
                "Error: a repair task can be configured only with explicit --account.",
                file=sys.stderr,
            )
            return 1
        if (repair_install_task or repair_uninstall_task) and repair_dry_run:
            print(
                "Error: --dry-run cannot be combined with task installation or removal.",
                file=sys.stderr,
            )
            return 1
        if repair_account and requested:
            print(
                "Error: --account repair cannot select an API profile.",
                file=sys.stderr,
            )
            return 1
        if repair_all and requested:
            print(
                "Error: --all repair cannot select an individual API profile.",
                file=sys.stderr,
            )
            return 1
        if repair_account:
            # Deliberately branch before load_codex_profiles(): that routine
            # can migrate API credentials and must never run for account repair.
            if repair_install_task or repair_uninstall_task:
                return configure_account_image_repair_task(
                    install=repair_install_task,
                )
            account_home = (HOME / ".codex").resolve()
            return finish_explicit_image_repair(
                account_home,
                label="account Codex",
                dry_run=repair_dry_run,
            )

        profiles, invalid_profiles = load_codex_profiles_for_image_repair()
        result = int(bool(invalid_profiles))
        if repair_all:
            selected_profiles = profiles
        else:
            selected = select_codex_image_repair_profile(profiles, requested)
            if not selected:
                return 1
            selected_profiles = [selected]
        for profile in selected_profiles:
            home = codex_profile_home(profile)
            if not is_safe_api_profile_home(profile):
                print(
                    f"Error: refusing to repair profile outside ~/.codex-api: {home}",
                    file=sys.stderr,
                )
                result = 1
                continue
            result = max(
                result,
                finish_explicit_image_repair(
                    home,
                    label=f"API profile '{profile.get('name') or profile.get('id')}'",
                    dry_run=repair_dry_run,
                ),
            )
        return result

    if repair_all or repair_account or repair_dry_run:
        # Without --repair-images these remain ordinary Codex pass-through
        # arguments, preserving the launcher contract.
        pass

    if do_custom_cli:
        if (
            do_add
            or do_list
            or do_remove
            or do_help
            or do_upgrade
            or do_vscode
            or do_desktop
            or do_json
            or pass_through
        ):
            print(
                "Error: --cus cannot be combined with another command.",
                file=sys.stderr,
            )
            return 1
        return configure_codex_custom_cli(requested)
    if do_help:
        codex_help()
        return 0
    if do_json and not do_list:
        print("Error: --json is only supported with --api-list.", file=sys.stderr)
        return 1
    if do_upgrade:
        return upgrade_codex()
    if do_desktop and do_vscode:
        print("Error: --desktop and --vscode cannot be used together.", file=sys.stderr)
        return 1
    if do_desktop:
        if pass_through:
            print(
                f"Error: unexpected desktop arguments: {' '.join(pass_through)}",
                file=sys.stderr,
            )
            return 1
        profiles = load_codex_profiles()
        selected = select_codex_profile(profiles, requested, account_menu=True)
        if not selected:
            return 1
        if selected.get("type") == "menu_cancelled":
            return 0
        if selected.get("type") == "official_default":
            from codex_accounts import launch_default, AccountError
            try:
                return launch_default([], sys.modules[__name__], desktop=True)
            except AccountError as exc:
                print(f"Error: {exc}", file=sys.stderr)
                return 1
        return launch_codex_desktop(profiles, selected)
    if do_vscode:
        if pass_through:
            print(
                f"Error: unexpected VS Code arguments: {' '.join(pass_through)}",
                file=sys.stderr,
            )
            return 1
        profiles = load_codex_profiles()
        selected = select_codex_profile(profiles, requested)
        if not selected:
            return 1
        return launch_codex_vscode(profiles, selected)
    if do_list:
        flags = pass_through + (["--json"] if do_json else [])
        return profile_archive.list_command(sys.modules[__name__], "codex", flags)
    if do_remove:
        return remove_codex_profile(requested)
    if do_add:
        code = add_codex_profile(
            requested,
            name=add_name,
            base_url=add_base_url,
            model=add_model,
            reasoning_effort=add_reasoning_effort,
            model_catalog=add_model_catalog,
        )
        if code != 0 or not pass_through:
            return code

    profiles = load_codex_profiles()
    selected = select_codex_profile(profiles, requested, account_menu=True)
    if not selected:
        return 1
    if selected.get("type") == "menu_cancelled":
        return 0
    if selected.get("type") == "official_default":
        from codex_accounts import launch_default, AccountError
        try:
            return launch_default(pass_through, sys.modules[__name__])
        except AccountError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
    if selected.get("type") == "chatgpt":
        from codex_accounts import launch
        return launch(selected, pass_through, sys.modules[__name__])
    home = codex_profile_home(selected)
    if not is_safe_api_profile_home(selected):
        print(
            "Error: refusing to run a Codex profile outside ~/.codex-api.",
            file=sys.stderr,
        )
        return 1
    codex_exe = find_codex_cli_executable(selected)
    if not codex_exe:
        print("Error: Codex CLI was not found.", file=sys.stderr)
        return 1
    if any(arg in {"--version", "-V", "--help", "-h"} for arg in pass_through):
        return run_command(
            codex_exe, pass_through,
            env={"CODEX_HOME": str(home)}, env_remove=CODEX_API_ENV_REMOVE,
        )
    if not (home / "config.toml").exists():
        write_codex_config(
            home,
            codex_vision_proxy_base_url(selected),
            selected.get("model") or DEFAULT_CODEX_MODEL,
            selected.get("reasoningEffort") or DEFAULT_CODEX_REASONING_EFFORT,
        )
    api_key = resolve_codex_api_key(selected, profiles)
    if api_key is None:
        return 1

    auto_refresh_codex_models(selected)
    if not prepare_codex_vision_runtime(selected):
        return 1
    sync_codex_shared_mcp(profiles)

    codex_defaults.prepare(sys.modules[__name__], selected)
    add_current_project_trust(home)
    update_codex_last_used(selected)
    if sys.platform == "darwin":
        # The launcher owns the Keychain credential and passes it through the
        # provider's env_key. Persist the memory-only official auth setting in
        # this isolated profile instead of forcing embedded mode with -c.
        try:
            ensure_codex_keyring_store(home, store="ephemeral")
        except OSError as exc:
            print(f"Error: could not prepare the isolated CLI config: {exc}.", file=sys.stderr)
            return 1
        launch_args = pass_through
    else:
        launch_args = [
            "-c", CODEX_EPHEMERAL_AUTH_OVERRIDE,
            "--disable", "apps", "--disable", "plugins", *pass_through,
        ]
    codex_exe, audit_env = exec_environment(codex_exe, launch_args, home)
    return run_command(
        codex_exe,
        launch_args,
        env={
            "CODEX_HOME": str(home),
            "APICODEX_API_KEY": clean_hidden_prefix(api_key),
            **audit_env,
        },
        env_remove=CODEX_API_ENV_REMOVE,
    )


class _ClaudeConfig(dict[str, Any]):
    """An in-memory baseline; no tracking fields are added to the JSON format."""

    def __init__(self, value: dict[str, Any]) -> None:
        super().__init__(value)
        self.baseline = copy.deepcopy(value)


@contextmanager
def _claude_config_lock() -> Iterator[None]:
    from codex_accounts import AccountError, operation_lock

    deadline = time.monotonic() + 5
    with ExitStack() as stack:
        while True:
            try:
                stack.enter_context(operation_lock(CLAUDE_CONFIG_PATH.with_suffix(".json.lock")))
                break
            except AccountError:
                if time.monotonic() >= deadline:
                    raise ValueError("Claude configuration is busy; retry when the other operation finishes.") from None
                time.sleep(0.05)
        yield


def _read_claude_config() -> dict[str, Any]:
    config = _read_json_object_strict(CLAUDE_CONFIG_PATH, missing_ok=True)
    config.setdefault("nodes", {})
    config.setdefault("current", None)
    nodes = config.get("nodes")
    if nodes is None:
        config["nodes"] = {}
    elif not isinstance(nodes, dict) or not all(isinstance(node, dict) for node in nodes.values()):
        raise ValueError("Claude configuration nodes must contain objects; the file was retained.")
    return config


def _merge_claude_edits(baseline: dict[str, Any], edited: dict[str, Any], current: dict[str, Any],
                        path: tuple[str, ...] = ()) -> dict[str, Any]:
    merged = copy.deepcopy(current)
    missing = object()
    for key in baseline.keys() | edited.keys():
        previous, updated, latest = baseline.get(key, missing), edited.get(key, missing), current.get(key, missing)
        if updated == previous:
            continue
        field = (*path, key)
        if isinstance(previous, dict) and isinstance(updated, dict) and isinstance(latest, dict):
            merged[key] = _merge_claude_edits(previous, updated, latest, field)
            continue
        launch_metadata = field == ("current",) or (len(field) == 3 and field[0] == "nodes" and field[-1] == "lastUsedAt")
        if latest != previous and latest != updated and not launch_metadata:
            raise ValueError("Claude configuration changed in another process; reload before applying this edit.")
        if updated is missing:
            merged.pop(key, None)
        else:
            merged[key] = copy.deepcopy(updated)
    return merged


def load_claude_config(*, read_only: bool = False) -> dict[str, Any]:
    if read_only:
        return _read_claude_config()
    with _claude_config_lock():
        config = _read_claude_config()
        changed = migrate_claude_secrets(config, SECRET_STORE)
        if migrate_claude_proxy_settings(config):
            changed = True
        if changed:
            write_json_atomic(CLAUDE_CONFIG_PATH, config)
        return _ClaudeConfig(config)


def save_claude_config(config: dict[str, Any]) -> None:
    with _claude_config_lock():
        _save_claude_config_locked(config)


def _save_claude_config_locked(config: dict[str, Any]) -> None:
    updated = _merge_claude_edits(config.baseline, config, _read_claude_config()) if isinstance(config, _ClaudeConfig) else config
    write_json_atomic(CLAUDE_CONFIG_PATH, updated)
    if isinstance(config, _ClaudeConfig):
        config.baseline = copy.deepcopy(dict(config))


@contextmanager
def _edit_claude_node(config: dict[str, Any], name: str) -> Iterator[Callable[[dict[str, Any]], None]]:
    if not isinstance(config, _ClaudeConfig):
        yield save_claude_config
        return
    with _claude_config_lock():
        if _read_claude_config()["nodes"].get(name) != config.baseline["nodes"].get(name):
            raise ValueError("Claude node changed in another process. Reload and retry.")
        yield _save_claude_config_locked


def claude_credential_id(name: str) -> str:
    return f"claude:{name}"


def claude_desktop_bridge_credential_id(name: str) -> str:
    return f"claude-desktop-bridge:{name}"


def get_or_create_claude_desktop_bridge_token(name: str) -> str:
    credential_id = claude_desktop_bridge_credential_id(name)
    try:
        return clean_hidden_prefix(SECRET_STORE.get(credential_id))
    except KeyError:
        token = secrets.token_urlsafe(32)
        SECRET_STORE.set(credential_id, token)
        return token


def is_claude_codex_bridge(node: dict[str, Any]) -> bool:
    return node.get("type") == "codex_bridge"


def claude_node_isolation(node: dict[str, Any]) -> str:
    return "isolated" if node.get("isolation") == "isolated" else "shared"


def claude_node_proxy_enabled(node: dict[str, Any]) -> bool:
    enabled = node.get("proxy_enabled")
    if isinstance(enabled, bool):
        return enabled
    return clean_hidden_prefix(str(node.get("proxy_url") or "")).lower() != "direct"


def claude_node_proxy_url(node: dict[str, Any]) -> str:
    proxy_url = clean_hidden_prefix(str(node.get("proxy_url") or ""))
    if not proxy_url or proxy_url.lower() == "direct":
        return DEFAULT_CLAUDE_PROXY_URL
    return proxy_url


def claude_node_effective_proxy(node: dict[str, Any]) -> str:
    return claude_node_proxy_url(node) if claude_node_proxy_enabled(node) else "direct"


def add_claude_proxy_environment(env: dict[str, str], node: dict[str, Any]) -> None:
    if not claude_node_proxy_enabled(node):
        return
    proxy_url = claude_node_proxy_url(node)
    env["HTTP_PROXY"] = proxy_url
    env["HTTPS_PROXY"] = proxy_url


def claude_node_home(name: str, node: dict[str, Any]) -> Path:
    raw = node.get("home") or f"nodes/{slugify(name)}"
    return CLAUDE_NODES_ROOT / raw


def default_claude_node_home(config: dict[str, Any], name: str) -> str:
    candidate = f"nodes/{slugify(name)}"
    taken = {
        other_node.get("home")
        for other_name, other_node in (config.get("nodes") or {}).items()
        if other_name != name
    }
    if candidate in taken:
        digest = hashlib.sha256(name.encode("utf-8")).hexdigest()[:8]
        candidate = f"{candidate}-{digest}"
    return candidate


def is_safe_claude_node_home(name: str, node: dict[str, Any]) -> bool:
    """Reject node config dirs that could reach the account home or arbitrary state."""

    raw = node.get("home") or f"nodes/{slugify(name)}"
    if not isinstance(raw, str) or not raw:
        return False
    candidate = Path(raw)
    if candidate.is_absolute() or ".." in candidate.parts:
        return False
    home = CLAUDE_NODES_ROOT / candidate
    try:
        resolved = home.resolve()
        if resolved != home.absolute():
            return False
    except (OSError, RuntimeError, ValueError):
        return False
    account_home = (HOME / ".claude").resolve()
    return resolved != account_home and resolved.is_relative_to(CLAUDE_NODES_ROOT.resolve())


def claude_node_slug(name: str, node: dict[str, Any]) -> str:
    raw = node.get("home")
    if isinstance(raw, str) and raw:
        tail = Path(raw).name
        if tail:
            return slugify(tail)
    return slugify(name)


def normalize_claude_desktop_models(values: Any) -> list[str]:
    if values is None:
        return []
    if not isinstance(values, (list, tuple)):
        raise ValueError("desktop models must be a list")
    normalized: list[str] = []
    seen: set[str] = set()
    for value in values:
        model = clean_hidden_prefix(str(value or "")).strip()
        if not model or not CLAUDE_DESKTOP_MODEL_RE.fullmatch(model):
            raise ValueError(f"invalid Claude Desktop model ID: {model!r}")
        if model not in seen:
            normalized.append(model)
            seen.add(model)
    return normalized


def claude_desktop_models_support_1m(node: dict[str, Any]) -> bool:
    if is_claude_codex_bridge(node):
        return False
    configured = node.get("desktop_models_support_1m")
    if isinstance(configured, bool):
        return configured
    return True


def claude_model_with_1m(model: str) -> str:
    normalized = clean_hidden_prefix(model)
    if normalized.lower().endswith(CLAUDE_1M_MODEL_SUFFIX):
        return normalized
    if "[" in normalized or "]" in normalized:
        return normalized
    lowered = normalized.lower()
    if lowered in {"opus", "fable", "sonnet", "haiku"} or lowered.startswith(
        "claude-"
    ):
        return normalized + CLAUDE_1M_MODEL_SUFFIX
    return normalized


def claude_native_default_model(node: dict[str, Any]) -> str:
    configured = normalize_claude_desktop_models(node.get("desktop_models"))
    if configured:
        return configured[0]
    discovered = normalize_claude_desktop_models(
        node.get("desktop_discovered_models")
    )
    if discovered:
        return discovered[0]
    model = clean_hidden_prefix(str(node.get("model") or ""))
    return model or "opus"


def prepare_native_claude_args(
    node: dict[str, Any], claude_args: list[str]
) -> tuple[list[str], str | None]:
    prepared = list(claude_args)
    option_end = prepared.index("--") if "--" in prepared else len(prepared)
    model_index: int | None = None
    model_value: str | None = None
    has_autocompact = False
    i = 0
    while i < option_end:
        value = prepared[i]
        if value == "--model":
            if i + 1 < option_end:
                model_index = i + 1
                model_value = prepared[i + 1]
                i += 1
        elif value.startswith("--model="):
            model_index = i
            model_value = value.split("=", 1)[1]
        elif value == "--autocompact" or value.startswith("--autocompact="):
            has_autocompact = True
            if value == "--autocompact" and i + 1 < option_end:
                i += 1
        i += 1

    selected_model: str | None = None
    if claude_desktop_models_support_1m(node) and (
        model_value is not None or node.get("cli_force_default_model", False)
    ):
        selected_model = claude_model_with_1m(
            model_value or claude_native_default_model(node)
        )
        if model_index is None:
            prepared[0:0] = ["--model", selected_model]
        elif prepared[model_index].startswith("--model="):
            prepared[model_index] = f"--model={selected_model}"
        else:
            prepared[model_index] = selected_model

    if not has_autocompact:
        prepared[0:0] = ["--autocompact", "auto"]
    return prepared, selected_model


def claude_native_model_environment(
    node: dict[str, Any], selected_model: str | None
) -> dict[str, str]:
    if not selected_model and (
        node.get("cli_force_default_model", False)
        or not claude_desktop_models_support_1m(node)
    ):
        return {}
    # Keep 1M family aliases without overriding Claude Code's saved model.
    environment = {"ANTHROPIC_MODEL": selected_model} if selected_model else {}
    candidates = normalize_claude_desktop_models(node.get("desktop_models"))
    candidates += normalize_claude_desktop_models(
        node.get("desktop_discovered_models")
    )
    if selected_model:
        candidates.append(selected_model)
    family_keys = {
        "opus": "ANTHROPIC_DEFAULT_OPUS_MODEL",
        "fable": "ANTHROPIC_DEFAULT_FABLE_MODEL",
        "sonnet": "ANTHROPIC_DEFAULT_SONNET_MODEL",
        "haiku": "ANTHROPIC_DEFAULT_HAIKU_MODEL",
    }
    for candidate in candidates:
        normalized = claude_model_with_1m(candidate)
        lowered = normalized.lower()
        for family, key in family_keys.items():
            if key not in environment and (
                lowered == family + CLAUDE_1M_MODEL_SUFFIX
                or f"-{family}-" in lowered
            ):
                environment[key] = normalized
    return environment


def claude_node_metadata(name: str, node: dict[str, Any]) -> dict[str, Any]:
    isolation = claude_node_isolation(node)
    if isolation == "isolated" and not is_safe_claude_node_home(name, node):
        raise ValueError(
            f"refusing to expose an unsafe Claude node home: {node.get('home')}"
        )
    if isolation == "isolated":
        config_dir = str(claude_node_home(name, node).resolve())
    else:
        config_dir = str((HOME / ".claude").resolve())
    return {
        "name": name,
        "type": str(node.get("type") or "anthropic"),
        "baseUrl": str(node.get("base_url") or ""),
        "codexProfile": node.get("codex_profile"),
        "model": node.get("model"),
        "desktopModels": normalize_claude_desktop_models(
            node.get("desktop_models")
        ),
        "desktopModelsSupport1m": claude_desktop_models_support_1m(node),
        "proxyEnabled": claude_node_proxy_enabled(node),
        "proxyUrl": claude_node_proxy_url(node),
        "isolation": isolation,
        "configDir": config_dir,
        "vscodeData": str((CLAUDE_VSCODE_DATA_ROOT / claude_node_slug(name, node)).resolve()),
        "lastUsedAt": node.get("lastUsedAt"),
        **({"archivedAt": node["archivedAt"]} if node.get("archivedAt") else {}),
    }


def show_claude_nodes_json(config: dict[str, Any]) -> bool:
    try:
        metadata = [
            claude_node_metadata(name, node)
            for name, node in (config.get("nodes") or {}).items()
        ]
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return False
    payload = {
        "schemaVersion": 1,
        "current": config.get("current"),
        "nodes": metadata,
    }
    print(json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    return True


def ensure_claude_node_home(
    config: dict[str, Any], name: str, node: dict[str, Any]
) -> Path | None:
    if not node.get("home"):
        node["home"] = default_claude_node_home(config, name)
    if not is_safe_claude_node_home(name, node):
        print(
            f"Error: refusing unsafe isolated config dir for Claude node '{name}'.",
            file=sys.stderr,
        )
        return None
    home = claude_node_home(name, node)
    home.mkdir(parents=True, exist_ok=True)
    return home


def claude_account_mcp_config_path() -> Path:
    return HOME / ".claude.json"


def claude_shared_mcp_state_path() -> Path:
    return CLAUDE_NODES_ROOT / CLAUDE_SHARED_MCP_STATE_NAME


def load_claude_shared_mcp_state() -> dict[str, Any]:
    raw = read_json(
        claude_shared_mcp_state_path(),
        {"version": 1, "accountMcpEnabled": False, "managedServers": {}},
    )
    if not isinstance(raw, dict):
        return {"version": 1, "accountMcpEnabled": False, "managedServers": {}}
    managed = raw.get("managedServers")
    raw["managedServers"] = (
        {
            str(name): str(fingerprint)
            for name, fingerprint in managed.items()
            if isinstance(name, str) and isinstance(fingerprint, str)
        }
        if isinstance(managed, dict)
        else {}
    )
    return raw


def _read_json_object_strict(path: Path, *, missing_ok: bool = False) -> dict[str, Any]:
    if not path.exists():
        if missing_ok:
            return {}
        raise OSError(f"file was not found: {path}")
    try:
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"failed to read JSON config '{path}': {exc}") from exc
    if not isinstance(payload, dict):
        raise ValueError(f"JSON config '{path}' must contain an object")
    return payload


def _claude_shared_mcp_targets(
    config: dict[str, Any],
) -> list[tuple[str, Path]]:
    targets: list[tuple[str, Path]] = []
    seen: set[Path] = set()
    for name, node in (config.get("nodes") or {}).items():
        if not isinstance(name, str) or not isinstance(node, dict):
            continue
        if claude_node_isolation(node) == "isolated":
            if not is_safe_claude_node_home(name, node):
                raise ValueError(f"unsafe isolated config dir for Claude node '{name}'")
            path = claude_node_home(name, node) / ".claude.json"
            resolved = path.resolve()
            if resolved not in seen:
                targets.append((f"node:{name}", path))
                seen.add(resolved)

        desktop_config_home = claude_desktop_config_home(name, node)
        if desktop_config_home is None:
            continue
        desktop_path = desktop_config_home / ".claude.json"
        if desktop_path.exists():
            resolved = desktop_path.resolve()
            if resolved not in seen:
                targets.append((f"desktop:{name}", desktop_path))
                seen.add(resolved)
    return targets


def _claude_shared_mcp_backup_root() -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    return CLAUDE_NODES_ROOT / CLAUDE_SHARED_MCP_BACKUP_DIR / stamp


def _backup_claude_shared_mcp_configs(
    changes: list[tuple[str, Path, str | None, dict[str, Any]]],
) -> Path | None:
    if not changes:
        return None
    backup_root = _claude_shared_mcp_backup_root()
    backup_root.mkdir(parents=True, exist_ok=False)
    manifest: list[dict[str, Any]] = []
    for index, (label, config_path, existing, _updated) in enumerate(changes, 1):
        backup_path = backup_root / f"{index:02d}-{slugify(label)}.claude.json"
        write_text_atomic(backup_path, existing or "")
        manifest.append(
            {
                "target": label,
                "source": str(config_path),
                "backup": str(backup_path),
                "existed": existing is not None,
            }
        )
    write_json_atomic(
        backup_root / "manifest.json",
        {"version": 1, "createdAt": now_iso(), "files": manifest},
    )
    return backup_root


def sync_claude_shared_mcp(
    config: dict[str, Any],
    *,
    enabled: bool | None = None,
    dry_run: bool = False,
    quiet: bool = False,
) -> tuple[bool, dict[str, Any]]:
    state = load_claude_shared_mcp_state()
    was_enabled = state.get("accountMcpEnabled") is True
    desired_enabled = was_enabled if enabled is None else enabled
    report: dict[str, Any] = {
        "enabled": desired_enabled,
        "changedTargets": [],
        "conflicts": {},
        "servers": [],
        "backup": None,
        "dryRun": dry_run,
    }
    if enabled is None and not was_enabled:
        return True, report

    source_path = claude_account_mcp_config_path()
    try:
        source_payload = (
            _read_json_object_strict(source_path)
            if desired_enabled
            else {"mcpServers": {}}
        )
        previous_hashes = state.get("managedServers") or {}
        source_summary = merge_claude_shared_mcp({}, source_payload, previous_hashes)
        source_hashes = source_summary.source_hashes
        targets = _claude_shared_mcp_targets(config)
    except (OSError, ValueError) as exc:
        if not quiet:
            print(f"Error: failed to prepare shared Claude MCP sync: {exc}", file=sys.stderr)
        return False, report

    changes: list[tuple[str, Path, str | None, dict[str, Any]]] = []
    for label, config_path in targets:
        try:
            existing = (
                config_path.read_text(encoding="utf-8-sig")
                if config_path.exists()
                else None
            )
            target_payload = (
                _read_json_object_strict(config_path, missing_ok=True)
                if existing is not None
                else {}
            )
            result = merge_claude_shared_mcp(
                target_payload,
                source_payload,
                previous_hashes,
            )
        except (OSError, UnicodeError, ValueError) as exc:
            if not quiet:
                print(f"Error: failed to inspect {config_path}: {exc}", file=sys.stderr)
            return False, report
        if result.conflicts:
            report["conflicts"][label] = list(result.conflicts)
        if result.changed:
            changes.append((label, config_path, existing, result.payload))
            report["changedTargets"].append(label)

    report["servers"] = list(source_hashes)
    next_state = {
        "version": 1,
        "accountMcpEnabled": desired_enabled,
        "source": str(source_path),
        "managedServers": source_hashes,
        "updatedAt": now_iso(),
    }
    if dry_run:
        return True, report

    backup_root: Path | None = None
    written: list[tuple[Path, str | None]] = []
    try:
        backup_root = _backup_claude_shared_mcp_configs(changes)
        for _label, config_path, existing, updated in changes:
            write_json_atomic(config_path, updated)
            written.append((config_path, existing))
        write_json_atomic(claude_shared_mcp_state_path(), next_state)
    except OSError as exc:
        for config_path, existing in reversed(written):
            try:
                if existing is None:
                    config_path.unlink(missing_ok=True)
                else:
                    write_text_atomic(config_path, existing)
            except OSError:
                pass
        if not quiet:
            print(f"Error: shared Claude MCP sync failed: {exc}", file=sys.stderr)
        return False, report
    report["backup"] = str(backup_root) if backup_root else None
    return True, report


def _print_claude_shared_mcp_report(report: dict[str, Any]) -> None:
    status = "enabled" if report.get("enabled") else "disabled"
    print(f"Account MCP sharing: {status}")
    servers = report.get("servers") or []
    print(f"Shared servers: {', '.join(servers) if servers else '(none)'}")
    changed = report.get("changedTargets") or []
    action = "Would update" if report.get("dryRun") else "Updated"
    print(f"{action} targets: {', '.join(changed) if changed else '(none)'}")
    for target, names in (report.get("conflicts") or {}).items():
        print(
            f"Conflict in '{target}' (kept target-local): {', '.join(names)}",
            file=sys.stderr,
        )
    if report.get("backup"):
        print(f"Backup: {report['backup']}")


def claude_account_instructions_path() -> Path:
    return HOME / ".claude" / "CLAUDE.md"


def claude_account_skills_path() -> Path:
    return HOME / ".claude" / "skills"


def claude_shared_files_state_path() -> Path:
    return CLAUDE_NODES_ROOT / CLAUDE_SHARED_FILES_STATE_NAME


def load_claude_shared_files_state() -> dict[str, Any]:
    raw = read_json(claude_shared_files_state_path(), {})
    state: dict[str, Any] = raw if isinstance(raw, dict) else {}
    for key in ("managedInstructions", "managedSkills"):
        managed = state.get(key)
        state[key] = (
            {
                str(path): str(value)
                for path, value in managed.items()
                if isinstance(path, str) and isinstance(value, str)
            }
            if isinstance(managed, dict)
            else {}
        )
    return state


def _claude_shared_files_targets(config: dict[str, Any]) -> list[tuple[str, Path]]:
    """List the node config dirs that do not read the account ~/.claude."""

    targets: list[tuple[str, Path]] = []
    seen: set[Path] = set()
    account_home = (HOME / ".claude").resolve()
    for name, node in (config.get("nodes") or {}).items():
        if not isinstance(name, str) or not isinstance(node, dict):
            continue
        if claude_node_isolation(node) != "isolated" and not is_claude_codex_bridge(node):
            continue
        if not is_safe_claude_node_home(name, node):
            raise ValueError(f"unsafe isolated config dir for Claude node '{name}'")
        home = claude_node_home(name, node)
        resolved = home.resolve()
        if resolved == account_home or resolved in seen:
            continue
        seen.add(resolved)
        targets.append((f"node:{name}", home))
    return targets


def _backup_claude_shared_instructions(
    changes: list[tuple[str, Path]],
) -> Path | None:
    existing = [(label, path) for label, path in changes if path.exists()]
    if not existing:
        return None
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    backup_root = CLAUDE_NODES_ROOT / CLAUDE_SHARED_FILES_BACKUP_DIR / stamp
    backup_root.mkdir(parents=True, exist_ok=False)
    manifest: list[dict[str, Any]] = []
    for index, (label, path) in enumerate(existing, 1):
        backup_path = backup_root / f"{index:02d}-{slugify(label)}.CLAUDE.md"
        shutil.copy2(path, backup_path)
        manifest.append(
            {"target": label, "source": str(path), "backup": str(backup_path)}
        )
    write_json_atomic(
        backup_root / "manifest.json",
        {"version": 1, "createdAt": now_iso(), "files": manifest},
    )
    return backup_root


def sync_claude_shared_files(
    config: dict[str, Any],
    *,
    instructions: bool | None = None,
    skills: bool | None = None,
    dry_run: bool = False,
    quiet: bool = False,
) -> tuple[bool, dict[str, Any]]:
    """Refresh node copies of the account CLAUDE.md and links to its skills.

    ``None`` keeps a component's saved on/off state. Nothing under the account
    directory is read unless a component is, or is being switched, on.
    A step that fails midway is not rolled back: the saved state is written
    last, and the next run adopts whatever already matches the account.
    """

    state = load_claude_shared_files_state()
    was_instructions = state.get("accountInstructionsEnabled") is True
    was_skills = state.get("accountSkillsEnabled") is True
    want_instructions = was_instructions if instructions is None else instructions
    want_skills = was_skills if skills is None else skills
    report: dict[str, Any] = {
        "instructionsEnabled": want_instructions,
        "skillsEnabled": want_skills,
        "instructionTargets": [],
        "instructionRemovals": [],
        "instructionConflicts": [],
        "skills": [],
        "skillLinks": {},
        "skillRemovals": {},
        "skillConflicts": {},
        "warnings": [],
        "backup": None,
        "dryRun": dry_run,
    }
    if not (want_instructions or was_instructions or want_skills or was_skills):
        return True, report

    instructions_path = claude_account_instructions_path()
    skills_path = claude_account_skills_path()
    instructions_plan = None
    skills_plan = None
    source_bytes: bytes | None = None
    try:
        targets = _claude_shared_files_targets(config)
        if want_instructions:
            try:
                source_bytes = instructions_path.read_bytes()
            except FileNotFoundError:
                report["warnings"].append(
                    f"account instructions were not found at {instructions_path}; "
                    "node copies were left unchanged"
                )
            else:
                instructions_plan = plan_claude_shared_instructions(
                    source_bytes, targets, state["managedInstructions"]
                )
        elif was_instructions:
            instructions_plan = plan_claude_shared_instructions(
                None, targets, state["managedInstructions"]
            )
        if want_skills:
            try:
                shared_skills = discover_claude_shared_skills(skills_path)
            except FileNotFoundError:
                report["warnings"].append(
                    f"account skills were not found at {skills_path}; "
                    "node skill links were left unchanged"
                )
            else:
                skills_plan = plan_claude_shared_skills(
                    shared_skills, targets, state["managedSkills"]
                )
        elif was_skills:
            skills_plan = plan_claude_shared_skills(
                None, targets, state["managedSkills"]
            )
    except (OSError, ValueError) as exc:
        if not quiet:
            print(
                f"Error: failed to prepare shared Claude files sync: {exc}",
                file=sys.stderr,
            )
        return False, report

    if instructions_plan is not None:
        report["instructionTargets"] = [label for label, _path in instructions_plan.writes]
        report["instructionRemovals"] = [label for label, _path in instructions_plan.removes]
        report["instructionConflicts"] = list(instructions_plan.conflicts)
    if skills_plan is not None:
        report["skills"] = list(skills_plan.skills)
        for label, link, _target in (*skills_plan.links, *skills_plan.relinks):
            report["skillLinks"].setdefault(label, []).append(link.name)
        for label, link in skills_plan.unlinks:
            report["skillRemovals"].setdefault(label, []).append(link.name)
        report["skillConflicts"] = {
            label: list(names) for label, names in skills_plan.conflicts.items()
        }

    next_state = dict(state)
    next_state.update(
        {
            "version": 1,
            "accountInstructionsEnabled": want_instructions,
            "accountSkillsEnabled": want_skills,
            "managedInstructions": (
                instructions_plan.managed
                if instructions_plan is not None
                else state["managedInstructions"]
            ),
            "managedSkills": (
                skills_plan.managed
                if skills_plan is not None
                else state["managedSkills"]
            ),
        }
    )
    state_changed = any(
        next_state.get(key) != state.get(key)
        for key in next_state
        if key != "updatedAt"
    )
    if dry_run:
        return True, report

    try:
        if instructions_plan is not None:
            backup_root = _backup_claude_shared_instructions(
                [*instructions_plan.writes, *instructions_plan.removes]
            )
            report["backup"] = str(backup_root) if backup_root else None
            apply_claude_shared_instructions(instructions_plan, source_bytes)
        if skills_plan is not None:
            apply_claude_shared_skills(skills_plan)
        if state_changed:
            next_state["updatedAt"] = now_iso()
            write_json_atomic(claude_shared_files_state_path(), next_state)
    except (OSError, ValueError) as exc:
        if not quiet:
            print(f"Error: shared Claude files sync failed: {exc}", file=sys.stderr)
        return False, report
    return True, report


def release_claude_shared_files(home: Path) -> None:
    """Detach a node that is going away from the account's shared files.

    Its skill links are removed, so the archived directory no longer reaches
    into the account's skill directories. The instructions copy is an ordinary
    file and stays in the archive; only its record is dropped.
    """

    state = load_claude_shared_files_state()
    plan = plan_claude_shared_skills(None, [("node", home)], state["managedSkills"])
    apply_claude_shared_skills(plan)
    instructions = dict(state["managedInstructions"])
    instructions.pop(
        claude_shared_path_key(home / CLAUDE_SHARED_INSTRUCTIONS_FILE_NAME), None
    )
    if (
        plan.managed == state["managedSkills"]
        and instructions == state["managedInstructions"]
    ):
        return
    state["managedSkills"] = plan.managed
    state["managedInstructions"] = instructions
    state["updatedAt"] = now_iso()
    write_json_atomic(claude_shared_files_state_path(), state)


def _print_claude_shared_groups(title: str, groups: dict[str, list[str]]) -> None:
    if not groups:
        print(f"{title}: (none)")
        return
    print(f"{title}:")
    for target, names in groups.items():
        print(f"  {target}: {', '.join(names)}")


def _print_claude_shared_files_report(report: dict[str, Any]) -> None:
    dry_run = report.get("dryRun")
    update = "Would update" if dry_run else "Updated"
    remove = "Would remove" if dry_run else "Removed"

    status = "enabled" if report.get("instructionsEnabled") else "disabled"
    print(f"Account instructions sharing: {status}")
    changed = report.get("instructionTargets") or []
    print(f"{update} instruction copies: {', '.join(changed) if changed else '(none)'}")
    removed = report.get("instructionRemovals") or []
    if removed:
        print(f"{remove} instruction copies: {', '.join(removed)}")
    for target in report.get("instructionConflicts") or []:
        print(
            f"Conflict in '{target}' (kept target-local): CLAUDE.md",
            file=sys.stderr,
        )

    status = "enabled" if report.get("skillsEnabled") else "disabled"
    print(f"Account skills sharing: {status}")
    names = report.get("skills") or []
    print(f"Shared skills: {', '.join(names) if names else '(none)'}")
    _print_claude_shared_groups(f"{update} skill links", report.get("skillLinks") or {})
    if report.get("skillRemovals"):
        _print_claude_shared_groups(f"{remove} skill links", report["skillRemovals"])
    for target, kept in (report.get("skillConflicts") or {}).items():
        print(
            f"Conflict in '{target}' (kept target-local): {', '.join(kept)}",
            file=sys.stderr,
        )

    for warning in report.get("warnings") or []:
        print(f"Warning: {warning}", file=sys.stderr)
    if report.get("backup"):
        print(f"Backup: {report['backup']}")


def _print_claude_shared_files_status(state: dict[str, Any]) -> None:
    status = "enabled" if state.get("accountInstructionsEnabled") is True else "disabled"
    print(f"Account instructions sharing: {status}")
    print(f"Instructions source: {claude_account_instructions_path()}")
    print(f"Managed instruction copies: {len(state.get('managedInstructions') or {})}")
    status = "enabled" if state.get("accountSkillsEnabled") is True else "disabled"
    print(f"Account skills sharing: {status}")
    print(f"Skills source: {claude_account_skills_path()}")
    print(f"Managed skill links: {len(state.get('managedSkills') or {})}")


def refresh_claude_shared(config: dict[str, Any], name: str | None = None) -> bool:
    """Refresh every enabled account-sharing component before a launch.

    A failed MCP refresh stops the launch, as it always has. Claude starts fine
    without fresh instructions or skills, so a failure there is reported and
    the node keeps what it already has. ``name`` is the node being launched;
    content it keeps instead of the account version is pointed out, because a
    node that silently stops following the account is easy to miss.
    """

    mcp_ok, _mcp_report = sync_claude_shared_mcp(config)
    if not mcp_ok:
        return False
    ok, report = sync_claude_shared_files(config)
    for warning in report.get("warnings") or []:
        print(f"Warning: {warning}", file=sys.stderr)
    if not ok:
        print(
            "Warning: launching with the node's existing instructions and skills.",
            file=sys.stderr,
        )
        return True
    label = f"node:{name}"
    if label in (report.get("instructionConflicts") or []):
        print(
            f"Warning: node '{name}' keeps its own edited CLAUDE.md, so account "
            "instructions are not synced to it. Remove that file to resume "
            "syncing, or copy it over the account file to keep its changes.",
            file=sys.stderr,
        )
    kept_skills = (report.get("skillConflicts") or {}).get(label)
    if kept_skills:
        print(
            f"Warning: node '{name}' keeps its own copy of these skills instead "
            f"of the account version: {', '.join(kept_skills)}.",
            file=sys.stderr,
        )
    return True


def claude_shared_main(args: list[str]) -> int:
    action = args[0] if args else "status"
    flags = set(args[1:])
    allowed_flags = {"--account", "--dry-run", "--all", *CLAUDE_SHARED_COMPONENT_FLAGS}
    if action not in {"enable", "sync", "status", "disable"} or not flags.issubset(
        allowed_flags
    ):
        print(
            "Usage: apiclaude shared <enable|sync|status|disable> [--account] "
            "[--mcp] [--instructions] [--skills] [--all] [--dry-run]",
            file=sys.stderr,
        )
        return 1
    if action == "enable" and "--account" not in flags:
        print(
            "Error: shared enable requires --account to authorize reading the "
            "account Claude configuration (~/.claude.json, ~/.claude/CLAUDE.md, "
            "~/.claude/skills).",
            file=sys.stderr,
        )
        return 1

    components = {
        component
        for flag, component in CLAUDE_SHARED_COMPONENT_FLAGS.items()
        if flag in flags
    }
    if "--all" in flags:
        components = set(CLAUDE_SHARED_COMPONENT_FLAGS.values())
    if components and action in {"sync", "status"}:
        print(
            f"Error: shared {action} covers every enabled component and does "
            "not take --mcp, --instructions, --skills or --all.",
            file=sys.stderr,
        )
        return 1

    state = load_claude_shared_mcp_state()
    files_state = load_claude_shared_files_state()
    if action == "status":
        report = {
            "enabled": state.get("accountMcpEnabled") is True,
            "servers": list((state.get("managedServers") or {}).keys()),
            "changedTargets": [],
            "conflicts": {},
            "dryRun": False,
        }
        _print_claude_shared_mcp_report(report)
        print(f"Source: {state.get('source') or claude_account_mcp_config_path()}")
        _print_claude_shared_files_status(files_state)
        return 0

    file_components = components & {"instructions", "skills"}
    if action == "sync":
        mcp_selected = state.get("accountMcpEnabled") is True
        files_selected = (
            files_state.get("accountInstructionsEnabled") is True
            or files_state.get("accountSkillsEnabled") is True
        )
        if not mcp_selected and not files_selected:
            print(
                "Error: account sharing is disabled. Run "
                "'apiclaude shared enable --account' first.",
                file=sys.stderr,
            )
            return 1
    else:
        # Without a component flag, enable and disable keep their original
        # MCP-only meaning.
        mcp_selected = "mcp" in components or not components
        files_selected = bool(file_components)

    config = load_claude_config()
    requested_enabled = True if action == "enable" else False if action == "disable" else None
    dry_run = "--dry-run" in flags
    ok = True
    if mcp_selected:
        ok, report = sync_claude_shared_mcp(
            config,
            enabled=requested_enabled,
            dry_run=dry_run,
        )
        if ok:
            _print_claude_shared_mcp_report(report)
            if action == "enable" and not report.get("dryRun"):
                print(
                    "Future ApiClaude isolated nodes will refresh shared MCP servers "
                    "from the account user config."
                )
    if ok and files_selected:
        ok, files_report = sync_claude_shared_files(
            config,
            instructions=requested_enabled if "instructions" in file_components else None,
            skills=requested_enabled if "skills" in file_components else None,
            dry_run=dry_run,
        )
        if ok:
            _print_claude_shared_files_report(files_report)
            if action == "enable" and not dry_run:
                print(
                    "Future ApiClaude launches will refresh the shared instructions "
                    "and skill links from the account directory."
                )
    return 0 if ok else 1


def ensure_claude_codex_bridge_settings(home: Path) -> None:
    settings_path = home / "settings.json"
    if settings_path.exists():
        settings = json.loads(settings_path.read_text(encoding="utf-8-sig"))
        if not isinstance(settings, dict):
            raise ValueError("settings.json must contain a JSON object")
    else:
        settings = {}

    skill_overrides = settings.get("skillOverrides")
    if skill_overrides is None:
        skill_overrides = {}
    elif not isinstance(skill_overrides, dict):
        raise ValueError("settings.json skillOverrides must contain a JSON object")
    if "claude-api" in skill_overrides:
        return

    settings["skillOverrides"] = {
        **skill_overrides,
        "claude-api": "user-invocable-only",
    }
    write_json(settings_path, settings)


def migrate_claude_secrets(config: dict[str, Any], store: SecureStore) -> bool:
    changed = False
    for name, node in (config.get("nodes") or {}).items():
        token = clean_hidden_prefix(node.get("token", ""))
        if not token:
            continue
        credential_id = node.get("credential_id") or claude_credential_id(name)
        store.set(credential_id, token)
        if store.get(credential_id) != token:
            raise SecureStoreError(f"Failed to verify migrated credential '{credential_id}'")
        node["credential_id"] = credential_id
        node.pop("token", None)
        changed = True
    return changed


def migrate_claude_proxy_settings(config: dict[str, Any]) -> bool:
    changed = False
    for node in (config.get("nodes") or {}).values():
        if not isinstance(node, dict):
            continue
        proxy_url = claude_node_proxy_url(node)
        proxy_enabled = claude_node_proxy_enabled(node)
        if node.get("proxy_url") != proxy_url:
            node["proxy_url"] = proxy_url
            changed = True
        if node.get("proxy_enabled") is not proxy_enabled:
            node["proxy_enabled"] = proxy_enabled
            changed = True
    return changed


def get_claude_secret(name: str, node: dict[str, Any]) -> str:
    credential_id = node.get("credential_id") or claude_credential_id(name)
    if "apiKeys" in node or "api_keys" in node:
        from claude_api_keys import node_keys
        from codex_api_keys import ApiKeyError, _read

        try:
            node_keys(node)
            return _read(credential_id, sys.modules[__name__])
        except ApiKeyError:
            raise SecureStoreError("Invalid named Claude API key or registration; credentials were retained.") from None
    return SECRET_STORE.get(credential_id)


def show_claude_nodes(config: dict[str, Any]) -> None:
    nodes = config.get("nodes") or {}
    if not nodes:
        print("No Claude API nodes saved. Use 'apiclaude add' to add one.")
        return
    current = config.get("current")
    for index, (name, node) in enumerate(nodes.items(), 1):
        marker = " [current]" if name == current else ""
        if node.get("archivedAt"):
            marker += " [archived]"
        print(f"[{index}] {name}{marker}")
        if is_claude_codex_bridge(node):
            print(
                f"    Codex bridge: {node.get('codex_profile')} "
                f"(model={node.get('model')})"
            )
        else:
            print(f"    Base URL: {node.get('base_url')}")
        if claude_node_isolation(node) == "isolated":
            print(f"    Mode: isolated ({claude_node_home(name, node)})")
        else:
            print(f"    Mode: shared ({HOME / '.claude'})")
        proxy_status = "enabled" if claude_node_proxy_enabled(node) else "disabled"
        print(f"    Proxy: {proxy_status} ({claude_node_proxy_url(node)})")
        print(f"    Last used: {node.get('lastUsedAt') or '-'}")
        if is_claude_codex_bridge(node):
            print("    Token: managed by the referenced Codex profile")
        else:
            print("    Token: stored")


def claude_desktop_models_main(args: list[str]) -> int:
    if not args or args[0] in {"-h", "--help"}:
        print(
            "Usage: apiclaude desktop-models NODE "
            "[MODEL ... | --auto] [--1m | --standard]"
        )
        return 0 if args else 1
    name = clean_hidden_prefix(args[0])
    config = load_claude_config()
    node = (config.get("nodes") or {}).get(name)
    if not node:
        print(f"Error: Claude node '{name}' was not found.", file=sys.stderr)
        return 1

    values = args[1:]
    if not values:
        try:
            configured = normalize_claude_desktop_models(
                node.get("desktop_models")
            )
            discovered = normalize_claude_desktop_models(
                node.get("desktop_discovered_models")
            )
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        if configured:
            mode = "explicit override"
        elif is_claude_codex_bridge(node):
            mode = "compatibility route only"
        else:
            mode = "automatic discovery"
        print(f"Claude Desktop models for '{name}'")
        print(f"Mode: {mode}")
        print(
            "Configured: "
            + (", ".join(configured) if configured else "(none)")
        )
        print(
            "Last discovered: "
            + (", ".join(discovered) if discovered else "(none)")
        )
        print(
            "Discovered at: "
            + str(node.get("desktop_models_discovered_at") or "-")
        )
        print(
            "Context: "
            + (
                "prefer 1M (default for native nodes)"
                if claude_desktop_models_support_1m(node)
                else "standard"
            )
        )
        return 0

    unknown_options = [
        value
        for value in values
        if value.startswith("--")
        and value not in {"--auto", "--1m", "--standard"}
    ]
    if unknown_options:
        print(
            "Error: unknown desktop-models option: " + unknown_options[0],
            file=sys.stderr,
        )
        return 1
    if "--1m" in values and "--standard" in values:
        print("Error: --1m and --standard are mutually exclusive.", file=sys.stderr)
        return 1
    if "--1m" in values and is_claude_codex_bridge(node):
        print(
            "Error: --1m is only supported for native Claude nodes; "
            "Codex/CPA bridge nodes use standard context.",
            file=sys.stderr,
        )
        return 1
    use_auto = "--auto" in values
    model_values = [value for value in values if not value.startswith("--")]
    if use_auto and model_values:
        print(
            "Error: --auto cannot be combined with explicit model IDs.",
            file=sys.stderr,
        )
        return 1
    if use_auto:
        node.pop("desktop_models", None)
        if "--1m" in values:
            node["desktop_models_support_1m"] = True
        elif "--standard" in values:
            node["desktop_models_support_1m"] = False
        save_claude_config(config)
        restored = (
            "the compatibility route"
            if is_claude_codex_bridge(node)
            else "automatic discovery"
        )
        context = (
            "1M context"
            if claude_desktop_models_support_1m(node)
            else "standard context"
        )
        print(f"Claude Desktop node '{name}' now uses {restored} with {context}.")
        return 0
    if not model_values:
        if "--1m" in values:
            node["desktop_models_support_1m"] = True
        else:
            node["desktop_models_support_1m"] = False
        save_claude_config(config)
        context = "1M" if claude_desktop_models_support_1m(node) else "standard"
        print(f"Claude Desktop node '{name}' now uses {context} context.")
        return 0
    try:
        configured = normalize_claude_desktop_models(model_values)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    if not configured:
        print("Error: at least one Desktop model is required.", file=sys.stderr)
        return 1
    invalid = [model for model in configured if not model.startswith("claude-")]
    if invalid:
        print(
            "Error: native Claude Desktop models must start with 'claude-': "
            + ", ".join(invalid),
            file=sys.stderr,
        )
        return 1
    node["desktop_models"] = configured
    if "--1m" in values:
        node["desktop_models_support_1m"] = True
    elif "--standard" in values:
        node["desktop_models_support_1m"] = False
    save_claude_config(config)
    print(
        f"Saved {len(configured)} Claude Desktop model(s) for '{name}': "
        + ", ".join(configured)
    )
    return 0


def add_claude_node(config: dict[str, Any], requested: str | None = None) -> int:
    from claude_api_keys import node_keys, read_hidden_key, set_node_keys, staged_credential

    print("Add or update a Claude API node")
    name = (requested or input("Node name: ")).strip()
    if not name:
        print("Error: node name cannot be empty.", file=sys.stderr)
        return 1
    existing = (config.get("nodes") or {}).get(name)
    if existing is not None and name in profile_archive.read(CLAUDE_CONFIG_PATH):
        print("Error: that node is archived. Restore it before editing or use a new name.", file=sys.stderr)
        return 1
    if existing is not None and input(f"Node '{name}' exists. Overwrite? (y/N): ").strip().lower() != "y":
        print("Cancelled.")
        return 0
    keys = node_keys(existing or {})
    base_url = clean_hidden_prefix(input("ANTHROPIC_BASE_URL: "))
    if keys and base_url.rstrip("/") != str(existing.get("base_url", "")).rstrip("/"):
        print("Error: use the existing base URL when updating a key on a multi-key node.", file=sys.stderr)
        return 1
    if keys:
        token = clean_hidden_prefix(read_hidden_key(getpass, "ANTHROPIC_AUTH_TOKEN: "))
    else:
        token = clean_hidden_prefix(getpass("ANTHROPIC_AUTH_TOKEN: "))
    if not base_url or not token:
        print("Error: base URL and token cannot be empty.", file=sys.stderr)
        return 1
    default_mode = claude_node_isolation(existing) if existing else "isolated"
    mode_choice = input(f"Config mode, isolated/shared [{default_mode}]: ").strip().lower()
    if not mode_choice:
        mode = default_mode
    elif mode_choice in ("isolated", "i"):
        mode = "isolated"
    elif mode_choice in ("shared", "s"):
        mode = "shared"
    else:
        print("Error: config mode must be 'isolated' or 'shared'.", file=sys.stderr)
        return 1
    default_proxy_enabled = (
        claude_node_proxy_enabled(existing) if existing is not None else True
    )
    proxy_default = "Y/n" if default_proxy_enabled else "y/N"
    proxy_choice = input(
        f"Use proxy {DEFAULT_CLAUDE_PROXY_URL}? [{proxy_default}]: "
    ).strip().lower()
    if not proxy_choice:
        proxy_enabled = default_proxy_enabled
    elif proxy_choice in ("y", "yes"):
        proxy_enabled = True
    elif proxy_choice in ("n", "no"):
        proxy_enabled = False
    else:
        print("Error: proxy choice must be 'y' or 'n'.", file=sys.stderr)
        return 1
    node: dict[str, Any] = {
        **(existing if keys else {}),
        "base_url": base_url,
        "isolation": mode,
        "proxy_enabled": proxy_enabled,
        "proxy_url": (
            claude_node_proxy_url(existing)
            if existing is not None
            else DEFAULT_CLAUDE_PROXY_URL
        ),
        "lastUsedAt": existing.get("lastUsedAt") if existing else None,
    }
    if existing and existing.get("home"):
        node["home"] = existing["home"]
    if mode == "isolated" and not node.get("home"):
        node["home"] = default_claude_node_home(config, name)
    with _edit_claude_node(config, name) as save:
        config.setdefault("nodes", {})[name] = node
        if not config.get("current"):
            config["current"] = name
        if keys:
            previous = node["credential_id"]
            with staged_credential(SECRET_STORE, token) as reference:
                for item in keys:
                    if item["credentialId"] == previous:
                        item["credentialId"] = reference
                        break
                set_node_keys(node, keys)
                node["credential_id"] = reference
                save(config)
            stored = _read_claude_config()["nodes"][name]
            if stored.get("credential_id") != reference or node_keys(stored) != keys:
                raise ValueError("Could not verify the updated key registration. Both credentials were retained.")
            SECRET_STORE.clear(previous)
        else:
            credential_id = claude_credential_id(name)
            SECRET_STORE.set(credential_id, token)
            node["credential_id"] = credential_id
            save(config)
    if not refresh_claude_shared(config, name):
        return 1
    print(f"Saved Claude node '{name}' ({mode}).")
    return 0


def add_claude_codex_bridge(
    config: dict[str, Any],
    codex_profile_name: str,
    *,
    node_name: str | None = None,
    model: str | None = None,
    cpa_executable: Path | None = None,
    proxy_url: str | None = None,
    desktop_models: list[str] | None = None,
) -> int:
    profiles = load_codex_profiles()
    profile = find_profile(profiles, clean_hidden_prefix(codex_profile_name))
    if profile and profile.get("type", "api_key") != "api_key":
        print("Error: ChatGPT profiles cannot be used by the CPA bridge.", file=sys.stderr)
        return 1
    if not profile:
        print(
            f"Error: Codex profile '{codex_profile_name}' was not found.",
            file=sys.stderr,
        )
        return 1
    if not is_safe_api_profile_home(profile):
        print(
            "Error: refusing to bridge a Codex profile outside ~/.codex-api.",
            file=sys.stderr,
        )
        return 1

    name = clean_hidden_prefix(node_name or f"codex-{profile.get('name')}")
    if not name:
        print("Error: bridge node name cannot be empty.", file=sys.stderr)
        return 1
    existing = (config.get("nodes") or {}).get(name)
    if existing is not None and name in profile_archive.read(CLAUDE_CONFIG_PATH):
        print("Error: that node is archived. Restore it before editing or use a new name.", file=sys.stderr)
        return 1
    if existing and not is_claude_codex_bridge(existing):
        print(
            f"Error: Claude node '{name}' already exists and is not a Codex bridge.",
            file=sys.stderr,
        )
        return 1

    selected_model = clean_hidden_prefix(
        model or extract_model_from_config(codex_profile_home(profile))
    )
    if not selected_model:
        print("Error: bridge model cannot be empty.", file=sys.stderr)
        return 1
    if cpa_executable is None:
        print(
            "Error: --cpa-exe is required for a new CPA bridge node.",
            file=sys.stderr,
        )
        return 1
    resolved_cpa_executable = cpa_executable.expanduser().resolve()
    if not resolved_cpa_executable.is_file():
        print(
            f"Error: CPA executable was not found: {resolved_cpa_executable}",
            file=sys.stderr,
        )
        return 1

    node: dict[str, Any] = {
        "type": "codex_bridge",
        "codex_profile": str(profile.get("id") or profile.get("name")),
        "model": selected_model,
        "gateway": "cpa",
        "cpa_executable": str(resolved_cpa_executable),
        "isolation": "isolated",
        "lastUsedAt": existing.get("lastUsedAt") if existing else None,
    }
    cleaned_proxy_url = clean_hidden_prefix(proxy_url or "")
    if cleaned_proxy_url.lower() == "direct":
        node["proxy_enabled"] = False
        node["proxy_url"] = (
            claude_node_proxy_url(existing)
            if existing is not None
            else DEFAULT_CLAUDE_PROXY_URL
        )
    elif cleaned_proxy_url:
        node["proxy_enabled"] = True
        node["proxy_url"] = cleaned_proxy_url
    else:
        node["proxy_enabled"] = (
            claude_node_proxy_enabled(existing) if existing is not None else True
        )
        node["proxy_url"] = (
            claude_node_proxy_url(existing)
            if existing is not None
            else DEFAULT_CLAUDE_PROXY_URL
        )
    requested_desktop_models = (
        desktop_models
        if desktop_models is not None
        else (existing or {}).get("desktop_models")
    )
    try:
        normalized_desktop_models = normalize_claude_desktop_models(
            requested_desktop_models
        )
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    if normalized_desktop_models:
        node["desktop_models"] = normalized_desktop_models
    if existing and existing.get("home"):
        node["home"] = existing["home"]
    else:
        node["home"] = default_claude_node_home(config, name)
    if not is_safe_claude_node_home(name, node):
        print(
            f"Error: refusing unsafe isolated config dir for bridge node '{name}'.",
            file=sys.stderr,
        )
        return 1

    config.setdefault("nodes", {})[name] = node
    if not config.get("current"):
        config["current"] = name
    save_claude_config(config)
    if not refresh_claude_shared(config, name):
        return 1
    print(
        f"Saved isolated Claude bridge node '{name}' from Codex profile "
        f"'{profile.get('name')}' (model={selected_model}, "
        f"desktop_models={len(normalized_desktop_models)})."
    )
    return 0


def remove_claude_node(config: dict[str, Any], name: str | None) -> int:
    visible = profile_archive.claude_view(CLAUDE_CONFIG_PATH, config)
    nodes = visible["nodes"]
    if not nodes and not name:
        print("No active nodes. Use 'apiclaude list --archived' to see archived nodes.")
        return 0
    if not name:
        show_claude_nodes(visible)
        choice = input("Remove which node number or name: ").strip()
        if choice.isdigit() and 1 <= int(choice) <= len(nodes):
            name = list(nodes.keys())[int(choice) - 1]
        else:
            name = choice
    if not name:
        print("Error: specify node name.", file=sys.stderr)
        return 1
    if name not in nodes:
        print(f"Error: no active node '{name}'. Restore archived nodes before removal.", file=sys.stderr)
        return 1
    if input(f"Remove '{name}'? Type YES to confirm: ") != "YES":
        print("Cancelled.")
        return 0
    with _edit_claude_node(config, name) as save:
        return _remove_claude_node_locked(config, name, save)


def _remove_claude_node_locked(
    config: dict[str, Any], name: str, save: Callable[[dict[str, Any]], None],
) -> int:
    from claude_api_keys import node_keys

    nodes = config["nodes"]
    node = nodes[name]
    credentials = []
    if not is_claude_codex_bridge(node):
        credentials = [item["credentialId"] for item in node_keys(node)]
        if not credentials:
            credentials = [node.get("credential_id") or claude_credential_id(name)]
    archived_path: Path | None = None
    if claude_node_isolation(node) == "isolated":
        if not is_safe_claude_node_home(name, node):
            print(
                f"Error: refusing unsafe isolated config dir of '{name}'.",
                file=sys.stderr,
            )
            return 1
        home = claude_node_home(name, node)
        if home.exists():
            CLAUDE_ARCHIVE_ROOT.mkdir(parents=True, exist_ok=True)
            archive_path = (
                CLAUDE_ARCHIVE_ROOT
                / f"{slugify(name)}-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
            )
            archive_base = archive_path
            suffix = 2
            while archive_path.exists():
                archive_path = Path(f"{archive_base}-{suffix}")
                suffix += 1
            try:
                release_claude_shared_files(home)
                shutil.move(str(home), str(archive_path))
            except OSError as exc:
                print(
                    f"Error: failed to archive Claude node '{name}': {exc}",
                    file=sys.stderr,
                )
                return 1
            archived_path = archive_path
    current = config.get("current")
    del nodes[name]
    if current == name:
        config["current"] = None
    try:
        save(config)
    except (OSError, ValueError):
        nodes[name] = node
        config["current"] = current
        if archived_path is not None and not home.exists():
            try:
                shutil.move(str(archived_path), str(home))
            except OSError:
                print(f"Error: could not restore the retained archive at {archived_path} to {home}.", file=sys.stderr)
        raise
    cleanup_failed = False
    for reference in credentials:
        try:
            SECRET_STORE.clear(reference)
        except (OSError, SecureStoreError):
            cleanup_failed = True
    if archived_path is not None:
        print(f"Archived node config dir to {archived_path}")
    if cleanup_failed:
        print("Error: node was unregistered but some credentials could not be cleared.", file=sys.stderr)
        return 1
    print(f"Removed Claude node '{name}'.")
    return 0


def select_claude_node(config: dict[str, Any]) -> str | None:
    visible = profile_archive.claude_view(CLAUDE_CONFIG_PATH, config)
    nodes = visible["nodes"]
    if not nodes:
        print("No active Claude API nodes. Use 'apiclaude add' or 'apiclaude restore NAME'.")
        return None
    if len(nodes) == 1:
        return next(iter(nodes.keys()))
    show_claude_nodes(visible)
    hidden = len(config.get("nodes") or {}) - len(nodes)
    if hidden:
        print(f"Archived: {hidden} (apiclaude list --archived)")
    current = visible.get("current")
    prompt = f"Choose number or name [{current}]: " if current else "Choose number or name: "
    choice = input(prompt).strip()
    if not choice and current in nodes:
        return current
    if choice.isdigit() and 1 <= int(choice) <= len(nodes):
        return list(nodes.keys())[int(choice) - 1]
    if choice in nodes:
        return choice
    print(f"Error: Claude node '{choice}' was not found.", file=sys.stderr)
    return None


def run_claude_codex_bridge_node(
    config: dict[str, Any],
    name: str,
    node: dict[str, Any],
    claude_args: list[str],
) -> int:
    profiles = load_codex_profiles()
    profile_name = str(node.get("codex_profile") or "")
    profile = find_profile(profiles, profile_name)
    if not profile:
        print(
            f"Error: bridge node '{name}' references missing Codex profile "
            f"'{profile_name}'.",
            file=sys.stderr,
        )
        return 1
    if not is_safe_api_profile_home(profile):
        print(
            f"Error: bridge node '{name}' references an unsafe Codex profile.",
            file=sys.stderr,
        )
        return 1
    try:
        api_key = clean_hidden_prefix(get_codex_secret(profile))
    except (KeyError, SecureStoreError):
        print(
            f"Error: Codex profile '{profile.get('name')}' has no saved API key.",
            file=sys.stderr,
        )
        return 1
    model = clean_hidden_prefix(str(node.get("model") or ""))
    if not model:
        print(f"Error: bridge node '{name}' has no model.", file=sys.stderr)
        return 1
    home = ensure_claude_node_home(config, name, node)
    if home is None:
        return 1
    try:
        ensure_claude_codex_bridge_settings(home)
        prepare_claude_gateway_mcp_config(home)
    except (ClaudeDesktopError, OSError, UnicodeError, ValueError) as exc:
        print(
            f"Error: failed to configure bridge node settings for '{name}': {exc}",
            file=sys.stderr,
        )
        return 1

    upstream_base_url = clean_hidden_prefix(
        str(profile.get("baseUrl") or DEFAULT_CODEX_BASE_URL)
    ).rstrip("/")
    if not ensure_codex_vision_worker(profile):
        return 1
    if codex_vision_config(profile) is not None:
        upstream_base_url = codex_vision_proxy_base_url(profile).rstrip("/")
    try:
        gateway = str(node.get("gateway") or "litellm")
        if gateway == "cpa":
            cpa_executable = clean_hidden_prefix(
                str(node.get("cpa_executable") or "")
            )
            if not cpa_executable:
                print(
                    f"Error: CPA bridge node '{name}' has no CPA executable.",
                    file=sys.stderr,
                )
                return 1
            bridge_context = cpa_bridge(
                upstream_base_url=upstream_base_url,
                upstream_api_key=api_key,
                model=model,
                cpa_executable=cpa_executable,
                proxy_url=claude_node_effective_proxy(node),
            )
        else:
            bridge_context = litellm_bridge(
                upstream_base_url=upstream_base_url,
                upstream_api_key=api_key,
                model=model,
            )
        with bridge_context as endpoint:
            env = {
                "ANTHROPIC_BASE_URL": endpoint.base_url,
                "ANTHROPIC_AUTH_TOKEN": endpoint.token,
                "ANTHROPIC_MODEL": model,
                "ANTHROPIC_DEFAULT_OPUS_MODEL": model,
                "ANTHROPIC_DEFAULT_SONNET_MODEL": model,
                "ANTHROPIC_DEFAULT_HAIKU_MODEL": model,
                "CLAUDE_CODE_SUBAGENT_MODEL": model,
                "CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS": "1",
                "CLAUDE_CODE_DISABLE_ADAPTIVE_THINKING": "1",
                "CLAUDE_CODE_ATTRIBUTION_HEADER": "0",
                "CLAUDE_CONFIG_DIR": str(home),
            }
            if (
                endpoint.hosted_search_url
                and endpoint.hosted_search_token
                and endpoint.hosted_search_model
            ):
                env.update(
                    {
                        "APICLAUDE_WEB_SEARCH_BASE_URL": endpoint.hosted_search_url,
                        "APICLAUDE_WEB_SEARCH_TOKEN": endpoint.hosted_search_token,
                        "APICLAUDE_WEB_SEARCH_MODEL": endpoint.hosted_search_model,
                    }
                )
            config["current"] = name
            node["lastUsedAt"] = now_iso()
            save_claude_config(config)
            print(
                f"Using Claude bridge node '{name}' "
                f"(gateway={gateway}, Codex profile={profile.get('name')}, "
                f"model={model}, "
                f"isolated: {home})"
            )
            return run_command(
                "claude",
                claude_args,
                env=env,
                env_remove=CLAUDE_PROFILE_ENV,
            )
    except BridgeStartupError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


def claude_desktop_profile_home(name: str, node: dict[str, Any]) -> Path | None:
    candidate = CLAUDE_DESKTOP_DATA_ROOT / claude_node_slug(name, node)
    try:
        resolved = candidate.resolve()
        root = CLAUDE_DESKTOP_DATA_ROOT.resolve()
    except (OSError, RuntimeError, ValueError):
        return None
    if resolved != candidate.absolute() or not resolved.is_relative_to(root):
        return None
    return candidate


def claude_desktop_config_home(name: str, node: dict[str, Any]) -> Path | None:
    if (
        not is_claude_codex_bridge(node)
        and claude_node_isolation(node) != "isolated"
    ):
        return (HOME / ".claude").resolve()
    if not is_safe_claude_node_home(name, node):
        return None
    return claude_node_home(name, node).resolve()


def resolve_claude_desktop_bridge(
    config: dict[str, Any],
    name: str,
) -> tuple[dict[str, Any], dict[str, Any], str, str, str] | None:
    node = (config.get("nodes") or {}).get(name)
    if not node:
        print(f"Error: Claude node '{name}' was not found.", file=sys.stderr)
        return None
    if not is_claude_codex_bridge(node) or node.get("gateway") != "cpa":
        print(
            "Error: --desktop currently requires a CPA-backed Codex bridge node.",
            file=sys.stderr,
        )
        return None
    profile_name = clean_hidden_prefix(str(node.get("codex_profile") or ""))
    profile = find_profile(load_codex_profiles(), profile_name)
    if not profile or not is_safe_api_profile_home(profile):
        print(
            f"Error: bridge node '{name}' references a missing or unsafe Codex profile.",
            file=sys.stderr,
        )
        return None
    model = clean_hidden_prefix(str(node.get("model") or ""))
    cpa_executable = clean_hidden_prefix(str(node.get("cpa_executable") or ""))
    if not model or not cpa_executable:
        print(f"Error: bridge node '{name}' is incomplete.", file=sys.stderr)
        return None
    upstream_base_url = clean_hidden_prefix(
        str(profile.get("baseUrl") or DEFAULT_CODEX_BASE_URL)
    ).rstrip("/")
    return node, profile, model, cpa_executable, upstream_base_url


def resolve_claude_desktop_node(
    config: dict[str, Any],
    name: str,
) -> dict[str, Any] | None:
    node = (config.get("nodes") or {}).get(name)
    if not node:
        print(f"Error: Claude node '{name}' was not found.", file=sys.stderr)
        return None
    if is_claude_codex_bridge(node):
        return node if resolve_claude_desktop_bridge(config, name) is not None else None
    base_url = clean_hidden_prefix(str(node.get("base_url") or ""))
    parsed = urlparse(base_url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        print(
            f"Error: Claude node '{name}' has an invalid Anthropic base URL.",
            file=sys.stderr,
        )
        return None
    return node


def _redact_desktop_worker_error(message: str, *secrets_to_hide: str) -> str:
    safe = str(message)
    for value in secrets_to_hide:
        if value:
            safe = safe.replace(value, "<redacted>")
    return safe[:4000]


def run_claude_desktop_worker(
    config: dict[str, Any],
    name: str,
    *,
    port: int | None = None,
    key_reference: str | None = None,
) -> int:
    if os.name != "nt":
        print("Error: Claude Desktop currently requires Windows.", file=sys.stderr)
        return 1
    profile_dir: Path | None = None
    claude_config_dir: Path | None = None
    upstream_api_key = ""
    local_token = ""
    desktop_process: subprocess.Popen[bytes] | None = None
    try:
        node = resolve_claude_desktop_node(config, name)
        if node is None:
            return 1
        credential_node = node
        if key_reference is not None:
            from claude_api_keys import node_keys

            if is_claude_codex_bridge(node) or not any(
                item["credentialId"] == key_reference for item in node_keys(node)
            ):
                raise ClaudeDesktopError("the selected API key changed. Restart this node and select an available key")
            credential_node = {**node, "credential_id": key_reference}
        try:
            desktop_models = normalize_claude_desktop_models(
                node.get("desktop_models")
            )
        except ValueError as exc:
            raise ClaudeDesktopError(str(exc)) from exc
        profile_dir = claude_desktop_profile_home(name, node)
        if profile_dir is None:
            raise ClaudeDesktopError("refusing an unsafe Claude Desktop profile path")
        claude_config_dir = claude_desktop_config_home(name, node)
        if claude_config_dir is None:
            raise ClaudeDesktopError("refusing an unsafe Claude config path")
        claude_config_dir.mkdir(parents=True, exist_ok=True)
        ensure_private_desktop_directory(profile_dir)
        executable = find_claude_desktop_executable()
        if executable is None:
            raise ClaudeDesktopError(
                "a healthy Claude Desktop MSIX package was not found; reinstall "
                "the official Windows app"
            )

        with desktop_instance_lock(profile_dir):
            clear_runtime_state(profile_dir)
            clear_startup_error(profile_dir)
            clear_desktop_stop_request(profile_dir)
            try:
                local_token = get_or_create_claude_desktop_bridge_token(name)
                if is_claude_codex_bridge(node):
                    resolved = resolve_claude_desktop_bridge(config, name)
                    if resolved is None:
                        return 1
                    node, profile, model, cpa_executable, upstream_base_url = resolved
                    upstream_api_key = clean_hidden_prefix(get_codex_secret(profile))
                else:
                    profile = None
                    model = ""
                    cpa_executable = ""
                    upstream_base_url = clean_hidden_prefix(
                        str(node.get("base_url") or "")
                    ).rstrip("/")
                    upstream_api_key = clean_hidden_prefix(
                        get_claude_secret(name, credential_node)
                    )
            except (KeyError, SecureStoreError) as exc:
                raise ClaudeDesktopError(
                    f"failed to load Desktop gateway credentials: {exc}"
                ) from exc

            native = profile is None
            if not native:
                if not ensure_codex_vision_worker(profile):
                    raise ClaudeDesktopError(
                        f"vision worker for '{profile.get('name')}' is unavailable"
                    )
                if codex_vision_config(profile) is not None:
                    upstream_base_url = codex_vision_proxy_base_url(profile).rstrip("/")
                bridge_context = cpa_bridge(
                    upstream_base_url=upstream_base_url,
                    upstream_api_key=upstream_api_key,
                    model=model,
                    cpa_executable=cpa_executable,
                    proxy_url=claude_node_effective_proxy(node),
                    listen_port=port,
                    local_token=local_token,
                    route_model=CLAUDE_DESKTOP_GATEWAY_MODEL,
                    extra_models=desktop_models,
                )
            else:
                bridge_context = anthropic_passthrough_bridge(
                    upstream_base_url=upstream_base_url,
                    upstream_api_key=upstream_api_key,
                    proxy_url=claude_node_effective_proxy(node),
                    listen_port=port,
                    local_token=local_token,
                    enable_1m=claude_desktop_models_support_1m(node),
                )

            with bridge_context as endpoint:
                if native:
                    if desktop_models:
                        active_models = desktop_models
                    else:
                        active_models = discover_anthropic_models(
                            gateway_base_url=endpoint.base_url,
                            local_token=local_token,
                        )
                        node["desktop_discovered_models"] = active_models
                        node["desktop_models_discovered_at"] = now_iso()
                        save_claude_config(config)
                    invalid_native_models = [
                        item
                        for item in active_models
                        if not item.startswith("claude-")
                    ]
                    if invalid_native_models:
                        raise ClaudeDesktopError(
                            "native Claude Desktop models must start with "
                            "'claude-': " + ", ".join(invalid_native_models)
                        )
                    model = active_models[0]
                    state_models = active_models
                    gateway_kind = "anthropic"
                else:
                    active_models = desktop_models
                    state_models = [
                        CLAUDE_DESKTOP_GATEWAY_MODEL,
                        *desktop_models,
                    ]
                    gateway_kind = "cpa"
                prepare_claude_desktop_profile(
                    profile_dir,
                    node_name=name,
                    gateway_base_url=endpoint.base_url,
                    local_token=local_token,
                    model=model,
                    route_model=CLAUDE_DESKTOP_GATEWAY_MODEL,
                    extra_models=desktop_models,
                    native_models=active_models if native else None,
                    native_models_support_1m=(
                        native and claude_desktop_models_support_1m(node)
                    ),
                    claude_config_dir=claude_config_dir,
                )
                if not refresh_claude_shared(config, name):
                    return 1
                migrated_sessions = migrate_claude_desktop_sessions(
                    profile_dir / CLAUDE_DESKTOP_CODE_CONFIG_DIR_NAME,
                    claude_config_dir,
                )
                desktop_process = launch_claude_desktop_process(
                    executable,
                    profile_dir,
                    web_search_base_url=endpoint.hosted_search_url,
                    web_search_token=endpoint.hosted_search_token,
                    web_search_model=endpoint.hosted_search_model,
                    claude_config_dir=claude_config_dir,
                )
                wait_for_claude_desktop_start(desktop_process)
                endpoint_port = urlparse(endpoint.base_url).port
                if endpoint_port is None:
                    raise ClaudeDesktopError("Desktop gateway URL has no port")
                write_runtime_state(
                    profile_dir,
                    {
                        "schemaVersion": 1,
                        "node": name,
                        "model": model,
                        "models": state_models,
                        "gateway": gateway_kind,
                        "workerPid": os.getpid(),
                        "desktopPid": desktop_process.pid,
                        "port": endpoint_port,
                        "baseUrl": endpoint.base_url,
                        "userDataDir": str(profile_dir.resolve()),
                        "effectiveUserDataDir": str(
                            claude_desktop_effective_user_data_dir(profile_dir)
                        ),
                        "claudeConfigDir": str(claude_config_dir),
                        "migratedSessions": len(migrated_sessions),
                        "startedAt": now_iso(),
                    },
                )
                print(
                    f"Claude Desktop worker ready for '{name}' "
                    f"(gateway={gateway_kind}, model={model}, "
                    f"desktop_models={len(active_models)}, "
                    f"port={endpoint_port}, pid={desktop_process.pid}).",
                    flush=True,
                )
                try:
                    monitor_claude_desktop_process(desktop_process, profile_dir)
                except KeyboardInterrupt:
                    close_claude_desktop_process(desktop_process)
                return 0
    except (BridgeStartupError, ClaudeDesktopAlreadyRunning, ClaudeDesktopError, OSError) as exc:
        message = _redact_desktop_worker_error(
            str(exc),
            upstream_api_key,
            local_token,
        )
        if profile_dir is not None:
            try:
                write_startup_error(profile_dir, message)
            except OSError:
                pass
        print(f"Error: {message}", file=sys.stderr, flush=True)
        return 1
    finally:
        if desktop_process is not None and desktop_process.poll() is None:
            close_claude_desktop_process(desktop_process)
        if profile_dir is not None:
            clear_runtime_state(profile_dir, worker_pid=os.getpid())
            clear_desktop_stop_request(profile_dir)


def _spawn_claude_desktop_worker(
    profile_dir: Path,
    name: str,
    *,
    port: int | None,
    key_reference: str | None = None,
) -> int:
    clear_runtime_state(profile_dir)
    clear_startup_error(profile_dir)
    clear_desktop_stop_request(profile_dir)
    log_path = worker_log_path(profile_dir)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable,
        str(Path(__file__).resolve()),
        "claude",
        "--desktop-worker",
        "--api-profile",
        name,
    ]
    if port is not None:
        command.extend(["--desktop-port", str(port)])
    if key_reference is not None:
        command.extend(["--key-reference", key_reference])
    environment = os.environ.copy()
    for key in (*CLAUDE_PROFILE_ENV, "OPENAI_API_KEY", "OPENAI_BASE_URL", "APICODEX_API_KEY"):
        environment.pop(key, None)
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    creationflags |= getattr(subprocess, "DETACHED_PROCESS", 0)
    creationflags |= getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    try:
        with log_path.open("w", encoding="utf-8") as log:
            worker = subprocess.Popen(
                command,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                env=environment,
                close_fds=True,
                creationflags=creationflags,
            )
    except OSError as exc:
        print(f"Error: failed to start the Desktop worker: {exc}", file=sys.stderr)
        return 1
    state, error = wait_for_worker_start(profile_dir, worker)
    if state is None:
        print(f"Error: {error or 'Desktop worker failed to start'}", file=sys.stderr)
        print(f"Worker log: {log_path}", file=sys.stderr)
        return 1
    print(
        f"Opened isolated Claude Desktop node '{name}' "
        f"(model={state.get('model')}, port={state.get('port')}, "
        f"pid={state.get('desktopPid')})."
    )
    print(
        "User data: "
        + str(state.get("effectiveUserDataDir") or state.get("userDataDir"))
    )
    return 0


def launch_claude_desktop_bridge(
    config: dict[str, Any],
    name: str,
    *,
    port: int | None = None,
    foreground: bool = False,
) -> int:
    if os.name != "nt":
        print("Error: Claude Desktop currently requires Windows.", file=sys.stderr)
        return 1
    if port is not None and not 1 <= port <= 65535:
        print("Error: --desktop-port must be between 1 and 65535.", file=sys.stderr)
        return 1
    node = resolve_claude_desktop_node(config, name)
    if node is None:
        return 1
    profile_dir = claude_desktop_profile_home(name, node)
    if profile_dir is None:
        print("Error: refusing an unsafe Claude Desktop profile path.", file=sys.stderr)
        return 1
    state = read_runtime_state(profile_dir)
    if runtime_is_active(state):
        print(
            f"Claude Desktop node '{name}' is already running "
            f"(pid={state.get('desktopPid')}, port={state.get('port')})."
        )
        return 0
    try:
        ensure_private_desktop_directory(profile_dir)
    except (ClaudeDesktopError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    if find_claude_desktop_executable() is None:
        print(
            "Error: a healthy Claude Desktop MSIX package was not found. "
            "Install or repair the official Windows app first.",
            file=sys.stderr,
        )
        return 1
    pinned_key = None
    if not is_claude_codex_bridge(node):
        from claude_api_keys import choose_for_launch, node_keys

        if not choose_for_launch(config, name, sys.modules[__name__]):
            return 1
        if node_keys(node):
            pinned_key = node["credential_id"]
    config["current"] = name
    node["lastUsedAt"] = now_iso()
    save_claude_config(config)
    if foreground:
        print(
            f"Starting Claude Desktop node '{name}' in foreground debug mode. "
            "Closing its window will stop the bridge."
        )
        return run_claude_desktop_worker(config, name, port=port)
    if pinned_key is not None:
        return _spawn_claude_desktop_worker(profile_dir, name, port=port, key_reference=pinned_key)
    return _spawn_claude_desktop_worker(profile_dir, name, port=port)


def show_claude_desktop_status(
    config: dict[str, Any],
    name: str | None = None,
) -> int:
    nodes = config.get("nodes") or {}
    selected = [name] if name else [
        node_name
        for node_name in nodes
    ]
    if name and name not in nodes:
        print(f"Error: Claude node '{name}' was not found.", file=sys.stderr)
        return 1
    print("Claude Desktop instances")
    print("NAME                 STATE     MODEL                 PID      PORT")
    for node_name in selected:
        node = nodes.get(node_name) or {}
        profile_dir = claude_desktop_profile_home(node_name, node)
        state = read_runtime_state(profile_dir) if profile_dir else None
        if runtime_is_active(state):
            status = "running"
        elif state:
            status = "stale"
        else:
            status = "stopped"
        configured_models = node.get("desktop_models")
        configured_model = (
            str(configured_models[0])
            if isinstance(configured_models, list) and configured_models
            else "auto"
        )
        model = str(
            (state or {}).get("model")
            or node.get("model")
            or configured_model
        )
        pid = str((state or {}).get("desktopPid") or "-")
        runtime_port = str((state or {}).get("port") or "-")
        print(
            f"{node_name[:20]:20} {status:9} {model[:21]:21} "
            f"{pid:8} {runtime_port}"
        )
    return 0


def stop_claude_desktop(
    config: dict[str, Any],
    name: str | None,
    *,
    timeout: float = 15.0,
) -> int:
    selected = name or config.get("current")
    node = (config.get("nodes") or {}).get(selected) if selected else None
    if not selected or not node:
        print("Error: select a Claude Desktop node.", file=sys.stderr)
        return 1
    profile_dir = claude_desktop_profile_home(str(selected), node)
    if profile_dir is None:
        print("Error: refusing an unsafe Claude Desktop profile path.", file=sys.stderr)
        return 1
    state = read_runtime_state(profile_dir)
    if not runtime_is_active(state):
        print(f"Claude Desktop node '{selected}' is not running.")
        return 0
    worker_pid = int(state.get("workerPid") or 0)
    request_desktop_stop(profile_dir)
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not process_is_running(worker_pid) or not read_runtime_state(profile_dir):
            print(f"Stopped Claude Desktop node '{selected}'.")
            return 0
        time.sleep(0.1)
    print(
        f"Error: Claude Desktop node '{selected}' did not stop within "
        f"{timeout:.0f} seconds.",
        file=sys.stderr,
    )
    return 1


def show_claude_desktop_bridge_token(config: dict[str, Any], name: str | None) -> int:
    selected = name or config.get("current")
    node = (config.get("nodes") or {}).get(selected) if selected else None
    if not selected or not node:
        print("Error: select a Claude Desktop node.", file=sys.stderr)
        return 1
    try:
        print(get_or_create_claude_desktop_bridge_token(str(selected)))
    except SecureStoreError as exc:
        print(f"Error: failed to load desktop bridge token: {exc}", file=sys.stderr)
        return 1
    return 0


def run_claude_node(config: dict[str, Any], name: str, claude_args: list[str]) -> int:
    node = config.get("nodes", {}).get(name)
    if not node:
        print(f"Error: Claude node '{name}' was not found.", file=sys.stderr)
        return 1
    if not refresh_claude_shared(config, name):
        return 1
    if is_claude_codex_bridge(node):
        return run_claude_codex_bridge_node(config, name, node, claude_args)
    if not any(arg in {"--help", "-h", "--version", "-v"} for arg in claude_args):
        from claude_api_keys import choose_for_launch

        if not choose_for_launch(config, name, sys.modules[__name__]):
            return 1
    try:
        token = get_claude_secret(name, node)
    except (KeyError, SecureStoreError, OSError):
        print(f"Error: could not read the saved API key for Claude node '{name}'.", file=sys.stderr)
        return 1
    prepared_args, selected_model = prepare_native_claude_args(node, claude_args)
    env = {
        "ANTHROPIC_BASE_URL": clean_hidden_prefix(node.get("base_url", "")),
        "ANTHROPIC_AUTH_TOKEN": token,
    }
    env.update(claude_native_model_environment(node, selected_model))
    add_claude_proxy_environment(env, node)
    if claude_node_isolation(node) == "isolated":
        home = ensure_claude_node_home(config, name, node)
        if home is None:
            return 1
        env["CLAUDE_CONFIG_DIR"] = str(home)
        mode_label = f"isolated: {home}"
    else:
        mode_label = f"shared: {HOME / '.claude'}"
    config["current"] = name
    node["lastUsedAt"] = now_iso()
    save_claude_config(config)
    print(f"Using Claude node '{name}' ({env['ANTHROPIC_BASE_URL']}, {mode_label})")
    return run_command(
        "claude",
        prepared_args,
        env=env,
        env_remove=CLAUDE_PROFILE_ENV,
    )


def launch_claude_vscode(config: dict[str, Any], name: str) -> int:
    node = (config.get("nodes") or {}).get(name)
    if not node:
        print(f"Error: Claude node '{name}' was not found.", file=sys.stderr)
        return 1
    if not refresh_claude_shared(config, name):
        return 1
    if is_claude_codex_bridge(node):
        print(
            "Error: Codex bridge nodes are a CLI prototype; VS Code needs a "
            "persistent gateway lifecycle and is not enabled yet.",
            file=sys.stderr,
        )
        return 1
    from claude_api_keys import choose_for_launch

    if not choose_for_launch(config, name, sys.modules[__name__]):
        return 1
    try:
        token = get_claude_secret(name, node)
    except (KeyError, SecureStoreError):
        print(f"Error: Claude node '{name}' has no saved token.", file=sys.stderr)
        return 1

    env = {
        "ANTHROPIC_BASE_URL": clean_hidden_prefix(node.get("base_url", "")),
        "ANTHROPIC_AUTH_TOKEN": clean_hidden_prefix(token),
    }
    add_claude_proxy_environment(env, node)
    if claude_node_isolation(node) == "isolated":
        home = ensure_claude_node_home(config, name, node)
        if home is None:
            return 1
        env["CLAUDE_CONFIG_DIR"] = str(home)

    vscode_data = CLAUDE_VSCODE_DATA_ROOT / claude_node_slug(name, node)
    vscode_data.mkdir(parents=True, exist_ok=True)
    config["current"] = name
    node["lastUsedAt"] = now_iso()
    save_claude_config(config)
    print(
        f"Opening VS Code with Claude node '{name}' "
        f"({env['ANTHROPIC_BASE_URL']}, {claude_node_isolation(node)})"
    )
    return run_command(
        "code",
        [
            "--new-window",
            "--user-data-dir",
            str(vscode_data),
            str(Path.cwd()),
        ],
        env=env,
        env_remove=CLAUDE_PROFILE_ENV,
    )


def _claude_version(command: list[str], environment: dict[str, str], expected: str | None = None) -> str:
    if _claude_npm_placeholder(command[-1]):
        raise ValueError("Claude Code version check failed because the npm executable is still a placeholder.")
    try:
        result = subprocess.run(
            _cli_command_line(command, ["--version"]),
            env={**environment, "DISABLE_AUTOUPDATER": "1"},
            stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ValueError(f"Claude Code version check failed: {exc}") from exc
    match = re.fullmatch(r"(\d+\.\d+\.\d+(?:[-+][\w.+-]+)?)(?:\s+\(Claude Code\))?", result.stdout.strip())
    if result.returncode != 0 or not match:
        raise ValueError("Claude Code version check failed. The executable did not report a working version.")
    version = match[1]
    if expected is not None and version != expected:
        raise ValueError(f"Claude Code version check failed. npm installed {expected}, but the executable reported {version}.")
    return version


def _npm_claude_manifest(package: Path) -> tuple[str, str]:
    metadata = json.loads((package / "package.json").read_text(encoding="utf-8-sig"))
    if isinstance(metadata, dict) and metadata.get("name") == CLAUDE_NPM_PACKAGE:
        version = metadata.get("version")
        bins = metadata.get("bin")
        executable = bins.get("claude") if isinstance(bins, dict) else None
        if isinstance(version, str) and executable in ("bin/claude.exe", "bin/claude", "cli.js"):
            return version, executable
    raise ValueError("Claude Code has an invalid npm package manifest.")


def _verify_staged_npm_claude(package: Path, environment: dict[str, str]) -> str:
    expected, executable = _npm_claude_manifest(package)
    command = [str(package / executable)]
    if executable == "cli.js":
        node = shutil.which("node", path=environment.get("PATH"))
        if not node:
            raise ValueError("Node.js is required to verify this Claude Code npm package.")
        command.insert(0, node)
    return _claude_version(command, environment, expected)


def _publish_npm_claude(stage: Path, prefix: Path, package: Path, version: str, environment: dict[str, str]) -> None:
    shims = [Path(name) for name in ("claude", "claude.cmd", "claude.ps1")] if os.name == "nt" else [Path("bin/claude")]
    paths = [package, *shims]
    if not all((stage / path).exists() for path in paths):
        raise ValueError("npm did not create the expected Claude Code launchers. The current installation was retained.")
    if os.name != "nt" and (stage / shims[0]).readlink().is_absolute():
        raise ValueError("npm created a non-relocatable Claude Code launcher. The current installation was retained.")
    backup = Path(tempfile.mkdtemp(prefix=".apiclaude-backup-", dir=prefix))
    undo: list[tuple[Path, Path]] = []
    try:
        for index, path in enumerate(paths):
            installed = prefix / path
            installed.parent.mkdir(parents=True, exist_ok=True)
            previous = backup / str(index)
            if os.path.lexists(installed):
                installed.replace(previous)
                undo.append((previous, installed))
            (stage / path).replace(installed)
            undo.append((installed, stage / path))
        command = find_claude_cli_command(environment)
        if not command or _claude_npm_install(command) != (prefix, package):
            raise ValueError("The verified npm package is not the Claude Code executable selected by apiclaude.")
        _claude_version(command, environment, version)
    except BaseException:
        rollback_failed = False
        for source, target in reversed(undo):
            try:
                source.replace(target)
            except OSError:
                rollback_failed = True
        if rollback_failed:
            raise OSError(f"Could not fully restore the previous Claude Code installation. Recovery files are in {backup}.")
        shutil.rmtree(backup, ignore_errors=True)
        raise
    shutil.rmtree(backup, ignore_errors=True)
    if backup.exists():
        print(f"Previous Claude Code files are still in use or could not be cleaned up: {backup}", file=sys.stderr)


def _upgrade_npm_claude(prefix: Path, package: Path, environment: dict[str, str]) -> str:
    from codex_accounts import AccountError, operation_lock

    npm = shutil.which("npm", path=environment.get("PATH"))
    if not npm:
        raise ValueError("npm was not found on PATH. The current Claude Code installation was retained.")
    npm_info = subprocess.run(
        _cli_command_line([npm], ["--version"]), env=environment, stdin=subprocess.DEVNULL,
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20,
    )
    npm_version = re.match(r"(\d+)\.", npm_info.stdout.strip())
    if npm_info.returncode != 0 or not npm_version:
        raise ValueError("Could not determine the npm version. The current Claude Code installation was retained.")
    try:
        with operation_lock(prefix / ".apiclaude-update.lock"), tempfile.TemporaryDirectory(
            prefix=".apiclaude-update-", dir=prefix, ignore_cleanup_errors=True,
        ) as directory:
            stage = Path(directory)
            args = [
                "install", "--global", "--prefix", str(stage), "--include=optional", "--foreground-scripts",
                "--bin-links=true", "--ignore-scripts=false", "--no-audit", "--no-fund", f"{CLAUDE_NPM_PACKAGE}@latest",
            ]
            if int(npm_version[1]) >= 12:
                args.append(f"--allow-scripts={CLAUDE_NPM_PACKAGE}")
            result = subprocess.run(_cli_command_line([npm], args), env=environment)
            if result.returncode != 0:
                raise ValueError(f"npm exited with code {result.returncode}. The current Claude Code installation was retained.")
            version = _verify_staged_npm_claude(stage / package, environment)
            _publish_npm_claude(stage, prefix, package, version, environment)
            return version
    except AccountError as exc:
        raise ValueError("Could not acquire the Claude Code update lock. Retry when the other updater finishes.") from exc


def upgrade_claude(*, check_only: bool = False) -> int:
    environment = {key: value for key, value in os.environ.items() if key not in CLAUDE_UPDATE_ENV_REMOVE}
    try:
        command = find_claude_cli_command(environment)
        if not command:
            raise ValueError("command not found: claude")
        npm_install = _claude_npm_install(command)
        if check_only:
            expected = _npm_claude_manifest(npm_install[0] / npm_install[1])[0] if npm_install else None
            version = _claude_version(command, environment, expected)
        elif npm_install:
            print("Staging the Claude Code npm update...", flush=True)
            version = _upgrade_npm_claude(*npm_install, environment)
        else:
            code = run_command("claude", ["update"], env_remove=CLAUDE_UPDATE_ENV_REMOVE)
            if code != 0:
                return code
            command = find_claude_cli_command(environment)
            if not command:
                raise ValueError("Claude Code version check failed. The updater left no usable launch command.")
            version = _claude_version(command, environment)
    except KeyboardInterrupt:
        return 130
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print(f"Verified Claude Code {version}.")
    return 0


def _claude_update_main(args: list[str]) -> int:
    if args not in ([], ["--check"]):
        print("Error: usage: apiclaude update [--check].", file=sys.stderr)
        return 1
    return upgrade_claude(check_only=bool(args))


def set_claude_node_mode(config: dict[str, Any], name: str, requested: str | None) -> int:
    node = (config.get("nodes") or {}).get(name)
    if not node:
        print(f"Error: Claude node '{name}' was not found.", file=sys.stderr)
        return 1
    current_mode = claude_node_isolation(node)
    if requested is None:
        if current_mode == "isolated":
            print(f"Node '{name}' mode: isolated ({claude_node_home(name, node)})")
        else:
            print(f"Node '{name}' mode: shared ({HOME / '.claude'})")
        return 0
    value = requested.strip().lower()
    if value not in ("isolated", "shared"):
        print("Error: mode must be 'isolated' or 'shared'.", file=sys.stderr)
        return 1
    if value == current_mode:
        print(f"Node '{name}' is already {value}.")
        return 0
    if value == "isolated":
        home = ensure_claude_node_home(config, name, node)
        if home is None:
            return 1
        node["isolation"] = "isolated"
        save_claude_config(config)
        if not refresh_claude_shared(config, name):
            return 1
        print(f"Node '{name}' switched to isolated (CLAUDE_CONFIG_DIR={home}).")
        print(
            "Note: an empty isolated dir starts fresh (onboarding, trust prompts). "
            f"History under {HOME / '.claude'} is not moved."
        )
    else:
        node["isolation"] = "shared"
        save_claude_config(config)
        print(f"Node '{name}' switched to shared ({HOME / '.claude'}).")
        print(
            f"Note: isolated data is kept at {claude_node_home(name, node)} "
            "for switching back."
        )
    return 0


def set_claude_node_proxy(config: dict[str, Any], name: str) -> int:
    node = (config.get("nodes") or {}).get(name)
    if not node:
        print(f"Error: Claude node '{name}' was not found.", file=sys.stderr)
        return 1
    enabled = claude_node_proxy_enabled(node)
    proxy_url = claude_node_proxy_url(node)
    current = "enabled" if enabled else "disabled"
    print(f"Node '{name}' proxy: {current} ({proxy_url})")
    default = "Y/n" if enabled else "y/N"
    choice = input(f"Enable proxy for '{name}'? [{default}]: ").strip().lower()
    if not choice:
        requested = enabled
    elif choice in ("y", "yes"):
        requested = True
    elif choice in ("n", "no"):
        requested = False
    else:
        print("Error: proxy choice must be 'y' or 'n'.", file=sys.stderr)
        return 1
    node["proxy_enabled"] = requested
    node["proxy_url"] = proxy_url
    save_claude_config(config)
    status = "enabled" if requested else "disabled"
    print(f"Node '{name}' proxy {status}: {proxy_url}")
    return 0


def claude_help() -> None:
    print(
        """apiclaude commands
  apiclaude                        Select a saved API node, then start Claude Code
  apiclaude --api-add              Add or update an API node
  apiclaude --setup                Alias for --api-add
  apiclaude --api-list             List saved API nodes
  apiclaude --api-list --json      List non-sensitive node metadata as JSON
  apiclaude list [--all | --archived] [--json]
  apiclaude archive NAME... [--dry-run]  Hide nodes on this device
  apiclaude restore NAME... [--dry-run]  Show archived nodes again
  apiclaude --api-profile <name>   Start a specific API node
  apiclaude --yolo                 Start with all permission checks bypassed
  apiclaude --api-remove           Unregister/archive a saved API node
  apiclaude keys add NODE NAME     Save an additional API key on a native node
  apiclaude keys list NODE         List key names and the current choice
  apiclaude keys use NODE NAME     Select a saved API key for the next launch
  apiclaude keys import-codex NODE PROFILE [--dry-run]
                                   Import saved keys from a Codex API profile
  apiclaude sync                  Choose which API upstreams to sync between devices
  apiclaude --proxy                Choose a node and enable/disable its proxy
  apiclaude --proxy --api-profile <name>
                                   Configure the proxy for a specific node
  apiclaude --vscode               Choose a node and open VS Code here
  apiclaude --vscode --api-profile <name>
                                   Open VS Code with a specific node
  apiclaude --desktop [--api-profile <node>]
             [--desktop-port PORT] Open an isolated Claude Desktop instance
  apiclaude --desktop-foreground [--api-profile <node>]
             [--desktop-port PORT] Run the Desktop bridge visibly for debugging
  apiclaude --desktop-status [--api-profile <node>]
                                   Show isolated Desktop instance status
  apiclaude --desktop-stop [--api-profile <node>]
                                   Stop one isolated Desktop instance
  apiclaude desktop-models NODE [MODEL ... | --auto] [--1m | --standard]
                                   Show/override models and their context mode
  apiclaude desktop-token [NODE]   Print the securely stored local gateway token
  apiclaude --up | update          Update Claude Code and verify the installed version
  apiclaude update --check         Verify the current Claude Code installation
  apiclaude --api-help             Show this help
  apiclaude shared enable --account Share account user MCP with isolated nodes
  apiclaude shared enable --account --instructions --skills
                                    Also share ~/.claude/CLAUDE.md and skills
                                    (--all selects MCP, instructions and skills)
  apiclaude shared sync             Refresh everything that is shared now
  apiclaude shared status           Show account sharing status
  apiclaude shared disable [--instructions] [--skills] [--all]
                                    Remove managed copies from isolated nodes
                                    (MCP only unless a component is named)
  apiclaude mode NAME [MODE]       Show or switch a node between isolated/shared
                                   isolated: node-scoped CLAUDE_CONFIG_DIR
                                   shared:   default ~/.claude (legacy behavior)
  apiclaude bridge CODEX_PROFILE [--name NODE] [--model MODEL]
                   --cpa-exe PATH [--proxy-url URL]
                   [--desktop-model MODEL]...
                                   Create/update an isolated CLI prototype node
                                   backed by an existing Codex API profile via CPA

Native Claude nodes default to the 1M model variant and --autocompact auto.
Use 'desktop-models NODE --standard' to opt that node out of 1M context.
Codex/CPA bridge nodes use standard context and reject '--1m'.

Legacy subcommands remain available: add, list [--json], current,
remove [NAME], proxy [NAME], run [ARGS], vscode [NAME], update, help.

Any remaining arguments are passed to Claude Code."""
    )


def claude_bridge_main(args: list[str]) -> int:
    if not args or args[0] in ("-h", "--help"):
        print(
            "Usage: apiclaude bridge CODEX_PROFILE "
            "[--name NODE] [--model MODEL] --cpa-exe PATH "
            "[--proxy-url URL] [--desktop-model MODEL]..."
        )
        return 0 if args else 1

    codex_profile = args[0]
    node_name: str | None = None
    model: str | None = None
    cpa_executable: Path | None = None
    proxy_url: str | None = None
    desktop_models: list[str] = []
    i = 1
    while i < len(args):
        option = args[i]
        if option not in (
            "--name",
            "--model",
            "--cpa-exe",
            "--proxy-url",
            "--desktop-model",
        ):
            print(f"Error: unexpected bridge argument: {option}", file=sys.stderr)
            return 1
        if i + 1 >= len(args):
            print(f"Error: {option} requires a value.", file=sys.stderr)
            return 1
        value = args[i + 1]
        if option == "--name":
            node_name = value
        elif option == "--model":
            model = value
        elif option == "--cpa-exe":
            cpa_executable = Path(value)
        elif option == "--proxy-url":
            proxy_url = value
        else:
            desktop_models.append(value)
        i += 2

    config = load_claude_config()
    return add_claude_codex_bridge(
        config,
        codex_profile,
        node_name=node_name,
        model=model,
        cpa_executable=cpa_executable,
        proxy_url=proxy_url,
        desktop_models=desktop_models or None,
    )


def claude_desktop_worker_main(args: list[str]) -> int:
    requested: str | None = None
    port: int | None = None
    key_reference: str | None = None
    i = 0
    while i < len(args):
        option = args[i]
        if option == "--api-profile" and i + 1 < len(args):
            requested = args[i + 1]
            i += 1
        elif option == "--key-reference" and i + 1 < len(args):
            key_reference = args[i + 1]
            i += 1
        elif option == "--desktop-port" and i + 1 < len(args):
            try:
                port = int(args[i + 1])
            except ValueError:
                print("Error: --desktop-port must be an integer.", file=sys.stderr)
                return 1
            i += 1
        else:
            print(f"Error: unexpected Desktop worker argument: {option}", file=sys.stderr)
            return 1
        i += 1
    if not requested:
        print("Error: Desktop worker requires --api-profile.", file=sys.stderr)
        return 1
    if port is not None and not 1 <= port <= 65535:
        print("Error: --desktop-port must be between 1 and 65535.", file=sys.stderr)
        return 1
    return run_claude_desktop_worker(load_claude_config(), requested, port=port, key_reference=key_reference)


def claude_legacy_main(args: list[str]) -> int:
    """Dispatch the original subcommand style (add/list/current/...)."""

    command = args[0]
    if command == "list":
        return profile_archive.list_command(sys.modules[__name__], "claude", args[1:])
    config = load_claude_config()
    if command == "add":
        return add_claude_node(config)
    if command == "vscode":
        if len(args) > 2:
            print("Error: usage: apiclaude vscode [NAME].", file=sys.stderr)
            return 1
        selected = args[1] if len(args) == 2 else select_claude_node(config)
        return launch_claude_vscode(config, selected) if selected else 1
    if command == "current":
        current = config.get("current")
        if not current:
            print("No current Claude node.")
            return 0
        node = (config.get("nodes") or {}).get(current)
        if not node:
            print(f"Current node '{current}' no longer exists.")
            return 1
        print(f"Current Claude node: {current}")
        if is_claude_codex_bridge(node):
            print(
                f"Codex bridge: profile={node.get('codex_profile')} "
                f"model={node.get('model')}"
            )
        else:
            print(f"ANTHROPIC_BASE_URL={node.get('base_url')}")
        if claude_node_isolation(node) == "isolated":
            print(f"CLAUDE_CONFIG_DIR={claude_node_home(current, node)} (isolated)")
        else:
            print(f"Config dir: {HOME / '.claude'} (shared)")
        proxy_status = "enabled" if claude_node_proxy_enabled(node) else "disabled"
        print(f"Proxy: {proxy_status} ({claude_node_proxy_url(node)})")
        if is_claude_codex_bridge(node):
            print("ANTHROPIC_AUTH_TOKEN=<ephemeral local bridge token>")
        else:
            print("ANTHROPIC_AUTH_TOKEN=<stored>")
        return 0
    if command == "mode":
        if len(args) < 2:
            show_claude_nodes(profile_archive.claude_view(CLAUDE_CONFIG_PATH, config))
            return 0
        return set_claude_node_mode(config, args[1], args[2] if len(args) > 2 else None)
    if command == "proxy":
        if len(args) > 2:
            print("Error: usage: apiclaude proxy [NAME].", file=sys.stderr)
            return 1
        selected = args[1] if len(args) == 2 else select_claude_node(config)
        return set_claude_node_proxy(config, selected) if selected else 1
    if command == "remove":
        return remove_claude_node(config, args[1] if len(args) > 1 else None)
    # command == "run"
    current = profile_archive.claude_view(CLAUDE_CONFIG_PATH, config)["current"]
    if not current:
        print("No current Claude node. Use 'apiclaude add' or 'apiclaude'.", file=sys.stderr)
        return 1
    return run_claude_node(config, current, args[1:])


def claude_main(args: list[str]) -> int:
    if args and args[0] in ("archive", "restore"):
        return profile_archive.command(sys.modules[__name__], "claude", args)
    if args and args[0] == "sync":
        return upstream_sync_main(args[1:])
    if args and args[0] == "keys":
        from claude_api_keys import main as keys_main

        return keys_main(args[1:], sys.modules[__name__])
    if args and args[0] == "--desktop-worker":
        return claude_desktop_worker_main(args[1:])
    if args and args[0] == "shared":
        return claude_shared_main(args[1:])
    if args and args[0] in ("--up", "update"):
        return _claude_update_main(args[1:])
    if args and args[0] in ("help", "-h", "--help", "--api-help"):
        claude_help()
        return 0
    if args and args[0] == "bridge":
        return claude_bridge_main(args[1:])
    if args and args[0] == "desktop-models":
        return claude_desktop_models_main(args[1:])
    if args and args[0] == "desktop-token":
        if len(args) > 2:
            print("Error: usage: apiclaude desktop-token [NODE].", file=sys.stderr)
            return 1
        return show_claude_desktop_bridge_token(
            load_claude_config(),
            args[1] if len(args) == 2 else None,
        )
    if args and args[0] in (
        "add",
        "list",
        "current",
        "mode",
        "proxy",
        "remove",
        "run",
        "vscode",
    ):
        return claude_legacy_main(args)

    # Codex-style flag parsing, mirroring codex_main.
    pass_through: list[str] = []
    requested: str | None = None
    do_add = do_list = do_remove = do_proxy = do_vscode = do_desktop = do_json = False
    do_desktop_foreground = do_desktop_status = do_desktop_stop = False
    desktop_port: int | None = None
    i = 0
    while i < len(args):
        arg = args[i]
        if arg in ("--api-add", "--setup"):
            do_add = True
        elif arg == "--api-list":
            do_list = True
        elif arg == "--api-remove":
            do_remove = True
        elif arg == "--proxy":
            do_proxy = True
        elif arg == "--vscode":
            do_vscode = True
        elif arg == "--desktop":
            do_desktop = True
        elif arg == "--desktop-foreground":
            do_desktop_foreground = True
        elif arg == "--desktop-status":
            do_desktop_status = True
        elif arg == "--desktop-stop":
            do_desktop_stop = True
        elif arg == "--desktop-port":
            if i + 1 >= len(args):
                print("Error: --desktop-port requires a value.", file=sys.stderr)
                return 1
            try:
                desktop_port = int(args[i + 1])
            except ValueError:
                print("Error: --desktop-port must be an integer.", file=sys.stderr)
                return 1
            i += 1
        elif arg == "--json":
            do_json = True
        elif arg == "--api-profile":
            if i + 1 >= len(args):
                print("Error: --api-profile requires a node name.", file=sys.stderr)
                return 1
            requested = args[i + 1]
            i += 1
        elif arg == "--yolo":
            pass_through.extend(["--permission-mode", "bypassPermissions"])
        else:
            pass_through.append(arg)
        i += 1

    if do_json and not do_list:
        print("Error: --json is only supported with --api-list.", file=sys.stderr)
        return 1

    desktop_actions = sum(
        bool(value)
        for value in (
            do_desktop,
            do_desktop_foreground,
            do_desktop_status,
            do_desktop_stop,
        )
    )
    if desktop_actions > 1:
        print("Error: choose only one Desktop action.", file=sys.stderr)
        return 1
    if desktop_port is not None and not (do_desktop or do_desktop_foreground):
        print(
            "Error: --desktop-port requires --desktop or --desktop-foreground.",
            file=sys.stderr,
        )
        return 1

    if do_list and not (desktop_actions or do_proxy or do_vscode):
        flags = pass_through + (["--json"] if do_json else [])
        return profile_archive.list_command(sys.modules[__name__], "claude", flags)
    config = load_claude_config()
    if do_desktop or do_desktop_foreground:
        if do_vscode or do_add or do_list or do_remove or do_proxy or do_json or pass_through:
            print(
                "Error: a Desktop launch cannot be combined with other actions or "
                "Claude Code arguments.",
                file=sys.stderr,
            )
            return 1
        selected = requested or select_claude_node(config)
        if not selected:
            return 1
        if do_desktop_foreground:
            return launch_claude_desktop_bridge(
                config,
                selected,
                port=desktop_port,
                foreground=True,
            )
        return launch_claude_desktop_bridge(
            config,
            selected,
            port=desktop_port,
        )
    if do_desktop_status:
        if do_vscode or do_add or do_list or do_remove or do_proxy or do_json or pass_through:
            print("Error: --desktop-status cannot be combined with other actions.", file=sys.stderr)
            return 1
        return show_claude_desktop_status(config, requested)
    if do_desktop_stop:
        if do_vscode or do_add or do_list or do_remove or do_proxy or do_json or pass_through:
            print("Error: --desktop-stop cannot be combined with other actions.", file=sys.stderr)
            return 1
        return stop_claude_desktop(config, requested)
    if do_proxy:
        if do_vscode or do_add or do_list or do_remove or do_json or pass_through:
            print("Error: --proxy cannot be combined with other actions.", file=sys.stderr)
            return 1
        selected = requested or select_claude_node(config)
        return set_claude_node_proxy(config, selected) if selected else 1
    if do_vscode:
        if pass_through:
            print(
                f"Error: unexpected VS Code arguments: {' '.join(pass_through)}",
                file=sys.stderr,
            )
            return 1
        selected = requested or select_claude_node(config)
        return launch_claude_vscode(config, selected) if selected else 1
    if do_remove:
        return remove_claude_node(config, requested)
    if do_add:
        code = add_claude_node(config, requested)
        if code != 0 or not pass_through:
            return code
    if requested:
        return run_claude_node(config, requested, pass_through)
    selected = select_claude_node(config)
    return run_claude_node(config, selected, pass_through) if selected else 1


def apiagent_help() -> None:
    print(
        """apiagent commands
  apiagent codex [ARGS]     Run/manage Codex API profiles
  apiagent claude [ARGS]    Run/manage Claude API nodes
  apiagent list             List both Codex profiles and Claude nodes
  apiagent sync             Choose which API upstreams to sync between devices
  apiagent help             Show this help

Shortcuts:
  apicodex [ARGS]
  apiclaude [ARGS]"""
    )


def upstream_sync_main(args: list[str]) -> int:
    from upstream_sync import main as sync_main

    return sync_main(args, sys.modules[__name__])


def apiagent_main(args: list[str]) -> int:
    if not args or args[0] in ("help", "-h", "--help"):
        apiagent_help()
        return 0
    target = args[0].lower()
    rest = args[1:]
    if target in ("codex", "c"):
        return codex_main(rest)
    if target in ("claude", "cl"):
        return claude_main(rest)
    if target == "claude-cli":
        if rest and rest[0] == "update":
            return _claude_update_main(rest[1:])
        return run_command("claude", rest, guard_claude_settings=False)
    if target == "sync":
        return upstream_sync_main(rest)
    if target in ("list", "ls"):
        if rest not in ([], ["--all"], ["--archived"]):
            print("Usage: apiagent list [--all | --archived]", file=sys.stderr)
            return 1
        print("Codex API profiles")
        profile_archive.list_command(sys.modules[__name__], "codex", rest)
        print("\nClaude API nodes")
        return profile_archive.list_command(sys.modules[__name__], "claude", rest)
    print(f"Unknown apiagent target: {args[0]}", file=sys.stderr)
    apiagent_help()
    return 1


def main() -> int:
    try:
        invoked = Path(sys.argv[0]).stem.lower()
        if invoked == "apicodex":
            return codex_main(sys.argv[1:])
        if invoked == "apiclaude":
            return claude_main(sys.argv[1:])
        return apiagent_main(sys.argv[1:])
    except (ValueError, OSError, SecureStoreError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
