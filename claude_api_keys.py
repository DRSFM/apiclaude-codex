"""Named credentials for native Claude nodes."""
from __future__ import annotations

import argparse
from contextlib import ExitStack, contextmanager, suppress
from getpass import GetPassWarning
import sys
from typing import Any, Callable, Iterator
import uuid
import warnings

from codex_accounts import registry_profiles
from codex_api_keys import ApiKeyError, _read, prompt_key_choice, saved_keys, validated_key_name
from secure_store import SecureStore, SecureStoreError


def node_keys(node: dict[str, Any]) -> list[dict[str, str]]:
    if "api_keys" not in node:
        return saved_keys(node, active_field="credential_id")
    if "apiKeys" in node:
        raise ApiKeyError("Claude node has two saved key lists; both were retained.")
    entries = node["api_keys"]
    if not isinstance(entries, list) or any(not isinstance(item, dict) for item in entries):
        raise ApiKeyError("Invalid saved Claude API key list; node was retained.")
    normalized = [{"name": item.get("name"), "credentialId": item.get("credential_id")} for item in entries]
    return saved_keys({"apiKeys": normalized, "credentialId": node.get("credential_id")})


def set_node_keys(node: dict[str, Any], entries: list[dict[str, str]]) -> None:
    # Keep existing Windows installations able to read previously saved nodes.
    if "api_keys" in node:
        node["api_keys"] = [{"name": item["name"], "credential_id": item["credentialId"]} for item in entries]
    else:
        node["apiKeys"] = entries


def _native_node(config: dict[str, Any], name: str, api: Any) -> dict[str, Any]:
    node = config["nodes"].get(name)
    if node is None:
        raise ApiKeyError("Select an existing Claude API node.")
    if api.is_claude_codex_bridge(node):
        raise ApiKeyError("Manage bridge credentials with 'apicodex keys' on the linked Codex profile.")
    if api.claude_node_isolation(node) == "isolated" and not api.is_safe_claude_node_home(name, node):
        raise ApiKeyError("Refusing an unsafe Claude node home.")
    return node


def read_hidden_key(getpass: Callable[[str], str], prompt: str) -> str:
    with warnings.catch_warnings():
        warnings.simplefilter("error", GetPassWarning)
        try:
            return getpass(prompt)
        except GetPassWarning:
            raise ApiKeyError("Use an interactive terminal that can hide API key input.") from None


@contextmanager
def staged_credential(store: SecureStore, token: str) -> Iterator[str]:
    reference = f"claude-key:{uuid.uuid4().hex}"
    try:
        store.set(reference, token)
        if store.get(reference) != token:
            raise ApiKeyError("Could not verify the new API key.")
        yield reference
    except (KeyError, OSError, SecureStoreError, ValueError):
        with suppress(OSError, SecureStoreError):
            store.clear(reference)
        raise


def _add(name: str, label: str, api: Any) -> None:
    label = validated_key_name(label)
    initial = _native_node(api.load_claude_config(), name, api)
    active = initial.get("credential_id") or api.claude_credential_id(name)
    entries = node_keys(initial) or [{"name": "account-1", "credentialId": active}]
    if any(item["name"].casefold() == label.casefold() for item in entries):
        raise ApiKeyError("That API key name already exists.")
    _read(active, api)
    token = api.clean_hidden_prefix(read_hidden_key(api.getpass, "API key (hidden): "))
    if not token.strip() or token == api.CODEX_API_AUTH_MARKER:
        raise ApiKeyError("API key cannot be empty or a placeholder.")
    with api._claude_config_lock():
        config = api._read_claude_config()
        node = _native_node(config, name, api)
        if node != initial:
            raise ApiKeyError("Claude node changed during key entry. Reload and retry.")
        with staged_credential(api.SECRET_STORE, token) as reference:
            set_node_keys(node, [*entries, {"name": label, "credentialId": reference}])
            node["credential_id"] = active
            api.write_json_atomic(api.CLAUDE_CONFIG_PATH, config)
    print(f"Saved API key '{label}' for Claude node '{name}'.")


def import_codex(name: str, profile_name: str, api: Any, *, dry_run: bool = False) -> None:
    initial = _native_node(api._read_claude_config(), name, api)
    node_keys(initial)
    profile = api.find_profile(registry_profiles(api), profile_name)
    if (not profile or profile.get("type", "api_key") != "api_key"
            or not api.is_safe_api_profile_home(profile)):
        raise ApiKeyError("Select an existing, safe Codex API profile to import.")
    incoming = saved_keys(profile) or [{
        "name": "account-1",
        "credentialId": profile.get("credentialId") or api.codex_credential_id(profile),
    }]
    if dry_run:
        print(f"Would import into Claude node '{name}': {', '.join(item['name'] for item in incoming)}")
        return
    source_values = [_read(item["credentialId"], api) for item in incoming]
    with api._claude_config_lock():
        config = api._read_claude_config()
        node = _native_node(config, name, api)
        if node != initial:
            raise ApiKeyError("Claude node changed during key import. Reload and retry.")
        active = node.get("credential_id") or api.claude_credential_id(name)
        registered = node_keys(node)
        existing = registered or [{"name": "account-1", "credentialId": active}]
        old_values = {item["credentialId"]: _read(item["credentialId"], api) for item in existing}
        planned = []
        used = set()
        for item, value in zip(incoming, source_values):
            label = item["name"]
            current = next((old for old in existing if old["name"].casefold() == label.casefold()), None)
            if registered and current is not None:
                reference = current["credentialId"]
                if old_values[reference] != value:
                    raise ApiKeyError("A Claude API key name has a different value; choose different names before importing.")
            elif not registered:
                reference = active if active not in used and old_values[active] == value else None
            else:
                reference = None
            if reference:
                used.add(reference)
            planned.append((label, reference, value))
        retained = [item.copy() for item in existing if item["credentialId"] not in used]
        labels = {item["name"].casefold() for item in incoming}
        for item in retained:
            if item["name"].casefold() in labels:
                label = "previous-key"
                suffix = 2
                while label.casefold() in labels:
                    label = f"previous-key-{suffix}"
                    suffix += 1
                item["name"] = label
            labels.add(item["name"].casefold())
        with ExitStack() as credentials:
            imported = []
            for label, reference, value in planned:
                if reference is None:
                    reference = credentials.enter_context(staged_credential(api.SECRET_STORE, value))
                imported.append({"name": label, "credentialId": reference})
            entries = [*imported, *retained]
            if entries != registered:
                set_node_keys(node, entries)
                node["credential_id"] = active
                api.write_json_atomic(api.CLAUDE_CONFIG_PATH, config)
        # If read-back fails after publication, retain the keys the registry may now reference.
        if entries != registered:
            saved = api._read_claude_config()["nodes"][name]
            if saved.get("credential_id") != active or node_keys(saved) != entries:
                raise ApiKeyError("Could not verify Claude API key metadata; credentials were retained.")
    print(f"Imported saved key names into Claude node '{name}'. Its current key and conversation paths are unchanged.")


def _select(
    name: str, label: str, api: Any, *, expected: dict[str, Any] | None = None,
) -> str:
    with api._claude_config_lock():
        config = api._read_claude_config()
        node = _native_node(config, name, api)
        if expected is not None and node != expected:
            raise ApiKeyError("Claude node changed during key selection. Reload and retry.")
        active = node.get("credential_id") or api.claude_credential_id(name)
        entries = node_keys(node) or [{"name": "account-1", "credentialId": active}]
        entry = next((item for item in entries if item["name"].casefold() == label.casefold()), None)
        if entry is None:
            raise ApiKeyError("Saved API key name not found.")
        selected = entry["credentialId"]
        _read(selected, api)
        if selected != active:
            node["credential_id"] = selected
            api.write_json_atomic(api.CLAUDE_CONFIG_PATH, config)
        return selected


def choose_for_launch(config: dict[str, Any], name: str, api: Any) -> bool:
    try:
        node = config["nodes"][name]
        entries = node_keys(node)
        if len(entries) < 2 or not sys.stdin.isatty():
            return True
        entry = prompt_key_choice(
            name, entries, node["credential_id"],
            "Restart an existing Claude client to apply a different key.",
        )
        if entry is None:
            return False
        selected = _select(name, entry["name"], api, expected=node)
        node["credential_id"] = selected
        # The selection is already committed. Subsequent launch metadata saves
        # must not write it back over a later selection from another process.
        if isinstance(config, api._ClaudeConfig):
            config.baseline["nodes"][name]["credential_id"] = selected
        return True
    except (EOFError, KeyboardInterrupt):
        print("\nCancelled.")
    except ApiKeyError as exc:
        print(f"Error: {exc}", file=sys.stderr)
    except (KeyError, OSError, SecureStoreError, ValueError):
        print("Error: could not read or select a saved Claude API key.", file=sys.stderr)
    return False


def main(args: list[str], api: Any) -> int:
    parser = argparse.ArgumentParser(prog="apiclaude keys", description="Manage named API keys for a Claude node.")
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("add", "list", "use"):
        sub = commands.add_parser(command)
        sub.add_argument("node")
        if command != "list":
            sub.add_argument("name")
    importer = commands.add_parser("import-codex")
    importer.add_argument("node")
    importer.add_argument("profile")
    importer.add_argument("--dry-run", action="store_true")
    try:
        options = parser.parse_args(args)
    except SystemExit as exc:
        return int(exc.code or 0)
    try:
        if options.command == "add":
            _add(options.node, options.name, api)
        elif options.command == "import-codex":
            import_codex(options.node, options.profile, api, dry_run=options.dry_run)
        elif options.command == "use":
            api.load_claude_config()
            _select(options.node, options.name, api)
            print("API key selected. Restart this node's running clients to apply the change.")
        else:
            node = _native_node(api._read_claude_config(), options.node, api)
            active = node.get("credential_id") or api.claude_credential_id(options.node)
            entries = node_keys(node) or [{"name": "account-1", "credentialId": active}]
            for index, entry in enumerate(entries, 1):
                marker = " (current)" if entry["credentialId"] == active else ""
                print(f"[{index}] {entry['name']}{marker}")
        return 0
    except (EOFError, KeyboardInterrupt):
        print("\nCancelled.")
    except ApiKeyError as exc:
        print(f"Error: {exc}", file=sys.stderr)
    except (KeyError, OSError, SecureStoreError, ValueError):
        print("Error: could not access the saved Claude API keys or node configuration.", file=sys.stderr)
    return 1
