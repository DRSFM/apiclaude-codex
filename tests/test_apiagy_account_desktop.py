import os
import shutil
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

import apiagy
import apiagy_account_desktop as mod
import apiagy_official as official
import apiagy_desktop
from apiagent import write_json_atomic
from tests.support import MemoryStore, windows_os


def credential(name, token="initial"):
    return json.dumps({"auth_method": "consumer", "id_token_email": name.lower() + "@example.invalid",
                       "token": {"access_token": token, "refresh_token": "synthetic"}})


@pytest.fixture
def account(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "test-official")
    monkeypatch.setattr(apiagy, "is_encrypted", lambda _: True)
    monkeypatch.setattr(mod, "require_desktop_executable", lambda: Path("official.exe"))
    monkeypatch.setattr(mod, "process_running", lambda _: False)
    monkeypatch.setattr("apiagy_desktop.process_running", lambda _: False)
    stores = {}
    monkeypatch.setattr(apiagy, "SecureStore", lambda root: stores.setdefault(root, MemoryStore()))
    d = mod.AccountDesktop(tmp_path / "managed", "A")
    d.manager.save("A", credential("A"))
    d.manager.save("B", credential("B"))
    return d


@pytest.mark.parametrize("inputs,expected", [(["0", "1"], ("A", True)), (["0", "2"], ("B", True)),
    (["1"], ("A", False)), (["2"], ("B", False)), (["0", ""], None), ([""], None)])
def test_desktop_menu_matches_cli_layers(account, monkeypatch, inputs, expected):
    calls = []
    monkeypatch.setattr(mod.AccountDesktop, "launch", lambda self: calls.append((self.name, self.official)) or 0)
    choices = iter(inputs)
    monkeypatch.setattr("builtins.input", lambda _: next(choices))
    assert mod.account_command(account.root, []) == 0
    assert calls == ([expected] if expected else [])


def test_anyrouter_menu_and_explicit_key_still_route_to_api(account, monkeypatch):
    write_json_atomic(account.root / "api-profiles/anyrouter.json", {})
    calls = []
    monkeypatch.setattr(apiagy_desktop, "api_command", lambda root, args: calls.append(args) or 0)
    monkeypatch.setattr("builtins.input", lambda _: "3")
    assert mod.account_command(account.root, []) == 0
    assert mod.account_command(account.root, ["--key", "account-2"]) == 0
    assert mod.account_command(account.root, ["anyrouter"]) == 0
    assert calls == [[], ["--key", "account-2"], ["anyrouter"]]


def test_archived_anyrouter_keeps_google_account_labels_in_desktop_menu(account, monkeypatch, capsys):
    config = account.root / "api-profiles/anyrouter.json"
    write_json_atomic(config, {})
    write_json_atomic(config.with_suffix(".archive.json"), {
        "version": 1, "archived": {"anyrouter": "2026-12-14T00:00:00Z"},
    })
    monkeypatch.setattr("builtins.input", lambda _: "")
    assert mod.account_command(account.root, []) == 0
    menu = capsys.readouterr().out
    assert "[1] a@example.invalid (A)" in menu and "[2] b@example.invalid (B)" in menu
    assert "AnyRouter" not in menu


requires_junction = pytest.mark.skipif(
    os.name != "nt" or not shutil.which("pwsh"), reason="Windows junction and PowerShell 7 required"
)


@pytest.fixture
def auth_account(account, monkeypatch):
    # Authentication needs a prepared profile, but does not exercise NTFS junctions.
    if os.name != "nt" or not shutil.which("pwsh"):
        def prepare_history(home):
            apiagy.prepare_profile(home)
            return home / ".gemini" / apiagy.APP_DIR

        monkeypatch.setattr(mod, "shared_history_link", prepare_history)
    return account


@requires_junction
def test_desktop_shares_exact_cli_data_and_keeps_other_accounts_separate(account):
    apiagy.prepare_profile(account.home)
    history = account.native / "conversations/existing.db"
    history.parent.mkdir()
    history.write_bytes(b"existing history")
    before = history.read_bytes()
    env = account.prepare()
    alias = account.home / ".gemini/antigravity"
    assert alias.resolve() == account.native
    assert (alias / "conversations/existing.db").read_bytes() == before
    (alias / "conversations/new.db").write_bytes(b"new Desktop history")
    assert (account.native / "conversations/new.db").read_bytes() == b"new Desktop history"
    other = mod.AccountDesktop(account.root, "B")
    assert other.home != account.home and other.native != account.native
    assert env["HOME"] == str(account.home)
    assert env["ANTIGRAVITY_USER_DATA_DIR"] == str(account.electron)
    assert not any(name.startswith("AGY_LLM_GATEWAY_") for name in env)
    account.prepare()  # Idempotent, without replacing the existing data.
    assert history.read_bytes() == before


def test_history_conflict_is_retained(account, monkeypatch):
    if os.name != "nt":
        monkeypatch.setattr(mod, "stat", SimpleNamespace(IO_REPARSE_TAG_MOUNT_POINT=0xA0000003))
    alias = account.home / ".gemini/antigravity"
    alias.mkdir(parents=True)
    saved = alias / "user-data"
    saved.write_text("keep")
    with pytest.raises(apiagy.AgyError, match="other data"):
        account.prepare()
    assert saved.read_text() == "keep"


def test_google_authentication_stages_refreshes_and_removes_only_its_own_token(auth_account):
    account = auth_account
    original_b = account.manager.store.get("b")
    with account.authentication() as env:
        assert apiagy.read_credential(account.token) == credential("A")
        assert account.token.parent == account.home / ".gemini"
        assert account.token.name == "jetski-standalone-oauth-token"
        assert env["SSH_CONNECTION"]
        account.token.write_text(credential("A", "refreshed"))
    assert not account.token.exists() and not account.marker.exists()
    assert account.manager.store.get("a") == credential("A", "refreshed")
    assert account.manager.store.get("b") == original_b


def test_wrong_google_identity_is_retained_and_not_saved(auth_account):
    account = auth_account
    with pytest.raises(apiagy.AgyError, match="changed Google accounts"):
        with account.authentication():
            account.token.write_text(credential("B"))
    assert account.token.exists() and account.marker.exists()
    assert account.manager.store.get("a") == credential("A")


def test_crash_recovery_keeps_existing_files_in_encrypted_archive(auth_account):
    account = auth_account
    account.prepare()
    account.token.write_text(credential("A", "refreshed"))
    write_json_atomic(account.marker, {"account": "a", "credentialHash": hashlib.sha256(credential("A").encode()).hexdigest()})
    account.recover()
    assert account.manager.store.get("a") == credential("A", "refreshed")
    assert not account.token.exists()
    archived = list((account.directory / "recovered").glob("*/jetski-standalone-oauth-token"))
    assert len(archived) == 1 and archived[0].read_text() == credential("A", "refreshed")


def test_orphan_backend_blocks_cli_recovery(account, monkeypatch):
    write_json_atomic(account.native / "daemon/hub_34567.json", {"pid": 12345})
    monkeypatch.setattr(mod, "process_running", lambda _: True)
    with pytest.raises(apiagy.AgyError, match="backend may still"):
        account.manager.launch("agy", "A", False, [])
    assert not (account.native / apiagy.TOKEN_FILE).exists()


def test_backend_identity_must_match_selected_google_account(account):
    account.expected_identity = "a@example.invalid"
    answers = {"GetAuthStatus": {"authResult": {"hasValidAuth": True}},
               "GetUserStatus": {"userStatus": {"email": "a@example.invalid"}}}
    assert account.validate_backend(answers.__getitem__)
    answers["GetUserStatus"]["userStatus"]["email"] = "b@example.invalid"
    with pytest.raises(apiagy.AgyError, match="different Google account"):
        account.validate_backend(answers.__getitem__)


def test_same_account_cli_and_desktop_are_mutually_exclusive(account):
    with account.manager.lock("account-a"):
        with pytest.raises(ValueError, match="operation is running"):
            account.launch()


def test_official_default_uses_real_home_without_snapshot(account, monkeypatch, tmp_path):
    monkeypatch.setattr(official.Path, "home", lambda: tmp_path)
    seen = []
    @contextmanager
    def login(manager, name):
        seen.append(name)
        yield official.official_environment()
    monkeypatch.setattr(official, "official_login", login)
    monkeypatch.setattr(official.subprocess, "call", lambda cmd, env: seen.append((cmd, env)) or 0)
    assert account.manager.launch("agy.exe", "B", True, ["--continue"]) == 0
    assert seen[0] == "B" and seen[1][0] == ["agy.exe", "--continue"]
    assert seen[1][1]["GEMINI_HOME"] == str(tmp_path / ".gemini")
    assert "SSH_CONNECTION" not in seen[1][1]
    assert not (account.root / "profiles/default").exists()


def test_official_running_process_blocks_before_credentials_are_read(account, monkeypatch):
    monkeypatch.setattr(official, "ensure_official_stopped", lambda root: (_ for _ in ()).throw(apiagy.AgyError("Close official")))
    monkeypatch.setattr(official, "windows_login", lambda: pytest.fail("Must not read or replace active login"))
    with pytest.raises(apiagy.AgyError, match="Close official"):
        with official.official_login(account.manager, "A"):
            pytest.fail("Must not launch")


def test_official_credentials_keep_saved_accounts_separate_and_save_refresh(account, monkeypatch, tmp_path):
    monkeypatch.setattr(official.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(official, "ensure_official_stopped", lambda _: None)
    current = [credential("B")]
    monkeypatch.setattr(official, "windows_login", lambda: current[0])
    monkeypatch.setattr(official, "write_windows_login", lambda value: current.__setitem__(0, value))
    with official.official_login(account.manager, "A"):
        assert current[0] == credential("A")
        current[0] = credential("A", "refreshed")
    assert account.manager.store.get("a") == credential("A", "refreshed")
    assert account.manager.store.get("b") == credential("B")
    assert account.manager.store.get("official-default-backup") == credential("B")


def test_official_start_failure_restores_previous_login(account, monkeypatch, tmp_path):
    monkeypatch.setattr(official.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(official, "ensure_official_stopped", lambda _: None)
    current = [credential("B")]
    monkeypatch.setattr(official, "windows_login", lambda: current[0])
    monkeypatch.setattr(official, "write_windows_login", lambda value: current.__setitem__(0, value))
    with pytest.raises(OSError, match="cannot start"):
        with official.official_login(account.manager, "A"):
            raise OSError("cannot start")
    assert current[0] == credential("B")
    assert account.manager.store.get("a") == credential("A")


@pytest.mark.parametrize("official_running", [False, True])
def test_process_check_distinguishes_isolated_desktop_and_original(account, monkeypatch, official_running):
    monkeypatch.setattr(official.shutil, "which", lambda _: "pwsh")
    monkeypatch.setattr(official.subprocess, "CREATE_NO_WINDOW", 0x08000000, raising=False)
    rows = [{"Name": "Antigravity.exe", "ProcessId": 123, "ParentProcessId": 1,
             "CommandLine": 'Antigravity.exe --user-data-dir="' + str(account.electron) + '"'},
            {"Name": "language_server.exe", "ProcessId": 456, "ParentProcessId": 123, "CommandLine": "native"}]
    if official_running:
        rows.append({"Name": "Antigravity.exe", "ProcessId": 789, "ParentProcessId": 1, "CommandLine": "Antigravity.exe"})
    monkeypatch.setattr(official.subprocess, "run", lambda *a, **kw: SimpleNamespace(returncode=0, stdout=json.dumps(rows)))
    if official_running:
        with pytest.raises(apiagy.AgyError, match="Close the official"):
            official.ensure_official_stopped(account.root)
    else:
        official.ensure_official_stopped(account.root)


def test_google_worker_cleans_up_after_its_own_desktop_exits(auth_account, monkeypatch, windows_startup):
    account = auth_account
    account.prepare()  # Create the junction on Windows before replacing Popen.
    monkeypatch.setattr(apiagy_desktop, "os", windows_os())
    seen = []
    labels = []
    monkeypatch.setattr("apiagy_desktop.label_desktop_windows", lambda pid, title: labels.append((pid, title)) or 1)
    class Child:
        pid = 12345
        def __init__(self, command, **kwargs):
            assert command == ["official.exe", "--remote-debugging-port=0",
                               "--user-data-dir=" + str(account.electron)]
            assert "initial" not in json.dumps(command) and "synthetic" not in json.dumps(kwargs["env"])
            assert account.token.exists()
            seen.append(kwargs["env"]["USERPROFILE"])
        def poll(self):
            return None
        def wait(self, timeout=None):
            assert timeout is not None
            assert mod.read_object(account.runtime)["phase"] == "running"
            account.token.write_text(credential("A", "worker-refreshed"))
            return 0
    monkeypatch.setattr(mod.subprocess, "Popen", Child)
    monkeypatch.setattr(account, "backend", lambda _: 45678)
    assert account.run("test-run") == 0
    assert labels == [(12345, "Antigravity (a@example.invalid)")]
    assert seen == [str(account.home)]
    assert mod.read_object(account.runtime)["phase"] == "stopped"
    assert not account.token.exists() and not account.marker.exists()
    assert account.manager.store.get("a") == credential("A", "worker-refreshed")
