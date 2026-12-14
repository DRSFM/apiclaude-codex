from __future__ import annotations

from contextlib import closing
import json
import sqlite3
from unittest.mock import Mock

import pytest

import apiagent as api
import codex_defaults as defaults
import upstream_sync

MODEL = "gpt-6.3-astra"


def command(*args):
    return api.codex_main(["defaults", *args])


def settings(home, *, owner="user", mode="full-access"):
    with closing(sqlite3.connect(home / defaults.STATE)) as db, db:
        db.execute("CREATE TABLE settings (scope TEXT, key TEXT, value TEXT, PRIMARY KEY(scope,key))")
        db.execute("PRAGMA user_version=1")
        db.executemany("INSERT INTO settings VALUES (?,?,?)", [
            ("global", defaults.OWNER, json.dumps(owner)),
            (defaults.PREFIX + owner, defaults.MODE, json.dumps({"local": mode, "remote": "auto"})),
            (defaults.PREFIX + owner, "skip-full-access-confirm", "true"),
            (defaults.PREFIX + "unrelated", defaults.MODE, '{"local":"read-only"}'),
        ])


def snapshot(path):
    return {p.relative_to(path): p.read_bytes() for p in path.rglob("*") if p.is_file()}


@pytest.fixture
def device(tmp_path, monkeypatch):
    root = tmp_path.resolve()
    official = root / ".codex"
    official.mkdir()
    (official / "AGENTS.md").write_bytes("# global\r\n".encode())
    (official / "config.toml").write_text(
        'model = "another"\nmodel_reasoning_effort = "xhigh"\n'
        'approval_policy = "never"\n[desktop]\nsansFontSize = 16\ncodeFontSize = 11\n'
        'pagesFontSize = 16\nappearanceTheme = "dark"\n'
        'enabled-reasoning-efforts = ["low", "high", "xhigh", "max"]\n'
        'show-context-window-usage = true\nselected-avatar-id = "private"\n'
        '[desktop.appearanceDarkChromeTheme]\naccent = "#ff00bb"\n'
        '[mcp_servers.private]\ncommand = "do-not-share"\n'
        '[projects.private]\ntrust_level = "trusted"\n', encoding="utf-8")
    settings(official)
    home = root / ".codex-api"
    monkeypatch.setattr(api, "HOME", root)
    monkeypatch.setattr(api, "CODEX_HOME", home)
    monkeypatch.setattr(api, "CODEX_PROFILES_PATH", home / "profiles.json")
    values = {}
    monkeypatch.setattr(api, "SECRET_STORE", Mock(get=values.__getitem__, set=values.__setitem__))
    monkeypatch.setattr(api, "getpass", lambda _: "synthetic")
    native = api.build_codex_provider_catalog([MODEL], MODEL)
    native["models"][0]["supported_reasoning_levels"].append({"effort": "max", "description": "more"})
    monkeypatch.setattr(api, "fetch_codex_builtin_model_catalog", lambda p: native)
    monkeypatch.setattr(api, "fetch_codex_provider_models", lambda *a, **kw: [MODEL])
    monkeypatch.setattr(api, "choose_codex_provider_model", lambda *a: MODEL)
    return official


def add(name="demo", **kw):
    assert api.add_codex_profile(name=name, base_url="https://demo.invalid/v1", **kw) == 0
    profile = api.find_profile(api.load_codex_profiles(read_only=True), name)
    return profile, api.codex_profile_home(profile)


def config(home):
    return defaults._toml((home / "config.toml").read_text(encoding="utf-8-sig"))


def enable():
    assert command("enable", "--account") == 0


def test_explicit_opt_in_no_account_read_before_enable(device, monkeypatch):
    with monkeypatch.context() as m:
        m.setattr(api, "codex_account_config_path", Mock(side_effect=AssertionError))
        assert command("enable", "--account", "--dry-run") == 0
        assert not api.CODEX_HOME.exists()
        _, home = add()
        assert config(home)[defaults.EFFORT] == "high"
        assert not (home / defaults.STATE).exists()
        assert not (home / "AGENTS.md").exists()
        assert command("sync-agents") == 1
        enable()
        assert command("disable") == 0
        assert not defaults.enabled(api)


def test_new_profile_and_relaunch_follow_only_instructions(device):
    before = snapshot(device)
    enable()
    profile, h = add()
    c = config(h)
    assert c[defaults.EFFORT] == profile["reasoningEffort"] == "xhigh"
    assert c["model"] == MODEL and c["model_provider"] == "apicodex"
    assert c["desktop"]["appearanceDarkChromeTheme"]["accent"] == "#ff00bb"
    assert c["desktop"]["codeFontSize"] == 11 and c["desktop"]["pagesFontSize"] == 16
    assert c["desktop"]["enabled-reasoning-efforts"][-1] == "max"
    assert c["desktop"]["show-context-window-usage"]
    assert not {"approval_policy", "mcp_servers", "projects"} & set(c)
    assert "selected-avatar-id" not in c["desktop"]
    assert (h / "AGENTS.md").read_bytes() == (device / "AGENTS.md").read_bytes()
    with closing(sqlite3.connect(h / defaults.STATE)) as db:
        assert defaults._settings(db, "global", defaults.OWNER) == "signed-out"
        assert db.execute("SELECT * FROM settings WHERE scope != 'global'").fetchall() == [
            (defaults.SIGNED_OUT, defaults.MODE, '{"local":"full-access"}')]
    assert snapshot(device) == before
    (device / "AGENTS.md").write_text("revision")
    path = h / "config.toml"
    path.write_text(path.read_text().replace("codeFontSize = 11", "codeFontSize = 13"))
    old = path.read_bytes()
    defaults.prepare(api, profile)
    assert path.read_bytes() == old
    assert (h / "AGENTS.md").read_text() == "revision"
    api.write_codex_config(h, profile["baseUrl"], MODEL, profile["reasoningEffort"])
    assert config(h)["desktop"]["codeFontSize"] == 13


def test_apply_is_targeted_idempotent_and_keeps_confirmation_and_remote(device):
    p, h = add()
    _, other = add("other")
    before = snapshot(other)
    settings(h, owner="signed-out", mode="auto")
    old = api.build_codex_provider_catalog([MODEL], MODEL)
    old["models"][0]["context_window"] = 272000
    api.install_codex_model_catalog(h, old)
    enable()
    baseline = snapshot(api.CODEX_HOME)
    assert command("apply", p["id"], "--dry-run") == 0
    assert snapshot(api.CODEX_HOME) == baseline
    assert command("apply", p["id"]) == 0
    assert snapshot(other) == before
    assert config(h)[defaults.EFFORT] == "xhigh"
    assert api.load_codex_profiles(read_only=True)[0]["reasoningEffort"] == "xhigh"
    row = api.read_codex_model_catalog(h / "models.json", MODEL)["models"][0]
    assert row["context_window"] == 272000
    assert defaults._efforts(row)[-1] == "max"
    with closing(sqlite3.connect(h / defaults.STATE)) as db:
        assert defaults._settings(db, defaults.SIGNED_OUT, defaults.MODE) == {
            "local": "full-access", "remote": "auto"}
        assert defaults._settings(db, defaults.PREFIX + "unrelated", defaults.MODE) == {"local": "read-only"}
        assert defaults._settings(db, defaults.SIGNED_OUT, "skip-full-access-confirm") is True
    saved = snapshot(h)
    assert command("apply", p["id"]) == 0
    assert saved == snapshot(h)


def test_explicit_and_unsupported_efforts_and_catalog(device):
    enable()
    profile, home = add(model=MODEL, reasoning_effort="medium")
    assert profile["reasoningEffort"] == config(home)[defaults.EFFORT] == "medium"
    custom = device.parent / "vendor.json"
    custom.write_text(json.dumps({"models": [{"slug": MODEL, "supported_reasoning_levels": [{"effort": "high"}]}]}))
    profile, home = add("vendor", model=MODEL, model_catalog=custom)
    assert command("apply", "vendor") == 0
    assert profile["reasoningEffort"] == config(home)[defaults.EFFORT] == "high"
    assert json.loads((home / "models.json").read_bytes()) == json.loads(custom.read_bytes())


def test_rules_cover_registered_account_and_archives_and_preserve_old_copy(device):
    enable()
    items = [{"id": "one", "home": ".", "name": "one"},
             {"id": "two", "home": "profiles/two", "name": "two"},
             {"id": "three", "home": "accounts/three", "type": "chatgpt", "name": "three"}]
    api.save_codex_profiles(items)
    target = api.CODEX_HOME / "AGENTS.md"
    target.write_text("local rules")
    api.profile_archive.change(api, api.CODEX_PROFILES_PATH, {"two": "two"}, "archive", False)
    archive = api.profile_archive.read(api.CODEX_PROFILES_PATH)
    assert command("apply", "three") == 1
    before = snapshot(api.CODEX_HOME)
    assert command("sync-agents", "--dry-run") == 0
    assert snapshot(api.CODEX_HOME) == before
    assert command("sync-agents") == 0
    for p in items:
        assert (api.codex_profile_home(p) / "AGENTS.md").read_bytes() == (device / "AGENTS.md").read_bytes()
    [saved] = (api.CODEX_HOME / "configuration-backups").rglob("AGENTS.md")
    assert saved.read_text() == "local rules"
    assert api.profile_archive.read(api.CODEX_PROFILES_PATH) == archive
    assert defaults.sync_agents(api, items) == 0
    (device / "AGENTS.md").write_text("")
    assert command("sync-agents") == 1
    assert target.read_text().strip() == "# global"


def test_reject_wrong_owner_redirect_and_version(device):
    p, home = add()
    settings(home, owner="another")
    enable()
    before = snapshot(home)
    assert command("apply", "demo") == 1
    assert (home / "config.toml").read_bytes() == before[home.joinpath("config.toml").relative_to(home)]
    with closing(sqlite3.connect(home / defaults.STATE)) as db, db:
        db.execute("PRAGMA user_version=9")
    assert command("apply", "demo") == 1
    with pytest.raises(ValueError):
        defaults.sync_agents(api, [{**p, "home": "../outside"}])
    (home / "AGENTS.md").hardlink_to(device / "AGENTS.md")
    with pytest.raises(ValueError):
        defaults.sync_agents(api, [p])


def test_failed_registry_write_rolls_back_settings_and_toml(device, monkeypatch):
    p, home = add()
    settings(home, owner="signed-out", mode="auto")
    enable()
    original = (home / "config.toml").read_bytes()
    write = api.write_text_atomic
    def fail(path, text):
        if path == api.CODEX_PROFILES_PATH:
            raise OSError("registry write failed")
        write(path, text)
    monkeypatch.setattr(api, "write_text_atomic", fail)
    assert command("apply", p["id"]) == 1
    assert (home / "config.toml").read_bytes() == original
    assert defaults._local_mode(home) == "auto"


def test_import_respects_incoming_effort(device):
    enable()
    entry = {"family": "codex", "name": "relay", "base_url": "https://relay.invalid/v1",
             "model": MODEL, "effort": "medium", "active": "k", "keys": {"k": "synthetic"}}
    assert upstream_sync.apply(api, [entry], dry_run=False, update_keys=False) == 1
    home = api.codex_profile_home(api.load_codex_profiles(read_only=True)[0])
    assert config(home)[defaults.EFFORT] == "medium"
    assert config(home)["desktop"]["pagesFontSize"] == 16
    assert defaults._local_mode(home) == "full-access"
    assert (home / "AGENTS.md").read_bytes() == (device / "AGENTS.md").read_bytes()
