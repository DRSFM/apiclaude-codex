"""Local API menu visibility. Keep registries intact for named launches and bridges."""
from __future__ import annotations

from contextlib import nullcontext
import json
from pathlib import Path
import sys
from typing import Any

from codex_accounts import operation_lock


def read(registry: Path) -> dict[str, str]:
    path = registry.with_suffix(".archive.json")
    if path.is_symlink() or (path.exists() and path.resolve() != path.absolute()):
        raise ValueError(f"Refusing a redirected archive file: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return {}
    except ValueError:
        raise ValueError(f"Cannot read {path}. The archive was retained.") from None
    items = data.get("archived") if isinstance(data, dict) else None
    if (not isinstance(items, dict) or data.get("version") != 1
            or not all(key and isinstance(value, str) and value for key, value in items.items())):
        raise ValueError(f"Invalid archive file: {path}. The archive was retained.")
    return items


def change(api: Any, registry: Path, selected: dict[str, str], action: str, dry_run: bool) -> int:
    """Keys are stable local IDs, values are display names. Validate the whole batch first."""
    path = registry.with_suffix(".archive.json")
    with nullcontext() if dry_run else operation_lock(path.with_suffix(".lock")):
        before = read(registry)
        after = before.copy()
        now = api.now_iso()
        for key in selected:
            if action == "archive":
                after.setdefault(key, now)
            else:
                after.pop(key, None)
        if not dry_run and before != after:
            api.write_json_atomic(path, {"version": 1, "archived": after})
            if read(registry) != after:
                raise ValueError(f"Could not verify archive changes in {path}.")
    for key, label in selected.items():
        if before.get(key) == after.get(key):
            print(f"Unchanged: {label}")
        else:
            verb = f"Would {action}" if dry_run else action.capitalize() + "d"
            print(f"{verb}: {label}")
    return 0


def command(api: Any, family: str, args: list[str]) -> int:
    action, *names = args
    usage = f"Usage: api{family} {action} NAME [NAME ...] [--dry-run]"
    if names in (["-h"], ["--help"]):
        print(usage)
        return 0
    dry_run = "--dry-run" in names
    if dry_run:
        names.remove("--dry-run")
    if not names or any(not name or name.startswith("-") for name in names):
        print(usage, file=sys.stderr)
        return 1
    try:
        selected = {}
        if family == "codex":
            registry = api.CODEX_PROFILES_PATH
            profiles = api.load_codex_profiles(read_only=True)
            for name in names:
                profile = api.find_profile(profiles, name)
                if not profile or profile.get("type", "api_key") != "api_key":
                    raise ValueError(f"No Codex API profile named '{name}'.")
                selected[profile.get("id") or profile["name"]] = profile.get("name") or name
        else:
            registry = api.CLAUDE_CONFIG_PATH
            nodes = api.load_claude_config(read_only=True)["nodes"]
            for name in names:
                if name not in nodes:
                    raise ValueError(f"No Claude API node named '{name}'.")
                selected[name] = name
        return change(api, registry, selected, action, dry_run)
    except (ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


def codex_view(registry: Path, profiles: list[dict], scope: str = "active") -> list[dict]:
    archived = read(registry)
    visible = []
    for profile in profiles:
        key = profile.get("id") or profile.get("name")
        if profile.get("type", "api_key") == "api_key" and key in archived:
            if scope != "active":
                visible.append({**profile, "archivedAt": archived[key]})
        elif scope != "archived":
            visible.append(profile)
    return visible


def claude_view(registry: Path, config: dict, scope: str = "active") -> dict:
    archived = read(registry)
    nodes = {}
    for name, node in (config.get("nodes") or {}).items():
        if name in archived:
            if scope != "active":
                nodes[name] = {**node, "archivedAt": archived[name]}
        elif scope != "archived":
            nodes[name] = node
    current = config.get("current")
    return {**config, "nodes": nodes, "current": current if current in nodes else None}


def list_command(api: Any, family: str, args: list[str]) -> int:
    flags = set(args)
    if (len(args) != len(flags) or flags - {"--all", "--archived", "--json"}
            or {"--all", "--archived"} <= flags):
        print(f"Usage: api{family} list [--all | --archived] [--json]", file=sys.stderr)
        return 1
    scope = "all" if "--all" in flags else "archived" if "--archived" in flags else "active"
    if family == "codex":
        profiles = codex_view(api.CODEX_PROFILES_PATH, api.load_codex_profiles(read_only=True), scope)
        if "--json" in flags:
            return 0 if api.show_codex_profiles_json(profiles) else 1
        if profiles:
            api.show_codex_profiles(profiles)
        else:
            print(f"No {scope if scope != 'all' else 'saved'} Codex profiles.")
    else:
        config = claude_view(api.CLAUDE_CONFIG_PATH, api.load_claude_config(read_only=True), scope)
        if "--json" in flags:
            return 0 if api.show_claude_nodes_json(config) else 1
        if config["nodes"]:
            api.show_claude_nodes(config)
        else:
            print(f"No {scope if scope != 'all' else 'saved'} Claude nodes.")
    return 0
