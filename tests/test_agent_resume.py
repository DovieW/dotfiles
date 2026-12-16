import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import unittest

PICKER = Path(__file__).resolve().parents[1] / "config/shell/agent-resume"


class Resume(unittest.TestCase):
    def test_strict_directory_and_explicit_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            cwd = home / "test folder"
            cwd.mkdir()
            for tool, db, schema in [
                ("copilot", ".copilot/session-store.db", "sessions(id,cwd,summary,updated_at)"),
                ("opencode", ".local/share/opencode/opencode.db",
                 "session(id,directory,title,time_updated,parent_id,time_archived)"),
                ("codex", ".codex/state_5.sqlite", "threads(id,cwd,title,updated_at,archived)")
            ]:
                path = home / db
                path.parent.mkdir(parents=True)
                with sqlite3.connect(path) as c:
                    c.execute("CREATE TABLE " + schema)
                    fields = schema.replace(")", "").split("(")[1].split(",")
                    for index, folder in enumerate([cwd, cwd, home]):
                        args = [str(index), str(folder), "test", index] + [
                            0 if name == "archived" else None for name in fields[4:]]
                        c.execute("INSERT INTO " + schema.split("(")[0] +
                                  " VALUES (" + ",".join("?" for _ in args) + ")", args)
                def run(*args):
                    return subprocess.run([PICKER,tool,*args], cwd=cwd,
                                          env={"HOME": tmp, "PATH": os.environ["PATH"]},
                                          capture_output=True, text=True)
                self.assertEqual(run("latest").stdout.splitlines(), ["1", str(cwd.resolve())])
                self.assertEqual(run("resume", "2").stdout.splitlines(), ["2", str(home.resolve())])
                self.assertNotEqual(run("resume", "missing").returncode, 0)
