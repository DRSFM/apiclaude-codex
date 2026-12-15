from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import Mock, patch

import apiagent as api


class ClaudeCliResolutionTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.environment = {
            "PATH": str(self.root / "empty-path"),
            "APPDATA": str(self.root / "roaming"),
        }
        for context in (
            patch.object(api, "HOME", self.root),
            patch.dict(os.environ, self.environment, clear=True),
        ):
            context.start()
            self.addCleanup(context.stop)

    def file(self, path: Path, text: str = "synthetic executable") -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        path.chmod(0o755)
        return path

    def launch(self, found=None, args=None, env=None):
        commands = found or {}
        output = io.StringIO()
        with (
            patch.object(api.shutil, "which", side_effect=lambda name, path=None: commands.get(name)),
            patch.object(api.subprocess, "run", return_value=Mock(returncode=0)) as run,
            redirect_stderr(output),
        ):
            code = api.run_command("claude", args or ["--version"], env=env)
        return code, run, output.getvalue()

    def test_native_install_outside_path(self) -> None:
        name = "claude.exe" if os.name == "nt" else "claude"
        target = self.file(self.root / ".local/bin" / name)
        code, run, _ = self.launch()
        self.assertEqual(code, 0)
        self.assertEqual(run.call_args.args[0], [str(target), "--version"])

    def test_existing_path_entry_keeps_priority(self) -> None:
        preferred = self.file(self.root / "preferred/claude.exe")
        self.file(self.root / ".local/bin/claude.exe")
        code, run, _ = self.launch({"claude": str(preferred)})
        self.assertEqual(code, 0)
        self.assertEqual(run.call_args.args[0], [str(preferred), "--version"])

    @unittest.skipUnless(os.name == "nt", "Windows npm prefix")
    def test_npm_native_install_without_command_shim(self) -> None:
        target = self.file(self.root / "roaming/npm/node_modules/@anthropic-ai/claude-code/bin/claude.exe")
        code, run, _ = self.launch()
        self.assertEqual(code, 0)
        self.assertEqual(run.call_args.args[0], [str(target), "--version"])

    def test_custom_npm_prefix_without_shim(self) -> None:
        prefix = self.root / "自定义 npm"
        target = self.file(prefix / "node_modules/@anthropic-ai/claude-code/cli.js")
        node = self.file(prefix / ("node.exe" if os.name == "nt" else "node"))
        code, run, _ = self.launch({"node": str(node)}, env={"NPM_CONFIG_PREFIX": str(prefix)})
        self.assertEqual(code, 0)
        self.assertEqual(run.call_args.args[0], [str(node), str(target), "--version"])

    @unittest.skipUnless(os.name == "nt", "Windows npm prefix")
    def test_path_npm_prefix_without_shim(self) -> None:
        prefix = self.root / "另一个 npm"
        target = self.file(prefix / "node_modules/@anthropic-ai/claude-code/bin/claude.exe")
        code, run, _ = self.launch(env={"PATH": str(prefix)})
        self.assertEqual(code, 0)
        self.assertEqual(run.call_args.args[0], [str(target), "--version"])

    @unittest.skipUnless(os.name == "nt", "Windows native launcher")
    def test_stale_npm_shim_falls_back_to_native_install(self) -> None:
        shim = self.file(self.root / "stale/claude.cmd", '"%dp0%\\node_modules\\@anthropic-ai\\claude-code\\cli.js" %*')
        target = self.file(self.root / ".local/bin/claude.exe")
        code, run, _ = self.launch({"claude": str(shim)})
        self.assertEqual(code, 0)
        self.assertEqual(run.call_args.args[0], [str(target), "--version"])

    @unittest.skipUnless(os.name == "nt", "Windows npm launcher")
    def test_old_javascript_shim_can_find_new_native_npm_target(self) -> None:
        prefix = self.root / "custom-prefix"
        shim = self.file(prefix / "claude.cmd", '"%dp0%\\node_modules\\@anthropic-ai\\claude-code\\cli.js" %*')
        target = self.file(prefix / "node_modules/@anthropic-ai/claude-code/bin/claude.exe")
        code, run, _ = self.launch({"claude": str(shim)})
        self.assertEqual(code, 0)
        self.assertEqual(run.call_args.args[0], [str(target), "--version"])

    @unittest.skipUnless(os.name == "nt", "Windows JavaScript npm launcher")
    def test_npm_javascript_fallback_preserves_arguments_and_environment(self) -> None:
        target = self.file(self.root / "roaming/npm/node_modules/@anthropic-ai/claude-code/cli.js")
        node = self.file(self.root / "node.exe")
        arguments = ["-p", '中文 & | %PATH% !value! "quotes" trailing\\']
        code, run, _ = self.launch({"node": str(node)}, arguments, {"ANTHROPIC_AUTH_TOKEN": "synthetic-secret"})
        self.assertEqual(code, 0)
        self.assertEqual(run.call_args.args[0], [str(node), str(target), *arguments])
        self.assertEqual(run.call_args.kwargs["env"]["ANTHROPIC_AUTH_TOKEN"], "synthetic-secret")
        self.assertEqual(run.call_args.kwargs["env"]["DISABLE_AUTOUPDATER"], "1")
        self.assertNotIn("synthetic-secret", run.call_args.args[0])

    @unittest.skipUnless(os.name == "nt", "Windows npm launcher")
    def test_javascript_without_node_reports_missing_cli(self) -> None:
        self.file(self.root / "roaming/npm/node_modules/@anthropic-ai/claude-code/cli.js")
        code, run, error = self.launch()
        self.assertEqual(code, 1)
        run.assert_not_called()
        self.assertIn("command not found: claude", error)

    @unittest.skipUnless(os.name == "nt", "Windows custom wrapper")
    def test_unknown_path_wrapper_remains_authoritative(self) -> None:
        shim = self.file(self.root / "custom/claude.cmd", "@echo CUSTOM %*\n")
        self.file(self.root / ".local/bin/claude.exe")
        code, run, _ = self.launch({"claude": str(shim)})
        self.assertEqual(code, 0)
        self.assertIn(str(shim), run.call_args.args[0])

    def test_missing_install_does_not_launch_or_install_anything(self) -> None:
        code, run, error = self.launch()
        self.assertEqual(code, 1)
        run.assert_not_called()
        self.assertIn("command not found: claude", error)

    @unittest.skipUnless(os.name == "nt", "Windows native launcher")
    def test_update_uses_the_same_fallback(self) -> None:
        target = self.file(self.root / ".local/bin/claude.exe")
        code, run, _ = self.launch(args=["update"])
        self.assertEqual(code, 0)
        self.assertEqual(run.call_args.args[0], [str(target), "update"])

    @unittest.skipUnless(os.name == "nt", "Windows npm launcher")
    def test_npm_placeholder_defers_to_a_native_install(self) -> None:
        prefix = self.root / "roaming/npm"
        shim = self.file(prefix / "claude.cmd", r'"%dp0%\node_modules\@anthropic-ai\claude-code\bin\claude.exe" %*')
        self.file(prefix / "node_modules/@anthropic-ai/claude-code/bin/claude.exe", NPM_PLACEHOLDER)
        target = self.file(self.root / ".local/bin/claude.exe")
        code, run, _ = self.launch({"claude": str(shim)})
        self.assertEqual(code, 0)
        self.assertEqual(run.call_args.args[0], [str(target), "--version"])

    @unittest.skipUnless(os.name == "nt", "Windows npm launcher")
    def test_npm_placeholder_reports_update_instructions(self) -> None:
        self.file(self.root / "roaming/npm/node_modules/@anthropic-ai/claude-code/bin/claude.exe", NPM_PLACEHOLDER)
        code, run, error = self.launch()
        self.assertEqual(code, 1)
        run.assert_not_called()
        self.assertIn("apiclaude update", error)

    @unittest.skipUnless(os.name == "nt", "Windows Claude update entry point")
    def test_real_claude_lookup_skips_the_managed_command_directory(self) -> None:
        local_data = self.root / "LocalAppData"
        shim = local_data / "ApiAgent/claude-bin"
        actual = self.file(self.root / "underlying/claude.exe")
        search_path = os.pathsep.join([f'"{shim}"', str(actual.parent)])
        with patch.object(api.shutil, "which", return_value=str(actual)) as which:
            command = api.find_claude_cli_command({"PATH": search_path, "LOCALAPPDATA": str(local_data)})
        self.assertEqual(command, [str(actual)])
        which.assert_called_once_with("claude", path=str(actual.parent))

    @unittest.skipUnless(os.name == "nt", "Windows current directory precedence")
    def test_managed_command_is_skipped_when_found_in_the_current_directory(self) -> None:
        local_data = self.root / "LocalAppData"
        shim = self.file(local_data / "ApiAgent/claude-bin/claude.cmd")
        actual = self.file(self.root / "underlying/claude.exe")
        with patch.object(api.shutil, "which", side_effect=[str(shim), str(actual)]):
            command = api.find_claude_cli_command({"PATH": str(actual.parent), "LOCALAPPDATA": str(local_data)})
        self.assertEqual(command, [str(actual)])


NPM_PLACEHOLDER = 'echo "Error: claude native binary not installed." >&2\nexit 1\n'


class ClaudeUpdateTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.prefix = self.root / "npm prefix"
        self.bin_dir = Path() if os.name == "nt" else Path("bin")
        modules_dir = Path("node_modules") if os.name == "nt" else Path("lib/node_modules")
        self.package_dir = modules_dir / "@anthropic-ai/claude-code"
        self.binary_name = "bin/claude.exe"
        self.npm = str(self.root / ("npm.exe" if os.name == "nt" else "npm"))
        self.launches = []
        self.updates = []
        self.old_version = "2.1.325"
        self.new_version = "2.1.332"
        self.candidate_binary = self.new_version
        self.fail_after_publish = False
        self.install(self.prefix, self.old_version, self.old_version)
        for context in (
            patch.object(api, "HOME", self.root),
            patch.dict(os.environ, {"ANTHROPIC_AUTH_TOKEN": "synthetic-secret"}, clear=True),
            patch.object(api.shutil, "which", side_effect=self.which),
            patch.object(api.subprocess, "run", side_effect=self.process),
        ):
            context.start()
            self.addCleanup(context.stop)

    def install(self, prefix: Path, version: str, binary: str) -> None:
        package = prefix / self.package_dir
        executable = package / self.binary_name
        executable.parent.mkdir(parents=True)
        executable.write_text(binary, encoding="utf-8")
        executable.chmod(0o755)
        (package / "package.json").write_text(json.dumps({
            "name": "@anthropic-ai/claude-code", "version": version, "bin": {"claude": self.binary_name},
        }), encoding="utf-8")
        shims = prefix / self.bin_dir
        shims.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            for name in ("claude", "claude.cmd", "claude.ps1"):
                (shims / name).write_text(r'"%dp0%\node_modules\@anthropic-ai\claude-code\bin\claude.exe" %*', encoding="utf-8")
        else:
            (shims / "claude").symlink_to(os.path.relpath(executable, shims))

    def which(self, name, path=None):
        if name == "npm":
            return self.npm
        if name == "claude":
            return str(self.prefix / self.bin_dir / ("claude.cmd" if os.name == "nt" else "claude"))
        return None

    def process(self, cmd, **kwargs):
        self.assertNotIn("ANTHROPIC_AUTH_TOKEN", kwargs["env"])
        if cmd[0] == self.npm:
            if cmd[1:] == ["--version"]:
                return Mock(returncode=0, stdout="12.1.0\n")
            self.updates.append(cmd)
            stage = Path(cmd[cmd.index("--prefix") + 1])
            self.assertNotEqual(stage, self.prefix)
            self.install(stage, self.new_version, self.candidate_binary)
            return Mock(returncode=0)
        self.launches.append(cmd)
        if cmd[-1] != "--version":
            return Mock(returncode=0)
        executable = Path(cmd[0])
        version = executable.read_text(encoding="utf-8")
        if self.fail_after_publish and version == self.new_version and executable.resolve().is_relative_to((self.prefix / self.package_dir).resolve()):
            return Mock(returncode=1, stdout="")
        return Mock(returncode=0, stdout=f"{version} (Claude Code)\n")

    def test_npm_update_verifies_candidate_and_installed_version(self) -> None:
        self.assertEqual(api.claude_main(["--up"]), 0)
        self.assertIn("--include=optional", self.updates[0])
        self.assertIn("--allow-scripts=@anthropic-ai/claude-code", self.updates[0])
        self.assertEqual([command[-1] for command in self.launches], ["--version", "--version"])
        self.assertEqual((self.prefix / self.package_dir / self.binary_name).read_text(), self.new_version)
        self.assertEqual(api.claude_main(["update", "--check"]), 0)

    def test_npm_claimed_success_with_placeholder_preserves_previous_version(self) -> None:
        self.candidate_binary = NPM_PLACEHOLDER
        with redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(api.claude_main(["update"]), 1)
        self.assertIn("version check", errors.getvalue())
        self.assertEqual((self.prefix / self.package_dir / self.binary_name).read_text(), self.old_version)

    def test_npm_binary_with_wrong_version_preserves_previous_version(self) -> None:
        self.candidate_binary = self.old_version
        self.assertEqual(api.claude_main(["update"]), 1)
        self.assertEqual((self.prefix / self.package_dir / self.binary_name).read_text(), self.old_version)

    def test_npm_update_rolls_back_when_the_published_version_fails(self) -> None:
        self.fail_after_publish = True
        self.assertEqual(api.claude_main(["update"]), 1)
        self.assertEqual((self.prefix / self.package_dir / self.binary_name).read_text(), self.old_version)
        self.assertEqual(api.claude_main(["update", "--check"]), 0)

    def test_npm_update_can_repair_a_missing_executable(self) -> None:
        target = self.prefix / self.package_dir / self.binary_name
        target.unlink()
        with patch.dict(os.environ, {"NPM_CONFIG_PREFIX": str(self.prefix)}):
            self.assertEqual(api.claude_main(["update"]), 0)
        self.assertEqual(target.read_text(), self.new_version)

    def test_native_update_and_check_use_the_official_cli(self) -> None:
        native = self.root / ("native.exe" if os.name == "nt" else "native")
        native.write_text(self.old_version, encoding="utf-8")
        with patch.object(api.shutil, "which", return_value=str(native)):
            self.assertEqual(api.claude_main(["update"]), 0)
        self.assertEqual(self.updates, [])
        self.assertEqual(self.launches, [[str(native), "update"], [str(native), "--version"]])

    def test_native_update_success_still_requires_a_working_executable(self) -> None:
        native = self.root / ("native.exe" if os.name == "nt" else "native")
        native.write_text("broken version", encoding="utf-8")
        with patch.object(api.shutil, "which", return_value=str(native)):
            self.assertEqual(api.claude_main(["update"]), 1)
        self.assertEqual(self.launches, [[str(native), "update"], [str(native), "--version"]])


class ClaudeCommandEntryTests(unittest.TestCase):
    def test_all_update_aliases_call_the_same_updater(self) -> None:
        for args in (["claude-cli", "update"], ["claude", "update"], ["claude", "--up"]):
            with self.subTest(args=args), patch.object(api, "upgrade_claude", return_value=17) as update:
                self.assertEqual(api.apiagent_main(args), 17)
                update.assert_called_once_with(check_only=False)

    def test_native_version_check_uses_the_same_check(self) -> None:
        with patch.object(api, "upgrade_claude", return_value=0) as update:
            self.assertEqual(api.apiagent_main(["claude-cli", "update", "--check"]), 0)
        update.assert_called_once_with(check_only=True)

    def test_non_update_commands_keep_literal_arguments_and_exit_status(self) -> None:
        args = ["-p", 'update & | %PATH% !value! "quotes"']
        with patch.object(api, "run_command", return_value=42) as run:
            self.assertEqual(api.apiagent_main(["claude-cli", *args]), 42)
        run.assert_called_once_with("claude", args, guard_claude_settings=False)
