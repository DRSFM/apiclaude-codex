"""Opt-in, local Desktop defaults for new API profiles and one-way AGENTS.md sync."""
from __future__ import annotations

import argparse
from contextlib import closing, contextmanager
from datetime import datetime
import json
import re
from pathlib import Path
import sqlite3
import sys
from typing import Any

from codex_account_resources import config_parts
from codex_accounts import operation_lock, profile_home as account_home

# Desktop owns its placement, onboarding, project state and confirmation history.
# In particular do not copy auth, suppressed warnings or account-specific atoms.
PREFERENCES = {
    "appearanceTheme", "appearanceLightChromeTheme", "appearanceDarkChromeTheme",
    "appearanceLightCodeThemeId", "appearanceDarkCodeThemeId", "appearanceDiffMarkerStyle",
    "sansFontSize", "codeFontSize", "pagesFontSize", "useFontSmoothing",
    "accessibilityHighContrast", "conversationDetailMode", "show-context-window-usage",
    "enabled-reasoning-efforts", "show-ultra-in-model-picker-slider",
}
EFFORT = "model_reasoning_effort"
STATE = ".codex-global-state.sqlite"
MODE = "agent-mode-by-host-id"
OWNER = "electron-renderer-content-owner"
PREFIX = "electron-owner-atoms:"
SIGNED_OUT = PREFIX + "signed-out"
MODES = {"auto", "read-only", "full-access", "guardian-approvals"}
ERRORS = (OSError, ValueError, sqlite3.Error, RuntimeError)


def _plain(path: Path) -> Path:
    if path.resolve() != path.absolute() or path.is_symlink() or (
        path.exists() and (not path.is_file() or path.stat().st_nlink != 1)
    ):
        raise ValueError(f"Refusing a redirected or non-regular file: {path.name}")
    return path


def _switch(api: Any) -> Path:
    return _plain(api.CODEX_PROFILES_PATH.with_name("profile-defaults.json"))


def enabled(api: Any) -> bool:
    # A different registry must not inherit the device's real consent flag.
    if api.CODEX_PROFILES_PATH.parent != api.CODEX_HOME:
        return False
    path = _switch(api)
    if not path.is_file():
        return False
    state = json.loads(path.read_bytes())
    return isinstance(state, dict) and state.get("version") == 1 and state.get("account") is True


def _backup(api: Any, name: str, text: str) -> None:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    path = _plain(api.CODEX_HOME / "configuration-backups" / f"defaults-{stamp}" / name)
    api.write_text_atomic(path, text)
    if path.read_bytes() != text.encode():
        raise OSError("Could not verify backup")
    print(f"Backup: {path}")


def _home(api: Any, profile: dict) -> Path:
    if profile.get("type") == "chatgpt":
        return account_home(profile, api)
    if profile.get("type", "api_key") != "api_key" or not api.is_safe_api_profile_home(profile):
        raise ValueError("Unsafe API profile home")
    return api.codex_profile_home(profile)


def sync_agents(api: Any, profiles: list[dict], *, dry_run: bool = False) -> int:
    source = _plain(api.codex_account_config_path().parent / "AGENTS.md")
    content = source.read_bytes()
    if not content.decode("utf-8-sig").strip():
        raise ValueError("Empty official AGENTS.md; local instructions were retained")
    changes = []
    for profile in profiles:
        path = _plain(_home(api, profile) / "AGENTS.md")
        old = path.read_bytes() if path.exists() else None
        if old != content:
            changes.append((path, old))
    if not dry_run:
        for path, old in changes:
            if old is not None:
                _backup(api, "AGENTS.md", old.decode("utf-8"))
            if (path.read_bytes() if path.exists() else None) != old:
                raise ValueError("AGENTS.md changed during synchronization")
            api.write_text_atomic(path, content.decode("utf-8"))
            if path.read_bytes() != content:
                raise OSError("AGENTS.md verification failed")
    return len(changes)


def _toml(text: str) -> dict:
    try:
        import tomllib
    except ImportError:  # Python 3.10
        try:
            import tomli as tomllib
        except ImportError:
            raise ValueError("Desktop defaults require Python 3.11+ or tomli") from None
    try:
        return tomllib.loads(text)
    except ValueError:
        raise ValueError("Invalid config.toml; no preferences were copied") from None


def _value(value: Any) -> str:
    if isinstance(value, dict):
        return "{ " + ", ".join(f"{_value(k)} = {_value(v)}" for k, v in value.items()) + " }"
    if isinstance(value, list):
        return "[" + ", ".join(map(_value, value)) + "]"
    if type(value) not in (bool, str, int, float):
        raise ValueError("Unsupported Desktop preference type")
    return json.dumps(value, ensure_ascii=False, allow_nan=False).replace("\x7f", "\\u007f")


def _desktop(config: dict) -> dict:
    desktop = config.get("desktop", {})
    if not isinstance(desktop, dict):
        raise ValueError("Invalid Desktop preferences")
    return {k: v for k, v in desktop.items() if k in PREFERENCES}


def merge(text: str, preferences: dict, effort: str | None = None) -> str:
    """Rebuild only Desktop's table and the root effort. Check all other TOML values."""
    current = _toml(text)
    _desktop(current)  # Reject malformed target tables before planning any writes.
    desktop = {k: v for k, v in current.get("desktop", {}).items() if k not in PREFERENCES}
    desktop.update(preferences)
    expected = {**current, "desktop": desktop}
    if effort:
        expected[EFFORT] = effort
    if current == expected:
        return text
    keep = [block for root, block in config_parts(text)
            if root != "desktop" and not (root == EFFORT and effort)]
    prefix = f"{EFFORT} = {_value(effort)}\n" if effort else ""
    def name(k: str) -> str:
        return k if re.fullmatch("[a-zA-Z0-9_-]+", k) else _value(k)
    table = "".join(f"{name(k)} = {_value(v)}\n" for k, v in desktop.items())
    result = prefix + "".join(keep).rstrip() + "\n\n[desktop]\n" + table
    if _toml(result) != expected:
        raise ValueError("Unsafe TOML merge; no changes written")
    return result


def preserve_desktop(text: str, existing: str) -> str:
    local = _desktop(_toml(existing))
    return merge(text, local) if local else text


def _settings(db: sqlite3.Connection, scope: str, key: str, default: Any = None) -> Any:
    row = db.execute("SELECT value FROM settings WHERE scope=? AND key=?", (scope, key)).fetchone()
    return json.loads(row[0]) if row else default


def _check(db: sqlite3.Connection) -> None:
    if db.execute("PRAGMA user_version").fetchone() != (1,):
        raise ValueError("Unrecognized Desktop settings database version")
    if db.execute("SELECT count(*) FROM sqlite_master WHERE type='trigger'").fetchone()[0]:
        raise ValueError("Unexpected Desktop settings triggers")


def _state_path(home: Path) -> Path:
    for suffix in ("-wal", "-shm", "-journal"):
        _plain(home / (STATE + suffix))
    return _plain(home / STATE)


def _local_mode(home: Path) -> str | None:
    path = _state_path(home)
    if not path.is_file():
        return None
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        _check(db)
        owner = _settings(db, "global", OWNER)
        if not isinstance(owner, str) or not owner:
            return None
        modes = _settings(db, PREFIX + owner, MODE, {})
        local = modes.get("local") if isinstance(modes, dict) else None
        return local if isinstance(local, str) and local in MODES else None


@contextmanager
def _mode_edit(home: Path, mode: str | None, dry_run: bool):
    """Only the local host on the API Desktop. Leave CLI policy and other hosts alone."""
    path = _state_path(home)
    if mode is None:
        yield None
        return
    create = not path.exists()
    if create and (home / ".codex-global-state.json").exists():
        raise ValueError("Start Desktop once to migrate legacy settings before applying defaults")
    if create and dry_run:
        yield None
        return
    uri = path.as_uri() + ("?mode=ro" if dry_run else "?mode=rwc")
    with closing(sqlite3.connect(uri, uri=True, timeout=3)) as db, db:
        db.execute("BEGIN" if dry_run else "BEGIN IMMEDIATE")
        if create:
            db.execute("CREATE TABLE settings (scope TEXT NOT NULL, key TEXT NOT NULL, "
                       "value TEXT NOT NULL, PRIMARY KEY(scope,key)) WITHOUT ROWID")
            db.execute("PRAGMA user_version = 1")
            # A new API Desktop starts in its own signed-out settings namespace.
            # Never import the official account's owner identifier.
            db.execute("INSERT INTO settings VALUES ('global', ?, ?)", (OWNER, json.dumps("signed-out")))
        _check(db)
        if _settings(db, "global", OWNER, "signed-out") != "signed-out":
            raise ValueError("Refusing to change settings for a signed-in target")
        modes = _settings(db, SIGNED_OUT, MODE, {})
        if not isinstance(modes, dict):
            raise ValueError("Invalid target permission setting")
        old = modes.get("local")
        if not dry_run and old != mode:
            updated = {**modes, "local": mode}
            db.execute("INSERT INTO settings(scope,key,value) VALUES (?,?,?) "
                       "ON CONFLICT(scope,key) DO UPDATE SET value=excluded.value",
                       (SIGNED_OUT, MODE, json.dumps(updated, separators=(",", ":"))))
            if _settings(db, SIGNED_OUT, MODE) != updated:
                raise ValueError("Could not verify the local Desktop permission")
        yield old


def _efforts(row: dict) -> list[str]:
    return [e["effort"] for e in (row.get("supported_reasoning_levels") or [])
            if isinstance(e, dict) and isinstance(e.get("effort"), str)]


def _model(api: Any, profile: dict, home: Path, config: dict, repair: bool):
    """Refresh only the launcher's legacy fallback effort list, never custom catalogs."""
    slug = config.get("model", profile.get("model"))
    if not isinstance(slug, str):
        return [], None
    path = _plain(home / "models.json")
    if config.get("model_catalog_json"):
        if not isinstance(config["model_catalog_json"], str) or Path(config["model_catalog_json"]) != path:
            return [], None
        catalog = api.read_codex_model_catalog(path, slug)
        [row] = [m for m in catalog["models"] if isinstance(m, dict) and m.get("slug") == slug]
        generic = api.build_codex_provider_catalog([slug], slug)["models"][0]
        if not repair or not all(row.get(k) == generic[k] for k in
                                 ("base_instructions", "supported_reasoning_levels")):
            return _efforts(row), None
    else:
        row = None
    native = api.fetch_codex_builtin_model_catalog(profile) or {}
    match = next((m for m in native.get("models", []) if isinstance(m, dict) and m.get("slug") == slug), {})
    if row is None:
        return _efforts(match), None
    if set(_efforts(row)) < set(_efforts(match)):
        row["supported_reasoning_levels"] = match["supported_reasoning_levels"]
        return _efforts(row), catalog
    return _efforts(row), None


def _write(api: Any, path: Path, before: bytes, after: bytes) -> None:
    if _plain(path).read_bytes() != before:
        raise ValueError(f"Concurrent update to {path.name}; retry")
    api.write_text_atomic(path, after.decode("utf-8"))


def apply(api: Any, profile: dict, *, initial: bool = False, keep_effort: bool = False,
          dry_run: bool = False) -> None:
    if profile.get("type", "api_key") != "api_key":
        raise ValueError("Choose an API profile")
    home = _home(api, profile)
    source = _plain(api.codex_account_config_path())
    official = _toml(source.read_text(encoding="utf-8-sig"))
    preferences = _desktop(official)
    preferences.setdefault("appearanceTheme", "system")
    mode = _local_mode(source.parent)
    path = _plain(home / "config.toml")
    raw = path.read_bytes()
    text = raw.decode("utf-8-sig")
    config = _toml(text)
    model_file = _plain(home / "models.json")
    before_model = model_file.read_bytes() if model_file.exists() else None
    levels, repaired = _model(api, profile, home, config, not initial)
    effort = official.get(EFFORT)
    if keep_effort or not isinstance(effort, str) or effort not in levels:
        effort = None
    updated = merge(text, preferences, effort)
    edits = {}
    backup = {"desktop": _desktop(config), EFFORT: config.get(EFFORT),
              "reasoningEffort": profile.get("reasoningEffort")}
    if updated != text:
        edits[path] = raw, updated.encode()
    if repaired is not None:
        backup["levels"] = next(m["supported_reasoning_levels"] for m in json.loads(before_model)["models"]
                                if isinstance(m, dict) and m.get("slug") == config.get("model", profile.get("model")))
        edits[model_file] = before_model, (json.dumps(repaired, indent=2, ensure_ascii=False) + "\n").encode()
    if not initial and effort and effort != profile.get("reasoningEffort"):
        registry = _plain(api.CODEX_PROFILES_PATH)
        old = registry.read_bytes()
        data = json.loads(old)
        [record] = [r for r in data["profiles"] if r.get("id") == profile.get("id")]
        if profile != record or any(r.get("apiKey") or r.get("api_key") for r in data["profiles"]):
            raise ValueError("Registry changed or has legacy credentials; no defaults applied")
        record["reasoningEffort"] = effort
        edits[registry] = old, json.dumps(data, indent=2, ensure_ascii=False).encode()
    committed = []
    try:
        with _mode_edit(home, mode, dry_run) as previous:
            changed_mode = mode is not None and mode != previous
            print(f"{profile['id']}: {', '.join(p.name for p in edits) or 'no file changes'}; "
                  f"local Desktop mode={mode or 'unchanged'} (change={changed_mode}); "
                  f"effort={effort or config.get(EFFORT)}; model levels={','.join(levels)}")
            if dry_run:
                return
            if not initial and (edits or changed_mode):
                backup["local"] = previous
                _backup(api, "preferences.json", json.dumps(backup, ensure_ascii=False, indent=2))
            for file, (old, new) in edits.items():
                _write(api, file, old, new)
                committed.append(file)
                if file.read_bytes() != new:
                    raise OSError(f"Could not verify {file.name}")
    except BaseException:
        conflicts = []
        for file in reversed(committed):
            old, new = edits[file]
            try:
                _write(api, file, new, old)
                if file.read_bytes() != old:
                    conflicts.append(file.name)
            except ERRORS:
                conflicts.append(file.name)
        if conflicts:
            raise OSError("Could not roll back " + ", ".join(conflicts)) from None
        raise
    if effort:
        profile["reasoningEffort"] = effort


def prepare(api: Any, profile: dict, *, new: bool = False, keep_effort: bool = False) -> None:
    """Refresh instructions at launch. Desktop preferences are seeded only once."""
    try:
        if not enabled(api):
            return
        sync_agents(api, [profile])
    except ERRORS as exc:
        print(f"Warning: AGENTS.md sync failed: {exc}", file=sys.stderr)
    if new:
        try:
            if enabled(api):
                apply(api, profile, initial=True, keep_effort=keep_effort)
        except ERRORS as exc:
            print(f"Warning: could not initialize Desktop defaults: {exc}", file=sys.stderr)


def main(args: list[str], api: Any) -> int:
    parser = argparse.ArgumentParser(prog="apicodex defaults")
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("status")
    for verb in ("enable", "disable", "sync-agents", "apply"):
        cmd = commands.add_parser(verb)
        cmd.add_argument("--dry-run", action="store_true")
        if verb == "enable":
            cmd.add_argument("--account", action="store_true", required=True,
                             help="Follow official AGENTS.md and seed new API profiles, including Desktop permissions")
        if verb == "apply":
            cmd.add_argument("profile")
    ns = parser.parse_args(args)
    try:
        active = enabled(api)
        if ns.action == "status":
            print("Official initial preferences and AGENTS.md sync:", "enabled" if active else "disabled")
            return 0
        if ns.dry_run:
            print("Preview only")
        if ns.action in ("enable", "disable"):
            on = ns.action == "enable"
            if on:
                print("New API profiles inherit official Desktop preferences, including local access. "
                      "API launches refresh AGENTS.md.")
            if not ns.dry_run and active != on:
                api.write_json_atomic(_switch(api), {"version": 1, "account": on})
            return 0
        if not active:
            raise ValueError("Run 'apicodex defaults enable --account' first")
        profiles = api.load_codex_profiles(read_only=True)
        if ns.action == "sync-agents":
            count = sync_agents(api, profiles, dry_run=ns.dry_run)
            print(f"AGENTS.md: {count} changes across {len(profiles)} registered profiles")
        else:
            target = api.find_profile(profiles, ns.profile)
            if not target or target.get("type", "api_key") != "api_key":
                raise ValueError("Unknown API profile")
            if ns.dry_run:
                apply(api, target, dry_run=True)
            else:
                with operation_lock(api.CODEX_HOME / ".account-operation.lock"), \
                        api.codex_model_refresh_lock(_home(api, target)):
                    apply(api, target)
        return 0
    except ERRORS as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
