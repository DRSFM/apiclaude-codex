import json
from unittest.mock import Mock

import pytest

import apiagent as api
import codex_account_menu as menu
import upstream_sync


@pytest.fixture
def registered(tmp_path, monkeypatch):
    root = tmp_path / ".codex-api"
    monkeypatch.setattr(api, "HOME", tmp_path)
    monkeypatch.setattr(api, "CODEX_HOME", root)
    monkeypatch.setattr(api, "CODEX_PROFILES_PATH", root / "profiles.json")
    monkeypatch.setattr(api, "CLAUDE_CONFIG_PATH", tmp_path / ".apiclaude_config.json")
    monkeypatch.setattr(api, "CLAUDE_NODES_ROOT", tmp_path / ".apiclaude")
    monkeypatch.setattr(api, "SECRET_STORE", Mock(spec=[]))
    profiles = [
        {"id": "old-id", "name": "old", "home": "profiles/old-id", "lastUsedAt": "2026-12-01",
         "baseUrl": "https://old.example", "credentialId": "hidden-reference"},
        {"id": "new", "name": "new", "home": "profiles/new", "lastUsedAt": "2026-11-01"},
        {"id": "account", "type": "chatgpt", "name": "account", "home": "accounts/account"},
    ]
    nodes = {"old": {"base_url": "https://old.example", "credential_id": "hidden-reference"},
             "new": {"base_url": "https://new.example"},
             "bridge": {"type": "codex_bridge", "codex_profile": "old-id"}}
    api.save_codex_profiles(profiles)
    api.save_claude_config({"nodes": nodes, "current": "old"})
    return profiles


@pytest.mark.parametrize("main,field,registry", [
    (api.codex_main, "profiles", "CODEX_PROFILES_PATH"),
    (api.claude_main, "nodes", "CLAUDE_CONFIG_PATH"),
])
def test_archive_is_local_atomic_and_reversible(registered, main, field, registry, capsys):
    path = getattr(api, registry)
    original = path.read_bytes()
    other = path.with_suffix(".archive.json")
    assert main(["archive", "old", "--dry-run"]) == 0
    assert main(["archive", "old", "missing"]) == 1
    assert not other.exists()
    assert main(["archive", "old"]) == 0
    assert "hidden-reference" not in other.read_text()
    capsys.readouterr()
    assert main(["--api-list", "--json"]) == 0
    visible = json.loads(capsys.readouterr().out)
    assert "old" not in [entry["name"] for entry in visible[field]]
    assert visible.get("current") != "old"
    assert main(["list", "--archived", "--json"]) == 0
    archived = json.loads(capsys.readouterr().out)[field]
    assert [entry["name"] for entry in archived] == ["old"]
    assert archived[0]["archivedAt"]
    assert main(["--api-list", "--all", "--json"]) == 0
    assert len(json.loads(capsys.readouterr().out)[field]) == 3
    assert main(["restore", "old"]) == 0
    capsys.readouterr()
    assert main(["list", "--archived", "--json"]) == 0
    assert not json.loads(capsys.readouterr().out)[field]
    assert original == path.read_bytes()


def test_codex_menu_default_numbers_and_explicit_launch(registered, monkeypatch, capsys):
    assert api.codex_main(["archive", "account"]) == 1
    assert api.codex_main(["archive", "old"]) == 0
    capsys.readouterr()
    monkeypatch.setattr("builtins.input", lambda _: "")
    assert menu.choose(registered, api)["name"] == "new"
    output = capsys.readouterr().out
    assert "old" not in output and "[0] Account login" in output and "[1] new" in output
    assert api.select_codex_profile(registered, "old")["id"] == "old-id"
    assert api.select_codex_profile(registered, None)["name"] == "new"
    assert api.codex_main(["archive", "new"]) == 0
    assert menu.choose(registered, api) == menu.DEFAULT


def test_claude_keeps_full_config_and_bridge(registered, monkeypatch):
    assert api.codex_main(["archive", "old"]) == 0
    assert api.claude_main(["archive", "old", "bridge"]) == 0
    config = api.load_claude_config()
    assert api.select_claude_node(config) == "new"
    assert config["current"] == "old" and len(config["nodes"]) == 3
    run = Mock(return_value=0)
    monkeypatch.setattr(api, "run_claude_node", run)
    assert api.claude_main(["--api-profile", "bridge"]) == 0
    assert run.call_args.args[1] == "bridge"
    assert api.claude_main(["archive", "new"]) == 0
    assert api.select_claude_node(config) is None
    assert api.claude_main(["run"]) == 1


def test_archive_excluded_from_batch_maintenance(registered, monkeypatch):
    assert api.codex_main(["archive", "old"]) == 0
    assert api.claude_main(["archive", "old"]) == 0
    assert [(family, name) for family, name, _ in upstream_sync._source_records(api)] == [
        ("codex", "new"), ("claude", "new")]
    refresh = Mock(return_value={"status": "ok", "added": 0})
    monkeypatch.setattr(api, "refresh_codex_models", refresh)
    api.auto_refresh_codex_models(registered[0])
    refresh.assert_not_called()
    assert api.codex_main(["models", "refresh", "--all"]) == 0
    assert [c.args[0]["name"] for c in refresh.call_args_list] == ["new"]
    assert api.codex_main(["models", "refresh", "--api-profile", "old"]) == 0
    assert refresh.call_args.args[0]["name"] == "old"


def test_archive_and_list_skip_migrations_and_reject_corrupt_state(registered, monkeypatch, capsys):
    def unexpected(*_):
        pytest.fail("metadata queries must not run credential migration")

    monkeypatch.setattr(api, "migrate_codex_secrets", unexpected)
    monkeypatch.setattr(api, "migrate_claude_secrets", unexpected)
    assert api.codex_main(["archive", "old"]) == 0
    assert api.claude_main(["archive", "bridge"]) == 0
    assert api.apiagent_main(["list", "--all"]) == 0
    assert capsys.readouterr().out.count("[archived]") == 2
    path = api.CODEX_PROFILES_PATH.with_suffix(".archive.json")
    path.write_text('{"archived":', encoding="utf-8")
    assert api.codex_main(["archive", "new"]) == 1
    assert path.read_text() == '{"archived":'


def test_new_profiles_appear_without_overwriting_archived_names(registered, monkeypatch, capsys):
    assert api.codex_main(["archive", "old"]) == 0
    assert api.claude_main(["archive", "old"]) == 0
    monkeypatch.setattr("builtins.input", lambda _: pytest.fail("unexpected overwrite prompt"))
    assert api.add_codex_profile(name="old") == 1
    assert api.add_claude_node(api.load_claude_config(), "old") == 1
    assert api.remove_codex_profile("old") == 1
    assert api.remove_claude_node(api.load_claude_config(), "old") == 1
    profiles = api.load_codex_profiles(read_only=True)
    profiles.append({"name": "fresh", "id": "fresh", "home": "profiles/fresh"})
    api.save_codex_profiles(profiles)
    capsys.readouterr()
    assert api.codex_main(["list", "--json"]) == 0
    assert [p["name"] for p in json.loads(capsys.readouterr().out)["profiles"]] == [
        "new", "account", "fresh"]
    assert api.codex_main(["restore", "old-id"]) == 0
    assert api.load_codex_profiles(read_only=True)[0]["credentialId"] == "hidden-reference"
