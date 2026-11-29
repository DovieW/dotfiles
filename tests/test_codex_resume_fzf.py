from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock


PICKER = runpy.run_path(str(Path(__file__).resolve().parents[1] / "config/shell/codex-resume-fzf"))


class CodexPickerTests(unittest.TestCase):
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
