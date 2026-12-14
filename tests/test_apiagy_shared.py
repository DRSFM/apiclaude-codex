import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

import apiagy_overleaf as mcp
import apiagy_shared as shared


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value, encoding="utf-8")
    return path


@pytest.fixture
def homes(tmp_path):
    src = tmp_path / "real user's home"
    dst = tmp_path / "anyrouter"
    (src / ".agents/skills/codex-tui/state/desktop").mkdir(parents=True)
    for name, commands in shared.SKILLS.items():
        folder = src / ".gemini/config/skills" / name
        write(folder / "SKILL.md", f"---\nname: {name}\n---\n{folder}\n")
        for command in commands:
            write(folder / "scripts" / f"{command}.ps1", "# fake")
        write(folder / "state/default.json", "not-public")
        write(folder / ".env", "not-public")
    write(src / ".gemini/config/skills/codex-tui/scripts/desktop/usage.md", "usage")
    write(src / ".gemini/config/skills/private/SKILL.md", "channel only")
    return src, dst


@pytest.mark.skipif(os.name != "nt", reason="Windows desktop junction")
def test_scope_ownership_and_resync(homes):
    src, dst = homes
    config = dst / ".gemini/config"
    bridge = write(config / "plugins/desktop-bridge/plugin.json", "separate")
    local = write(config / "skills/remote-desktop-kiwi/SKILL.md", "local entry")
    sync = lambda **kw: shared.sync_anyrouter_tools(dst, official_home=src, **kw)
    assert sync(dry_run=True)["codex-tui"] == "planned"
    skill = config / "skills/codex-tui"
    assert not skill.exists()
    assert sync() == {"remote-desktop-kiwi": "local", "codex-tui": "synced", "overleaf": "unavailable"}
    assert not (config / "skills/private").exists() and not (skill / ".env").exists()
    assert not (skill / "state/default.json").exists()
    assert (skill / "state/desktop").samefile(src / ".agents/skills/codex-tui/state/desktop")
    assert str(skill) in (skill / "SKILL.md").read_text(encoding="utf-8")
    assert sync()["codex-tui"] == "current"
    write(src / ".gemini/config/skills/codex-tui/SKILL.md", "official update")
    assert sync()["codex-tui"] == "synced"
    assert (skill / "SKILL.md").read_text() == "official update"
    write(skill / "SKILL.md", "user edit")
    assert sync()["codex-tui"] == "local"
    assert (skill / "SKILL.md").read_text() == "user edit"
    assert local.read_text() == "local entry" and bridge.read_text() == "separate"
    assert not (src / ".gemini/config/plugins/desktop-bridge").exists()


@pytest.mark.skipif(os.name != "nt" or not shutil.which("pwsh"), reason="PowerShell 7 on Windows")
def test_skill_host_uses_real_home_private_pointer_and_original_cwd(homes):
    src, dst = homes
    write(src / ".gemini/config/skills/codex-tui/scripts/read.ps1", """
param([string]$Account, [switch]$Wait)
@{account=$Account; wait=$Wait.IsPresent; cwd=$PWD.ProviderPath; homeDir=$HOME;
  state=$env:CODEX_TUI_STATE_DIR; leak=[bool]$env:AGY_LLM_GATEWAY_API_KEY} | ConvertTo-Json -Compress
exit 7
""")
    write(src / ".gemini/config/skills/remote-desktop-kiwi/scripts/Invoke-Kiwi.ps1", """
param([string]$Command, [object[]]$ArgumentList, [switch]$Json)
@{command=$Command; data=$ArgumentList; asJson=$Json.IsPresent} | ConvertTo-Json -Compress
""")
    for folder in ["Local/Temp", "Roaming"]:
        (src / "AppData" / folder).mkdir(parents=True)
    shared.sync_anyrouter_tools(dst, official_home=src)
    skills = dst / ".gemini/config/skills"
    env = dict(os.environ, USERPROFILE=str(dst), AGY_LLM_GATEWAY_API_KEY="synthetic")
    ps = [shutil.which("pwsh"), "-NoProfile"]
    cli = skills / "codex-tui/scripts/read.ps1"
    r = subprocess.run([*ps, "-File", str(cli), "-Account", "demo", "-Wait"], cwd=dst, env=env,
                       capture_output=True, timeout=20)
    assert r.returncode == 7
    data = json.loads(r.stdout)
    assert data["account"] == "demo" and data["wait"] and not data["leak"]
    assert Path(data["homeDir"]) == src and Path(data["cwd"]) == dst
    assert Path(data["state"]).resolve() == skills / "codex-tui/state"
    env["TEST_ENTRY"] = str(skills / "remote-desktop-kiwi/scripts/Invoke-Kiwi.ps1")
    r = subprocess.run([*ps, "-Command", "& $env:TEST_ENTRY -Command 'literal $x' -ArgumentList @('a b',5) -Json"],
                       env=env, capture_output=True, timeout=20, check=True)
    assert json.loads(r.stdout) == {"command": "literal $x", "data": ["a b", 5], "asJson": True}


@pytest.fixture
def configured(tmp_path):
    if sys.version_info < (3, 11):
        pytest.skip("Overleaf requires the stdlib TOML reader")
    src = tmp_path / "official"
    url = "https://latexpro.sjtu.edu.cn/project/" + "1" * 24 + "/mcp"
    write(src / ".agents/mcp/shared-config.toml", f'[mcp_servers.overleaf]\nurl="{url}"\n'
          f'bearer_token_env_var="{mcp.TOKEN_ENV}"\n')
    entry = {"url": url, "headers": {"Authorization": "Bearer $" + "{" + mcp.TOKEN_ENV + "}"}}
    write(src / ".gemini/config/mcp_config.json", json.dumps({"mcpServers": {
        "overleaf": entry, "private": {"command": "channel-only"}}}))
    return src, tmp_path / "desktop"


@pytest.mark.parametrize("initial", ["", '{"mcpServers":{"custom":{"command":"keep"}}}'])
def test_only_ref_with_no_token_or_private_source(configured, monkeypatch, initial):
    src, dst = configured
    path = write(dst / ".gemini/config/mcp_config.json", initial)
    monkeypatch.setenv(mcp.TOKEN_ENV, "synthetic-secret")
    assert shared.sync_anyrouter_tools(dst, official_home=src)["overleaf"] == "synced"
    assert shared.sync_anyrouter_tools(dst, official_home=src)["overleaf"] == "current"
    text = path.read_text(encoding="utf-8")
    assert "synthetic-secret" not in text and "channel-only" not in text
    servers = json.loads(text)["mcpServers"]
    if initial:
        assert servers["custom"] == {"command": "keep"}
    assert servers["overleaf"]["args"][-1] == str(src)


@pytest.mark.parametrize("raw", ["broken", "[]", '{"mcpServers":{"overleaf":{"disabled":true}}}'])
def test_mcp_never_overwrites_unknown_settings(configured, raw):
    src, dst = configured
    path = write(dst / ".gemini/config/mcp_config.json", raw)
    assert shared.sync_anyrouter_tools(dst, official_home=src)["overleaf"] in ("skipped", "local")
    assert path.read_text() == raw


@pytest.mark.parametrize("name,replacement", [
    ("latexpro.sjtu.edu.cn", "example.invalid"),
    ("https://", "http://"),
    ("1" * 24, "2" * 24),
    (mcp.TOKEN_ENV, "UNRELATED_SECRET"),
    ("Bearer $" + "{" + mcp.TOKEN_ENV + "}", "Bearer inline"),
])
def test_mcp_rejects_wrong_endpoint_or_credentials(configured, name, replacement):
    src, dst = configured
    path = src / ".gemini/config/mcp_config.json"
    write(path, path.read_text().replace(name, replacement))
    assert shared.sync_anyrouter_tools(dst, official_home=src)["overleaf"] == "unavailable"
    assert not dst.exists()


def test_stdio_only_contacts_pinned_service_and_never_retries(configured, monkeypatch, capsys):
    src, _ = configured
    calls = []

    class Connection:
        def __init__(self, host, timeout):
            assert host == "latexpro.sjtu.edu.cn"

        def request(self, method, path, data, headers):
            calls.append(json.loads(data)["method"])
            assert path == "/project/" + "1" * 24 + "/mcp"
            assert headers["Authorization"] == "Bearer synthetic-secret"

        def getresponse(self):
            response = io.BytesIO(b'{"jsonrpc":"2.0","id":1,"result":{"tools":[]}}')
            response.status = 200 if len(calls) == 1 else 307
            return response

        def close(self):
            pass

    monkeypatch.setenv(mcp.TOKEN_ENV, "\ufeffsynthetic-secret")
    monkeypatch.setattr(mcp.http.client, "HTTPSConnection", Connection)
    monkeypatch.setattr(sys, "stdin", io.StringIO('{"jsonrpc":"2.0","id":1,"method":"tools/list"}\n'
                                                '{"jsonrpc":"2.0","id":2,"method":"tools/call"}\n'))
    assert mcp.serve(src) == 0
    out, err = capsys.readouterr()
    assert calls == ["tools/list", "tools/call"] and "synthetic-secret" not in out + err
    first, second = map(json.loads, out.splitlines())
    assert first["result"] == {"tools": []} and second["error"]["code"] == -32000
