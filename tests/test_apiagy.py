from contextlib import closing
import json
from pathlib import Path
import sqlite3
from types import SimpleNamespace

import pytest

import apiagy


def sample(label, version="initial"):
    return json.dumps({"auth_method": "consumer", "id_token_email": f"{label}@example.invalid",
                       "token": {"access_token": version, "refresh_token": "synthetic"}})


class MemoryStore:
    def __init__(self):
        self.values = {}

    def get(self, account):
        return self.values[account]

    def set(self, account, value):
        self.values[account] = value

    def clear(self, account):
        self.values.pop(account, None)


@pytest.fixture
def manager(tmp_path, monkeypatch):
    monkeypatch.setattr(apiagy, "is_encrypted", lambda path: True)
    launch = apiagy.Accounts(tmp_path / "accounts", tmp_path / "original")
    launch.store = MemoryStore()
    launch.save("A", sample("a"))
    launch.save("B", sample("b"))
    return launch


def test_named_accounts_keep_separate_history_and_refresh_credentials(manager, monkeypatch):
    originals = manager.original / "conversations"
    originals.mkdir(parents=True)
    with closing(sqlite3.connect(originals / "chat.db")) as chat:
        chat.execute("CREATE TABLE chat (message TEXT)")
        chat.execute("INSERT INTO chat VALUES ('existing')")
        chat.commit()
    (manager.original / apiagy.TOKEN_FILE).write_text("original login")
    observed = []

    class Native:
        pid = 1254

        def __init__(self, cmd, env):
            native = Path(env["GEMINI_HOME"]) / apiagy.APP_DIR
            token = native / apiagy.TOKEN_FILE
            login = apiagy.read_credential(token)
            observed.append((native, apiagy.login_identity(login), cmd[1:]))
            self.token = token
            self.login = login

        def wait(self):
            document = json.loads(self.login)
            document["token"]["access_token"] = "refreshed"
            self.token.write_text(json.dumps(document), encoding="utf-8")
            return 0

        def poll(self):
            return 0

    monkeypatch.setattr(apiagy.subprocess, "Popen", Native)
    assert manager.launch("agy", "A", False, []) == 0
    assert manager.launch("agy", "B", False, ["--continue"]) == 0
    separate_a, separate_b = (item[0] for item in observed)
    assert separate_a != separate_b
    assert not (separate_a / "conversations").exists()
    assert not (separate_b / "conversations").exists()
    assert [item[1] for item in observed] == ["a@example.invalid", "b@example.invalid"]
    assert observed[1][2] == ["--continue"]
    assert json.loads(manager.store.get("b"))["token"]["access_token"] == "refreshed"
    assert not list(manager.root.rglob(apiagy.TOKEN_FILE))
    assert (manager.original / apiagy.TOKEN_FILE).read_text() == "original login"


@pytest.mark.parametrize("choices,expected", [(["0", "2"], ("B", True)), (["1"], ("A", False)),
                                              (["2"], ("B", False)), (["0", ""], None)])
def test_menu_routes_account_and_history(choices, expected, monkeypatch, capsys, tmp_path):
    observed = []
    store = MemoryStore()
    store.values = {"a": sample("a"), "b": sample("b")}
    monkeypatch.setattr(apiagy, "SecureStore", lambda _: store)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    executable = str(tmp_path / "agy.exe")
    monkeypatch.setattr(apiagy, "os", SimpleNamespace(name="nt"))
    monkeypatch.setattr(apiagy.shutil, "which", lambda _: executable)
    monkeypatch.setattr(apiagy.subprocess, "run", lambda *a, **kw: pytest.fail("A version probe must not block launch"))
    monkeypatch.setattr(apiagy.Accounts, "names", lambda _: ["A", "B"])
    monkeypatch.setattr(apiagy.Accounts, "launch", lambda self, exe, name, shared, args:
                        observed.append((exe, name, shared)) or 0)
    inputs = iter(choices)
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))
    assert apiagy.main([]) == 0
    assert observed == ([(executable, *expected)] if expected else [])
    menu = capsys.readouterr().out
    assert "[0] Default (official history)" in menu
    assert "[1] a@example.invalid (A)" in menu and "[2] b@example.invalid (B)" in menu
    assert "synthetic" not in menu and "initial" not in menu


def test_display_labels_fall_back_to_alias_on_missing_or_unreadable_login(manager):
    manager.store.values["b"] = "not-json"
    assert manager.display_labels(["A", "B", "C"]) == {"A": "a@example.invalid (A)"}


def test_staging_verifies_encryption_before_writing(tmp_path, monkeypatch):
    token = tmp_path / apiagy.TOKEN_FILE
    monkeypatch.setattr(apiagy, "is_encrypted", lambda path: False)
    with pytest.raises(apiagy.AgyError, match="inherit encryption"):
        apiagy.write_credential(token, sample("b"))
    assert token.stat().st_size == 0


def test_recovery_preserves_running_profile_and_updated_login(manager, tmp_path, monkeypatch):
    token = tmp_path / apiagy.TOKEN_FILE
    marker = tmp_path / "active-login.json"
    token.write_text(sample("a", "refreshed"), encoding="utf-8")
    marker.write_text(json.dumps({"account": "a", "pid": 1254}), encoding="utf-8")
    monkeypatch.setattr(apiagy, "process_running", lambda pid: True)
    with pytest.raises(apiagy.AgyError, match="still be using"):
        manager.recover(marker, token)
    assert token.exists()
    monkeypatch.setattr(apiagy, "process_running", lambda pid: False)
    manager.recover(marker, token)
    assert manager.store.get("a") == sample("a", "refreshed")
    assert not token.exists() and not marker.exists()


def test_native_relogin_cannot_replace_saved_account(manager, tmp_path):
    token = tmp_path / apiagy.TOKEN_FILE
    marker = tmp_path / "active-login.json"
    token.write_text(sample("b"), encoding="utf-8")
    marker.touch()
    with pytest.raises(apiagy.AgyError, match="changed Google accounts"):
        manager.finish(marker, token, "a", allow_logout=False)
    assert token.exists() and marker.exists()
    assert manager.store.get("a") == sample("a")


def test_missing_agy_executable_is_reported(monkeypatch):
    monkeypatch.setattr(apiagy.shutil, "which", lambda _: None)
    with pytest.raises(apiagy.AgyError, match="agy.exe is not on PATH"):
        apiagy.require_agy_executable()


def test_storage_overrides_are_rejected(manager):
    with pytest.raises(apiagy.AgyError, match="manages the login and data directory"):
        manager.launch("agy.exe", "A", False, ["acp", "--app-data-dir=external"])
