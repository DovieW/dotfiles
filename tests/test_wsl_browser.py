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
                self.assertEqual("--ignoreDefaultChromeArg=--enable-automation" in args, not daemons)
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
            with self.assertRaisesRegex(browser.Error, "Identify"):
                self.execute("start", env, *second)
            self.db.execute("INSERT INTO identities VALUES ('chat-second', 'Second')")
            self.db.commit()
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

    def test_password_offer_only_for_visible_persistent_profiles(self):
        env = self.create(self.home, "Login", "Prompt test")
        for flags in ([], ["--temporary"], ["--invisible"], ["--temporary", "--invisible"]):
            with self.subTest(flags=flags), patch.object(browser, "devtools", return_value="daemon is not running") as cli:
                self.execute("start", env, "--chat-id", "chat-first", *flags)
                args = next(c.args for c in cli.call_args_list if c.args[1] == "start")
                for option in ("--ignoreDefaultChromeArg=--enable-automation",
                               "--ignoreDefaultChromeArg=--password-store=basic",
                               "--ignoreDefaultChromeArg=--use-mock-keychain",
                               "--chromeArg=--password-store=gnome-libsecret"):
                    self.assertEqual(option in args, not flags)

    def test_existing_temporary_session_is_never_replaced_and_failed_restart_preserves_profile(self):
        env = self.create(self.home, "Review", "Editing")
        args = env, "--chat-id", "original"
        with patch.object(browser, "devtools", return_value="daemon is not running"):
            self.execute("start", *args, "--temporary", "--chat-title", "Original")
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
                self.execute("start", env, "--chat-id", "fork", "--chat-title", "Fork")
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
            self.execute("start", *second, "--temporary", "--chat-title", "Second")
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
            self.execute("start", env, "--chat-id", "fork", "--chat-title", "Fork")
            launch = next(call.args for call in cli.call_args_list if call.args[1] == "start")
            self.assertIn(f"--userDataDir={directory}", launch)
            self.assertEqual(prefs.read_text(), '{"test":true}')
            self.assertEqual(directory.stat().st_mode & 0o777, 0o700)
            cli.reset_mock()
            self.execute("start", *args, "--temporary", "--chat-title", "Original")
            launch = next(call.args for call in cli.call_args_list if call.args[1] == "start")
            temp = Path(next(arg.split("=", 1)[1] for arg in launch if arg.startswith("--userDataDir=")))
            self.assertTrue(temp.exists())
            self.execute("stop", *args)
            self.assertFalse(temp.exists())
            self.assertTrue(directory.exists())
            self.assertEqual(self.execute("bookmarks", "list", env), f"Project docs\t{url}\n")

    def test_join_requires_identity_and_explicit_choice_then_lists_participants(self):
        env = self.create(self.home, "Team", "review")
        first = ("--chat-id", "chat-first")
        fork = ("--chat-id", "child", "--chat-title", "Review fork")
        with patch.object(browser, "live_mode", return_value=None):
            with self.assertRaisesRegex(browser.Error, "Identify"):
                self.execute("start", env, "--chat-id", "child", "--join")
            with self.assertRaisesRegex(browser.Error, "No shareable"):
                self.execute("start", env, *fork, "--join")
        with self.db:
            self.db.execute("INSERT INTO sessions VALUES (?, 'chat-first', 'original')", (env,))
            self.db.execute("INSERT INTO participants VALUES ('original','original')")
            self.db.execute("INSERT INTO profile_owners VALUES (?, 'original')", (env,))
            self.db.execute("INSERT INTO owned_tabs VALUES ('original', 1, 'A')")
        def assign(db, env, session, daemon):
            self.assertEqual(daemon, "original")
            db.execute("INSERT INTO owned_tabs VALUES (?,2,'B')", (session,))
            return 2
        with patch.object(browser, "live_mode", side_effect=lambda sid: "visible" if sid == "original" else None), \
             patch.object(browser, "assign_tab", side_effect=assign) as new, \
             patch.object(browser, "pages", return_value=[{"id":1, "url":"about:blank"}, {"id":2,"url":"about:blank"}]), \
             patch.object(browser, "devtools", return_value="") as cli:
            with self.assertRaisesRegex(browser.Error, "busy"):
                self.execute("start", env, *fork)
            new.assert_not_called()
            text = self.execute("start", env, *fork, "--join")
            self.assertIn("Original Chat (chat-first)", text)
            self.assertIn("Review fork (child)", text)
            self.assertIn("yourself", text)
            self.execute("start", env, *fork, "--join")
            new.assert_called_once()
            roster = json.loads(self.execute("status", env, *first, "--json"))["participants"]
            self.assertEqual([r["chat"] for r in roster], ["chat-first", "child"])
            with self.assertRaisesRegex(browser.Error, "owned"):
                self.execute("run", "--chat-id", "child", env, "close_page", "1")
            self.execute("handoff", env, *first, "--page", "1", "--to", "child")
            self.assertEqual(json.loads(self.execute("tabs", env, *first)), [])
            self.execute("stop", env, *first)
            cli.assert_not_called()
            self.execute("stop", env, "--chat-id", "child")
            cli.assert_called_once_with("original", "stop")
            self.assertIsNone(browser.profile_owner(self.db, env))

    def test_workspace_templates_links_aliases_and_domains(self):
        env = self.create(self.home, "Testing", "review")
        config = self.home / ".config/dotfiles/browser.json"
        config.parent.mkdir(parents=True)
        config.write_text(json.dumps({"aliases":{"demo":{"environment":env,"domains":["example.org"]}}}))
        self.assertEqual(json.loads(self.execute("find", "--domain", "example.org", "--json"))[0]["id"], env)
        folder = Path(self.execute("workspace","demo").strip())
        self.assertTrue((folder / "scripts/summary.mjs").exists())
        (folder / "README.md").write_text("User notes")
        self.execute("workspace", env)
        self.assertEqual((folder / "README.md").read_text(), "User notes")
        other = self.create(self.home, "Other", "Separate")
        with self.assertRaisesRegex(browser.Error, "another environment"):
            self.execute("workspace", other, "--link", str(folder))
        existing = self.home / "research"
        existing.mkdir(mode=0o700)
        self.assertEqual(self.execute("workspace", other, "--link", str(existing)).strip(), str(existing))
        self.assertTrue((existing / "notes").is_dir())


class LiveBrowserTests(unittest.TestCase):
    @unittest.skipUnless(browser.os.environ.get("WSL_BROWSER_LIVE") == "1", "requires WSLg and Chrome")
    def test_visible_profile_shares_site_data_and_survives_first_participant_exit(self):
        import http.server
        import os
        import threading

        class Page(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.end_headers()
                self.wfile.write(b"<h1>Browser test</h1>")

            def log_message(self, *args):
                pass

        server = self.enterContext(http.server.HTTPServer(("127.0.0.1", 0), Page))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        url = f"http://127.0.0.1:{server.server_port}/"
        home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        packages = home / ".local/share/dotfiles"
        packages.mkdir(parents=True)
        (packages / "playwright-cli").symlink_to(Path.home() / ".local/share/dotfiles/playwright-cli")

        def run(*args):
            return subprocess.check_output([str(ROOT / "scripts/wsl-browser"), *args],
                                           env=dict(os.environ, HOME=str(home)), text=True)

        env = run("create", "--name", "Local test", "--description", "Synthetic page",
                  "--path", str(home), "--chat-id", "a", "--chat-title", "Original").split()[0]
        a = (env, "--chat-id", "a")
        b = (env, "--chat-id", "b")
        root = Path(run("workspace", env).strip())
        (root / "scripts/read.mjs").write_text(
            "export default async ({page}) => page.evaluate(() => localStorage.getItem('fixture'))")
        run("start", *a)
        self.addCleanup(run, "stop", *a)
        run("open", *a, url)
        page = json.loads(run("tabs", *a))[0]["id"]
        run("run", "--chat-id", "a", env, "evaluate_script",
            "() => localStorage.setItem('fixture', 'saved')", "--pageId", str(page))
        self.assertIn("Original (a)", run("start", *b, "--chat-title", "Fork", "--join"))
        self.addCleanup(run, "stop", *b)
        run("open", *b, url)
        self.assertNotEqual(json.loads(run("tabs", *b))[0]["id"], page)
        run("stop", *a)
        self.assertEqual(json.loads(run("playwright", *b, "--script", "scripts/read.mjs")), "saved")
        run("stop", *b)
        run("start", *a)
        run("open", *a, url)
        self.assertEqual(json.loads(run("playwright", *a, "--script", "scripts/read.mjs")), "saved")
