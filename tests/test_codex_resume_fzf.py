from contextlib import nullcontext, redirect_stdout
from datetime import datetime
from io import StringIO
import os
from pathlib import Path
import runpy
import shlex
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import Mock, call, patch


PICKER = runpy.run_path(str(Path(__file__).resolve().parents[1] / "config/shell/codex-resume-fzf"))


class CodexPickerTests(unittest.TestCase):
    def test_app_server_cleanup_after_a_failed_flush(self):
        stub = subprocess.Popen(
            [sys.executable, "-c", """
import json
import sys

request = json.loads(sys.stdin.readline())
print(json.dumps({"id": request["id"], "result": {}}), flush=True)
sys.stdin.read()
"""],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8",
        )
        with stub, patch.object(subprocess, "Popen", return_value=stub):
            with PICKER["app_server"]() as (server, request):
                server.terminate()
                server.wait(timeout=5)
                with self.assertRaisesRegex(ConnectionError, "closed its input during thread/list"):
                    request("thread/list", {})

    def test_last_message_ignores_tool_turns_and_progress(self):
        request = Mock(side_effect=[
            {"data": [{"items": [{"type": "commandExecution", "completedAtMs": 9000}]}], "nextCursor": "older"},
            {"data": [{"status": "completed", "items": [
                {"type": "userMessage", "startedAtMs": 1000},
                {"type": "agentMessage", "phase": "final_answer", "completedAtMs": 8800},
                {"type": "agentMessage", "phase": "commentary", "completedAtMs": 8900},
            ]}]},
        ])
        self.assertEqual(PICKER["latest_message_time"](request, "session"), 8.8)
        self.assertEqual(request.call_args.args[1]["cursor"], "older")

        request = Mock(return_value={"data": [{"status": "inProgress", "items": [
            {"type": "userMessage", "startedAtMs": 10000},
            {"type": "agentMessage", "phase": "final_answer", "startedAtMs": 11000},
        ]}]})
        self.assertEqual(PICKER["latest_message_time"](request, "session"), 10)

        request = Mock(return_value={"data": [{"items": [{"type": "userMessage"}]}]})
        self.assertIsNone(PICKER["latest_message_time"](request, "session"))
        self.assertEqual(PICKER["message_order"]({"updatedAt": 12}, {"latest": None}), 12)

    def test_history_cache_reuses_unchanged_records_and_checks_rollout(self):
        with TemporaryDirectory() as scratch, patch.dict(os.environ, {"XDG_CACHE_HOME": scratch}):
            rollout = Path(scratch) / "rollout.jsonl"
            rollout.write_text("first", encoding="utf-8")
            cache = PICKER["HistoryCache"]()
            thread = {"id": "chat", "updatedAt": 1, "path": str(rollout)}
            history = {"latest": 2, "opening": [["You", "first"]]}
            revision = cache.revision(thread)
            cache.write(thread, revision, 3, history)
            self.assertEqual(cache.read(thread, revision), history)
            self.assertEqual(cache.path(thread).stat().st_mode & 0o777, 0o600)
            rollout.write_text("second message", encoding="utf-8")
            self.assertEqual(cache.read(thread, cache.revision(thread)), {})

    def test_crl_prefers_this_panes_last_reconnect_over_newer_messages(self):
        old = "01234567-1234-1234-1234-012345678901"
        selected = "01234567-1234-1234-1234-012345678902"
        output = (f"To reconnect, run:\n  codex resume {old}\n"
                  f"Disconnected. No turn is running.\nTo reconnect, run:\n  codex resume {selected}\n"
                  f"❯ codex resume {old}\n")
        latest = PICKER["latest_in_folder"]
        chats = {key: ({"id": key, "cwd": str(Path.cwd())}, False) for key in (old, selected)}
        with patch.dict(os.environ, {"HERDR_PANE_ID": "w29:p1", "HERDR_SOCKET_PATH": "/tmp/test.sock"}), \
                patch.object(subprocess, "check_output", return_value=output) as read, \
                patch.dict(latest.__globals__, {"load_chats": Mock(return_value=chats)}):
            self.assertEqual(latest(None, [Path.cwd()]), selected)
            self.assertEqual(read.call_args.args[0][:4], ["herdr", "pane", "read", "w29:p1"])
            read.return_value = f"❯ codex resume {old}\n"
            self.assertIsNone(PICKER["pane_reconnect_id"]())
            read.side_effect = subprocess.TimeoutExpired("herdr", 0.5)
            self.assertIsNone(PICKER["pane_reconnect_id"]())

    def test_crl_prefers_message_recency_in_the_exact_directory(self):
        main = PICKER["main"]
        with TemporaryDirectory() as scratch, patch.dict(os.environ, {"XDG_CACHE_HOME": scratch}):
            cwd = Path(scratch) / "repo"
            cwd.mkdir()
            alias = Path(scratch) / "repo-alias"
            alias.symlink_to(cwd)
            threads = {
                key: ({"id": key, "updatedAt": updated, "cwd": str(folder)}, False)
                for key, folder, updated in [
                    ("reopened", cwd, 10),
                    ("recent", alias, 7),
                    ("nested", cwd / "src", 11),
                ]
            }
            load = Mock(return_value=threads)
            latest = Mock(side_effect=[4, 7])
            app_server = Mock(return_value=nullcontext((None, None)))
            with patch.dict(main.__globals__, {"app_server": app_server, "load_chats": load,
                                               "pane_reconnect_id": lambda: "nested",
                                               "latest_message_time": latest}), \
                    patch.object(Path, "cwd", return_value=cwd), \
                    patch.object(sys, "argv", ["picker", "--latest-in-cwd"]), \
                    patch.object(shutil, "which", return_value="/usr/bin/codex"), \
                    redirect_stdout(StringIO()) as selected:
                self.assertEqual(main(), 0)
            self.assertEqual(load.call_args_list, [
                call(None, False, useStateDbOnly=True),
                call(None, False, cwd=[str(cwd), str(alias)]),
            ])
            self.assertEqual(latest.call_count, 2)
            self.assertEqual(selected.getvalue(), "recent\n")

    def test_folder_lookup_keeps_unindexed_matches_and_checks_empty_folders(self):
        with TemporaryDirectory() as scratch:
            cwd = Path(scratch)
            other = cwd / "other"
            records = {
                key: ({"id": key, "cwd": str(folder)}, False)
                for key, folder in [("indexed", cwd), ("new", cwd), ("other", other)]
            }
            lookup = PICKER["folder_chats"]
            load = Mock(side_effect=[{"indexed": records["indexed"]}, {"new": records["new"]}, records])
            with patch.dict(lookup.__globals__, {"load_chats": load}):
                self.assertEqual(lookup(None, [cwd, other]), records)

    @unittest.skipUnless(shutil.which("fzf"), "fzf is required")
    def test_title_matches_rank_above_opening_message_matches(self):
        rows = [
            "body\tOther chat\t2026-11-30\tkolboo\t0",
            "long\tInstall latest kolboo version\t2026-10-11\trelease\t1",
            "title\tKolboo\t2026-11-29\tbug report\t2",
        ]
        with TemporaryDirectory() as scratch:
            index = Path(scratch) / "chats.tsv"
            index.write_text("\n".join(rows) + "\n", encoding="utf-8")
            binding = PICKER["ranked_filter_command"](shutil.which("fzf"), index)

            def search(query):
                output = subprocess.check_output(["sh", "-c", binding.replace("{q}", shlex.quote(query))], text=True)
                return [line.split("\t", 1)[0] for line in output.splitlines()]

            self.assertEqual(search("kolboo"), ["title", "long", "body"])
            self.assertEqual(search("kolboo report"), ["title"])
            self.assertEqual(search(""), ["body", "long", "title"])
            self.assertEqual(search("zzzz"), [])

    def test_only_first_three_user_messages_are_searchable(self):
        def user(text):
            return {"type": "userMessage", "content": [{"type": "text", "text": text}]}

        def reply(text, phase="final_answer"):
            return {"type": "agentMessage", "text": text, "phase": phase}

        request = Mock(side_effect=[
            {
                "data": [
                    {"items": [{"type": "commandExecution"}]},
                    {"items": [user("first"), reply("progress", "commentary"), reply("answer one")]},
                    {"items": [user("second"), reply("answer two")]},
                ],
                "nextCursor": "next-page",
            },
            {"data": [{"items": [user("third\nline"), reply("answer three"), user("fourth")]}]},
        ])
        messages = PICKER["opening_messages"](request, "session")
        self.assertEqual(request.call_args.args[1]["cursor"], "next-page")

        thread = {"id": "session", "name": "Chat title", "updatedAt": 1800000000, "cwd": "/project"}
        with TemporaryDirectory() as scratch:
            directory = Path(scratch)
            history = {"opening": messages, "latest": 1790000000}
            row, folder, activity_date = PICKER["write_entry"](directory, 0, thread, True, history)
            preview = (directory / "0").read_text(encoding="utf-8")

        _, title, date_label, search, _ = row.rstrip("\n").split("\t")
        self.assertEqual(title, "Chat title")
        self.assertEqual(folder, "/project")
        self.assertEqual(date_label, f"{activity_date}  [archived]")
        self.assertEqual(activity_date, datetime.fromtimestamp(history["latest"]).strftime("%Y-%m-%d"))
        self.assertEqual(search, "first second third line")
        self.assertIn("Codex\nanswer three", preview)
        self.assertIn("You\nthird\nline", preview)
        self.assertIn("/project", preview)
        self.assertNotIn("fourth", preview)
        self.assertNotIn("progress", preview)

    def test_current_directory_scope_can_toggle_without_clearing_query(self):
        picker = PICKER["pick_chat"]
        with TemporaryDirectory() as scratch:
            root = Path(scratch)
            (root / "other").mkdir()
            alias = root / "alias"
            alias.symlink_to(root / "other")
            threads = {
                "local": ({"id": "local", "name": "Here", "cwd": str(alias), "updatedAt": 1}, True),
                "remote": ({"id": "remote", "name": "Elsewhere", "cwd": scratch, "updatedAt": 2}, False),
            }
            cache = Mock()
            cache.read.return_value = {"opening": [], "latest": None}
            visible = []

            def run(options, **kwargs):
                socket_path = next(option.partition("=")[2] for option in options if option.startswith("--listen="))
                rows = Path(socket_path).with_name("chats.tsv").read_text().splitlines()
                visible.append([row.split("\t", 1)[0] for row in rows])
                self.assertIn("--query=example", options)
                self.assertIn("--expect=alt-c,alt-p,alt-d", options)
                if len(visible) < 3:
                    return subprocess.CompletedProcess(options, 0, "example\nalt-c\n")
                return subprocess.CompletedProcess(options, 130, "")

            with patch.object(Path, "cwd", return_value=root / "other"), patch.object(subprocess, "run", run):
                self.assertIsNone(picker(threads, "example", "fzf", cache, None, None, start_in_cwd=True))
            self.assertEqual(visible, [["local"], ["remote", "local"], ["local"]])

    def test_picker_loads_index_first_and_adds_unindexed_chats_in_background(self):
        main = PICKER["main"]
        with TemporaryDirectory() as folder:
            def chat(key, updated):
                return ({"id": key, "name": key, "cwd": folder, "updatedAt": updated}, False)

            indexed = chat("indexed", 1)
            unindexed = chat("unindexed", 2)
            first_results, refreshed = Event(), Event()
            visible = []
            cache = Mock()
            cache.read.return_value = {"opening": [], "latest": None}
            server = Mock()

            def load_chats(request, include_archived, **filters):
                if filters.get("useStateDbOnly"):
                    return {"indexed": indexed}
                if not first_results.wait(2):
                    raise RuntimeError("Picker did not show indexed results")
                return {"indexed": indexed, "unindexed": unindexed}

            def ids(socket_path):
                rows = Path(socket_path).with_name("chats.tsv").read_text().splitlines()
                return [row.split("\t", 1)[0] for row in rows]

            def run(options, **kwargs):
                socket_path = next(option.partition("=")[2] for option in options if option.startswith("--listen="))
                visible.append(ids(socket_path))
                first_results.set()
                self.assertTrue(refreshed.wait(2))
                return subprocess.CompletedProcess(options, 0, "\n\nunindexed\n")

            def reload(socket_path, command, header):
                visible.append(ids(socket_path))
                refreshed.set()

            with patch.dict(main.__globals__, {"HistoryCache": lambda: cache, "load_chats": load_chats,
                                               "app_server": lambda: nullcontext((server, None)),
                                               "reload_picker": reload}), \
                    patch.object(sys, "argv", ["picker", "--shell-selection"]), \
                    patch.object(shutil, "which", return_value="/usr/bin/fzf"), \
                    patch.object(subprocess, "run", run), redirect_stdout(StringIO()) as selected:
                self.assertEqual(main(), 0)
                self.assertEqual(selected.getvalue(), f"unindexed 0\n{folder}.")
            self.assertEqual(visible, [["indexed"], ["unindexed", "indexed"]])
