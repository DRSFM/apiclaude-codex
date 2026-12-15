"""Isolated Gemini API profiles for the native Windows Antigravity CLI."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid

import apiagent as api
import profile_archive
from apiagy import (APP_DIR, STORAGE_OPTIONS, TOKEN_FILE, AgyError, local_path,
                    prepare_profile, process_running, profile_environment)
from codex_accounts import operation_lock, registry_profiles
from codex_api_keys import saved_keys
from secure_store import SecureStore, SecureStoreError


PROVIDER = "anyrouter"
BASE_URL = "https://anyrouter.top"
MODEL = "gemini-4-neon"
DEFAULT_MODEL_LABEL = "Gemini 4 Neon (Medium)"
BLOCKED_OPTIONS = STORAGE_OPTIONS | {"--settings", "--remote-agent", "--remote-control"}


class ApiProfiles:
    def __init__(self, root: Path):
        self.root = root
        self.config = root / "api-profiles" / "anyrouter.json"
        self.home = root / "api-profiles" / "anyrouter"
        self.store = SecureStore(root / "secrets")

    def lock(self):
        return operation_lock(self.root / "locks" / "api-anyrouter.lock")

    def visible(self) -> bool:
        return self.config.exists() and PROVIDER not in profile_archive.read(self.config)

    def read(self) -> dict | None:
        local_path(self.config)
        if not self.config.exists():
            return None
        try:
            data = json.loads(self.config.read_text(encoding="utf-8"))
            if (not isinstance(data, dict) or data.get("version") != 1
                    or data.get("baseUrl") != BASE_URL or data.get("model") != MODEL
                    or not saved_keys(data)
                    or any(not e["credentialId"].startswith("apiagy:anyrouter:") for e in saved_keys(data))):
                raise ValueError
            return data
        except (UnicodeError, ValueError, TypeError):
            raise AgyError("The AnyRouter API profile is invalid. It was retained.") from None

    def secret(self, reference: str) -> str:
        try:
            value = api.clean_hidden_prefix(self.store.get(reference))
            if not value.strip() or value == api.CODEX_API_AUTH_MARKER:
                raise ValueError
            return value
        except (KeyError, SecureStoreError, ValueError):
            raise AgyError("The selected AnyRouter key is unavailable; no other key was substituted.") from None

    def import_codex(self, *, dry_run: bool = False) -> None:
        with self.lock():
            if self.read() is not None:
                raise AgyError("AnyRouter is already configured. Its keys and history were retained.")
            source = next((p for p in registry_profiles(api) if p.get("id") == PROVIDER), None)
            if (source is None or source.get("type", "api_key") != "api_key"
                    or source.get("baseUrl", "").rstrip("/") not in (BASE_URL, BASE_URL + "/v1")):
                raise AgyError("No saved Codex AnyRouter profile at https://anyrouter.top was found.")
            entries = saved_keys(source) or [{"name": "account-1", "credentialId": source.get("credentialId")
                                             or api.codex_credential_id(source)}]
            values = []
            for entry in entries:
                try:
                    value = api.clean_hidden_prefix(api.SECRET_STORE.get(entry["credentialId"]))
                    if not value.strip() or value == api.CODEX_API_AUTH_MARKER:
                        raise ValueError
                except (KeyError, SecureStoreError, ValueError):
                    raise AgyError("A saved Codex AnyRouter key is unavailable. Import stopped.") from None
                values.append(value)
            if dry_run:
                print(f"Would import {len(entries)} encrypted keys into an isolated AnyRouter profile.")
                return
            target_entries = []
            selected = None
            for entry, value in zip(entries, values):
                reference = "apiagy:anyrouter:" + uuid.uuid4().hex
                self.store.set(reference, value)
                if self.secret(reference) != value:
                    raise AgyError("Could not verify an imported API key. Original keys were retained.")
                target_entries.append({"name": entry["name"], "credentialId": reference})
                if entry["credentialId"] == source.get("credentialId"):
                    selected = reference
            data = {"version": 1, "baseUrl": BASE_URL, "model": MODEL, "apiKeys": target_entries,
                    "credentialId": selected or target_entries[0]["credentialId"]}
            api.write_json_atomic(self.config, data)
            if self.read() != data:
                raise AgyError("Could not verify the saved AnyRouter profile.")
            print(f"Imported {len(entries)} encrypted keys. AnyRouter starts with its own empty history.")

    def choose(self, data: dict, label: str | None = None) -> dict | None:
        entries = saved_keys(data)
        if label is None and len(entries) > 1 and sys.stdin.isatty():
            current = next(i for i, e in enumerate(entries, 1) if e["credentialId"] == data["credentialId"])
            print("AnyRouter API key (shared AnyRouter history)")
            for i, entry in enumerate(entries, 1):
                print(f"[{i}] {entry['name']}" + (" (current)" if i == current else ""))
            label = input(f"Choose number or name [{current}], q to cancel: ").strip() or str(current)
            if label.casefold() == "q":
                return None
        if label is None:
            return next(e for e in entries if e["credentialId"] == data["credentialId"])
        entry = (entries[int(label) - 1] if label.isdigit() and 1 <= int(label) <= len(entries)
                 else next((e for e in entries if e["name"].casefold() == label.casefold()), None))
        if entry is None:
            raise AgyError("Choose a listed AnyRouter key number or name.")
        return entry

    def remember(self, data: dict, entry: dict) -> None:
        if data["credentialId"] != entry["credentialId"]:
            updated = {**data, "credentialId": entry["credentialId"]}
            api.write_json_atomic(self.config, updated)
            if self.read() != updated:
                raise AgyError("Could not verify the selected AnyRouter key.")

    def prepare(self) -> dict[str, str]:
        prepare_profile(self.home)
        native = self.home / ".gemini" / APP_DIR
        token = native / TOKEN_FILE
        local_path(token)
        if token.exists():
            raise AgyError("Unexpected Google login in the AnyRouter profile. It was retained.")
        settings = native / "settings.json"
        local_path(settings)
        data = json.loads(settings.read_text(encoding="utf-8")) if settings.exists() else {}
        if not isinstance(data, dict) or data.get("modelProvider", "gemini") != "gemini":
            raise AgyError("AnyRouter settings select another login mode. Settings were retained.")
        updated = {**data, "modelProvider": "gemini", "model": data.get("model") or DEFAULT_MODEL_LABEL}
        if updated != data:
            api.write_json_atomic(settings, updated)
        env = profile_environment(self.home)
        # Native app data, home-based customizations and temporary files stay in this profile.
        for key in list(env):
            if key.upper() in {"ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "OPENAI_API_KEY", "CODEX_API_KEY"}:
                del env[key]
        directories = {"HOME": self.home, "APPDATA": self.home / "AppData" / "Roaming",
                       "LOCALAPPDATA": self.home / "AppData" / "Local",
                       "XDG_CONFIG_HOME": self.home / ".config", "XDG_CACHE_HOME": self.home / ".cache",
                       "XDG_DATA_HOME": self.home / ".local" / "share"}
        for key, path in directories.items():
            local_path(path)
            path.mkdir(parents=True, exist_ok=True)
            env[key] = str(path)
        env.update(HOMEDRIVE=self.home.drive, HOMEPATH=str(self.home)[len(self.home.drive):],
                   GOOGLE_GEMINI_BASE_URL=BASE_URL)
        return env

    def launch(self, executable: str, args: list[str]) -> int:
        if any(arg.split("=", 1)[0] in BLOCKED_OPTIONS for arg in args) or (args and args[0] == "remote-control"):
            raise AgyError("apiagy manages API authentication and local data; these overrides are not allowed.")
        with self.lock():
            data = self.read()
            if data is None:
                raise AgyError("Run 'apiagy api import-codex anyrouter' first.")
            marker = self.home / "active-api.json"
            local_path(marker)
            if marker.exists():
                pending = json.loads(marker.read_text(encoding="utf-8"))
                pid = pending.get("pid") if isinstance(pending, dict) else None
                if type(pid) is not int or pid <= 0 or process_running(pid):
                    raise AgyError("A previous AnyRouter process may still be running; its data was retained.")
            entry = self.choose(data)
            if entry is None:
                return 0
            secret = self.secret(entry["credentialId"])
            env = self.prepare()
            env["GEMINI_API_KEY"] = secret
            child = None
            api.write_json_atomic(marker, {"pid": None})
            try:
                child = subprocess.Popen([executable, *args], env=env)
                api.write_json_atomic(marker, {"pid": child.pid})
                self.remember(data, entry)
                return child.wait()
            finally:
                if child is None or child.poll() is not None:
                    marker.unlink()

    def command(self, args: list[str]) -> int:
        parser = argparse.ArgumentParser(prog="apiagy api")
        commands = parser.add_subparsers(dest="command", required=True)
        listing = commands.add_parser("list").add_mutually_exclusive_group()
        listing.add_argument("--archived", action="store_true")
        listing.add_argument("--all", action="store_true")
        for action in ("archive", "restore"):
            sub = commands.add_parser(action)
            sub.add_argument("provider", choices=[PROVIDER])
            sub.add_argument("--dry-run", action="store_true")
        imp = commands.add_parser("import-codex")
        imp.add_argument("provider", choices=[PROVIDER])
        imp.add_argument("--dry-run", action="store_true")
        use = commands.add_parser("use")
        use.add_argument("provider", choices=[PROVIDER])
        use.add_argument("key")
        options = parser.parse_args(args)
        if options.command == "import-codex":
            self.import_codex(dry_run=options.dry_run)
        elif options.command in ("archive", "restore"):
            if self.read() is None:
                raise AgyError("No AnyRouter API profile configured.")
            return profile_archive.change(api, self.config, {PROVIDER: PROVIDER}, options.command, options.dry_run)
        else:
            with self.lock():
                data = self.read()
                if data is None:
                    raise AgyError("No AnyRouter API profile configured.")
                if options.command == "use":
                    entry = self.choose(data, options.key)
                    self.secret(entry["credentialId"])
                    self.remember(data, entry)
                else:
                    archived = not self.visible()
                    if not options.all and options.archived != archived:
                        print("No matching API profiles.")
                        return 0
                    marker = " [archived]" if archived else ""
                    print(f"AnyRouter{marker} | {BASE_URL} | {MODEL} | {self.home}")
                    for entry in saved_keys(data):
                        print(entry["name"] + (" (current)" if entry["credentialId"] == data["credentialId"] else ""))
        return 0
