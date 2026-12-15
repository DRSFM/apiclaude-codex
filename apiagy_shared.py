"""One-way, allowlisted Antigravity customizations for the AnyRouter Desktop."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import sys

from apiagent import write_json_atomic, write_text_atomic
from apiagy import AgyError, local_path
from apiagy_overleaf import project_path


# A new skill or server is private until explicitly classified as portable.
SKILLS = {
    "codex-tui": ("desktop", "start-tui", "find-session", "read", "send", "limits", "headless", "codex-rpc"),
    "remote-desktop-kiwi": ("Invoke-Kiwi", "Set-KiwiCredential"),
}
HOST = Path(__file__).with_name("apiagy_skill_host.ps1").resolve()
OVERLEAF = Path(__file__).with_name("apiagy_overleaf.py").resolve()
MARKER = ".apiagy-shared.json"


def _quote(path: Path) -> str:
    return "'" + str(path).replace("'", "''") + "'"


def _entry(home: Path, script: Path) -> str:
    # Keep the official powershell scripts as the only implementation. The bridge
    # needs the real Windows home; changing HOME in the whole desktop breaks isolation.
    call = f"& {_quote(HOST)} -OfficialHome {_quote(home)} -Entry {_quote(script)}"
    if script.name == "Invoke-Kiwi.ps1":
        return ("#requires -Version 7.0\n"
                "param([switch]$Probe, [string]$Command, [string]$FilePath, [object[]]$ArgumentList,\n"
                "      [string]$RemoteWorkingDirectory, [int]$OperationTimeoutSeconds, [switch]$Json)\n"
                + call + " -KiwiParameters ([hashtable]$PSBoundParameters)\nexit $LASTEXITCODE\n")
    if script.parent.parent.name == "codex-tui" and script.name != "desktop.ps1":
        call += " -CliState (Join-Path $PSScriptRoot '..\\state')"
    else:
        call += " -CliState ''"
    return "#requires -Version 7.0\n" + call + " -KiwiParameters $null @args\nexit $LASTEXITCODE\n"


def _render(home: Path, dest: Path) -> dict[str, str]:
    name = dest.name
    src = home / ".gemini/config/skills" / name
    text = (src / "SKILL.md").read_text(encoding="utf-8-sig")
    files = {}
    for stem in SKILLS[name]:
        rel = f"scripts/{stem}.ps1"
        if not (src / rel).is_file() or not HOST.is_file():
            raise FileNotFoundError(rel)
        files[rel] = _entry(home, src / rel)
    if name == "codex-tui":
        rel = "scripts/desktop/usage.md"
        usage = (src / rel).read_text(encoding="utf-8-sig")
        files[rel] = usage.replace(r"$HOME\.gemini\config\skills\codex-tui", str(dest))
        text = text.replace("~/.codex-api/profiles.json", str(home / ".codex-api/profiles.json"))
        text = text.replace("| `common.ps1` |", f"| [common.ps1](<{(src / 'scripts/common.ps1').as_posix()}>) |")
    else:
        # Reference the existing public connection settings, never copy a credential.
        text = text.replace("(connection.json)", f"(<{(src / 'connection.json').as_posix()}>)")
        text = text.replace(str(home / ".agents/skills" / name / "scripts"), str(dest / "scripts"))
        text = text.replace("公共入口固定为", "AnyRouter 请使用下方本地脚本入口。原公共入口为")
    files["SKILL.md"] = text.replace(str(src), str(dest))
    return files


def _bindings(home: Path, dest: Path, dry_run: bool) -> None:
    # Only the guard records for Desktop threads are shared. The CLI's current
    # thread pointer lives in the private state directory above this junction.
    shared = home / ".agents/skills/codex-tui/state/desktop"
    link = dest / "state/desktop"
    local_path(link.parent)
    if not shared.is_dir():
        raise FileNotFoundError(shared)
    if not os.path.lexists(link) and not dry_run:
        import _winapi

        link.parent.mkdir(parents=True, exist_ok=True)
        _winapi.CreateJunction(str(shared.resolve()), str(link))
    if os.path.lexists(link) and link.resolve(strict=True) != shared.resolve():
        raise AgyError("Existing desktop bindings were retained.")


def _skill(home: Path, dest: Path, dry_run: bool) -> str:
    if not (home / ".gemini/config/skills" / dest.name / "SKILL.md").is_file():
        return "unavailable"
    marker = dest / MARKER
    local_path(marker)
    if dest.exists() and not marker.is_file():
        return "local"
    previous = json.loads(marker.read_text(encoding="utf-8")) if marker.exists() else {}
    if not isinstance(previous, dict):
        return "local"
    files = _render(home, dest)
    hashes = {name: hashlib.sha256(text.encode()).hexdigest() for name, text in files.items()}
    changed = []
    for name in files:
        path = dest / name
        local_path(path)
        if path.exists():
            current = hashlib.sha256(path.read_bytes()).hexdigest()
            if current == hashes[name]:
                continue
            if current != previous.get(name):
                return "local"
        changed.append(name)
    if dest.name == "codex-tui":
        _bindings(home, dest, dry_run)
    if not changed and previous == hashes:
        return "current"
    if not dry_run:
        for name in changed:
            write_text_atomic(dest / name, files[name])
        write_json_atomic(marker, hashes)
    return "planned" if dry_run else "synced"


def _overleaf(home: Path, config: Path, dry_run: bool) -> str:
    if not project_path(home) or not OVERLEAF.is_file():
        return "unavailable"
    path = config / "mcp_config.json"
    local_path(path)
    raw = path.read_text(encoding="utf-8-sig") if path.exists() else ""
    data = json.loads(raw) if raw.strip() else {}
    if not isinstance(data, dict) or not isinstance(data.get("mcpServers", {}), dict):
        return "local"
    servers = data.setdefault("mcpServers", {})
    entry = {"command": sys.executable, "args": ["-I", "-B", "-X", "utf8", str(OVERLEAF), str(home)]}
    if "overleaf" in servers:
        return "current" if servers["overleaf"] == entry else "local"
    if not dry_run:
        servers["overleaf"] = entry
        write_json_atomic(path, data)
    return "planned" if dry_run else "synced"


def sync_anyrouter_tools(target_home: Path, *, official_home: Path | None = None,
                         dry_run: bool = False) -> dict[str, str]:
    home = (official_home or Path.home()).resolve()
    config = target_home / ".gemini/config"
    local_path(config)
    if home == target_home.resolve():
        raise AgyError("Cannot synchronize tools into the official home.")
    result = {}
    for name in (*SKILLS, "overleaf"):
        try:
            if name == "overleaf":
                result[name] = _overleaf(home, config, dry_run)
            else:
                result[name] = _skill(home, config / "skills" / name, dry_run)
        except (OSError, ValueError, AgyError, ImportError, RuntimeError):
            # Optional tools must not prevent startup or log settings/credentials.
            result[name] = "skipped"
            print(f"Could not sync {name}. Check its source and local settings.", file=sys.stderr)
    return result
