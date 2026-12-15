"""Google Desktop accounts: official Default, or named profiles sharing CLI history."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import time
import uuid

from apiagy import (AgyError, Accounts, APP_DIR, TOKEN_FILE, account_id, credential_json,
                    encrypted_directory, local_path, login_identity, prepare_profile,
                    process_running, read_credential, select, write_credential)
from apiagy_desktop import (Desktop, format_desktop_window_title, read_object,
                            require_desktop_executable, sync_official_plugins,
                            wait_with_window_label)
from apiagy_official import ensure_official_stopped, official_login
from apiagent import write_json_atomic


DESKTOP_TOKEN = "jetski-standalone-oauth-token"


def shared_history_link(home: Path) -> Path:
    """Only allow the native Desktop alias to point to this account's canonical CLI data."""
    prepare_profile(home)
    source = home / ".gemini" / APP_DIR
    alias = home / ".gemini/antigravity"
    local_path(source)
    if os.path.lexists(alias):
        if getattr(alias.lstat(), "st_reparse_tag", 0) != stat.IO_REPARSE_TAG_MOUNT_POINT or alias.resolve() != source:
            raise AgyError("The Desktop history path already contains other data. It was retained.")
    else:
        shell = shutil.which("pwsh")
        if not shell:
            raise AgyError("PowerShell 7 is required to link Desktop and CLI history.")
        env = {**os.environ, "APIAGY_LINK": str(alias), "APIAGY_SOURCE": str(source)}
        result = subprocess.run([shell, "-NoProfile", "-NonInteractive", "-Command",
            "$ErrorActionPreference='Stop'; New-Item -ItemType Junction -Path $env:APIAGY_LINK -Target $env:APIAGY_SOURCE | Out-Null"],
            env=env, capture_output=True, timeout=15, creationflags=subprocess.CREATE_NO_WINDOW)
        if result.returncode or alias.resolve() != source:
            raise AgyError("Desktop/CLI history link verification failed. Existing files were retained.")
    return source


class AccountDesktop(Desktop):
    label = "Google account"
    def __init__(self, root: Path, name: str, official: bool = False):
        super().__init__(root)
        self.name = name
        self.identifier = account_id(name)
        self.official = official
        self.manager = Accounts(root, Path.home() / ".gemini" / APP_DIR)
        scope = "default" if official else "accounts/" + self.identifier
        self.directory = root / "desktop" / scope
        self.home = Path.home() if official else root / "profiles" / self.identifier
        self.native = self.home / ".gemini" / ("antigravity" if official else APP_DIR)
        self.electron = self.home / "AppData/Roaming/Antigravity" if official else self.directory / "electron"
        self.runtime = self.directory / "runtime.json"
        self.marker = self.directory / "active-login.json"
        self.token = self.home / ".gemini" / DESKTOP_TOKEN
        self.expected_identity = ""
        self.window_label = ""

    def ensure_stopped(self) -> None:
        super().ensure_stopped()
        # Covers a native backend restarted by Electron after its first PID was recorded.
        if self.native_active():
            raise AgyError("This Google Desktop backend may still be running. Close only its window first.")

    def native_active(self) -> bool:
        for path in (self.native / "daemon").glob("hub_*.json"):
            data = read_object(path)
            if not data and not path.exists():
                continue
            pid = data.get("pid")
            if type(pid) is not int or pid <= 0 or process_running(pid):
                return True
        return False

    def recover(self) -> None:
        if self.official:
            return
        self.ensure_stopped()
        marker = read_object(self.marker)
        local_path(self.token)
        if not marker:
            if self.token.exists():
                raise AgyError("An unclaimed Desktop login file was retained for review.")
            return
        if marker.get("account") != self.identifier:
            raise AgyError("The pending Desktop login belongs to another account. It was retained.")
        with self.manager.lock("account-" + self.identifier):
            self.finish_login(marker, recovered=True)

    def finish_login(self, marker: dict, *, recovered: bool = False) -> None:
        if not self.token.exists():
            raise AgyError("The Desktop login was removed or signed out. The saved Google account was retained.")
        updated = read_credential(self.token)
        saved = self.manager.store.get(self.identifier)
        if not login_identity(updated) or login_identity(updated) != login_identity(saved):
            raise AgyError("Desktop changed Google accounts. Its encrypted login and the saved account were retained.")
        if saved != updated and hashlib.sha256(saved.encode()).hexdigest() != marker.get("credentialHash"):
            raise AgyError("The saved Google login changed while Desktop was unavailable. Both versions were retained.")
        if saved != updated:
            self.manager.store.set(self.identifier, updated)
        if self.manager.store.get(self.identifier) != updated:
            raise AgyError("Could not verify the refreshed Google login. Its encrypted file was retained.")
        if recovered:
            # An earlier run's files are retained, never permanently deleted during recovery.
            archive = self.directory / "recovered" / uuid.uuid4().hex
            encrypted_directory(archive)
            os.replace(self.token, archive / DESKTOP_TOKEN)
            os.replace(self.marker, archive / "active-login.json")
        else:
            self.token.unlink()
            self.marker.unlink()

    def prepare(self) -> dict[str, str]:
        if self.official:
            raise AgyError("Official Default must use the native Windows login lifecycle.")
        encrypted_directory(self.directory)
        encrypted_directory(self.electron)
        self.native = shared_history_link(self.home)
        encrypted_directory(self.home / ".gemini/config")
        settings = read_object(self.home / ".gemini/config/config.json")
        cli_settings = read_object(self.native / "settings.json")
        if settings.get("gateway") or cli_settings.get("modelProvider") == "gemini":
            raise AgyError("This Google profile contains an API authentication override. Its settings were retained.")
        sync_official_plugins(self.home, native_data=self.native)
        return self.environment()

    def validate_backend(self, rpc) -> bool:
        auth = rpc("GetAuthStatus").get("authResult", {})
        if not auth.get("hasValidAuth"):
            return False
        if auth.get("isGcpTos") or auth.get("authMode") not in (None, "AUTH_MODE_PERSONAL_CONSUMER"):
            raise AgyError("Desktop activated an unexpected authentication mode. Its data was retained.")
        identity = rpc("GetUserStatus").get("userStatus", {}).get("email", "").casefold()
        if not identity:
            return False
        if identity != self.expected_identity:
            raise AgyError("Desktop identified a different Google account. No saved account was replaced.")
        return True

    @contextmanager
    def authentication(self):
        if self.official:
            with official_login(self.manager, self.name) as env:
                self.expected_identity = login_identity(self.manager.store.get(self.identifier))
                self.window_label = ""
                yield env
            return
        # Same locks as CLI: one writer per history and per saved Google credential.
        with self.manager.lock("profile-" + self.identifier):
            self.manager.recover(self.home / "active-login.json", self.native / TOKEN_FILE)
            self.recover()
            with self.manager.lock("account-" + self.identifier):
                env = self.prepare()
                credential = credential_json(self.manager.store.get(self.identifier))
                self.expected_identity = login_identity(credential)
                if not self.expected_identity:
                    raise AgyError("The saved Google account has no verified identity. Sign in again through apiagy.")
                raw_email = json.loads(credential).get("id_token_email")
                self.window_label = (raw_email if isinstance(raw_email, str) and raw_email.strip() else self.expected_identity)
                marker = {"account": self.identifier, "credentialHash": hashlib.sha256(credential.encode()).hexdigest()}
                write_json_atomic(self.marker, marker)
                write_credential(self.token, credential)
                try:
                    yield env
                finally:
                    # Retain authentication if a child backend survives its window or worker.
                    deadline = time.monotonic() + 10
                    while self.native_active() and time.monotonic() < deadline:
                        time.sleep(.2)
                    if self.native_active():
                        raise AgyError("The account backend is still active. Its encrypted login was retained.")
                    self.finish_login(marker)

    def launch(self) -> int:
        require_desktop_executable()
        if self.identifier not in {account_id(n) for n in self.manager.names()}:
            raise AgyError(f"Unknown Google account '{self.name}'.")
        scope = "default" if self.official else self.identifier
        with self.manager.lock("desktop-google-start-" + scope):
            self.ensure_stopped()
            if self.official:
                ensure_official_stopped(self.root)
            # Fail before spawning if this account is in use by its CLI.
            with self.manager.lock("account-" + self.identifier):
                credential_json(self.manager.store.get(self.identifier))
            encrypted_directory(self.directory)
            run_id = uuid.uuid4().hex
            worker = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--worker", str(self.root),
                self.name, "official" if self.official else "isolated", run_id], cwd=str(self.directory),
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                close_fds=True, creationflags=subprocess.CREATE_NO_WINDOW)
            for _ in range(150):
                state = read_object(self.runtime)
                if state.get("runId") == run_id:
                    if state.get("phase") == "running":
                        print(f"Opened {'official Default' if self.official else 'isolated'} Desktop with Google account {self.name}.")
                        print(f"History: {self.native}")
                        return 0
                    if state.get("phase") == "error":
                        raise AgyError(state.get("error", "Google Desktop startup failed."))
                if worker.poll() is not None:
                    raise AgyError("Google Desktop worker exited before startup completed. Existing data was retained.")
                time.sleep(.5)
            raise AgyError("Google Desktop is still starting. Do not restart an existing instance.")

    def run(self, run_id: str) -> int:
        scope = "default" if self.official else self.identifier
        with self.manager.lock("desktop-google-worker-" + scope):
            self.ensure_stopped()
            encrypted_directory(self.directory)
            state = {"runId": run_id, "workerPid": os.getpid(), "desktopPid": None, "nativePids": [],
                     "account": self.name, "official": self.official, "phase": "starting"}
            # The runtime is written after recovery, so it cannot block its own recovery.
            child = None
            try:
                executable = require_desktop_executable()
                with self.authentication() as env:
                    write_json_atomic(self.runtime, state)
                    started = time.time()
                    command = [str(executable), "--remote-debugging-port=0"]
                    if not self.official:
                        command.append("--user-data-dir=" + str(self.electron))
                    startup = subprocess.STARTUPINFO()
                    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                    startup.wShowWindow = 4
                    child = subprocess.Popen(command, env=env, cwd=str(self.home), stdin=subprocess.DEVNULL,
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True,
                        creationflags=subprocess.CREATE_NO_WINDOW, startupinfo=startup)
                    state["desktopPid"] = child.pid
                    write_json_atomic(self.runtime, state)
                    try:
                        for _ in range(140):
                            if child.poll() is not None:
                                raise AgyError("Google Desktop exited during startup. Existing data was retained.")
                            pid = self.backend(started)
                            if pid:
                                state.update(phase="running", nativePids=[pid])
                                write_json_atomic(self.runtime, state)
                                break
                            time.sleep(.5)
                        else:
                            raise AgyError("Google Desktop account verification did not complete. Close only its window.")
                    except Exception as exc:
                        state.update(phase="error", error=str(exc) if isinstance(exc, AgyError) else "Google Desktop verification failed.")
                        write_json_atomic(self.runtime, state)
                    finally:
                        window_title = None if self.official else format_desktop_window_title(self.window_label or self.name)
                        status = wait_with_window_label(child, window_title)
                state.update(phase="stopped", exitCode=status)
                write_json_atomic(self.runtime, state)
                return status
            except Exception as exc:
                state.update(phase="error", error=str(exc) if isinstance(exc, AgyError) else "Google Desktop startup or credential recovery failed. Data was retained.")
                write_json_atomic(self.runtime, state)
                return 1


def account_command(root: Path, args: list[str]) -> int:
    from apiagy_api import ApiProfiles
    from apiagy_desktop import api_command
    manager = Accounts(root, Path.home() / ".gemini" / APP_DIR)
    names = manager.names()
    if args and args[0] in ("anyrouter", "any"):
        return api_command(root, args)
    # Preserve the existing explicit --key shortcut for AnyRouter.
    if args[:1] == ["--key"]:
        return api_command(root, args)
    parser = argparse.ArgumentParser(prog="apiagy --desktop")
    parser.add_argument("profile", nargs="?", help="Google account, default, or anyrouter")
    parser.add_argument("account", nargs="?", help="Google account below Default")
    options = parser.parse_args(args)
    name = options.profile
    labels = manager.display_labels(names) if name is None or (name == "default" and not options.account) else None
    if name is None:
        name = select(
            names,
            shared_available=bool(names),
            api_available=ApiProfiles(root).visible(),
            labels=labels,
        )
    if name is None:
        return 0
    if name == "api:anyrouter":
        return api_command(root, [])
    official = name == "default"
    if official:
        name = options.account or select(names, shared_available=False, labels=labels)
    elif options.account:
        parser.error("Only Default accepts a second Google account argument.")
    if name is None:
        return 0
    return AccountDesktop(root, name, official).launch()


if __name__ == "__main__":
    if len(sys.argv) != 6 or sys.argv[1] != "--worker" or sys.argv[4] not in ("official", "isolated"):
        raise SystemExit("Use apiagy --desktop to launch a Google Desktop account.")
    raise SystemExit(AccountDesktop(Path(sys.argv[2]), sys.argv[3], sys.argv[4] == "official").run(sys.argv[5]))
