"""Verify environment discovery and the chat-scoped Chrome lifecycle."""

import contextlib
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
import io
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
loader = SourceFileLoader("wsl_browser", str(ROOT / "scripts/wsl-browser"))
browser = module_from_spec(spec_from_loader(loader.name, loader))
loader.exec_module(browser)


class WslBrowserTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(browser.Path, "home", return_value=self.home))
        self.db = self.enterContext(contextlib.closing(browser.registry()))
        self.out = self.enterContext(contextlib.redirect_stdout(io.StringIO()))

    def execute(self, *args):
        self.out.seek(0)
        self.out.truncate()
        options = browser.parser().parse_args(args)
        handler = {"create": browser.create, "find": browser.find}.get(options.action, browser.operate)
        handler(self.db, options)
        return self.out.getvalue()

    def create(self, path, name, description):
        result = self.execute(
            "create", "--path", str(path), "--name", name, "--description", description,
            "--chat-id", "chat-first", "--chat-title", "Original Chat",
        )
        return result.split()[0]

    def test_scoped_discovery_matches_worktree_and_description_but_not_unrelated_folder(self):
        project = self.home / "project"
        project.mkdir()
        checkout = self.home / "worktree"
        outside = self.home / "outside"
        outside.mkdir()
        git = ["git", "-C", str(project)]
        subprocess.run([*git, "init", "-q"], check=True)
        subprocess.run(
            [*git, "-c", "user.name=Test", "-c", "user.email=test@example.com",
             "-c", "commit.gpgsign=false", "commit", "-q", "--allow-empty", "-m", "Init"],
            check=True,
        )
        subprocess.run([*git, "worktree", "add", "-q", "--detach", str(checkout)], check=True)
        env = self.create(project, "Policy checks", "Read-only admin verification")
        self.create(outside, "Unrelated checks", "Read-only admin verification")
        result = self.execute("find", "--path", str(checkout), "--query", "ADMIN policy")
        self.assertIn(env, result)
        self.assertIn("Original Chat (chat-first)", result)
        self.assertNotIn("Unrelated", self.execute("find", "--path", str(checkout)))
        with self.assertRaisesRegex(browser.Error, "already exists"):
            self.create(project, "POLICY CHECKS", "Duplicate")

    def test_chats_share_metadata_not_sessions_and_live_browser_is_not_replaced(self):
        env = self.create(self.home, "Policy checks", "Read-only")
        daemons = {}

        def devtools(session, command, *args, **kwargs):
            if command == "status":
                mode = daemons.get(session)
                return (f'daemon is running. args=["{mode}"]' if mode
                        else "chrome-devtools-mcp daemon is not running.")
            if command == "start":
                self.assertNotIn(session, daemons)
                self.assertIn("--isolated", args)
                self.assertIn("--chromeArg=--profile-directory=policy-checks", args)
                self.assertIn("--headless=false" if kwargs.get("visible") else "--headless=true", args)
                daemons[session] = "--no-headless" if kwargs.get("visible") else "--headless"
            elif command == "stop":
                del daemons[session]

        with patch.object(browser, "devtools", side_effect=devtools) as cli:
            first = ("start", env, "--chat-id", "chat-first")
            self.assertIn("(visible)", self.execute(*first))
            self.assertIn("(visible)", self.execute(*first))
            with self.assertRaisesRegex(browser.Error, "already running"):
                self.execute(*first, "--invisible")
            second = "--chat-id", "chat-second"
            with self.assertRaisesRegex(browser.Error, "no running session"):
                self.execute("run", *second, env, "list_pages")
            self.assertIn("(headless)", self.execute("start", env, *second, "--invisible"))
            self.assertIn("(headless)", self.execute("start", env, *second, "--invisible"))
            with self.assertRaisesRegex(browser.Error, "already running"):
                self.execute("start", env, *second)
            self.assertIn("Running sessions: 2", self.execute("show", env))
            with self.assertRaisesRegex(browser.Error, "do not pass a session ID"):
                self.execute("run", *second, env, "list_pages", "--session-id=abcd")
            self.execute("stop", env, *second)
            self.assertIn("Running sessions: 1", self.execute("show", env))
            self.assertEqual(sum(call.args[1] == "start" for call in cli.call_args_list), 2)
