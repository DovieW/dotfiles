from pathlib import Path
import runpy
import shlex
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock


PICKER = runpy.run_path(str(Path(__file__).resolve().parents[1] / "config/shell/codex-resume-fzf"))


class CodexPickerTests(unittest.TestCase):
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
            row, folder, activity_date = PICKER["write_entry"](directory, 0, thread, True, messages)
            preview = (directory / "0").read_text(encoding="utf-8")

        _, title, date_label, search, _ = row.rstrip("\n").split("\t")
        self.assertEqual(title, "Chat title")
        self.assertEqual(folder, "/project")
        self.assertEqual(date_label, f"{activity_date}  [archived]")
        self.assertEqual(search, "first second third line")
        self.assertIn("Codex\nanswer three", preview)
        self.assertIn("You\nthird\nline", preview)
        self.assertIn("/project", preview)
        self.assertNotIn("fourth", preview)
        self.assertNotIn("progress", preview)
