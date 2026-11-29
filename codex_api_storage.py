"""Opt-in data routing; the registry, default homes and locks stay put.

api-storage.json is deliberately separate from profiles.json: existing profile
IDs, credential references and account registration retain their old meaning.
Named ChatGPT accounts require a separate account-storage.json opt-in.
"""
from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any


STORAGE_FILE = "api-storage.json"
ACCOUNT_STORAGE_FILE = "account-storage.json"


def _external_relative_home(profile: dict[str, Any]) -> Path:
    identity = profile.get("id")
    if not isinstance(identity, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,100}", identity):
        raise ValueError("Invalid external profile ID.")
    raw_home = profile.get("home", ".")
    if profile.get("type") == "chatgpt":
        match = re.fullmatch(r"accounts/([A-Za-z0-9][A-Za-z0-9._-]{0,100})",
                             raw_home.replace("\\", "/")) if isinstance(raw_home, str) else None
        if not match:
            raise ValueError("External account storage requires a canonical account home.")
        return Path("accounts") / match[1]
    if raw_home not in (".", f"profiles/{identity}", f"profiles\\{identity}"):
        raise ValueError("External API storage requires a canonical API profile home.")
    return Path("profiles") / identity


def _storage_location(registry_root: Path, profile: dict[str, Any]) -> tuple[Path | None, bool]:
    kind = profile.get("type", "api_key")
    if kind not in ("api_key", "chatgpt"):
        return None, False
    settings = registry_root / (ACCOUNT_STORAGE_FILE if kind == "chatgpt" else STORAGE_FILE)
    if not settings.exists():
        return None, False
    if settings.resolve() != settings.absolute():
        raise ValueError("Refusing redirected profile storage settings.")
    try:
        data = json.loads(settings.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, ValueError) as exc:
        raise ValueError("Cannot read profile storage settings; retained existing data.") from exc
    if (not isinstance(data, dict) or data.get("version") != 1
            or not isinstance(data.get("profiles"), list)
            or not all(isinstance(value, str) for value in data["profiles"])):
        raise ValueError("Invalid profile storage settings; retained existing data.")
    identity = profile.get("id")
    if identity not in data["profiles"]:
        return None, False
    _external_relative_home(profile)
    keep_root_home = data.get("keepRootHome", False)
    if not isinstance(keep_root_home, bool) or (keep_root_home and kind != "api_key"):
        raise ValueError("keepRootHome must be a boolean for API storage only.")
    raw_root = data.get("root")
    if not isinstance(raw_root, str) or not raw_root:
        raise ValueError("External profile storage needs an absolute local root.")
    root = Path(raw_root)
    if (not root.is_absolute() or ".." in root.parts or root == Path(root.anchor)
            or str(root).startswith(("\\\\", "//"))):
        raise ValueError("External profile storage needs an absolute local root.")
    if root.resolve() != root.absolute() or not root.is_dir():
        raise ValueError("External profile storage is unavailable or redirected.")
    user_root = registry_root.parent
    protected = [registry_root] + [user_root / name for name in (
        ".codex", ".claude", ".apiclaude", ".apiagent-secrets",
        ".apicodex-desktop", ".apicodex-vscode", ".apiclaude-desktop", ".apiclaude-vscode",
    )]
    if any(root.is_relative_to(path.absolute()) or path.absolute().is_relative_to(root)
           for path in protected):
        raise ValueError("External profile storage overlaps existing account or launcher data.")
    return root, keep_root_home and profile.get("home", ".") == "."


def external_root(registry_root: Path, profile: dict[str, Any]) -> Path | None:
    return _storage_location(registry_root, profile)[0]


def profile_home(registry_root: Path, profile: dict[str, Any]) -> Path:
    root, keep_root_home = _storage_location(registry_root, profile)
    if root is None:
        raw = profile.get("home", ".")
        return registry_root if raw == "." else registry_root / raw
    target = root / _external_relative_home(profile)
    if not target.is_dir() or target.resolve() != target.absolute():
        raise ValueError("External profile home is unavailable or redirected.")
    if keep_root_home:
        if not registry_root.is_dir() or registry_root.resolve() != registry_root.absolute():
            raise ValueError("Root profile control files are unavailable or redirected.")
        return registry_root
    return target


def surface_home(registry_root: Path, profile: dict[str, Any],
                 surface: str, legacy_root: Path, legacy_id: str) -> Path:
    if surface not in ("desktop", "vscode"):
        raise ValueError("Unknown profile data surface.")
    root = external_root(registry_root, profile)
    target = legacy_root / legacy_id if root is None else root / surface / profile["id"]
    if target.resolve() != target.absolute():
        raise ValueError("Refusing redirected profile application data.")
    return target
