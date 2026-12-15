from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import tempfile
from unittest import skipUnless
from unittest.mock import patch

import apiagent as api
import claude_api_keys as keys
from secure_store import SecureStore, SecureStoreError
from tests.support import KeychainIsolationMixin


class ClaudeApiKeysTests(KeychainIsolationMixin):
    def setUp(self):
        super().setUp()
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.store = SecureStore(self.root / 'secrets')
        for name, value in (
            ('HOME', self.root), ('SECRET_STORE', self.store),
            ('CODEX_HOME', self.root / '.codex-api'),
            ('CODEX_PROFILES_PATH', self.root / '.codex-api/profiles.json'),
            ('CLAUDE_CONFIG_PATH', self.root / 'claude.json'),
            ('CLAUDE_NODES_ROOT', self.root / '.apiclaude'),
            ('CLAUDE_DESKTOP_DATA_ROOT', self.root / 'desktop'),
            ('CLAUDE_VSCODE_DATA_ROOT', self.root / 'vscode'),
        ):
            p = patch.object(api, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.store.set('codex:first', 'synthetic-first-key')
        self.store.set('codex:second', 'synthetic-second-key')
        self.store.set('claude:anyrouter', 'synthetic-first-key')
        api.save_codex_profiles([{'id': 'anyrouter', 'name': 'anyrouter', 'home': '.',
                                 'baseUrl': 'https://example.test/v1', 'credentialId': 'codex:first',
                                 'apiKeys': [{'name': 'account-1', 'credentialId': 'codex:first'},
                                             {'name': 'account-2', 'credentialId': 'codex:second'}]}])
        self.node = {'base_url': 'https://example.test', 'credential_id': 'claude:anyrouter',
                     'isolation': 'isolated', 'home': 'nodes/anyrouter',
                     'proxy_enabled': False, 'proxy_url': api.DEFAULT_CLAUDE_PROXY_URL,
                     'desktop_models': ['claude-test'], 'custom_setting': 'keep'}
        api.save_claude_config({'nodes': {'anyrouter': self.node}, 'current': 'anyrouter', 'custom': 'keep'})
        self.home = api.claude_node_home('anyrouter', self.node)
        self.home.mkdir(parents=True)
        (self.home / 'chat.jsonl').write_bytes(b'existing Claude chat')
        self.desktop = api.CLAUDE_DESKTOP_DATA_ROOT / 'anyrouter'
        self.desktop.mkdir(parents=True)
        (self.desktop / 'sentinel').write_bytes(b'existing Desktop data')

    def current(self):
        return api._read_claude_config()['nodes']['anyrouter']

    def import_keys(self):
        with patch.object(api, 'getpass', side_effect=AssertionError('unexpected key prompt')), redirect_stdout(io.StringIO()):
            self.assertEqual(api.claude_main(['keys', 'import-codex', 'anyrouter', 'anyrouter']), 0)
        return self.current()

    def select_key(self, name):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(api.claude_main(['keys', 'use', 'anyrouter', name]), 0)
        return self.current()

    def test_import_into_an_existing_windows_registration_preserves_its_layout(self):
        config = api._read_claude_config()
        config['nodes']['anyrouter']['api_keys'] = [
            {'name': 'account-1', 'credential_id': 'claude:anyrouter'},
        ]
        api.write_json_atomic(api.CLAUDE_CONFIG_PATH, config)
        node = self.import_keys()
        self.assertNotIn('apiKeys', node)
        self.assertEqual([item['name'] for item in node['api_keys']], ['account-1', 'account-2'])
        self.assertEqual(node['api_keys'][0]['credential_id'], 'claude:anyrouter')
        with patch.object(keys.sys.stdin, 'isatty', return_value=True), patch('builtins.input', return_value='2'), patch.object(api, 'refresh_claude_shared', return_value=True), patch.object(api, 'run_command', return_value=0) as run, redirect_stdout(io.StringIO()):
            self.assertEqual(api.claude_main(['--api-profile', 'anyrouter']), 0)
        self.assertEqual(run.call_args.kwargs['env']['ANTHROPIC_AUTH_TOKEN'], 'synthetic-second-key')
        self.assertEqual(self.current()['credential_id'], node['api_keys'][1]['credential_id'])
        self.assertEqual(self.current()['api_keys'], node['api_keys'])

    def test_import_reuses_primary_and_copies_second_encrypted_without_touching_codex_or_history(self):
        codex_before = api.CODEX_PROFILES_PATH.read_bytes()
        primary_before = self.store._path('claude:anyrouter').read_bytes() if os.name == 'nt' else None
        node = self.import_keys()
        self.assertEqual([item['name'] for item in node['apiKeys']], ['account-1', 'account-2'])
        self.assertEqual(node['credential_id'], 'claude:anyrouter')
        self.assertEqual(node['apiKeys'][0]['credentialId'], 'claude:anyrouter')
        second = node['apiKeys'][1]['credentialId']
        self.assertNotEqual(second, 'codex:second')
        self.assertEqual(self.store.get(second), 'synthetic-second-key')
        self.assertEqual(api.CODEX_PROFILES_PATH.read_bytes(), codex_before)
        if primary_before is not None:
            self.assertEqual(self.store._path('claude:anyrouter').read_bytes(), primary_before)
        for key, value in self.node.items():
            self.assertEqual(node[key], value)
        self.assertEqual((self.home / 'chat.jsonl').read_bytes(), b'existing Claude chat')
        self.assertEqual((self.desktop / 'sentinel').read_bytes(), b'existing Desktop data')
        for path in self.root.rglob('*'):
            if path.is_file():
                self.assertNotIn(b'synthetic-first-key', path.read_bytes())
                self.assertNotIn(b'synthetic-second-key', path.read_bytes())

    def test_import_is_idempotent_and_list_dry_run_and_help_do_not_read_keys(self):
        self.import_keys()
        before = {p: p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        with redirect_stdout(io.StringIO()):
            keys.import_codex('anyrouter', 'anyrouter', api)
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob('*') if p.is_file()})
        output = io.StringIO()
        with patch.object(self.store, 'get', side_effect=AssertionError('credential read')), redirect_stdout(output):
            for args in (['list', 'anyrouter'], ['import-codex', 'anyrouter', 'anyrouter', '--dry-run'], ['--help']):
                self.assertEqual(keys.main(args, api), 0)
        self.assertIn('account-2', output.getvalue())
        self.assertNotIn('synthetic-', output.getvalue())
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob('*') if p.is_file()})

    def test_claude_and_codex_selections_and_credential_lifetimes_are_independent(self):
        self.import_keys()
        selected = self.select_key('account-2')
        self.assertEqual(api.get_claude_secret('anyrouter', selected), 'synthetic-second-key')
        self.assertEqual(json.loads(api.CODEX_PROFILES_PATH.read_text())['profiles'][0]['credentialId'], 'codex:first')
        self.store.clear('codex:second')
        self.assertEqual(api.get_claude_secret('anyrouter', self.current()), 'synthetic-second-key')
        self.select_key('account-1')
        self.assertEqual(api.get_claude_secret('anyrouter', self.current()), 'synthetic-first-key')

    def test_unmatched_previous_key_is_retained_and_stays_selected(self):
        self.store.set('claude:anyrouter', 'different-previous-key')
        node = self.import_keys()
        self.assertEqual([item['name'] for item in node['apiKeys']], ['account-1', 'account-2', 'previous-key'])
        self.assertEqual(api.get_claude_secret('anyrouter', node), 'different-previous-key')

    def test_existing_primary_that_matches_second_imported_key_stays_selected(self):
        self.store.set('claude:anyrouter', 'synthetic-second-key')
        node = self.import_keys()
        self.assertEqual(node['apiKeys'][1]['credentialId'], node['credential_id'])
        self.assertEqual(api.get_claude_secret('anyrouter', node), 'synthetic-second-key')

    def test_duplicate_values_under_different_names_get_distinct_claude_references(self):
        self.import_keys()
        self.store.set('codex:duplicate', 'synthetic-first-key')
        profile = keys.registry_profiles(api)[0]
        profile['apiKeys'] = [{'name': 'extra', 'credentialId': 'codex:first'},
                              {'name': 'account-1', 'credentialId': 'codex:duplicate'}]
        api.save_codex_profiles([profile])
        node = self.import_keys()
        self.assertEqual(len({item['credentialId'] for item in node['apiKeys']}), 3)
        self.assertEqual(node['credential_id'], 'claude:anyrouter')

    def test_conflicting_named_key_is_rejected_without_metadata_or_secret_writes(self):
        self.import_keys()
        self.store.set('codex:second', 'changed-source-key')
        before = api.CLAUDE_CONFIG_PATH.read_bytes()
        with patch.object(self.store, 'set') as save, redirect_stderr(io.StringIO()):
            self.assertEqual(keys.main(['import-codex', 'anyrouter', 'anyrouter'], api), 1)
        save.assert_not_called()
        self.assertEqual(api.CLAUDE_CONFIG_PATH.read_bytes(), before)

    def test_import_storage_failure_does_not_register_partial_keys_or_echo_exception(self):
        before = api.CLAUDE_CONFIG_PATH.read_bytes()
        output = io.StringIO()
        with patch.object(self.store, 'set', side_effect=SecureStoreError('sensitive-error-value')), redirect_stderr(output):
            self.assertEqual(keys.main(['import-codex', 'anyrouter', 'anyrouter'], api), 1)
        self.assertEqual(api.CLAUDE_CONFIG_PATH.read_bytes(), before)
        self.assertNotIn('sensitive-error-value', output.getvalue())

    def test_cli_picker_can_switch_both_ways_with_identical_claude_home(self):
        self.import_keys()
        homes = []
        for choice, expected in [('2', 'synthetic-second-key'), ('1', 'synthetic-first-key')]:
            with patch.object(keys.sys.stdin, 'isatty', return_value=True), patch('builtins.input', return_value=choice), patch.object(api, 'refresh_claude_shared', return_value=True), patch.object(api, 'run_command', return_value=0) as run, redirect_stdout(io.StringIO()):
                self.assertEqual(api.claude_main(['--api-profile', 'anyrouter', '--resume', 'existing-chat']), 0)
            env = run.call_args.kwargs['env']
            self.assertEqual(env['ANTHROPIC_AUTH_TOKEN'], expected)
            self.assertNotIn(expected, str(run.call_args.args))
            self.assertIn('existing-chat', run.call_args.args[1])
            homes.append(env['CLAUDE_CONFIG_DIR'])
        self.assertEqual(homes, [str(self.home), str(self.home)])
        self.assertEqual((self.home / 'chat.jsonl').read_bytes(), b'existing Claude chat')

    def test_cancel_or_missing_selected_key_does_not_start_cli_or_fall_back(self):
        self.import_keys()
        before = api.CLAUDE_CONFIG_PATH.read_bytes()
        with patch.object(keys.sys.stdin, 'isatty', return_value=True), patch('builtins.input', return_value='q'), patch.object(api, 'run_command') as run, redirect_stdout(io.StringIO()):
            self.assertEqual(api.claude_main(['--api-profile', 'anyrouter']), 1)
        run.assert_not_called()
        self.assertEqual(api.CLAUDE_CONFIG_PATH.read_bytes(), before)
        node = self.select_key('account-2')
        self.store.clear(node['credential_id'])
        with patch.object(keys.sys.stdin, 'isatty', return_value=False), patch.object(api, 'refresh_claude_shared', return_value=True), patch.object(api, 'run_command') as run, redirect_stderr(io.StringIO()):
            self.assertEqual(api.claude_main(['--api-profile', 'anyrouter']), 1)
        run.assert_not_called()
        self.assertEqual(api.get_claude_secret('anyrouter', self.node), 'synthetic-first-key')

    def test_noninteractive_and_version_keep_saved_selection_without_prompt(self):
        self.import_keys()
        self.select_key('account-2')
        for args, tty in [([], False), (['--version'], True)]:
            with patch.object(keys.sys.stdin, 'isatty', return_value=tty), patch('builtins.input', side_effect=AssertionError('unexpected prompt')), patch.object(api, 'refresh_claude_shared', return_value=True), patch.object(api, 'run_command', return_value=0) as run, redirect_stdout(io.StringIO()):
                self.assertEqual(api.claude_main(['--api-profile', 'anyrouter', *args]), 0)
            self.assertEqual(run.call_args.kwargs['env']['ANTHROPIC_AUTH_TOKEN'], 'synthetic-second-key')

    @skipUnless(os.name == 'nt', 'Claude Desktop is Windows-only')
    def test_desktop_selection_is_saved_before_worker_starts_and_data_path_stays_same(self):
        self.import_keys()
        directories = []
        for choice, expected in [('2', 'synthetic-second-key'), ('1', 'synthetic-first-key')]:
            def spawn(directory, name, *, port=None, key_reference=None):
                node = self.current()
                self.assertEqual(key_reference, node['credential_id'])
                self.assertEqual(api.get_claude_secret(name, node), expected)
                directories.append(directory)
                return 0
            with patch.object(keys.sys.stdin, 'isatty', return_value=True), patch('builtins.input', return_value=choice), patch.object(api, 'read_runtime_state', return_value=None), patch.object(api, 'find_claude_desktop_executable', return_value=self.root / 'Claude.exe'), patch.object(api, '_spawn_claude_desktop_worker', side_effect=spawn) as worker, redirect_stdout(io.StringIO()):
                self.assertEqual(api.claude_main(['--desktop', '--api-profile', 'anyrouter']), 0)
            self.assertNotIn(expected, str(worker.call_args))
        self.assertEqual(directories, [self.desktop, self.desktop])
        self.assertEqual((self.desktop / 'sentinel').read_bytes(), b'existing Desktop data')

    @skipUnless(os.name == 'nt', 'Claude Desktop is Windows-only')
    def test_running_desktop_does_not_prompt_or_change_saved_selection(self):
        self.import_keys()
        before = api.CLAUDE_CONFIG_PATH.read_bytes()
        with patch.object(api, 'read_runtime_state', return_value={'desktopPid': 123, 'port': 9999}), patch.object(api, 'runtime_is_active', return_value=True), patch('builtins.input', side_effect=AssertionError('unexpected prompt')), patch.object(api, '_spawn_claude_desktop_worker') as spawn, redirect_stdout(io.StringIO()):
            self.assertEqual(api.claude_main(['--desktop', '--api-profile', 'anyrouter']), 0)
        spawn.assert_not_called()
        self.assertEqual(api.CLAUDE_CONFIG_PATH.read_bytes(), before)

    def test_vscode_selects_named_key_without_changing_node_home(self):
        self.import_keys()
        with patch.object(keys.sys.stdin, 'isatty', return_value=True), patch('builtins.input', return_value='2'), patch.object(api, 'refresh_claude_shared', return_value=True), patch.object(api, 'run_command', return_value=0) as run, redirect_stdout(io.StringIO()):
            self.assertEqual(api.claude_main(['--vscode', '--api-profile', 'anyrouter']), 0)
        self.assertEqual(run.call_args.kwargs['env']['ANTHROPIC_AUTH_TOKEN'], 'synthetic-second-key')
        self.assertEqual(run.call_args.kwargs['env']['CLAUDE_CONFIG_DIR'], str(self.home))

    def test_add_keeps_concurrent_unrelated_settings_and_existing_key(self):
        def enter(prompt):
            config = api._read_claude_config()
            config['custom'] = 'concurrent-edit'
            api.write_json_atomic(api.CLAUDE_CONFIG_PATH, config)
            return 'new-synthetic-key'
        with patch.object(api, 'getpass', side_effect=enter), redirect_stdout(io.StringIO()):
            self.assertEqual(keys.main(['add', 'anyrouter', 'additional'], api), 0)
        config = api._read_claude_config()
        self.assertEqual(config['custom'], 'concurrent-edit')
        self.assertEqual(config['nodes']['anyrouter']['credential_id'], 'claude:anyrouter')
        self.assertEqual(self.store.get(config['nodes']['anyrouter']['apiKeys'][1]['credentialId']), 'new-synthetic-key')

    def test_updating_existing_node_changes_only_selected_key(self):
        self.import_keys()
        selected = self.select_key('account-2')['credential_id']
        with patch('builtins.input', side_effect=['y', 'https://example.test', '', '']), patch.object(api, 'getpass', return_value='replacement-key'), patch.object(api, 'refresh_claude_shared', return_value=True), redirect_stdout(io.StringIO()):
            self.assertEqual(api.add_claude_node(api.load_claude_config(), 'anyrouter'), 0)
        updated = self.current()
        self.assertNotEqual(updated['credential_id'], selected)
        self.assertEqual(updated['apiKeys'][1]['credentialId'], updated['credential_id'])
        self.assertEqual(self.store.get(updated['credential_id']), 'replacement-key')
        with self.assertRaises(KeyError):
            self.store.get(selected)
        self.assertEqual(self.store.get('claude:anyrouter'), 'synthetic-first-key')
        self.assertEqual(self.store.get('codex:second'), 'synthetic-second-key')
        self.assertEqual(len(self.current()['apiKeys']), 2)

    def test_unregister_only_clears_claude_owned_keys(self):
        node = self.import_keys()
        config = api.load_claude_config()
        config['nodes']['anyrouter']['isolation'] = 'shared'
        with patch('builtins.input', return_value='YES'), patch.object(self.store, 'clear') as clear, redirect_stdout(io.StringIO()):
            self.assertEqual(api.remove_claude_node(config, 'anyrouter'), 0)
        self.assertEqual({c.args[0] for c in clear.call_args_list}, {item['credentialId'] for item in node['apiKeys']})
        self.assertTrue(all(not c.args[0].startswith('codex:') for c in clear.call_args_list))
