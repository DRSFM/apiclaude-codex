from __future__ import annotations

import io
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import apiagent
import codex_request_counter as counter


A = "11111111-1111-1111-1111-111111111111"
B = "22222222-2222-2222-2222-222222222222"


class CounterTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.home = Path(self.temporary.name).resolve()
        counter.private_json(self.home / "request-counter/settings.json", {
            "threshold": 3, "limit": 100, "python": sys.executable,
        })
        self.counter = counter.Counter(self.home)
        self.addCleanup(self.counter.close)

    def event(self, **kwargs):
        return {"session_id": A, "thread_id": A, "request_id": "request-1",
                "attempt_number": 1, "kind": "sampling", "hook_event_name": "PreModelRequest",
                "turn_id": "turn-1", "cwd": str(self.home), **kwargs}

    def transcript(self, rows):
        path = self.home / "sessions/2026/11/21" / ("rollout-" + A + ".jsonl")
        path.parent.mkdir(parents=True)
        path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        return path

    def test_counts_model_sampling_compaction_and_retry_not_hook_duplicates(self):
        self.assertEqual(self.counter.observe(self.event()), (1, False))
        self.assertEqual(self.counter.observe(self.event()), (1, False))
        self.assertEqual(self.counter.observe(self.event(attempt_number=2)), (2, False))
        self.assertEqual(self.counter.observe(self.event(
            request_id="compact-1", kind="background_compaction")), (3, False))

    def test_shared_session_subthread_counts_without_duplicating_parent(self):
        self.counter.observe(self.event(thread_id=B))
        self.assertEqual(self.counter.count(A), (1, False))
        self.assertEqual(self.counter.count(B), (0, False))

    def test_history_seed_deduplicates_token_snapshots_and_marks_estimate(self):
        def row(total):
            return {"type": "event_msg", "payload": {"type": "token_count", "info": {
                "total_token_usage": {"total_tokens": total}}}}
        path = self.transcript([row(10), row(10), row(40)])
        original = path.read_bytes()
        self.assertEqual(self.counter.count(A), (2, True))
        self.assertEqual(self.counter.observe(self.event()), (3, True))
        self.assertEqual(path.read_bytes(), original)

    def test_state_survives_process_reopen(self):
        self.counter.observe(self.event())
        other = counter.Counter(self.home)
        try:
            self.assertEqual(other.count(A), (1, False))
        finally:
            other.close()

    def test_render_uses_displayed_thread_and_does_not_start_work(self):
        self.counter.observe(self.event())
        with patch.object(counter.subprocess, "Popen") as launch:
            text_a = json.dumps(counter.render(self.counter, {"thread": {"id": A}}), ensure_ascii=False)
            text_b = json.dumps(counter.render(self.counter, {"thread": {"id": B}}), ensure_ascii=False)
        self.assertIn("1/100", text_a)
        self.assertIn("0/100", text_b)
        launch.assert_not_called()

    def test_handoff_claim_is_durable_and_starts_only_one_worker(self):
        with patch.object(counter.subprocess, "Popen") as launch:
            self.assertTrue(self.counter.schedule(self.event()))
            self.assertFalse(self.counter.schedule(self.event()))
        self.assertEqual(launch.call_count, 1)
        self.assertTrue(launch.call_args.kwargs["start_new_session"])
        self.assertEqual(launch.call_args.kwargs["stdin"], subprocess.DEVNULL)
        self.assertEqual(self.counter.handoff(A)["phase"], "pending")

    def test_footer_keeps_selected_model_reasoning_directory_name_and_token_totals(self):
        state = {"config": {"statusline_items": ["model-with-reasoning", "current-dir",
            "thread-name", "total-input-tokens", "total-output-tokens"]}, "thread": {
                "id": A, "name": "Existing task", "workspace": {"cwd": "/tmp/example"},
                "model": {"display_name": "GPT-6.1-Sol", "reasoning_level": "max"},
                "usage": {"total": {"total_input_tokens": 123456, "output_tokens": 7890},
                          "context": {"used_percentage": 20}}}}
        tree = counter.render(self.counter, state)
        labels = [item["children"][0] for item in tree["children"]]
        self.assertEqual(labels[:5], ["GPT-6.1-Sol max", "/tmp/example", "Existing task",
                                    "输入 123,456", "输出 7,890"])
        self.assertIn("请求 0/100", labels[5])
        self.assertEqual(len(labels), 6)

    def test_footer_obeys_item_selection_order_and_preserves_zero_token_values(self):
        state = {"config": {"statusline_items": ["total-output-tokens", "reasoning", "model"]},
                 "thread": {"id": A, "model": {"display_name": "GPT", "reasoning_level": "max"},
                            "usage": {"total": {"output_tokens": 0}}}}
        tree = counter.render(self.counter, state)
        self.assertEqual([item["children"][0] for item in tree["children"]][:3], ["输出 0", "max", "GPT"])

    def test_empty_native_item_selection_keeps_only_counter(self):
        tree = counter.render(self.counter, {"config": {"statusline_items": []}, "thread": {
            "id": A, "model": {"display_name": "not selected"}}})
        self.assertEqual(len(tree["children"]), 1)
        self.assertIn("请求 0/100", tree["children"][0]["children"][0])

    def test_missing_snapshot_fields_are_omitted_without_losing_available_items(self):
        items = counter.configured_status_items({"config": {"statusline_items": [
            "thread-name", "model-with-reasoning", "total-output-tokens"]},
            "thread": {"model": {"display_name": "GPT"}}})
        self.assertEqual([item["children"][0] for item in items], ["GPT"])

    def test_brief_preserves_visible_context_excludes_hidden_and_tool_payloads(self):
        def msg(role, text):
            return {"type": "response_item", "payload": {"type": "message", "role": role,
                "content": [{"type": "input_text" if role == "user" else "output_text", "text": text}]}}
        self.transcript([msg("user", "Finish the existing task"), msg("assistant", "Changed a.py"),
                         msg("developer", "EXCLUDED-DEVELOPER"),
                         {"type": "response_item", "payload": {"type": "reasoning", "text": "EXCLUDED-REASONING"}},
                         {"type": "response_item", "payload": {"type": "function_call_output", "output": "EXCLUDED-TOOL"}}])
        path = counter.continuation_brief(self.counter,
            {"source": A, "session": A, "completed": False}, {"cwd": str(self.home)})
        text = path.read_text(encoding="utf-8")
        self.assertIn("Finish the existing task", text)
        self.assertIn("Changed a.py", text)
        self.assertNotIn("EXCLUDED", text)
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_worker_interrupts_before_start_and_records_native_target(self):
        with patch.object(counter.subprocess, "Popen"):
            self.counter.schedule(self.event())
        calls = []
        class Client:
            def __init__(self, home):
                pass
            def call(self, method, params):
                calls.append((method, params))
                if method == "thread/read":
                    return {"thread": {"id": A, "cwd": str(self.home), "name": "Original",
                                       "status": {"type": "idle"}}}
                if method == "mcpServer/tool/call":
                    return {"content": [{"type": "text", "text": json.dumps({"threadId": B})}]}
                return {}
            def close(self):
                pass
        Client.home = self.home
        with patch.object(counter, "DaemonClient", Client):
            counter.run_worker(self.home, A)
        self.assertEqual([m for m, _ in calls], ["thread/read", "turn/interrupt", "mcpServer/tool/call"])
        params = calls[-1][1]
        self.assertEqual(params["tool"], "create_thread")
        self.assertNotIn("model", params["arguments"])
        self.assertLessEqual(len(params["arguments"]["prompt"].encode()), 1000)
        self.assertEqual(self.counter.handoff(A)["target"], B)
        self.assertEqual(self.counter.handoff(A)["phase"], "done")

    def test_uncertain_native_creation_is_not_retried(self):
        with patch.object(counter.subprocess, "Popen"):
            self.counter.schedule(self.event(hook_event_name="Stop"))
        class Client:
            def __init__(self, home):
                pass
            def call(self, method, params):
                if method == "thread/read":
                    return {"thread": {"status": {"type": "idle"}}}
                raise TimeoutError("Lost reply")
            def close(self):
                pass
        with patch.object(counter, "DaemonClient", Client):
            counter.run_worker(self.home, A)
        self.assertEqual(self.counter.handoff(A)["phase"], "uncertain")
        with patch.object(counter.subprocess, "Popen") as launch:
            self.assertFalse(self.counter.schedule(self.event()))
        launch.assert_not_called()

    def test_dry_run_does_not_modify_config_or_create_backups(self):
        config = self.home / "config.toml"
        config.write_text('# keep\nmodel = "test"\n', encoding="utf-8")
        result = counter.install(self.home, apiagent, dry_run=True)
        self.assertTrue(result["dry_run"])
        self.assertEqual(config.read_text(), '# keep\nmodel = "test"\n')
        self.assertFalse((self.home / "hooks.json").exists())
        self.assertFalse((self.home / "request-counter/backups").exists())

    def test_failed_install_restores_original_files(self):
        config = self.home / "config.toml"
        config.write_text('model = "original"\n', encoding="utf-8")
        original_settings = (self.home / "request-counter/settings.json").read_bytes()
        with patch("codex_app_server.CodexAppServer", side_effect=RuntimeError("Unsupported runtime")):
            with self.assertRaises(RuntimeError):
                counter.install(self.home, apiagent)
        self.assertEqual(config.read_text(), 'model = "original"\n')
        self.assertFalse((self.home / "hooks.json").exists())
        self.assertEqual((self.home / "request-counter/settings.json").read_bytes(), original_settings)

    def test_install_preserves_other_hooks_is_idempotent_and_disable_is_local(self):
        (self.home / "config.toml").write_text(
            'model = "original"\n[features]\napps = false\n[mcp_servers.other]\ncommand = "keep"\n', encoding="utf-8")
        other = {"type": "command", "command": "echo existing"}
        counter.private_json(self.home / "hooks.json", {"description": "keep", "hooks": {
            "Stop": [{"hooks": [other]}]}})
        home = self.home
        class Inventory:
            def __init__(self, *args, **kwargs):
                pass
            def __enter__(self):
                return self
            def __exit__(self, *args):
                pass
            def request(self, method, params):
                hooks = json.loads((home / "hooks.json").read_text())["hooks"]
                return {"data": [{"hooks": [
                    {"key": name + ":" + str(i), "currentHash": "sha256:test", "command": h["command"]}
                    for name, groups in hooks.items() for i, group in enumerate(groups)
                    for h in group["hooks"] if counter.owned_hook(h)]}]}
        with patch("codex_app_server.CodexAppServer", Inventory):
            counter.install(home, apiagent)
            config_once = (home / "config.toml").read_bytes()
            counter.install(home, apiagent)
        self.assertEqual((home / "config.toml").read_bytes(), config_once)
        hooks = json.loads((home / "hooks.json").read_text())
        self.assertEqual(hooks["hooks"]["Stop"][0]["hooks"], [other])
        self.assertEqual(len(hooks["hooks"]["Stop"]), 2)
        counter.install(home, apiagent, disable=True)
        hooks = json.loads((home / "hooks.json").read_text())
        self.assertEqual(hooks["description"], "keep")
        self.assertEqual(hooks["hooks"]["Stop"], [{"hooks": [other]}])
        config = (home / "config.toml").read_text()
        self.assertIn('[mcp_servers.other]\ncommand = "keep"', config)
        self.assertNotIn('[mcp_servers.request_counter]', config)
        self.assertFalse(json.loads((home / "request-counter/settings.json").read_text())["enabled"])

    def test_completed_handoff_interrupts_reopened_source_without_another_copy(self):
        self.counter.observe(self.event())
        self.counter.observe(self.event(request_id="request-2"))
        self.counter.observe(self.event(request_id="request-3"))
        with patch.object(counter.subprocess, "Popen"):
            self.counter.schedule(self.event())
        self.counter.phase(A, "done", target=B)
        with patch.object(counter, "DaemonClient") as client:
            counter.run_hook(self.home, self.event(turn_id="new-turn", request_id="must-not-send"))
        client.return_value.call.assert_called_once_with("turn/interrupt", {"threadId": A, "turnId": "new-turn"})
        self.assertEqual(self.counter.count(A)[0], 3)

    def test_latest_user_task_survives_long_assistant_history_and_continuation_chain(self):
        rows = [{"type": "response_item", "payload": {"type": "function_call_output",
            "namespace": "codex_tui", "name": "create_thread", "output":
            "<codex_delegation>\n  <source_thread_id>original</source_thread_id>\n  <input>接续 /tmp/previous-brief.md</input>\n</codex_delegation>"}}]
        rows += [{"type": "response_item", "payload": {"type": "message", "role": "assistant",
            "content": [{"type": "output_text", "text": f"Progress {i}"}]}} for i in range(20)]
        self.transcript(rows)
        path = counter.continuation_brief(self.counter,
            {"source": A, "session": A, "completed": False}, {})
        text = path.read_text()
        self.assertIn("/tmp/previous-brief.md", text)
        self.assertIn("Progress 19", text)

    def test_stdio_mcp_contract(self):
        requests = [
            {"id": 1, "method": "initialize", "params": {}},
            {"method": "notifications/initialized"},
            {"id": 2, "method": "tools/list"},
            {"id": 3, "method": "resources/read", "params": {"uri": counter.URI,
                "_meta": {"com.openai/codex-statusline-state": {"thread": {"id": A}}}}},
        ]
        result = subprocess.run([sys.executable, counter.__file__, "serve", "--home", str(self.home)],
            input="\n".join(json.dumps(r) for r in requests) + "\n", capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)
        replies = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual([r["id"] for r in replies], [1, 2, 3])
        tool = replies[1]["result"]["tools"][0]
        self.assertEqual(tool["_meta"]["openai/ui"]["entrypoints"][0]["resourceUri"], counter.URI)
        contents = replies[2]["result"]["contents"]
        self.assertEqual(len(contents), 1)
        self.assertEqual(contents[0]["mimeType"], "application/json")
        self.assertIn("0/100", contents[0]["text"])


if __name__ == "__main__":
    unittest.main()
