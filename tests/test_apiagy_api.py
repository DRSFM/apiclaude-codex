import json
from pathlib import Path
from types import SimpleNamespace

import pytest

import apiagy
import apiagy_api as mod


class MemoryStore:
    def __init__(self):
        self.values = {}

    def get(self, reference):
        return self.values[reference]

    def set(self, reference, value):
        self.values[reference] = value


@pytest.fixture
def api_profile(tmp_path, monkeypatch):
    manager = mod.ApiProfiles(tmp_path / "managed")
    manager.store = MemoryStore()
    source_store = MemoryStore()
    source_store.values = {"one": "\ufeffsynthetic-one", "two": "synthetic-two"}
    source = {"id": "anyrouter", "baseUrl": mod.BASE_URL + "/v1", "credentialId": "one",
              "apiKeys": [{"name": "account-1", "credentialId": "one"},
                          {"name": "account-2", "credentialId": "two"}]}
    monkeypatch.setattr(mod.api, "SECRET_STORE", source_store)
    monkeypatch.setattr(mod, "registry_profiles", lambda _: [source])
    monkeypatch.setattr(apiagy, "is_encrypted", lambda _: True)
    monkeypatch.setattr(mod.sys, "stdin", SimpleNamespace(isatty=lambda: False))
    return manager, source_store, source


def test_import_copies_encrypted_keys_and_dry_run_does_not_write(api_profile):
    manager, source_store, source = api_profile
    before = json.dumps(source)
    manager.import_codex(dry_run=True)
    assert not manager.config.exists() and not manager.store.values
    manager.import_codex()
    data = manager.read()
    assert json.dumps(source) == before
    assert set(manager.store.values.values()) == {"synthetic-one", "synthetic-two"}
    assert not set(manager.store.values) & set(source_store.values)
    assert "synthetic" not in manager.config.read_text()
    assert not manager.home.exists()
    with pytest.raises(apiagy.AgyError, match="already configured"):
        manager.import_codex()


def test_missing_source_key_does_not_publish_partial_profile(api_profile):
    manager, source_store, _ = api_profile
    del source_store.values["two"]
    with pytest.raises(apiagy.AgyError, match="Import stopped"):
        manager.import_codex()
    assert not manager.store.values and not manager.config.exists()


def test_switching_keys_reuses_history_and_isolates_environment(api_profile, monkeypatch):
    manager, source_store, source = api_profile
    manager.import_codex()
    monkeypatch.setenv("GEMINI_API_KEY", "wrong-key")
    monkeypatch.setenv("GOOGLE_GEMINI_BASE_URL", "https://wrong.invalid")
    monkeypatch.setenv("AGY_LLM_GATEWAY_API_KEY", "wrong-gateway-key")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "unrelated-key")
    monkeypatch.setenv("HOME", "unrelated-home")
    observed = []

    class Child:
        pid = 123456

        def __init__(self, command, env):
            native = Path(env["GEMINI_HOME"]) / apiagy.APP_DIR
            history = native / "test-history"
            observed.append((env["GEMINI_API_KEY"], history.exists(), env["GEMINI_HOME"]))
            history.write_text("previous chat")
            assert env["GOOGLE_GEMINI_BASE_URL"] == mod.BASE_URL
            assert "AGY_LLM_GATEWAY_API_KEY" not in env and "ANTHROPIC_API_KEY" not in env
            assert env["HOME"] == env["USERPROFILE"] == str(manager.home)
            assert Path(env["APPDATA"]).is_relative_to(manager.home)
            assert Path(env["TEMP"]).is_relative_to(manager.home)
            assert not (native / apiagy.TOKEN_FILE).exists()
            assert "synthetic" not in json.dumps(command)
            settings = json.loads((native / "settings.json").read_text())
            assert settings["modelProvider"] == "gemini" and settings["model"] == mod.DEFAULT_MODEL_LABEL

        def wait(self):
            return 0

        def poll(self):
            return 0

    monkeypatch.setattr(mod.subprocess, "Popen", Child)
    assert manager.launch("agy", []) == 0
    assert manager.command(["use", "anyrouter", "account-2"]) == 0
    assert manager.launch("agy", ["--continue"]) == 0
    assert [item[:2] for item in observed] == [("synthetic-one", False), ("synthetic-two", True)]
    assert observed[0][2] == observed[1][2]
    assert source["credentialId"] == "one" and source_store.values["one"].startswith("\ufeff")
    assert not (manager.home / "active-api.json").exists()


def test_cancel_and_missing_selected_key_never_fall_back(api_profile, monkeypatch):
    manager, _, _ = api_profile
    manager.import_codex()
    monkeypatch.setattr(mod.sys, "stdin", SimpleNamespace(isatty=lambda: True))
    monkeypatch.setattr("builtins.input", lambda _: "q")
    before = manager.config.read_bytes()
    assert manager.launch("agy", []) == 0
    assert manager.config.read_bytes() == before and not manager.home.exists()
    monkeypatch.setattr("builtins.input", lambda _: "2")
    second = manager.read()["apiKeys"][1]["credentialId"]
    del manager.store.values[second]
    with pytest.raises(apiagy.AgyError, match="no other key"):
        manager.launch("agy", [])
    assert manager.config.read_bytes() == before and not manager.home.exists()


@pytest.mark.parametrize("args", [["--settings={}"], ["--gemini-dir", "other"],
                                   ["acp", "--app-data-dir=other"], ["--login"],
                                   ["--remote-agent"], ["remote-control", "start"]])
def test_api_auth_and_storage_overrides_are_rejected(api_profile, args):
    with pytest.raises(apiagy.AgyError, match="overrides"):
        api_profile[0].launch("agy", args)


def test_live_or_uncertain_child_blocks_relaunch(api_profile, monkeypatch):
    manager, _, _ = api_profile
    manager.import_codex()
    manager.home.mkdir(parents=True)
    marker = manager.home / "active-api.json"
    marker.write_text('{"pid": 1234}')
    monkeypatch.setattr(mod, "process_running", lambda _: True)
    with pytest.raises(apiagy.AgyError, match="still be running"):
        manager.launch("agy", [])
    assert marker.read_text() == '{"pid": 1234}'


def test_settings_preserve_user_preferences_and_reject_google_login(api_profile):
    manager, _, _ = api_profile
    manager.prepare()
    settings = manager.home / ".gemini" / apiagy.APP_DIR / "settings.json"
    data = json.loads(settings.read_text())
    data.update(colorScheme="dark", trustedWorkspaces=["user-workspace"])
    settings.write_text(json.dumps(data))
    manager.prepare()
    assert json.loads(settings.read_text()) == data


def test_native_settings_round_trip_keeps_builtin_model_choice(api_profile):
    manager, _, _ = api_profile
    manager.prepare()
    settings = manager.home / ".gemini" / apiagy.APP_DIR / "settings.json"
    data = json.loads(settings.read_text())
    # Native settings save the displayed model label, not the upstream model ID.
    data["model"] = "Gemini 4 Neon (High)"
    settings.write_text(json.dumps(data))
    manager.prepare()
    assert json.loads(settings.read_text()) == data
    data["modelProvider"] = ""
    settings.write_text(json.dumps(data))
    with pytest.raises(apiagy.AgyError, match="another login mode"):
        manager.prepare()
    assert json.loads(settings.read_text()) == data


def test_anyrouter_menu_keeps_google_shared_menu_separate(monkeypatch):
    monkeypatch.setattr("builtins.input", lambda _: "3")
    assert apiagy.select(["A", "B"], shared_available=True, api_available=True) == "api:anyrouter"
    with pytest.raises(apiagy.AgyError, match="Invalid selection"):
        apiagy.select(["A", "B"], shared_available=False)


def test_api_only_menu_and_direct_alias(tmp_path, monkeypatch):
    monkeypatch.setattr(apiagy.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(apiagy, "require_agy_executable", lambda: "agy")
    monkeypatch.setattr(mod.ApiProfiles, "launch", lambda self, exe, args: 37)
    assert apiagy.main(["anyrouter", "--", "models"]) == 37
    manager = mod.ApiProfiles(tmp_path / ".apiagy")
    manager.config.parent.mkdir(parents=True)
    manager.config.touch()
    monkeypatch.setattr("builtins.input", lambda _: "1")
    assert apiagy.main([]) == 37


def test_archive_visibility_in_cli_and_desktop_preserves_named_launch(api_profile, monkeypatch, capsys):
    import apiagy_account_desktop
    import apiagy_desktop

    manager, _, _ = api_profile
    manager.import_codex()
    original = manager.config.read_bytes()
    monkeypatch.setattr(manager.store, "get", lambda _: pytest.fail("archive read a key"))
    assert manager.command(["archive", "anyrouter", "--dry-run"]) == 0
    assert manager.visible()
    assert manager.command(["archive", "anyrouter"]) == 0
    assert not manager.visible()
    capsys.readouterr()
    assert manager.command(["list"]) == 0
    assert "AnyRouter" not in capsys.readouterr().out
    assert manager.command(["list", "--archived"]) == 0
    assert "AnyRouter [archived]" in capsys.readouterr().out
    monkeypatch.setattr("builtins.input", lambda _: "")
    assert apiagy_account_desktop.account_command(manager.root, []) == 0
    assert "AnyRouter" not in capsys.readouterr().out
    monkeypatch.setattr(apiagy_desktop, "api_command", lambda *args: 37)
    assert apiagy_account_desktop.account_command(manager.root, ["anyrouter"]) == 37
    assert manager.command(["restore", "anyrouter"]) == 0
    assert manager.visible() and manager.config.read_bytes() == original
