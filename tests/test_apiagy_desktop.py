import json
import io
from pathlib import Path
from types import SimpleNamespace

import pytest

import apiagy
import apiagy_desktop as mod
from apiagent import write_json_atomic


@pytest.fixture
def desktop(tmp_path, monkeypatch):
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
    for name in ["APPDATA", "LOCALAPPDATA", "GEMINI_HOME", "XDG_CONFIG_HOME", "TEMP", "CLOUDSDK_CONFIG"]:
        assert Path(env[name]).is_relative_to(desktop.home)
    assert desktop.home != desktop.profiles.home and not desktop.profiles.home.exists()
    assert desktop.profiles.config.read_bytes() == before
    assert mod.read_object(desktop.home / ".gemini/config/config.json")["models"]["defaultModelId"] == mod.MODEL
    assert mod.read_object(desktop.electron / "app_storage.json")["autoCheckForUpdates"] == "false"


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


def test_worker_uses_same_home_for_both_keys_without_modifying_cli_selection(desktop, monkeypatch):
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
            assert command == ["official.exe", "--user-data-dir=" + str(desktop.electron)]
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

        def wait(self):
            assert mod.read_object(desktop.runtime)["phase"] == "running"
            observed.append("desktop-exited")
            return 0

    monkeypatch.setattr(mod, "Gateway", Gateway)
    monkeypatch.setattr(mod.subprocess, "Popen", Child)
    monkeypatch.setattr(desktop, "backend", lambda _: 4321)
    assert desktop.run("account-1", "run1") == 0
    assert desktop.run("account-2", "run2") == 0
    assert observed == ["synthetic-one", False, "desktop-exited", "gateway-closed",
                        "synthetic-two", True, "desktop-exited", "gateway-closed"]
    assert desktop.profiles.config.read_bytes() == original
    assert mod.read_object(desktop.selection) == {"key": "account-2"}
    assert mod.read_object(desktop.runtime)["phase"] == "stopped"


def test_launcher_detaches_worker_and_remembers_desktop_selection(desktop, monkeypatch):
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
