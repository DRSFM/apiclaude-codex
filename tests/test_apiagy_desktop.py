import json
import io
from pathlib import Path
from types import SimpleNamespace

import pytest

import apiagy
import apiagy_desktop as mod
from apiagent import write_json_atomic
from tests.support import windows_os


@pytest.fixture
def desktop(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "official")
    d = mod.Desktop(tmp_path / "managed")
    monkeypatch.setattr(apiagy, "is_encrypted", lambda _: True)
    monkeypatch.setattr(mod, "require_desktop_executable", lambda: Path("official.exe"))
    monkeypatch.setattr(mod, "process_running", lambda _: False)
    monkeypatch.setattr(mod.sys, "stdin", SimpleNamespace(isatty=lambda: False))
    write_json_atomic(d.profiles.config, {"version": 1, "baseUrl": "https://anyrouter.top", "model": mod.MODEL,
        "credentialId": "apiagy:anyrouter:one", "apiKeys": [
            {"name": "account-1", "credentialId": "apiagy:anyrouter:one"},
            {"name": "account-2", "credentialId": "apiagy:anyrouter:two"}]})
    d.profiles.store = SimpleNamespace(get=lambda ref: "synthetic-" + ref.rsplit(":", 1)[-1])
    return d


def test_installed_desktop_is_resolved_without_a_version_gate(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.setenv("PROGRAMDATA", str(tmp_path / "ProgramData"))
    executable = tmp_path / "AppData/Local/Programs/antigravity/Antigravity.exe"
    with pytest.raises(apiagy.AgyError, match="Desktop was not found"):
        mod.require_desktop_executable()
    executable.parent.mkdir(parents=True)
    executable.touch()
    assert mod.require_desktop_executable() == executable
    policy = tmp_path / "ProgramData/Antigravity/admin_settings.json"
    policy.parent.mkdir(parents=True)
    policy.touch()
    with pytest.raises(apiagy.AgyError, match="managed Antigravity policy"):
        mod.require_desktop_executable()


def test_desktop_environment_and_settings_are_separate_from_cli(desktop, monkeypatch):
    for name in ["GEMINI_API_KEY", "GOOGLE_API_KEY", "GOOGLE_GEMINI_BASE_URL", "AGY_LLM_GATEWAY_API_KEY",
                 "JETSKI_LS_PORT", "DEV_URL", "ANTIGRAVITY_WSL_DISTRO", "CODEIUM_LANGUAGE_SERVER_BIN",
                 "ELECTRON_RUN_AS_NODE", "NODE_OPTIONS", "ANTHROPIC_API_KEY"]:
        monkeypatch.setenv(name, "inherited-invalid")
    before = desktop.profiles.config.read_bytes()
    env = desktop.prepare()
    assert "inherited-invalid" not in env.values()
    assert env["HOME"] == env["USERPROFILE"] == str(desktop.home)
    assert env["ANTIGRAVITY_USER_DATA_DIR"] == str(desktop.electron)
    for name in ["APPDATA", "LOCALAPPDATA", "GEMINI_HOME", "XDG_CONFIG_HOME", "TEMP", "CLOUDSDK_CONFIG"]:
        assert Path(env[name]).is_relative_to(desktop.home)
    assert desktop.home != desktop.profiles.home and not desktop.profiles.home.exists()
    assert desktop.profiles.config.read_bytes() == before
    assert mod.read_object(desktop.home / ".gemini/config/config.json")["models"]["defaultModelId"] == mod.MODEL
    assert mod.read_object(desktop.electron / "app_storage.json")["autoCheckForUpdates"] == "false"


def test_desktop_refreshes_shared_plugins_but_keeps_channel_settings(desktop):
    source = Path.home() / ".gemini/config"
    target = desktop.home / ".gemini/config"
    original = source / "plugins/quick-open"
    mirror = target / "plugins/quick-open"
    write_json_atomic(original / "plugin.json", {"version": "1"})
    write_json_atomic(original / "mcp_config.json", {
        "mcpServers": {"quick-open-opener": {"command": "node", "args": ["old"]}}})
    server = original / "mcp/server.mjs"
    server.parent.mkdir()
    server.write_text("original")
    write_json_atomic(source / "config.json", {
        "plugins": {"quick-open": {"enabled": True}},
        "sidecars": {"quick-open/a": {"enabled": True}, "quick-open/b": {"enabled": True}},
        "models": {"defaultModelId": "other"}})
    write_json_atomic(target / "config.json", {
        "plugins": {"quick-open": {"enabled": False}}, "sidecars": {"quick-open/a": {"enabled": False}}})
    write_json_atomic(source / "plugins/desktop-bridge/plugin.json", {"version": "official"})
    private = target / "plugins/desktop-bridge/plugin.json"
    write_json_atomic(private, {"version": "private"})
    (source / "AGENTS.md").write_text("original rules")
    desktop.prepare()
    cfg = mod.read_object(target / "config.json")
    assert cfg["models"]["defaultModelId"] == mod.MODEL
    assert cfg["plugins"]["quick-open"] == {"enabled": False}
    assert cfg["sidecars"] == {"quick-open/a": {"enabled": False}, "quick-open/b": {"enabled": True}}
    entry = mod.read_object(mirror / "mcp_config.json")["mcpServers"]["quick-open-opener"]
    assert entry["args"] == [str(mirror / "mcp/server.mjs")]
    assert json.loads((target / ".apiagy-synced-plugins.json").read_text()) == ["quick-open"]
    assert (target / "AGENTS.md").read_text() == "original rules"
    assert (mirror / "mcp/server.mjs").read_text() == "original"
    assert not server.samefile(mirror / "mcp/server.mjs")
    (target / "AGENTS.md").write_text("my own rules")
    (source / "AGENTS.md").write_text("new official rules")
    server.write_text("updated script")
    desktop.prepare()
    assert (mirror / "mcp/server.mjs").read_text() == "updated script"
    assert (target / "AGENTS.md").read_text() == "my own rules"
    assert mod.read_object(private) == {"version": "private"}
    assert mod.read_object(original / "mcp_config.json")["mcpServers"]["quick-open-opener"]["args"] == ["old"]


def test_plugin_manifest_cannot_prune_outside_its_directory_or_a_standalone_plugin(desktop):
    source = Path.home() / ".gemini/config/plugins"
    source.mkdir(parents=True)
    dest = desktop.home / ".gemini/config"
    private = dest / "plugins/private/plugin.json"
    write_json_atomic(private, {"name": "keep"})
    (dest / "plugins/private.standalone").touch()
    outside = dest / "unrelated/file.json"
    write_json_atomic(outside, {"data": "keep"})
    write_json_atomic(dest / ".apiagy-synced-plugins.json", ["../unrelated", str(outside), "private"])
    desktop.prepare()
    assert outside.exists() and private.exists()
    assert json.loads((dest / ".apiagy-synced-plugins.json").read_text()) == []


def test_plugin_sync_does_not_write_through_an_unmanaged_junction(desktop, tmp_path):
    winapi = pytest.importorskip("_winapi")
    write_json_atomic(Path.home() / ".gemini/config/plugins/example/plugin.json", {"version": 2})
    custom = tmp_path / "other-channel"
    write_json_atomic(custom / "plugin.json", {"version": 1})
    plugins = desktop.home / ".gemini/config/plugins"
    plugins.mkdir(parents=True)
    alias = plugins / "example"
    winapi.CreateJunction(str(custom), str(alias))
    desktop.prepare()
    assert alias.samefile(custom)
    assert mod.read_object(custom / "plugin.json") == {"version": 1}


def test_window_label_is_limited_to_the_selected_desktop(monkeypatch):
    class Windows:
        labels = {}

        def EnumWindows(self, callback, param):
            for hwnd in range(1, 7):
                callback(hwnd, param)

        def GetWindowThreadProcessId(self, hwnd, owner):
            owner._obj.value = 42 if hwnd != 2 else 99

        def IsWindowVisible(self, hwnd):
            return hwnd != 3

        def GetClassNameW(self, hwnd, buffer, size):
            buffer.value = "Other" if hwnd == 4 else "Chrome_WidgetWin_1"

        def GetWindowTextW(self, hwnd, buffer, size):
            buffer.value = {5: "Settings", 6: "Antigravity (other)"}.get(hwnd, "Antigravity")

        def SetWindowTextW(self, hwnd, text):
            self.labels[hwnd] = text
            return 1

    windows = Windows()
    monkeypatch.setattr(mod, "os", SimpleNamespace(name="nt"))
    title = mod.format_desktop_window_title("  AnyRouter \n ")
    assert mod.label_desktop_windows(42, title, _user32=windows) == 1
    assert windows.labels == {1: "Antigravity (AnyRouter)"}


def test_preferences_survive_and_native_gateway_override_is_rejected(desktop):
    desktop.prepare()
    path = desktop.home / ".gemini/config/config.json"
    data = {**mod.read_object(path), "userSettings": {"themeMode": "THEME_MODE_DARK"}}
    data["models"]["defaultModelId"] = "gemini-4-carbon"
    write_json_atomic(path, data)
    desktop.prepare()
    assert mod.read_object(path) == data
    data["gateway"] = {"enabled": True, "url": "https://other.invalid"}
    write_json_atomic(path, data)
    with pytest.raises(mod.AgyError, match="gateway override"):
        desktop.prepare()
    assert mod.read_object(path) == data


@pytest.mark.parametrize("field", ["workerPid", "desktopPid", "nativePids"])
def test_live_process_blocks_relaunch_without_touching_selection(desktop, monkeypatch, field):
    state = {"phase": "running", field: [1234] if field == "nativePids" else 1234}
    write_json_atomic(desktop.runtime, state)
    monkeypatch.setattr(mod, "process_running", lambda _: True)
    monkeypatch.setattr(desktop, "prepare", lambda: pytest.fail("Active profile must not be reconfigured"))
    monkeypatch.setattr(mod.subprocess, "Popen", lambda *a, **kw: pytest.fail("Active instance must not be restarted"))
    with pytest.raises(mod.AgyError, match="Close only"):
        desktop.launch("account-2")
    assert mod.read_object(desktop.runtime) == state and not desktop.selection.exists()


def test_worker_uses_same_home_for_both_keys_without_modifying_cli_selection(desktop, monkeypatch, windows_startup):
    monkeypatch.setattr(mod, "os", windows_os())
    original = desktop.profiles.config.read_bytes()
    observed = []

    class Gateway:
        url = "http://127.0.0.1:54321"
        token = "local-only-token"

        def __init__(self, key):
            self.key = key

        def __enter__(self):
            observed.append(self.key)
            return self

        def __exit__(self, *args):
            observed.append("gateway-closed")

    class Child:
        pid = 1234

        def __init__(self, command, **kwargs):
            env = kwargs["env"]
            assert command == ["official.exe", "--user-data-dir=" + str(desktop.electron),
                               "--remote-debugging-port=0"]
            assert "synthetic" not in json.dumps(command) and "synthetic" not in json.dumps(env)
            assert env["AGY_LLM_GATEWAY_API_KEY"] == "local-only-token"
            assert env["AGY_LLM_GATEWAY_MODELS"].split(",") == [
                "gemini-4-neon", "gemini-4-neon-low", "gemini-4-neon-medium", "gemini-4-neon-xhigh",
                "gemini-4-carbon", "gemini-4-carbon-low", "gemini-4-carbon-high"]
            history = desktop.home / "history-marker"
            observed.append(history.exists())
            history.write_text("prior conversation")

        def poll(self):
            return None

        def wait(self, timeout=None):
            assert timeout is not None
            assert mod.read_object(desktop.runtime)["phase"] == "running"
            observed.append("desktop-exited")
            return 0

    monkeypatch.setattr(mod, "Gateway", Gateway)
    labels = []
    monkeypatch.setattr(mod, "label_desktop_windows", lambda pid, title: labels.append((pid, title)) or 1)
    monkeypatch.setattr(mod.subprocess, "Popen", Child)
    monkeypatch.setattr(desktop, "backend", lambda _: 4321)
    assert desktop.run("account-1", "run1") == 0
    assert desktop.run("account-2", "run2") == 0
    assert labels == [(1234, "Antigravity (AnyRouter)")] * 2
    assert observed == ["synthetic-one", False, "desktop-exited", "gateway-closed",
                        "synthetic-two", True, "desktop-exited", "gateway-closed"]
    assert desktop.profiles.config.read_bytes() == original
    assert mod.read_object(desktop.selection) == {"key": "account-2"}
    assert mod.read_object(desktop.runtime)["phase"] == "stopped"


def test_launcher_detaches_worker_and_remembers_desktop_selection(desktop, monkeypatch, windows_startup):
    write_json_atomic(desktop.selection, {"key": "account-2"})
    commands = []

    class Worker:
        def __init__(self, command, **kwargs):
            commands.append(command)
            assert kwargs["creationflags"] == mod.subprocess.CREATE_NO_WINDOW
            assert "synthetic" not in json.dumps(command)
            write_json_atomic(desktop.runtime, {"runId": command[-1], "phase": "running"})

        def poll(self):
            return None

    monkeypatch.setattr(mod.subprocess, "Popen", Worker)
    assert desktop.launch() == 0
    assert commands[0][-2] == "account-2"


def test_cancel_does_not_prepare_profile_or_spawn(desktop, monkeypatch):
    monkeypatch.setattr(desktop.profiles, "choose", lambda *a: None)
    assert desktop.launch() == 0
    assert not desktop.home.exists() and not desktop.runtime.exists()


@pytest.mark.parametrize("args", [["--desktop", "anyrouter"], ["anyrouter", "--desktop"],
                                 ["--desktop", "any", "--key", "account-2"]])
def test_desktop_routes_without_requiring_cli(tmp_path, monkeypatch, args):
    monkeypatch.setattr(apiagy, "os", windows_os())
    monkeypatch.setattr(apiagy.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(apiagy, "require_agy_executable", lambda: pytest.fail("Desktop must not require the CLI"))
    calls = []
    monkeypatch.setattr(mod.Desktop, "launch", lambda self, key: calls.append(key) or 29)
    assert apiagy.main(args) == 29
    assert calls == ["account-2" if "--key" in args else None]


def test_unknown_desktop_args_cannot_override_storage(tmp_path):
    with pytest.raises(SystemExit):
        mod.command(tmp_path, ["anyrouter", "--user-data-dir=other"])


def test_google_token_is_retained_and_blocks_api_desktop(desktop):
    desktop.prepare()
    token = desktop.home / ".gemini/antigravity" / apiagy.TOKEN_FILE
    token.write_text("synthetic-google-login")
    with pytest.raises(mod.AgyError, match="Unexpected Google"):
        desktop.prepare()
    assert token.read_text() == "synthetic-google-login"


@pytest.mark.parametrize("complete", [True, False])
def test_backend_requires_all_native_level_choices(desktop, monkeypatch, complete):
    # The discovery filename identifies the port; the process ID comes from JSON.
    write_json_atomic(desktop.home / ".gemini/antigravity/daemon/hub_54321.json",
                      {"pid": 4321, "httpPort": 54321, "csrfToken": "synthetic-local"})
    monkeypatch.setattr(mod, "process_running", lambda pid: pid == 4321)
    model_ids = mod.GATEWAY_MODELS if complete else ("gemini-4-neon", "gemini-4-carbon")

    def open_request(request, **kwargs):
        assert request.full_url.startswith("http://127.0.0.1:54321/")
        data = ({"authResult": {"hasValidAuth": True, "authMode": "AUTH_MODE_ENTERPRISE_GATEWAY"}}
                if request.full_url.endswith("GetAuthStatus") else
                {"response": {"models": {key: {} for key in model_ids}}})
        return io.BytesIO(json.dumps(data).encode())

    monkeypatch.setattr(mod.urllib.request, "build_opener", lambda *a: SimpleNamespace(open=open_request))
    if complete:
        assert desktop.backend(0) == 4321
    else:
        with pytest.raises(mod.AgyError, match="unexpected model configuration"):
            desktop.backend(0)
