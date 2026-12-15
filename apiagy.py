#!/usr/bin/env python3
"""Launch native Antigravity CLI with shared or account-specific history."""

from __future__ import annotations

import argparse
from contextlib import closing
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import stat
import subprocess
import sys
import tempfile
import time

from apiagent import write_json_atomic
from codex_accounts import operation_lock
from secure_store import SecureStore, SecureStoreError


APP_DIR = "antigravity-cli"
TOKEN_FILE = "antigravity-oauth-token"
SHARED = "default"
HISTORY_DIRS = ("conversations", "brain", "annotations", "implicit", "knowledge")
HISTORY_FILES = ("conversation_summaries.db", "history.jsonl")
STORAGE_OPTIONS = {"--gemini-dir", "--gemini_dir", "--app-data-dir", "--app_data_dir", "--cli_dir_name", "--login"}
OTHER_AUTH = {
    "AGY_ADC_AUTH", "AGY_ACP_FORCE_FILE_STORAGE", "ANTIGRAVITY_CREDENTIAL_SCOPE",
    "ANTIGRAVITY_GEMINI_DIR", "GEMINI_API_KEY", "GOOGLE_API_KEY",
    "GOOGLE_APPLICATION_CREDENTIALS", "GOOGLE_GENAI_USE_VERTEXAI", "GOOGLE_GEMINI_BASE_URL",
    "SSH_CLIENT", "SSH_TTY",
}


class AgyError(ValueError):
    """An error safe to report without revealing authentication data."""


def account_id(name: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,39}", name) or name.endswith("."):
        raise AgyError("Use a name of 1–40 letters, digits, dots, underscores or hyphens.")
    identifier = name.lower()
    if identifier in {SHARED, "account"} or re.match(r"^(?:con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\.|$)", identifier):
        raise AgyError("This account name is reserved.")
    return identifier


def local_path(path: Path) -> None:
    if path.resolve() != path.absolute() or path.is_symlink():
        raise AgyError(f"Refusing a redirected path: {path}")


def is_encrypted(path: Path) -> bool:
    local_path(path)
    attributes = path.stat().st_file_attributes
    return bool(attributes & stat.FILE_ATTRIBUTE_ENCRYPTED)


def encrypted_directory(path: Path) -> None:
    local_path(path)
    path.mkdir(parents=True, exist_ok=True)
    if not is_encrypted(path):
        encrypt = ctypes.WinDLL("advapi32", use_last_error=True).EncryptFileW
        encrypt.argtypes = [wintypes.LPCWSTR]
        encrypt.restype = wintypes.BOOL
        if not encrypt(str(path)) or not is_encrypted(path):
            raise AgyError(f"Windows EFS could not encrypt {path}. Select an EFS-capable user directory.")


def credential_json(value: str) -> str:
    try:
        data = json.loads(value)
        token = data.get("token") if isinstance(data, dict) else None
        if not isinstance(token, dict) or not all(
            isinstance(token.get(key), str) and token[key] for key in ("access_token", "refresh_token")
        ) or data.get("auth_method") not in (None, "consumer"):
            raise ValueError
    except ValueError:
        raise AgyError("This is not a reusable personal Google login from Antigravity CLI.") from None
    return value


def login_identity(credential: str) -> str:
    email = json.loads(credential).get("id_token_email")
    return email.casefold() if isinstance(email, str) else ""


def read_credential(path: Path) -> str:
    if not is_encrypted(path):
        raise AgyError("The native login file is not EFS-encrypted. Its contents were retained.")
    try:
        return credential_json(path.read_text(encoding="utf-8-sig"))
    except UnicodeError:
        raise AgyError("The encrypted native login file is unreadable.") from None


def write_credential(path: Path, value: str) -> None:
    with path.open("x", encoding="utf-8", newline="") as stream:
        if not is_encrypted(path):
            raise AgyError("The native login file failed to inherit encryption before any credential was written.")
        stream.write(value)
        stream.flush()
        os.fsync(stream.fileno())


def windows_login() -> str:
    """Read the one native Antigravity credential on explicit import."""
    class Credential(ctypes.Structure):
        _fields_ = [
            ("flags", wintypes.DWORD), ("type", wintypes.DWORD), ("target", wintypes.LPWSTR),
            ("comment", wintypes.LPWSTR), ("written", wintypes.FILETIME),
            ("size", wintypes.DWORD), ("blob", ctypes.c_void_p),
        ]

    api = ctypes.WinDLL("advapi32", use_last_error=True)
    pointer = ctypes.POINTER(Credential)()
    api.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(type(pointer))]
    api.CredReadW.restype = wintypes.BOOL
    api.CredFree.argtypes = [ctypes.c_void_p]
    if not api.CredReadW("gemini:antigravity", 1, 0, ctypes.byref(pointer)):
        raise AgyError("Could not read the current Windows Antigravity login. Use 'apiagy account login NAME'.")
    try:
        raw = ctypes.string_at(pointer.contents.blob, pointer.contents.size)
        for encoding in ("utf-8-sig", "utf-16-le"):
            try:
                return credential_json(raw.decode(encoding).rstrip("\x00"))
            except (UnicodeError, AgyError):
                continue
        raise AgyError("The Windows Antigravity login uses an unsupported format. Sign in through apiagy.")
    finally:
        api.CredFree(pointer)


def profile_environment(home: Path) -> dict[str, str]:
    temp = home / "temp"
    encrypted_directory(temp)
    env = {key: value for key, value in os.environ.items() if key.upper() not in OTHER_AUTH
           and not key.upper().startswith("AGY_LLM_GATEWAY_")}
    env.update(USERPROFILE=str(home), GEMINI_HOME=str(home / ".gemini"), TMP=str(temp), TEMP=str(temp),
               SSH_CONNECTION="127.0.0.1 1 127.0.0.1 2", AGY_CLI_DISABLE_AUTO_UPDATE="true")
    return env


def require_agy_executable() -> str:
    executable = shutil.which("agy.exe")
    if not executable:
        raise AgyError("Official agy.exe is not on PATH.")
    return executable


def copy_database(source: Path, target: Path) -> None:
    deadline = time.monotonic() + 10

    def progress(_status: int, _remaining: int, _total: int) -> None:
        if time.monotonic() > deadline:
            raise AgyError(f"The current history database stayed busy: {source.name}")

    with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True, timeout=2)) as original:
        with closing(sqlite3.connect(target)) as snapshot:
            original.backup(snapshot, pages=64, progress=progress, sleep=0.05)
            if snapshot.execute("PRAGMA quick_check(1)").fetchone() != ("ok",):
                raise AgyError(f"The imported chat database failed validation: {source.name}")


def copy_history_item(source: Path, target: Path) -> None:
    local_path(source)
    if source.is_dir():
        target.mkdir()
        for item in source.iterdir():
            if not item.name.endswith((".db-wal", ".db-shm", ".db-journal")):
                copy_history_item(item, target / item.name)
    elif source.suffix.lower() == ".db":
        copy_database(source, target)
    elif source.is_file():
        shutil.copyfile(source, target)


def prepare_profile(home: Path, source: Path | None = None) -> None:
    native = home / ".gemini" / APP_DIR
    encrypted_directory(home)
    encrypted_directory(native.parent)
    if native.exists() or source is None:
        encrypted_directory(native)
        return
    with tempfile.TemporaryDirectory(prefix="history-", dir=native.parent) as staging:
        snapshot = Path(staging) / APP_DIR
        encrypted_directory(snapshot)
        for name in (*HISTORY_FILES, *HISTORY_DIRS):
            if (source / name).exists():
                copy_history_item(source / name, snapshot / name)
        os.replace(snapshot, native)


def process_running(pid: int) -> bool:
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel.WaitForSingleObject.restype = wintypes.DWORD
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
    if not handle:
        return ctypes.get_last_error() != 87  # ERROR_INVALID_PARAMETER: no such PID
    try:
        return kernel.WaitForSingleObject(handle, 0) != 0
    finally:
        kernel.CloseHandle(handle)


class Accounts:
    def __init__(self, root: Path, original: Path) -> None:
        self.root = root
        self.original = original
        self.registry = root / "accounts.json"
        self.store = SecureStore(root / "secrets")

    def names(self) -> list[str]:
        local_path(self.registry)
        if not self.registry.exists():
            return []
        try:
            data = json.loads(self.registry.read_text(encoding="utf-8"))
            if not isinstance(data, list) or not all(isinstance(name, str) for name in data):
                raise ValueError
            ids = {account_id(name) for name in data}
            if len(ids) != len(data):
                raise ValueError
            return data
        except (UnicodeError, ValueError):
            raise AgyError("The apiagy account list is invalid. It was retained.") from None

    def display_labels(self, names: list[str]) -> dict[str, str]:
        labels: dict[str, str] = {}
        for name in names:
            try:
                credential = self.store.get(account_id(name))
                data = json.loads(credential)
                email = data.get("id_token_email") if isinstance(data, dict) else None
                if isinstance(email, str) and email.strip():
                    clean = "".join(c for c in email if c.isprintable()).strip()
                    if not clean:
                        continue
                    labels[name] = clean if clean.casefold() == name.casefold() else f"{clean} ({name})"
            except (KeyError, SecureStoreError, TypeError, ValueError, OSError):
                continue
        return labels

    def lock(self, name: str):
        return operation_lock(self.root / "locks" / f"{name}.lock")

    def save(self, name: str, credential: str) -> None:
        identifier = account_id(name)
        with self.lock("registry"), self.lock(f"account-{identifier}"):
            names = self.names()
            self.store.set(identifier, credential_json(credential))
            if not any(account_id(saved) == identifier for saved in names):
                write_json_atomic(self.registry, [*names, name])

    def login(self, executable: str, name: str) -> int:
        account_id(name)
        parent = self.root / "login"
        encrypted_directory(parent)
        home = Path(tempfile.mkdtemp(prefix="sign-in-", dir=parent))
        native = home / ".gemini" / APP_DIR
        token = native / TOKEN_FILE
        try:
            prepare_profile(home)
            result = subprocess.run([executable, "acp", "--login", "--gemini-dir", str(native.parent),
                                     "--app-data-dir", APP_DIR], env=profile_environment(home))
            if result.returncode == 0:
                self.save(name, read_credential(token))
                token.unlink()
            return result.returncode
        finally:
            if token.exists():
                print(f"The encrypted sign-in was retained at {token}.", file=sys.stderr)
            else:
                shutil.rmtree(home)

    def recover(self, marker: Path, token: Path) -> None:
        local_path(marker)
        local_path(token)
        if not marker.exists():
            if token.exists():
                raise AgyError("Found an unclaimed native login file. It was retained.")
            return
        try:
            pending = json.loads(marker.read_text(encoding="utf-8"))
            identifier = account_id(pending["account"])
            pid = pending["pid"]
        except (KeyError, TypeError, ValueError):
            raise AgyError(f"The last launch record is unreadable. The encrypted login was retained at {token}.") from None
        if type(pid) is not int or pid <= 0 or process_running(pid):
            raise AgyError(f"A previous launch may still be using this profile. The encrypted login was retained at {token}.")
        with self.lock(f"account-{identifier}"):
            self.finish(marker, token, identifier, allow_logout=False)

    def finish(self, marker: Path, token: Path, identifier: str, *, allow_logout: bool) -> None:
        local_path(token)
        if token.exists():
            updated = read_credential(token)
            saved = self.store.get(identifier)
            old_identity, new_identity = login_identity(saved), login_identity(updated)
            if old_identity and new_identity and old_identity != new_identity:
                raise AgyError(f"The running CLI changed Google accounts. The encrypted login was retained at {token}.")
            if updated != saved:
                self.store.set(identifier, updated)
            token.unlink()
        elif allow_logout:
            self.store.clear(identifier)
        marker.unlink()

    def launch(self, executable: str, name: str, shared: bool, args: list[str]) -> int:
        if any(argument.split("=", 1)[0] in STORAGE_OPTIONS for argument in args):
            raise AgyError("apiagy manages the login and data directory for this session.")
        identifier = account_id(name)
        if identifier not in {account_id(saved) for saved in self.names()}:
            raise AgyError(f"Unknown account '{name}'. Use 'apiagy account login {name}'.")
        if shared:
            from apiagy_official import launch_cli
            return launch_cli(self, executable, name, args)
        scope = SHARED if shared else identifier
        home = self.root / "profiles" / scope
        native = home / ".gemini" / APP_DIR
        token = native / TOKEN_FILE
        marker = home / "active-login.json"
        with self.lock(f"profile-{scope}"):
            from apiagy_account_desktop import AccountDesktop
            AccountDesktop(self.root, name).recover()
            self.recover(marker, token)
            with self.lock(f"account-{identifier}"):
                try:
                    credential = self.store.get(identifier)
                except KeyError:
                    raise AgyError(f"Account '{name}' needs sign-in. Use 'apiagy account login {name}'.") from None
                prepare_profile(home, self.original if shared else None)
                env = profile_environment(home)
                write_json_atomic(marker, {"account": identifier, "pid": None})
                child = None
                status = None
                try:
                    write_credential(token, credential)
                    child = subprocess.Popen([executable, *args], env=env)
                    write_json_atomic(marker, {"account": identifier, "pid": child.pid})
                    status = child.wait()
                    return status
                finally:
                    if child is None or child.poll() is not None:
                        if child is None and token.exists() and token.stat().st_size == 0:
                            token.unlink()
                        self.finish(marker, token, identifier, allow_logout=status == 0)


def select(
    names: list[str],
    *,
    shared_available: bool,
    api_available: bool = False,
    labels: dict[str, str] | None = None,
) -> str | None:
    if shared_available:
        print("[0] Default (official history)")
    for index, name in enumerate(names, 1):
        display = labels.get(name, name) if labels else name
        print(f"[{index}] {display}")
    if api_available:
        print(f"[{len(names) + 1}] AnyRouter (isolated API history)")
    selection = input("Choose a number (Enter to cancel): ").strip()
    if not selection:
        return None
    if shared_available and selection == "0":
        return SHARED
    if api_available and selection == str(len(names) + 1):
        return "api:anyrouter"
    for index, name in enumerate(names, 1):
        if selection == str(index):
            return name
    raise AgyError("Invalid selection.")


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] in {"-h", "--help"}:
        print("apiagy [ACCOUNT | default ACCOUNT] [-- AGY_ARGS]\n"
              "apiagy anyrouter [-- AGY_ARGS]\n"
              "apiagy --desktop [ACCOUNT | default ACCOUNT | anyrouter] [--key NAME]\n"
              "apiagy api {list,import-codex,use,archive,restore} ...\n"
              "apiagy account {list,login,import-windows,import-encrypted} [NAME] [FILE]")
        return 0
    try:
        if os.name != "nt":
            raise AgyError("apiagy requires Windows with EFS support.")
        home = Path.home().resolve()
        manager = Accounts(home / ".apiagy", home / ".gemini" / APP_DIR)
        from apiagy_api import ApiProfiles
        api_profiles = ApiProfiles(home / ".apiagy")
        if "--desktop" in args:
            from apiagy_desktop import command as desktop_command
            args.remove("--desktop")
            return desktop_command(home / ".apiagy", args)
        if args[:1] == ["api"]:
            return api_profiles.command(args[1:])
        if args[:1] in (["anyrouter"], ["any"]) and args[0].casefold() not in {
            account_id(name) for name in manager.names()
        }:
            args.pop(0)
            if args[:1] == ["--"]:
                args.pop(0)
            return api_profiles.launch(require_agy_executable(), args)
        if args and args[0] == "account":
            parser = argparse.ArgumentParser(prog="apiagy account")
            commands = parser.add_subparsers(dest="command", required=True)
            commands.add_parser("list")
            for command in ("login", "import-windows", "import-encrypted"):
                sub = commands.add_parser(command)
                sub.add_argument("name")
                if command == "import-encrypted":
                    sub.add_argument("file", type=Path)
            options = parser.parse_args(args[1:])
            if options.command == "list":
                for name in manager.names():
                    print(name)
                return 0
            if options.command == "login":
                return manager.login(require_agy_executable(), options.name)
            credential = windows_login() if options.command == "import-windows" else read_credential(options.file.absolute())
            manager.save(options.name, credential)
            print(f"Saved Google login for '{options.name}'.")
            return 0
        names = manager.names()
        api_available = api_profiles.visible()
        if not names and not api_available:
            if api_profiles.config.exists():
                raise AgyError("No active profiles. Run 'apiagy api restore anyrouter' to show the API profile.")
            raise AgyError("No Google accounts saved. Start with 'apiagy account login NAME'.")
        shared = False
        labels = manager.display_labels(names) if not args or args == [SHARED] else None
        name = args.pop(0) if args else select(
            names, shared_available=bool(names), api_available=api_available, labels=labels,
        )
        if name == "api:anyrouter":
            return api_profiles.launch(require_agy_executable(), args)
        if name == SHARED:
            shared = True
            name = args.pop(0) if args else select(names, shared_available=False, labels=labels)
        if name is None:
            return 0
        if args[:1] == ["--"]:
            args.pop(0)
        return manager.launch(require_agy_executable(), name, shared, args)
    except (SecureStoreError, OSError, ValueError, sqlite3.Error) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except (EOFError, KeyboardInterrupt):
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
