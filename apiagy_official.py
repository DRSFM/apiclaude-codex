"""Select a saved Google login for the real, unmodified official environment."""
from __future__ import annotations

from contextlib import contextmanager
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import shutil
import subprocess

from apiagy import AgyError, Accounts, OTHER_AUTH, account_id, credential_json, login_identity, windows_login


TARGET = "gemini:antigravity"


def write_windows_login(value: str, target: str = TARGET) -> None:
    """Write the native generic credential through Windows Credential Manager."""
    credential_json(value)

    class Attribute(ctypes.Structure):
        _fields_ = [("keyword", wintypes.LPWSTR), ("flags", wintypes.DWORD),
                    ("size", wintypes.DWORD), ("value", ctypes.c_void_p)]

    class Credential(ctypes.Structure):
        _fields_ = [("flags", wintypes.DWORD), ("type", wintypes.DWORD), ("target", wintypes.LPWSTR),
                    ("comment", wintypes.LPWSTR), ("written", wintypes.FILETIME),
                    ("size", wintypes.DWORD), ("blob", ctypes.c_void_p), ("persist", wintypes.DWORD),
                    ("attribute_count", wintypes.DWORD), ("attributes", ctypes.POINTER(Attribute)),
                    ("alias", wintypes.LPWSTR), ("username", wintypes.LPWSTR)]

    api = ctypes.WinDLL("advapi32", use_last_error=True)
    old = ctypes.POINTER(Credential)()
    api.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(type(old))]
    api.CredReadW.restype = wintypes.BOOL
    api.CredWriteW.argtypes = [ctypes.POINTER(Credential), wintypes.DWORD]
    api.CredWriteW.restype = wintypes.BOOL
    api.CredFree.argtypes = [ctypes.c_void_p]
    found = api.CredReadW(target, 1, 0, ctypes.byref(old))
    if not found and ctypes.get_last_error() != 1168:
        raise AgyError("Windows could not inspect the existing official credential. It was not replaced.")
    try:
        encoding = "utf-8"
        if found:
            raw = ctypes.string_at(old.contents.blob, old.contents.size)
            try:
                credential_json(raw.decode("utf-8-sig").rstrip("\x00"))
            except (UnicodeError, AgyError):
                credential_json(raw.decode("utf-16-le").rstrip("\x00"))
                encoding = "utf-16-le"
        raw = value.encode(encoding)
        buffer = ctypes.create_string_buffer(raw)
        entry = Credential(type=1, target=target, size=len(raw), blob=ctypes.cast(buffer, ctypes.c_void_p),
                           persist=old.contents.persist if found else 2,
                           username=old.contents.username if found else "antigravity",
                           comment=old.contents.comment if found else None)
        if not api.CredWriteW(ctypes.byref(entry), 0):
            raise AgyError("Windows could not save the official Antigravity login.")
    finally:
        if found:
            api.CredFree(old)
    if target == TARGET and windows_login() != value:
        raise AgyError("The official Windows login did not pass read-back verification.")


def ensure_official_stopped(root: Path) -> None:
    """Fail closed for native processes not identified as managed Desktop children."""
    shell = shutil.which("pwsh")
    if not shell:
        raise AgyError("PowerShell 7 is required to check the official Antigravity processes.")
    script = ("$ErrorActionPreference='Stop'; ConvertTo-Json -Compress -InputObject @((Get-CimInstance Win32_Process -Filter "
              "\"Name = 'Antigravity.exe' OR Name = 'language_server.exe' OR Name = 'agy.exe'\") | "
              "Select-Object ProcessId,ParentProcessId,Name,CommandLine)")
    result = subprocess.run([shell, "-NoProfile", "-NonInteractive", "-Command", script],
                            capture_output=True, text=True, encoding="utf-8", timeout=15,
                            creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        raise AgyError("Could not verify whether the official Antigravity environment is stopped.")
    try:
        rows = json.loads(result.stdout or "[]")
        if not isinstance(rows, list):
            raise ValueError
        managed = set()
        prefix = (str(root / "desktop") + os.sep).lower().replace("/", "\\")
        for row in rows:
            command = (row.get("CommandLine") or "").lower().replace("/", "\\")
            if row["Name"].lower() == "antigravity.exe" and "--user-data-dir=" + prefix in command.replace('"', ''):
                managed.add(row["ProcessId"])
        for _ in range(len(rows)):
            managed.update(row["ProcessId"] for row in rows if row["ParentProcessId"] in managed)
        busy = any(row["ProcessId"] not in managed for row in rows)
    except (ValueError, KeyError, TypeError):
        raise AgyError("Could not safely identify the official Antigravity processes.") from None
    if busy:
        raise AgyError("Close the official Antigravity App and CLI before switching Default accounts. "
                       "No existing window or login was changed.")


def official_environment() -> dict[str, str]:
    env = {k: v for k, v in os.environ.items()
           if k.upper() not in OTHER_AUTH | {"SSH_CONNECTION", "DEV_URL", "NODE_OPTIONS", "NODE_PATH",
               "SSLKEYLOGFILE", "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "OPENAI_API_KEY", "CODEX_API_KEY"}
           and not k.upper().startswith(("AGY_", "ANTIGRAVITY_", "JETSKI_", "CODEIUM_", "ELECTRON_"))}
    home = Path.home()
    env.update(USERPROFILE=str(home), HOME=str(home), GEMINI_HOME=str(home / ".gemini"),
               APPDATA=str(home / "AppData/Roaming"), LOCALAPPDATA=str(home / "AppData/Local"),
               HOMEDRIVE=home.drive, HOMEPATH=str(home)[len(home.drive):])
    return env


@contextmanager
def official_login(manager: Accounts, name: str):
    identifier = account_id(name)
    if identifier not in {account_id(n) for n in manager.names()}:
        raise AgyError(f"Unknown Google account '{name}'.")
    with manager.lock("official-default"), manager.lock("account-" + identifier):
        ensure_official_stopped(manager.root)
        # A local file would take precedence over the Windows credential. Retain it.
        home = Path.home()
        for path in (home / ".gemini/jetski-standalone-oauth-token",
                     home / ".gemini/antigravity-cli/antigravity-oauth-token"):
            if path.exists():
                raise AgyError("An existing official file-based login needs review before Default can switch accounts. It was retained.")
        selected = credential_json(manager.store.get(identifier))
        if not login_identity(selected):
            raise AgyError("The saved Google account has no verified identity; sign in again through apiagy.")
        previous = windows_login()
        manager.store.set("official-default-backup", previous)
        if manager.store.get("official-default-backup") != previous:
            raise AgyError("Could not preserve the previous official login.")
        write_windows_login(selected)
        rolled_back = False
        try:
            yield official_environment()
        except BaseException:
            # Restore only when startup left no native process and no subsequent login change.
            try:
                ensure_official_stopped(manager.root)
                if windows_login() == selected:
                    write_windows_login(previous)
                    rolled_back = True
            except AgyError:
                pass
            raise
        finally:
            # Never persist an unrecognized account or overwrite the native user's choice.
            if not rolled_back:
                refreshed = windows_login()
                if login_identity(refreshed) != login_identity(selected):
                    raise AgyError("The official login changed to a different account. Saved A/B credentials were retained.")
                if refreshed != selected:
                    manager.store.set(identifier, refreshed)


def launch_cli(manager: Accounts, executable: str, name: str, args: list[str]) -> int:
    with official_login(manager, name) as env:
        return subprocess.call([executable, *args], env=env)
