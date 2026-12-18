"""Verify environment discovery and the chat-scoped Chrome lifecycle."""

import contextlib
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
import io
import json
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
        self.enterContext(patch.object(browser, "user_runtime", return_value=self.home))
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
                self.assertEqual("--isolated" in args, bool(daemons))
                self.assertIn("--chromeArg=--profile-directory=policy-checks", args)
                self.assertIn("--chromeArg=--force-prefers-no-reduced-motion", args)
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
            with self.assertRaisesRegex(browser.Error, "busy"):
                self.execute("start", env, *second)
            self.assertIn("busy", self.execute("status", env, *second))
            self.assertIn("(headless)", self.execute("start", env, *second, "--temporary", "--invisible"))
            self.assertIn("(headless)", self.execute("start", env, *second, "--invisible"))
            with self.assertRaisesRegex(browser.Error, "already running"):
                self.execute("start", env, *second)
            self.assertIn("Running sessions: 2", self.execute("show", env))
            with self.assertRaisesRegex(browser.Error, "do not pass a session ID"):
                self.execute("run", *second, env, "list_pages", "--session-id=abcd")
            self.execute("stop", env, *second)
            self.assertIn("Running sessions: 1", self.execute("show", env))
            self.assertEqual(sum(call.args[1] == "start" for call in cli.call_args_list), 2)

    def test_existing_temporary_session_is_never_replaced_and_failed_restart_preserves_profile(self):
        env = self.create(self.home, "Review", "Editing")
        args = env, "--chat-id", "original"
        with patch.object(browser, "devtools", return_value="daemon is not running"):
            self.execute("start", *args, "--temporary")
        with patch.object(browser, "devtools", return_value='daemon is running. args=["--no-headless"]') as cli:
            self.assertIn("Profile: temporary", self.execute("start", *args))
            self.assertEqual([call.args[1] for call in cli.call_args_list], ["status"])
        with patch.object(browser, "devtools", return_value="daemon is not running"):
            self.execute("stop", *args)
            self.execute("start", *args)
            self.execute("stop", *args)
        prefs = browser.persistent_root(env) / "review/Preferences"
        prefs.write_text('{"test":true}')
        with patch.object(browser, "devtools", side_effect=[
            "daemon is not running", browser.Error("launch failed"), "daemon is not running",
        ]):
            with self.assertRaisesRegex(browser.Error, "launch failed"):
                self.execute("start", env, "--chat-id", "fork")
        self.assertEqual(prefs.read_text(), '{"test":true}')
        self.assertIsNone(browser.profile_owner(self.db, env))

    def test_open_reuses_loopback_forward_and_stop_cleans_only_current_chat(self):
        env = self.create(self.home, "Local dev", "Read-only")
        first = (env, "--chat-id", "chat-first")
        second = (env, "--chat-id", "chat-second")
        masters = set()

        def ssh(control, *options):
            if options == ("-O", "check"):
                return (0, "") if control in masters else (1, "Connection refused")
            if options == ("-O", "exit"):
                masters.remove(control)
                control.unlink()
            else:
                self.assertIn("ExitOnForwardFailure=yes", options)
                self.assertRegex(options[options.index("-L") + 1], r"^127\.0\.0\.1:\d+:127\.0\.0\.1:5173$")
                control.touch()
                masters.add(control)
            return 0, ""

        with patch.object(browser, "ssh_forward", side_effect=ssh) as ssh_mock, \
                patch.object(browser, "devtools", return_value="daemon is not running") as cli:
            self.execute("start", *first)
            self.execute("start", *second, "--temporary")
            cli.return_value = 'daemon is running. args=["--no-headless"]'
            self.execute("open", *first, "https://example.com/", "--background")
            ssh_mock.assert_not_called()
            cli.assert_called_with(unittest.mock.ANY, "new_page", "https://example.com/", "--background", capture=True)
            with self.assertRaisesRegex(browser.Error, "requires a localhost"):
                self.execute("open", *first, "http://example.com:5173/", "--from", "dovw")
            url = "http://localhost:5173/app?view=demo#details"
            self.execute("open", *first, url, "--from", "dovw", "--background")
            opened = cli.call_args.args[2]
            self.assertRegex(opened, r"^http://localhost:\d+/app\?view=demo#details$")
            self.execute("open", *first, url, "--from", "dovw", "--background")
            self.assertEqual(cli.call_args.args[2], opened)
            self.execute("open", *second, url, "--from", "dovw", "--background")
            self.assertEqual(len(masters), 2)
            self.assertIn("(active)", self.execute("status", *first))
            cli.return_value = "daemon is not running"
            self.execute("stop", *first)
            self.assertEqual(len(masters), 1)
            self.assertIn("(active)", self.execute("status", *second))

    def test_failed_navigation_closes_a_new_forward(self):
        env = self.create(self.home, "Local dev", "Read-only")
        args = (env, "--chat-id", "chat-first")
        with patch.object(browser, "devtools", return_value="daemon is not running") as cli:
            self.execute("start", *args)
            cli.side_effect = ['daemon is running. args=["--no-headless"]',
                               subprocess.CalledProcessError(1, ["chrome-devtools"], output="private URL")]
            with patch.object(browser, "forwarded_port", return_value=(29421, True)), \
                    patch.object(browser, "close_forward") as close:
                with self.assertRaisesRegex(browser.Error, "Chrome could not open"):
                    self.execute("open", *args, "http://localhost:5173/", "--from", "dovw", "--background")
                self.assertTrue(close.call_args.args[0].name.endswith("-5173"))

    def test_foreground_open_reuses_sole_blank_tab_but_preserves_existing_pages(self):
        target = "https://example.com/"
        blank = '{"pages":[{"url":"about:blank","id":7}]}'
        with patch.object(browser, "devtools", side_effect=[
            blank, '{"message":"Successfully navigated to https://example.com/."}',
            '{"pages":[{"url":"https://example.org/","id":7}]}', None,
            blank, '{"message":"Unable to navigate in the selected page."}',
        ]) as cli:
            browser.open_tab("session", target, False)
            cli.assert_called_with(
                "session", "navigate_page", "7", "--url", target, "--output-format=json", capture=True,
            )
            browser.open_tab("session", target, False)
            cli.assert_called_with("session", "new_page", target, capture=True)
            with self.assertRaisesRegex(browser.Error, "could not navigate"):
                browser.open_tab("session", target, False)

    def test_bookmarks_seed_a_fresh_private_profile_and_survive_session_cleanup(self):
        env = self.create(self.home, "Repo browser", "Repo bookmarks")
        other = self.create(self.home, "Other browser", "Other bookmarks")
        url = "https://example.com/docs"
        self.execute("bookmarks", "add", env, url, "--title", "Docs")
        self.execute("bookmarks", "add", env, url, "--title", "Project docs")
        removed = "https://example.com/old"
        self.execute("bookmarks", "add", env, removed, "--title", "Old")
        self.execute("bookmarks", "remove", env, removed)
        with self.assertRaisesRegex(browser.Error, "stable HTTP"):
            self.execute("bookmarks", "add", env, "https://example.com/?token=sample", "--title", "Unsafe")
        self.assertEqual(self.execute("bookmarks", "list", other), "")
        args = env, "--chat-id", "chat-first"
        with patch.object(browser, "devtools", return_value="daemon is not running") as cli:
            self.execute("start", *args)
            launch = next(call.args for call in cli.call_args_list if call.args[1] == "start")
            directory = Path(next(arg.split("=", 1)[1] for arg in launch if arg.startswith("--userDataDir=")))
            bookmarks = json.loads((directory / "repo-browser/Bookmarks").read_text())
            entries = bookmarks["roots"]["bookmark_bar"]["children"]
            self.assertEqual([(entry["name"], entry["url"]) for entry in entries], [("Project docs", url)])
            self.execute("stop", *args)
            prefs = directory / "repo-browser/Preferences"
            prefs.write_text('{"test":true}')
            cli.reset_mock()
            self.execute("start", env, "--chat-id", "fork")
            launch = next(call.args for call in cli.call_args_list if call.args[1] == "start")
            self.assertIn(f"--userDataDir={directory}", launch)
            self.assertEqual(prefs.read_text(), '{"test":true}')
            self.assertEqual(directory.stat().st_mode & 0o777, 0o700)
            cli.reset_mock()
            self.execute("start", *args, "--temporary")
            launch = next(call.args for call in cli.call_args_list if call.args[1] == "start")
            temp = Path(next(arg.split("=", 1)[1] for arg in launch if arg.startswith("--userDataDir=")))
            self.assertTrue(temp.exists())
            self.execute("stop", *args)
            self.assertFalse(temp.exists())
            self.assertTrue(directory.exists())
            self.assertEqual(self.execute("bookmarks", "list", env), f"Project docs\t{url}\n")
