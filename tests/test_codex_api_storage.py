from __future__ import annotations

from contextlib import ExitStack, redirect_stdout
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import apiagent as api
import codex_api_storage as storage
import codex_accounts as accounts
from codex_share_cli import _safe_api_home


class ApiStorageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.registry = self.root / '.codex-api'
        self.registry.mkdir()
        self.external = self.root / 'external'
        self.target = self.external / 'profiles' / 'pilot'
        self.target.mkdir(parents=True)
        (self.target / 'config.toml').write_text('model = "test-model"\n', encoding='utf-8')
        self.profile = {'id': 'pilot', 'name': 'Pilot', 'home': 'profiles/pilot',
                        'baseUrl': 'https://example.test/v1', 'credentialId': 'codex:pilot'}
        for key, value in {'HOME': self.root, 'CODEX_HOME': self.registry,
                           'CODEX_PROFILES_PATH': self.registry / 'profiles.json',
                           'CODEX_DESKTOP_DATA_ROOT': self.root / '.apicodex-desktop',
                           'CODEX_VSCODE_DATA_ROOT': self.root / '.apicodex-vscode'}.items():
            p = patch.object(api, key, value)
            p.start()
            self.addCleanup(p.stop)
        self.configure()

    def configure(self, **changes):
        data = {'version': 1, 'root': str(self.external), 'profiles': ['pilot']}
        data.update(changes)
        (self.registry / storage.STORAGE_FILE).write_text(json.dumps(data), encoding='utf-8')

    def account(self):
        profile = {'id': 'chatgpt-work', 'name': 'work', 'type': 'chatgpt', 'home': 'accounts/short-name'}
        target = self.external / 'accounts/short-name'
        target.mkdir(parents=True)
        (target / 'config.toml').write_text(
            'model_provider = "openai"\nforced_login_method = "chatgpt"\ncli_auth_credentials_store = "keyring"\n',
            encoding='utf-8')
        (self.registry / storage.ACCOUNT_STORAGE_FILE).write_text(json.dumps({
            'version': 1, 'root': str(self.external), 'profiles': [profile['id']],
        }), encoding='utf-8')
        api.save_codex_profiles([self.profile, profile])
        return profile, target

    def test_named_account_requires_separate_opt_in_and_preserves_short_home(self):
        profile, target = self.account()
        self.assertEqual(accounts.profile_home(profile, api), target)
        self.assertEqual(_safe_api_home(self.registry, profile), target)
        self.assertEqual(accounts.desktop_data(profile, api), self.external / 'desktop/chatgpt-work')
        other = dict(profile, id='chatgpt-other', home='accounts/other')
        self.assertEqual(api.codex_profile_home(other), self.registry / 'accounts/other')
        (self.registry / storage.ACCOUNT_STORAGE_FILE).write_text('broken', encoding='utf-8')
        self.assertFalse(api.is_safe_api_profile_home(profile))
        self.assertEqual(api.codex_profile_home(self.profile), self.target)
        default = dict(profile, type='official_default', home='.')
        self.assertEqual(api.codex_profile_home(default), self.registry)

    def test_named_account_rejects_api_root_traversal_and_absolute_home(self):
        profile, _ = self.account()
        for home in ['.', 'profiles/pilot', 'accounts/../.codex', 'accounts/a/b', str(self.target)]:
            with self.subTest(home=home):
                self.assertFalse(api.is_safe_api_profile_home(dict(profile, home=home)))

    def test_named_account_cli_and_desktop_keep_official_auth_and_use_external_paths(self):
        profile, target = self.account()
        with ExitStack() as stack:
            stack.enter_context(redirect_stdout(io.StringIO()))
            stack.enter_context(patch.object(accounts, 'sync_resources'))
            stack.enter_context(patch.object(api, 'find_codex_cli_executable', return_value='codex'))
            stack.enter_context(patch.object(api, 'find_codex_desktop_executable', return_value=Path('ChatGPT.exe')))
            stack.enter_context(patch.object(api, 'desktop_environment', return_value={}))
            stack.enter_context(patch.object(api, 'exec_environment', return_value=('codex', {})))
            stack.enter_context(patch.object(api, 'get_codex_secret', side_effect=AssertionError('API credentials used for account')))
            stack.enter_context(patch.object(api, 'ensure_codex_keyring_auth', side_effect=AssertionError('API login used for account')))
            stack.enter_context(patch.object(api, 'label_codex_desktop_window'))
            run = stack.enter_context(patch.object(api, 'run_command', return_value=0))
            start = stack.enter_context(patch.object(api, 'start_detached_process', return_value=0))
            self.assertEqual(accounts.launch(profile, ['exec', 'test'], api), 0)
            self.assertEqual(run.call_args.kwargs['env']['CODEX_HOME'], str(target))
            self.assertNotIn('APICODEX_API_KEY', run.call_args.kwargs['env'])
            if os.name == 'nt':
                self.assertEqual(accounts.launch(profile, [], api, desktop=True), 0)
                self.assertEqual(start.call_args.kwargs['env']['CODEX_HOME'], str(target))
                self.assertIn(f'--user-data-dir={self.external / "desktop/chatgpt-work"}', start.call_args.args[1])

    @unittest.skipUnless(os.name == 'nt', 'Windows process checking')
    def test_named_account_busy_check_uses_external_desktop_data(self):
        profile, target = self.account()
        data = self.external / 'desktop/chatgpt-work'
        data.mkdir(parents=True)
        with patch.object(accounts.subprocess, 'run', return_value=subprocess.CompletedProcess([], 3)) as run:
            self.assertTrue(accounts.profile_busy(profile, api))
        self.assertEqual(run.call_args.kwargs['env']['APICODEX_CHECK_DATA'], str(data))
        leases = target / '.apicodex-runs'
        leases.mkdir()
        (leases / 'live.json').write_text('{"pid":12345}', encoding='utf-8')
        with patch.object(accounts, 'pid_alive', return_value=True):
            self.assertTrue(accounts.profile_busy(profile, api))

    def test_named_account_archive_stays_on_external_volume_and_retains_original_identity(self):
        profile, target = self.account()
        data = self.external / 'desktop/chatgpt-work'
        data.mkdir(parents=True)
        (target / 'history.jsonl').write_bytes(b'existing history')
        with patch.object(accounts, 'profile_busy', return_value=False), redirect_stdout(io.StringIO()):
            self.assertEqual(accounts.main(['archive', 'work', '--yes'], api), 0)
        archive = next((self.external / 'archived-profiles').iterdir())
        manifest = json.loads((archive / 'profile.json').read_text(encoding='utf-8'))
        self.assertEqual(manifest['originalHome'], str(target))
        self.assertEqual(manifest['originalDesktopData'], str(data))
        self.assertEqual((archive / 'home/history.jsonl').read_bytes(), b'existing history')

    def test_opt_in_routes_home_and_both_surfaces_without_changing_registry(self):
        api.save_codex_profiles([self.profile])
        before = api.CODEX_PROFILES_PATH.read_bytes()
        self.assertEqual(api.codex_profile_home(self.profile), self.target)
        self.assertTrue(api.is_safe_api_profile_home(self.profile))
        for surface in ('desktop', 'vscode'):
            self.assertEqual(storage.surface_home(self.registry, self.profile, surface,
                                                  self.root / 'legacy', 'pilot'),
                             self.external / surface / 'pilot')
        self.assertEqual(api.CODEX_PROFILES_PATH.read_bytes(), before)
        self.assertEqual(_safe_api_home(self.registry, self.profile), self.target)
        metadata = api.codex_profile_metadata(self.profile)
        self.assertEqual(metadata['desktopData'], str(self.external / 'desktop/pilot'))
        self.assertEqual(metadata['profileHome'], str(self.target))

    def test_unselected_profiles_and_account_homes_keep_legacy_routes(self):
        other = dict(self.profile, id='other', home='profiles/other')
        account = dict(self.profile, type='chatgpt', home='accounts/pilot')
        self.assertEqual(api.codex_profile_home(other), self.registry / 'profiles/other')
        self.assertEqual(api.codex_profile_home(account), self.registry / 'accounts/pilot')
        (self.registry / storage.STORAGE_FILE).write_text('broken', encoding='utf-8')
        self.assertEqual(api.codex_profile_home(account), self.registry / 'accounts/pilot')
        self.assertTrue(api.is_safe_api_profile_home(account))

    def test_root_profile_can_split_out_and_routing_can_roll_back(self):
        root_profile = dict(self.profile, home='.')
        self.assertEqual(api.codex_profile_home(root_profile), self.target)
        self.configure(profiles=[])
        self.assertEqual(api.codex_profile_home(root_profile), self.registry)
        self.assertEqual(api.codex_profile_home(self.profile), self.registry / 'profiles/pilot')

    def test_root_data_only_mode_keeps_control_files_and_routes_application_data(self):
        self.configure(keepRootHome=True)
        root_profile = dict(self.profile, home='.')
        config = self.registry / 'config.toml'
        config.write_bytes(b'model_provider = "existing-api"\n')
        before = config.read_bytes()
        self.assertEqual(api.codex_profile_home(root_profile), self.registry)
        self.assertTrue(api.is_safe_api_profile_home(root_profile))
        self.assertEqual(_safe_api_home(self.registry, root_profile), self.registry)
        metadata = api.codex_profile_metadata(root_profile)
        self.assertEqual(metadata['profileHome'], str(self.registry))
        self.assertEqual(metadata['desktopData'], str(self.external / 'desktop/pilot'))
        self.assertEqual(storage.surface_home(self.registry, root_profile, 'vscode',
                                              self.root / 'legacy', 'pilot'), self.external / 'vscode/pilot')
        self.assertEqual(api.codex_profile_home(self.profile), self.target)
        self.assertEqual(config.read_bytes(), before)

    def test_root_data_only_mode_requires_real_external_data_and_valid_api_setting(self):
        root_profile = dict(self.profile, home='.')
        for value in ['true', 1, [], None]:
            self.configure(keepRootHome=value)
            self.assertFalse(api.is_safe_api_profile_home(root_profile))
        self.configure(keepRootHome=True)
        with patch.object(Path, 'is_dir', return_value=False):
            self.assertFalse(api.is_safe_api_profile_home(root_profile))
        account, _ = self.account()
        settings = self.registry / storage.ACCOUNT_STORAGE_FILE
        data = json.loads(settings.read_text())
        data['keepRootHome'] = True
        settings.write_text(json.dumps(data))
        self.assertFalse(api.is_safe_api_profile_home(account))

    def test_unsafe_ids_and_original_homes_are_not_whitelisted_by_opt_in(self):
        for bad in ['../.codex', str(self.root / '.codex'), 'accounts/pilot', 'profiles/other']:
            with self.subTest(home=bad):
                self.assertFalse(api.is_safe_api_profile_home(dict(self.profile, home=bad)))
        self.configure(profiles=['../escape'])
        self.assertFalse(api.is_safe_api_profile_home(dict(self.profile, id='../escape')))

    def test_protected_or_missing_roots_fail_closed(self):
        for name in ['.codex', '.claude', '.apiclaude', '.apiagent-secrets', '.apicodex-desktop']:
            forbidden = self.root / name
            forbidden.mkdir(exist_ok=True)
            self.configure(root=str(forbidden))
            with self.subTest(root=name):
                self.assertFalse(api.is_safe_api_profile_home(self.profile))
        for root in [self.registry, self.root, self.root / 'offline', Path('relative')]:
            self.configure(root=str(root))
            self.assertFalse(api.is_safe_api_profile_home(self.profile))
        self.configure()
        self.target.rename(self.target.with_name('retained'))
        self.assertFalse(api.is_safe_api_profile_home(self.profile))

    def test_corrupt_settings_do_not_fall_back_to_old_home(self):
        (self.registry / storage.STORAGE_FILE).write_text('{broken', encoding='utf-8')
        with self.assertRaises(ValueError):
            api.codex_profile_home(self.profile)
        self.assertFalse(api.is_safe_api_profile_home(self.profile))

    @unittest.skipUnless(os.name == 'nt', 'Windows junction validation')
    def test_legacy_compatibility_junction_is_allowed_but_external_redirection_is_rejected(self):
        legacy = self.registry / 'profiles' / 'pilot'
        legacy.parent.mkdir()
        # Use literal quoting for PowerShell's native -Command argument parsing.
        def junction(link, target):
            quote = lambda p: "'" + str(p).replace("'", "''") + "'"
            subprocess.run(['pwsh', '-NoProfile', '-Command',
                            f'New-Item -ItemType Junction -Path {quote(link)} -Target {quote(target)} | Out-Null'],
                           check=True, capture_output=True)
        junction(legacy, self.target)
        self.assertTrue(api.is_safe_api_profile_home(self.profile))
        self.assertEqual(_safe_api_home(self.registry, self.profile), self.target)
        moved = self.target.with_name('retained')
        self.target.rename(moved)
        junction(self.target, moved)
        self.assertFalse(api.is_safe_api_profile_home(self.profile))

    def test_cli_desktop_vscode_and_bridge_resolve_the_same_home(self):
        with ExitStack() as stack:
            for name in ['auto_refresh_codex_models', 'sync_codex_shared_mcp',
                         'add_current_project_trust', 'update_codex_last_used',
                         'repair_codex_home_images', 'label_codex_desktop_window']:
                stack.enter_context(patch.object(api, name))
            stack.enter_context(patch.object(api, 'load_codex_profiles', return_value=[self.profile]))
            stack.enter_context(patch.object(api, 'get_codex_secret', return_value='synthetic-key'))
            stack.enter_context(patch.object(api, 'resolve_codex_api_key', return_value='synthetic-key'))
            stack.enter_context(patch.object(api, 'prepare_codex_vision_runtime', return_value=True))
            stack.enter_context(patch.object(api, 'find_codex_cli_executable', return_value='codex'))
            stack.enter_context(patch.object(api, 'find_codex_desktop_executable', return_value=Path('ChatGPT.exe')))
            stack.enter_context(patch.object(api, 'desktop_environment', return_value={}))
            stack.enter_context(patch.object(api, 'exec_environment', return_value=('codex', {})))
            auth = stack.enter_context(patch.object(api, 'ensure_codex_keyring_auth', return_value=True))
            run = stack.enter_context(patch.object(api, 'run_command', return_value=0))
            start = stack.enter_context(patch.object(api, 'start_detached_process', return_value=0))
            stack.enter_context(patch.dict(os.environ, {'APICODEX_DREAM_SKIN_SCRIPT': ''}))
            stack.enter_context(redirect_stdout(io.StringIO()))
            self.assertEqual(api.codex_main(['--api-profile', 'pilot', 'exec', 'test']), 0)
            self.assertEqual(run.call_args.kwargs['env']['CODEX_HOME'], str(self.target))
            self.assertEqual(api.launch_codex_vscode([self.profile], self.profile), 0)
            self.assertEqual(run.call_args.kwargs['env']['CODEX_HOME'], str(self.target))
            self.assertIn(str(self.external / 'vscode/pilot'), run.call_args.args[1])
            if os.name == 'nt':
                self.assertEqual(api.launch_codex_desktop([self.profile], self.profile), 0)
                self.assertEqual(auth.call_args.args[0], self.target)
                self.assertEqual(start.call_args.kwargs['env']['CODEX_HOME'], str(self.target))
                self.assertIn(f'--user-data-dir={self.external / "desktop/pilot"}', start.call_args.args[1])
            # Claude bridge's profile resolution shares the same API router.
            result = api.resolve_claude_desktop_bridge({'nodes': {'bridge': {
                'type': 'codex_bridge', 'gateway': 'cpa', 'codex_profile': 'pilot',
                'model': 'test-model', 'cpa_executable': 'cpa.exe',
            }}}, 'bridge')
            self.assertIsNotNone(result)
            self.assertEqual(api.codex_profile_home(result[1]), self.target)
