#!/usr/bin/env python3
import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import pty
import re
import runpy
import shutil
import stat
import subprocess
import tempfile
import tomllib
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
DOT = ROOT / "bin/dotfiles"
os.environ["DOTFILES_TESTING"] = "1"


class DotCliTests(unittest.TestCase):
    def test_dotboot_only_after_successful_desktop_setup(self):
        finish = runpy.run_path(str(DOT))["finish_dotboot"]
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            launcher = home / "first.sh"
            marker = home / ".local/state/dotfiles/workstation-setup.done"
            with mock.patch.object(Path, "home", return_value=home), mock.patch.dict(
                finish.__globals__, {"DOTBOOT_LAUNCHER": launcher}
            ):
                finish("kubuntu-desktop")
                self.assertFalse(marker.exists())
                launcher.touch()
                finish("kubuntu-laptop")
                self.assertFalse(marker.exists())
                finish("kubuntu-desktop")
                self.assertTrue(marker.is_file())
                os.utime(marker, (1, 1))
                finish("kubuntu-desktop")
                self.assertEqual(marker.stat().st_mtime, 1)

    def test_headless_apply_chatgpt_close_choices(self):
        module = runpy.run_path(str(DOT))
        ensure = module["ensure_chatgpt_closed_for_headless_apply"]
        for choices, states, closes in (
            (["c"], [0, 1], 1),
            (["m", "m"], [0, 0, 1], 0),
            ([], [1], 0),
        ):
            with self.subTest(choices=choices):
                states_iter = iter(states)
                def fake_run(command, **kwargs):
                    return subprocess.CompletedProcess(command, next(states_iter) if command[0] == "pgrep" else 0)
                with mock.patch.dict(ensure.__globals__, {"run": mock.Mock(side_effect=fake_run)}), \
                     mock.patch("sys.stdin.isatty", return_value=True), \
                     mock.patch("builtins.input", side_effect=choices) as prompt:
                    ensure()
                    calls = ensure.__globals__["run"].call_args_list
                    self.assertEqual(sum(call.args[0][0] == "pkill" for call in calls), closes)
                    self.assertEqual(prompt.call_count, len(choices))

    def test_headless_apply_chatgpt_still_running_prompts_again(self):
        module = runpy.run_path(str(DOT))
        ensure = module["ensure_chatgpt_closed_for_headless_apply"]
        runner = mock.Mock(return_value=subprocess.CompletedProcess([], 0))
        with mock.patch.dict(ensure.__globals__, {"run": runner}), \
             mock.patch("sys.stdin.isatty", return_value=True), \
             mock.patch("builtins.input", side_effect=["c", "q"]) as prompt, \
             mock.patch("time.sleep"):
            with self.assertRaisesRegex(module["DotError"], "cancelled"):
                ensure()
        self.assertIn("has not exited", prompt.call_args.args[0])
        self.assertEqual(sum(call.args[0][0] == "pkill" for call in runner.call_args_list), 1)

    def test_headless_apply_chatgpt_quit_does_not_close(self):
        module = runpy.run_path(str(DOT))
        ensure = module["ensure_chatgpt_closed_for_headless_apply"]
        runner = mock.Mock(return_value=subprocess.CompletedProcess([], 0))
        with mock.patch.dict(ensure.__globals__, {"run": runner}), \
             mock.patch("sys.stdin.isatty", return_value=True), \
             mock.patch("builtins.input", return_value="q"):
            with self.assertRaisesRegex(module["DotError"], "cancelled"):
                ensure()
        self.assertEqual(runner.call_count, 1)

    def test_headless_apply_chatgpt_ansible_uses_desktop_dialog(self):
        module = runpy.run_path(str(DOT))
        ensure = module["ensure_chatgpt_closed_for_headless_apply"]
        def fake_run(command, **kwargs):
            if command[0] == "kdialog":
                return subprocess.CompletedProcess(command, 0, "q\n")
            return subprocess.CompletedProcess(command, 0)
        with mock.patch.dict(ensure.__globals__, {"run": mock.Mock(side_effect=fake_run), "command_exists": lambda name: name == "kdialog"}), \
             mock.patch("sys.stdin.isatty", return_value=False), \
             mock.patch("builtins.open", side_effect=OSError("no controlling terminal")), \
             mock.patch.dict(os.environ, {"DISPLAY": ":0"}):
            with self.assertRaisesRegex(module["DotError"], "cancelled"):
                ensure()

    def codex_update_mocks(self, calls):
        return {
            "update_profile": lambda _: "selected", "active_package_transactions": lambda: [],
            "command_exists": lambda _: True,
            "STATE_DIR": Path(self.enterContext(tempfile.TemporaryDirectory())),
            "update_codex_desktop": calls.update_desktop,
            "restart_codex_desktop": calls.restart_desktop,
            "restart_codex_remote_control": calls.restart_remote,
            "codex_update_admin": lambda required: contextlib.nullcontext(),
            "codex_update_audit": calls.audit, "append_codex_update_log": calls.log,
            "codex_cli_versions": lambda: argparse.Namespace(
                name="Codex CLI", installed="0.162.0", available="0.163.0"),
            "codex_desktop_versions": lambda: argparse.Namespace(
                name="ChatGPT Desktop", installed="26.1014.1", available="26.1015.1"),
            "codex_desktop_activation": lambda changed: (changed, "desktop package will change"),
            "codex_remote_activation": lambda target, changed: (changed, "managed CLI will change"),
            "command_semver": lambda _: "0.163.0",
            "run": mock.Mock(return_value=subprocess.CompletedProcess([], 0, "ok", "")),
        }

    def test_codex_update_updates_installed_desktop_even_on_headless_profile(self):
        function = runpy.run_path(str(DOT))["cmd_codex_update"]
        for managed, installed in ((True, False), (False, True), (False, False)):
            with self.subTest(managed=managed, installed=installed):
                calls = mock.Mock(); overrides = self.codex_update_mocks(calls)
                overrides.update({
                    "load_profile": lambda _: {"features": {"chatgpt_desktop": managed}},
                    "CHATGPT_DESKTOP_EXECUTABLE": mock.Mock(is_file=lambda: installed),
                })
                with mock.patch.dict(function.__globals__, overrides), contextlib.redirect_stdout(io.StringIO()):
                    function(argparse.Namespace(profile="selected", yes=True))
                self.assertEqual(calls.update_desktop.call_count, int(managed or installed))
                self.assertEqual(calls.restart_desktop.call_count, int(managed or installed))
                calls.restart_remote.assert_called_once()
                calls.audit.assert_called_once()
                installer = overrides["run"].call_args_list[-1]
                self.assertTrue(installer.kwargs["capture"])
                self.assertFalse(installer.kwargs["check"])

    def test_codex_update_finishes_both_packages_before_activation(self):
        function = runpy.run_path(str(DOT))["cmd_codex_update"]
        calls = mock.Mock()
        overrides = self.codex_update_mocks(calls)
        overrides.update({
            "load_profile": lambda _: {"features": {"chatgpt_desktop": True}},
            "run": calls.run,
        })
        calls.run.return_value = subprocess.CompletedProcess([], 0, "ok", "")
        with mock.patch.dict(function.__globals__, overrides), contextlib.redirect_stdout(io.StringIO()):
            function(argparse.Namespace(profile="selected", yes=True))
        steps = [call[0] for call in calls.mock_calls]
        self.assertEqual(calls.run.call_args_list[-1].args[0][-1], "--update")
        self.assertLess(max(index for index, step in enumerate(steps) if step == "run"),
                        steps.index("update_desktop"))
        self.assertLess(steps.index("update_desktop"), steps.index("restart_remote"))
        self.assertLess(steps.index("restart_remote"), steps.index("restart_desktop"))
        self.assertLess(steps.index("restart_desktop"), steps.index("audit"))
        calls.restart_remote.assert_called_once()
        calls.restart_desktop.assert_called_once()
        calls.audit.assert_called_once()

    def test_codex_update_cli_failure_leaves_desktop_untouched(self):
        function = runpy.run_path(str(DOT))["cmd_codex_update"]
        calls = mock.Mock()
        overrides = self.codex_update_mocks(calls)
        overrides["load_profile"] = lambda _: {"features": {"chatgpt_desktop": True}}
        overrides["run"].side_effect = [
            subprocess.CompletedProcess([], 0, "", ""),
            subprocess.CompletedProcess([], 0, "", ""),
            subprocess.CompletedProcess([], 1, "", "failed"),
        ]
        with mock.patch.dict(function.__globals__, overrides), contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(Exception, "CLI update failed"):
                function(argparse.Namespace(profile="selected", yes=True))
        calls.update_desktop.assert_not_called()
        calls.restart_desktop.assert_not_called()
        calls.restart_remote.assert_not_called()

    def test_codex_update_confirmation_defaults_yes_and_no_cancels(self):
        function = runpy.run_path(str(DOT))["cmd_codex_update"]
        for answer, desktop, expected in (("", True, 1), ("Y", False, 1), ("n", True, 0)):
            calls = mock.Mock(); overrides = self.codex_update_mocks(calls)
            overrides.update({
                "load_profile": lambda _: {"features": {"chatgpt_desktop": desktop}},
                "CHATGPT_DESKTOP_EXECUTABLE": mock.Mock(is_file=lambda: False),
            })
            output = io.StringIO()
            def confirm(prompt):
                self.assertIn("Codex CLI: 0.162.0 → 0.163.0", output.getvalue())
                self.assertEqual("ChatGPT Desktop: 26.1014.1 → 26.1015.1"
                                 in output.getvalue(), desktop)
                self.assertIn("Remote Control: restart (managed CLI will change)", output.getvalue())
                self.assertIn("[Y/n]", prompt)
                self.assertEqual(overrides["run"].call_args.args[0][-1], "--check")
                self.assertFalse(list(overrides["STATE_DIR"].iterdir()))
                return answer
            with mock.patch.dict(function.__globals__, overrides), \
                 mock.patch("sys.stdin.isatty", return_value=True), \
                 mock.patch("builtins.input", side_effect=confirm) as prompt, contextlib.redirect_stdout(output):
                function(argparse.Namespace(profile="selected"))
            prompt.assert_called_once()
            if not expected:
                overrides["run"].assert_called_once()
            self.assertEqual(calls.restart_remote.call_count, expected)
            self.assertEqual(calls.audit.call_count, expected)

    def test_codex_update_current_packages_only_restart_verified_stale_components(self):
        function = runpy.run_path(str(DOT))["cmd_codex_update"]
        for stale in (False, True):
            calls = mock.Mock()
            overrides = self.codex_update_mocks(calls)
            overrides.update({
                "load_profile": lambda _: {"features": {"chatgpt_desktop": True}},
                "codex_cli_versions": lambda: argparse.Namespace(
                    name="Codex CLI", installed="0.163.0", available="0.163.0"),
                "codex_desktop_versions": lambda: argparse.Namespace(
                    name="ChatGPT Desktop", installed="26.1015.1", available="26.1015.1"),
                "codex_remote_activation": lambda target, changed: (stale, "test daemon status"),
            })
            with mock.patch.dict(function.__globals__, overrides), \
                 mock.patch("sys.stdin.isatty", return_value=True), \
                 mock.patch("builtins.input", return_value="y") as prompt, \
                 contextlib.redirect_stdout(io.StringIO()):
                function(argparse.Namespace(profile="selected"))
            self.assertEqual(prompt.call_count, int(stale))
            self.assertEqual(calls.restart_remote.call_count, int(stale))
            self.assertEqual(calls.audit.call_count, int(stale))
            calls.update_desktop.assert_not_called()
            calls.restart_desktop.assert_not_called()
            self.assertNotIn("--update", [call.args[0][-1] for call in overrides["run"].call_args_list])

    def test_codex_update_audit_is_concise_and_keeps_full_log(self):
        function = runpy.run_path(str(DOT))["codex_update_audit"]
        audit = {"stale_processes": [{"program": "plasmashell", "pid": p} for p in range(70)],
                 "unreadable_processes": 384, "reboot_required": False}
        with tempfile.TemporaryDirectory() as directory:
            log = Path(directory) / "update.log"; output = io.StringIO()
            with mock.patch.dict(function.__globals__, {"run": lambda *a, **k: subprocess.CompletedProcess([], 0, json.dumps(audit), "")}), \
                 contextlib.redirect_stdout(output):
                function(log)
            self.assertIn("70 older processes across 1 programs", output.getvalue())
            self.assertIn("384 processes could not be inspected", output.getvalue())
            self.assertNotIn('"pid"', output.getvalue())
            self.assertLess(len(output.getvalue().splitlines()), 6)
            self.assertIn('"pid": 69', log.read_text())

    def test_codex_admin_asks_once_and_releases_password_on_failure(self):
        module = runpy.run_path(str(DOT)); function = module["codex_update_admin"]
        globals_ = function.__wrapped__.__globals__
        for failed in (False, True):
            runner = mock.Mock()
            with mock.patch.dict(globals_, {"codex_admin_command": runner}), \
                 mock.patch("os.geteuid", return_value=1000), \
                 mock.patch("sys.stdin.isatty", return_value=True), \
                 mock.patch("getpass.getpass", return_value="synthetic-test-password") as prompt:
                try:
                    with function(True):
                        self.assertEqual(globals_["_CODEX_ADMIN_PASSWORD"], "synthetic-test-password")
                        self.assertNotIn("ANSIBLE_BECOME_PASS", os.environ)
                        if failed:
                            raise RuntimeError("test failure")
                except RuntimeError:
                    pass
                self.assertIsNone(globals_["_CODEX_ADMIN_PASSWORD"])
                prompt.assert_called_once()
                runner.assert_called_once_with(["-k", "-v"])

    def test_sudo_rs_cached_terminal_does_not_suppress_worker_prompt(self):
        function = runpy.run_path(str(DOT))["ansible_become_arguments"]
        for passwordless in (False, True):
            def probe(command, **kwargs):
                self.assertEqual(command, ["sudo", "-k", "-n", "true"])
                return subprocess.CompletedProcess(command, 0 if passwordless else 1)

            with mock.patch.dict(function.__globals__, {
                "_CODEX_ADMIN_PASSWORD": None, "run": probe,
                "require_commands": lambda *a: None, "gui_admin_authentication": lambda: False,
            }), mock.patch("os.geteuid", return_value=1000), \
                 mock.patch("shutil.which", return_value="/usr/lib/cargo/bin/sudo"), \
                 mock.patch("sys.stdin.isatty", return_value=True):
                args = function()
                self.assertEqual("--ask-become-pass" in args, not passwordless)
                self.assertIn("sudo_rs", args)

    def test_supplied_admin_does_not_depend_on_sudo_cache(self):
        function = runpy.run_path(str(DOT))["ansible_become_arguments"]
        with mock.patch.dict(function.__globals__, {
            "_CODEX_ADMIN_PASSWORD": "synthetic-test-password",
            "run": mock.Mock(side_effect=AssertionError("must not query timestamp cache")),
            "require_commands": lambda *a: None,
        }), mock.patch("os.geteuid", return_value=1000):
            self.assertNotIn("--ask-become-pass", function())

    def test_codex_admin_service_password_only_uses_stdin(self):
        function = runpy.run_path(str(DOT))["codex_admin_command"]
        with mock.patch.dict(function.__globals__, {"_CODEX_ADMIN_PASSWORD": "synthetic-test-password"}), \
             mock.patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0)) as runner:
            function(["systemctl", "restart", "codex-remote-control.service"])
        self.assertNotIn("synthetic-test-password", str(runner.call_args.args))
        self.assertEqual(runner.call_args.kwargs["input"], "synthetic-test-password\n")

    def test_real_ansible_receives_password_when_sudo_cache_is_unavailable(self):
        if not shutil.which("ansible-playbook"):
            self.skipTest("ansible-playbook unavailable")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); sudo = root / "sudo"
            sudo.write_text(
                "#!/usr/bin/python3\nimport os,sys\n"
                "a=sys.argv[1:]\n"
                "if '-n' in a: sys.exit(1)\n"
                "prompt=a[a.index('-p')+1] if '-p' in a else 'authenticate'\n"
                "print('[sudo: '+prompt+'] Password:',file=sys.stderr,flush=True)\n"
                "if sys.stdin.readline().strip() != 'synthetic-test-password': sys.exit(1)\n"
                "i=a.index('/bin/sh')\nos.execv(a[i],a[i:])\n"
            )
            sudo.chmod(0o700)
            play = root / "play.yml"
            play.write_text("- hosts: localhost\n  gather_facts: false\n  tasks:\n    - name: Verify become credential transport\n      become: true\n      ansible.builtin.command: /bin/true\n")
            env = os.environ.copy()
            env.update({"ANSIBLE_BECOME_PASS": "synthetic-test-password",
                        "ANSIBLE_BECOME_PLUGINS": str(ROOT / "ansible/become_plugins")})
            result = subprocess.run([
                "ansible-playbook", "-i", "localhost,", "-c", "local", str(play),
                "--become-method", "sudo_rs", "-e", f"ansible_become_exe={sudo}",
                "-e", "ansible_become_flags=-H -S",
                "-e", "ansible_python_interpreter=/usr/bin/python3",
            ], env=env, capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertNotIn("synthetic-test-password", result.stdout + result.stderr)

    def test_menu_pause_ctrl_c_does_not_print_traceback(self):
        function = runpy.run_path(str(DOT))["palette_pause"]
        with mock.patch("sys.stdin.isatty", return_value=True), \
             mock.patch("builtins.input", side_effect=KeyboardInterrupt), contextlib.redirect_stdout(io.StringIO()):
            function()

    def test_codex_update_check_never_mutates_or_restarts(self):
        function = runpy.run_path(str(DOT))["cmd_codex_update"]
        mutations = mock.Mock(side_effect=AssertionError("mutation during check"))
        overrides = self.codex_update_mocks(mock.Mock())
        output = io.StringIO()
        overrides.update({
            "load_profile": lambda _: {"features": {}},
            "CHATGPT_DESKTOP_EXECUTABLE": mock.Mock(is_file=lambda: True),
            "update_codex_desktop": mutations, "codex_update_admin": mutations,
            "restart_codex_remote_control": mutations, "restart_codex_desktop": mutations,
        })
        with mock.patch.dict(function.__globals__, overrides), \
             mock.patch("builtins.input", side_effect=AssertionError("prompt during check")), \
             contextlib.redirect_stdout(output):
            function(argparse.Namespace(profile="selected", check=True))
        self.assertIn("Codex CLI: 0.162.0 → 0.163.0", output.getvalue())
        self.assertIn("ChatGPT Desktop: 26.1014.1 → 26.1015.1", output.getvalue())
        self.assertEqual(overrides["run"].call_args.args[0][-1], "--check")
        mutations.assert_not_called()

    def test_codex_desktop_versions_reads_candidate_from_isolated_apt_index(self):
        function = runpy.run_path(str(DOT))["codex_desktop_versions"]
        def apt(command, **kwargs):
            config = Path(command[2])
            self.assertIn("#clear APT::Update::Post-Invoke-Success;", config.read_text())
            self.assertIn(f"Dir::State::lists={config.parent / 'lists'}", command)
            self.assertIn("Dir::Cache::pkgcache=", command)
            self.assertEqual(kwargs["env"]["LC_ALL"], "C")
            if command[0] == "apt-get":
                self.assertEqual(command[-1], "update")
                return subprocess.CompletedProcess(command, 0, "", "")
            self.assertEqual(command[-2:], ["policy", "chatgpt"])
            return subprocess.CompletedProcess(
                command, 0, "chatgpt:\n  Installed: (none)\n  Candidate: 26.1101.1\n", "")
        with mock.patch.dict(function.__globals__, {
            "run": mock.Mock(side_effect=apt),
        }):
            versions = function()
        self.assertEqual((versions.installed, versions.available), ("not installed", "26.1101.1"))

    def test_codex_desktop_restart_inactive_and_unavailable_display(self):
        module = runpy.run_path(str(DOT)); function = module["restart_codex_desktop"]
        with mock.patch.dict(function.__globals__, {"codex_desktop_processes": lambda: {}}):
            self.assertFalse(function())
        with mock.patch.dict(function.__globals__, {
            "codex_desktop_processes": lambda: {42: ("/usr/lib/chatgpt/ChatGPT",)},
            "inherit_graphical_session_environment": lambda: None,
        }), mock.patch.dict(os.environ, {}, clear=True), mock.patch("os.kill") as kill:
            with self.assertRaisesRegex(module["DotError"], "graphical session"):
                function()
            kill.assert_not_called()

    def test_codex_desktop_selection_includes_replaced_but_excludes_unowned(self):
        module = runpy.run_path(str(DOT)); select = module["codex_desktop_processes"]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            app = module["CHATGPT_DESKTOP_EXECUTABLE"]
            for pid, executable, arguments in (
                (1, str(app), (str(app),)),
                (2, str(app) + " (deleted)", (str(app),)),
                (3, "/unrelated/app", (str(app),)),
                (4, str(app), (str(app), "--type=renderer")),
            ):
                entry = root / str(pid); entry.mkdir()
                (entry / "exe").symlink_to(executable)
                (entry / "cmdline").write_bytes(b"\0".join(a.encode() for a in arguments))
            self.assertEqual(set(select(root)), {1, 2})
            with mock.patch("os.getuid", return_value=os.getuid() + 1):
                self.assertEqual(select(root), {})

    def test_graphical_session_inheritance_includes_x11_authorization(self):
        function = runpy.run_path(str(DOT))["inherit_graphical_session_environment"]
        with mock.patch.dict(os.environ, {}, clear=True), mock.patch.dict(function.__globals__, {
            "command_exists": lambda _: True,
            "run": lambda *a, **k: subprocess.CompletedProcess([], 0,
                "DISPLAY=:0\nXAUTHORITY=/run/user/1000/session-xauth\nWAYLAND_DISPLAY=wayland-0\n", ""),
        }):
            function()
            self.assertEqual(os.environ["XAUTHORITY"], "/run/user/1000/session-xauth")
            self.assertEqual(os.environ["DISPLAY"], ":0")

    def test_electron_flattened_process_title_detects_stale_main_and_excludes_renderer(self):
        module = runpy.run_path(str(DOT)); select = module["codex_desktop_processes"]
        app = str(module["CHATGPT_DESKTOP_EXECUTABLE"])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for pid, title in ((1, app + " --disable-features=WaylandWpColorManagerV1"),
                               (2, app + " --type=renderer --lang=en-US")):
                entry = root / str(pid); entry.mkdir()
                (entry / "exe").symlink_to(app + " (deleted)")
                (entry / "cmdline").write_bytes(title.encode() + b"\0")
            self.assertEqual(select(root), {1: (app, "--disable-features=WaylandWpColorManagerV1")})

    def test_codex_desktop_restart_timeout_does_not_force_kill_or_launch(self):
        module = runpy.run_path(str(DOT)); function = module["restart_codex_desktop"]
        processes = {42: ("/usr/lib/chatgpt/ChatGPT",)}
        with mock.patch.dict(function.__globals__, {
            "codex_desktop_processes": lambda: processes,
            "inherit_graphical_session_environment": lambda: None,
        }), mock.patch.dict(os.environ, {"DISPLAY": ":0"}), \
             mock.patch("os.kill") as kill, mock.patch("subprocess.Popen") as launch:
            with self.assertRaisesRegex(module["DotError"], "No force-kill"):
                function(wait_seconds=0)
            kill.assert_called_once_with(42, module["signal"].SIGTERM)
            launch.assert_not_called()

    def test_codex_desktop_restart_refreshes_current_and_stale_processes(self):
        for stale in (False, True):
            module = runpy.run_path(str(DOT)); function = module["restart_codex_desktop"]
            arguments = ("/usr/lib/chatgpt/ChatGPT", "--disable-features=WaylandWpColorManagerV1")
            with mock.patch.dict(function.__globals__, {
                "codex_desktop_processes": mock.Mock(side_effect=[{42: arguments}, {42: arguments}, {}, {43: arguments}]),
                "inherit_graphical_session_environment": lambda: None,
                "chatgpt_embedded_codex_servers": lambda: ((44, 43),),
            }), mock.patch.dict(os.environ, {"DISPLAY": ":0"}), \
                 mock.patch("os.kill") as kill, mock.patch("subprocess.Popen") as launch, \
                 mock.patch("os.path.samestat", return_value=True), \
                 mock.patch("os.stat") as stat_mock:
                stat_mock.return_value = mock.Mock()
                self.assertTrue(function())
                kill.assert_called_once_with(42, module["signal"].SIGTERM)
                self.assertEqual(launch.call_args.args[0], list(arguments))

    def test_chatgpt_embedded_codex_server_selection_is_process_scoped(self):
        module = runpy.run_path(str(DOT))
        select = module["chatgpt_embedded_codex_servers"]
        with tempfile.TemporaryDirectory() as directory:
            proc_root = Path(directory)
            desktop = Path("/opt/chatgpt/ChatGPT")
            bundled = Path("/opt/chatgpt/codex")

            def process(pid, parent, *arguments):
                process_dir = proc_root / str(pid)
                process_dir.mkdir()
                (process_dir / "cmdline").write_bytes(
                    b"\0".join(value.encode() for value in arguments) + b"\0"
                )
                (process_dir / "status").write_text(f"Name:\ttest\nPPid:\t{parent}\n")

            process(100, 1, str(desktop))
            process(101, 100, str(desktop), "--type=renderer")
            process(110, 100, str(bundled), "app-server", "--analytics-default-enabled")
            process(111, 1, str(bundled), "app-server", "--analytics-default-enabled")
            process(112, 100, "/other/codex", "app-server", "--analytics-default-enabled")
            process(113, 100, str(bundled), "app-server", "proxy")

            self.assertEqual(
                select(
                    proc_root=proc_root,
                    desktop_executable=desktop,
                    bundled_codex=bundled,
                ),
                ((110, 100),),
            )

    def test_chatgpt_embedded_codex_refresh_requires_positive_stale_evidence(self):
        predicate = runpy.run_path(str(DOT))["codex_server_needs_refresh"]
        self.assertTrue(predicate("/opt/chatgpt/codex (deleted)", None, "2.0.0"))
        self.assertTrue(predicate("/opt/chatgpt/codex", "1.0.0", "2.0.0"))
        self.assertFalse(predicate("/opt/chatgpt/codex", "2.0.0", "2.0.0"))
        self.assertFalse(predicate("/opt/chatgpt/codex", None, "2.0.0"))

    def test_update_set_selection_continues_and_accepts_all(self):
        function = runpy.run_path(str(DOT))["cmd_update"]
        for answers, expected in ((["n", "n", "y"], "app-updates"),
                                  (["y"], "system-updates,app-updates"),
                                  (["n", "a"], "system-updates,app-updates"),
                                  (["n", "n", "n"], None)):
            apply = mock.Mock()
            snapshot = mock.Mock(return_value=({}, set()))
            with self.subTest(answers=answers), mock.patch.dict(function.__globals__, {
                "update_profile": lambda _: "selected",
                "load_profile": lambda _: {"name": "selected", "features": {}},
                "active_package_transactions": lambda: [],
                "report_pending_updates": mock.Mock(),
                "installed_version_snapshot": snapshot,
                "cmd_apply": apply,
                "render_update_receipt": mock.Mock(),
            }), mock.patch("sys.stdin.isatty", return_value=True), \
                 mock.patch("builtins.input", side_effect=answers), \
                 contextlib.redirect_stdout(io.StringIO()):
                function(argparse.Namespace(profile="selected", system=False, apps=False, check=False))
            if expected is None:
                apply.assert_not_called()
            else:
                self.assertEqual(apply.call_args.args[0].tags, expected)

    def test_application_update_refreshes_desktop_owned_codex_server(self):
        function = runpy.run_path(str(DOT))["cmd_update"]
        calls = mock.Mock()
        profile = {
            "name": "selected",
            "features": {"chatgpt_desktop": True},
        }
        with mock.patch.dict(
            function.__globals__,
            {
                "update_profile": mock.Mock(return_value="selected"),
                "load_profile": mock.Mock(return_value=profile),
                "active_package_transactions": mock.Mock(return_value=[]),
                "installed_version_snapshot": mock.Mock(return_value=({}, set())),
                "cmd_apply": calls.apply,
                "refresh_chatgpt_desktop_codex_server": calls.refresh,
                "render_update_receipt": calls.receipt,
            },
        ), contextlib.redirect_stdout(io.StringIO()):
            function(
                argparse.Namespace(
                    profile="selected",
                    system=False,
                    apps=True,
                    check=False,
                )
            )
        calls.refresh.assert_called_once_with()

    def test_codex_remote_restart_preserves_inactive_and_unavailable(self):
        function = runpy.run_path(str(DOT))["restart_codex_remote_control"]
        for state in ({}, {"status": "stopped"}):
            with mock.patch("pathlib.Path.is_file", return_value=True), \
                 mock.patch.dict(function.__globals__, {"codex_daemon_status": lambda _: state, "run": mock.Mock()}) :
                function()
                function.__globals__["run"].assert_not_called()

    def test_codex_remote_activation_checks_running_version_before_restart(self):
        function = runpy.run_path(str(DOT))["codex_remote_activation"]
        for status, installed_changes, expected in (
            ({}, True, False),
            ({"status": "stopped"}, True, False),
            ({"status": "running"}, True, False),
            ({"status": "running", "appServerVersion": "1.0.0"}, False, True),
            ({"status": "running", "appServerVersion": "2.0.0"}, False, False),
            ({"status": "running", "appServerVersion": "2.0.0"}, True, True),
        ):
            with self.subTest(status=status, installed_changes=installed_changes), \
                 mock.patch("pathlib.Path.is_file", return_value=True), \
                 mock.patch.dict(function.__globals__, {"codex_daemon_status": lambda _: status}):
                restart, reason = function("2.0.0", installed_changes)
                self.assertEqual(restart, expected)
                self.assertTrue(reason)

    def test_codex_remote_restart_verifies_current_and_stale_versions(self):
        function = runpy.run_path(str(DOT))["restart_codex_remote_control"]
        for old in ("1.0.0", "2.0.0"):
            runner = mock.Mock(return_value=subprocess.CompletedProcess([], 0))
            with mock.patch("pathlib.Path.is_file", return_value=True), \
                 mock.patch.dict(function.__globals__, {
                    "codex_daemon_status": mock.Mock(side_effect=[
                        {"status": "running", "appServerVersion": old},
                        {"status": "running", "appServerVersion": "2.0.0"}]),
                    "command_semver": lambda _: "2.0.0", "command_exists": lambda _: True,
                    "run": runner, "codex_admin_command": runner,
                 }):
                function()
            self.assertIn(mock.call(["systemctl", "restart", "codex-remote-control.service"]), runner.mock_calls)

    def test_legacy_codex_daemon_selection_requires_exact_socket_owner(self):
        module = runpy.run_path(str(DOT))
        select = module["legacy_codex_daemon_pids"]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            proc_root = root / "proc"
            codex_home = root / "home/.codex"
            release = codex_home / "packages/standalone/releases/1.0.0/bin/codex"
            release.parent.mkdir(parents=True)
            release.touch()
            socket_path = codex_home / "app-server-control/app-server-control.sock"

            def process(pid, inode, *arguments):
                process_dir = proc_root / str(pid)
                (process_dir / "fd").mkdir(parents=True)
                (process_dir / "cmdline").write_bytes(
                    b"\0".join(value.encode() for value in arguments) + b"\0"
                )
                (process_dir / "exe").symlink_to(release)
                if inode:
                    (process_dir / "fd/3").symlink_to(f"socket:[{inode}]")

            process(10, 123, "codex", "app-server", "--listen", "unix://")
            process(11, 456, "codex", "app-server", "--listen", "unix://")
            process(12, 789, "codex", "app-server", "proxy")
            (proc_root / "net").mkdir()
            (proc_root / "net/unix").write_text(
                "Num RefCount Protocol Flags Type St Inode Path\n"
                f"0: 2 0 10000 1 01 123 {socket_path}\n"
            )
            with mock.patch.dict(
                select.__globals__,
                {"command_semver": mock.Mock(return_value="1.0.0")},
            ):
                self.assertEqual(
                    select(
                        "1.0.0",
                        proc_root=proc_root,
                        codex_home=codex_home,
                    ),
                    (10,),
                )

    def test_remote_control_refresh_replaces_one_unmanaged_legacy_owner(self):
        module = runpy.run_path(str(DOT))
        refresh = module["refresh_codex_remote_control_daemon"]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            executable = root / "codex"
            executable.touch()
            proc_root = root / "proc"
            legacy_process = proc_root / "99"
            legacy_process.mkdir(parents=True)
            old = {
                "status": "running",
                "managedCodexVersion": "2.0.0",
                "appServerVersion": "1.0.0",
            }
            current = {
                "status": "running",
                "managedCodexVersion": "2.0.0",
                "appServerVersion": "2.0.0",
            }
            restart_failed = subprocess.CompletedProcess(
                [],
                1,
                "",
                "app server is running but is not managed by codex app-server daemon",
            )
            bootstrap_ok = subprocess.CompletedProcess([], 0, "", "")

            def terminate(pid, _signal):
                self.assertEqual(pid, 99)
                legacy_process.rmdir()

            with (
                mock.patch.dict(
                    refresh.__globals__,
                    {
                    "codex_daemon_status": mock.Mock(side_effect=[old, current]),
                    "legacy_codex_daemon_pids": mock.Mock(return_value=(99,)),
                    "run": mock.Mock(side_effect=[restart_failed, bootstrap_ok]),
                    "command_exists": mock.Mock(return_value=False),
                },
                ),
                mock.patch.object(
                    refresh.__globals__["os"], "kill", side_effect=terminate
                ),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                self.assertTrue(
                    refresh(
                        managed_codex=executable,
                        proc_root=proc_root,
                        codex_home=root / ".codex",
                    )
                )

    def run_dot(self, *args):
        return subprocess.run([str(DOT), *args], text=True, capture_output=True)

    def test_help(self):
        result = self.run_dot("--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("bootstrap", result.stdout)
        self.assertIn("bootstrap-media", result.stdout)
        self.assertIn("codex", result.stdout)
        self.assertIn("doctor", result.stdout)
        self.assertIn("device", result.stdout)
        self.assertIn("finalize", result.stdout)
        self.assertIn("gestures", result.stdout)
        self.assertIn("nvim", result.stdout)
        self.assertIn("panel", result.stdout)
        self.assertIn("preflight", result.stdout)
        self.assertIn("save", result.stdout)
        self.assertIn("tailscale", result.stdout)
        self.assertIn("meshcentral", result.stdout)
        self.assertIn("update", result.stdout)

    def test_ci_runs_complete_pinned_validation(self):
        workflow = (ROOT / ".github/workflows/validate.yml").read_text()
        requirements = (
            ROOT / ".github/requirements-validation.txt"
        ).read_text()
        runner = (ROOT / "tests/run").read_text()
        safety = (ROOT / "scripts/check-public-safety").read_text()

        for action in (
            "actions/checkout",
            "actions/setup-python",
            "gitleaks/gitleaks-action",
        ):
            matches = re.findall(rf"{re.escape(action)}@([0-9a-f]{{40}})", workflow)
            self.assertTrue(matches, f"{action} must be pinned to a full commit SHA")
        for package in ("bats", "ripgrep", "shellcheck"):
            self.assertIn(package, workflow)
        self.assertIn("brew install neovim stylua", workflow)
        self.assertIn("RequiredVersion 6.0.0", workflow)
        self.assertIn("cancel-in-progress: true", workflow)
        for requirement in (
            "ansible-core==2.21.3",
            "ansible-lint==26.8.0",
            "yamllint==1.38.0",
        ):
            self.assertIn(requirement, requirements)
        self.assertIn('if [[ "${CI:-}" == true ]]', runner)
        self.assertIn("ripgrep is required", safety)

    def test_ansible_mutating_commands_report_changes(self):
        nomachine = (ROOT / "ansible/tasks/nomachine.yml").read_text()
        tailscale = (ROOT / "ansible/tasks/tailscale.yml").read_text()
        playbook = (ROOT / "ansible/local.yml").read_text()
        self.assertIn("notify: Restart NoMachine", nomachine)
        self.assertIn("ansible.builtin.meta: flush_handlers", nomachine)
        self.assertIn("failed_when: false", nomachine)
        self.assertIn("when: not dot_nomachine_tailscale_ready", nomachine)
        self.assertIn("when: dot_nomachine_tailscale_ready", nomachine)
        self.assertIn("handlers:", playbook)
        operator = tailscale.split(
            "- name: Allow the desktop user to operate Tailscale", 1
        )[1].split("- name: Read Tailscale connection state", 1)[0]
        self.assertIn("changed_when: true", operator)
        self.assertIn("check_mode: false", tailscale)

    def test_official_repositories_cover_supported_profiles(self):
        manifest = json.loads((ROOT / "repositories/official.yml").read_text())
        repositories = {entry["name"]: entry for entry in manifest["repositories"]}
        expected = {
            "obsidian-main",
            "obsidian-personal",
            "homelab",
            "nvim-config",
            "openclaw-infra",
            "vscode-workspaces",
        }
        self.assertEqual(set(repositories), expected)
        self.assertEqual(repositories["obsidian-main"]["path"], "~/repos/obsidian-main")
        self.assertEqual(repositories["obsidian-personal"]["path"], "~/repos/obsidian-personal")
        self.assertEqual(repositories["obsidian-main"]["url"], "git@github.com:DovieW/obsidian-main.git")
        supported = {
            "kubuntu-desktop",
            "kubuntu-laptop",
            "windows-host",
            "wsl-personal",
            "wsl-work",
        }
        for name, entry in repositories.items():
            profiles = set(entry["profiles"])
            if name == "obsidian-personal":
                self.assertEqual(profiles, supported - {"wsl-work"})
            else:
                self.assertEqual(profiles, supported)
            self.assertTrue(entry["url"].startswith("git@github.com:DovieW/"))

    def test_legacy_obsidian_paths_use_official_checkouts(self):
        module = runpy.run_path(str(DOT))
        merge = module["merged_repositories"]
        official = merge({})
        for vault in ("Main", "Personal"):
            name = f"obsidian-{vault.lower()}"
            repo = next(entry for entry in official if entry["name"] == name)
            legacy = {**repo, "path": f"~/repos/Obsidian/{vault}", "profiles": []}
            self.assertEqual(merge({"repositories": [legacy]}), official)
            for mismatch in ({"url": "git@github.com:DovieW/other.git"},
                             {"path": "~/repos/other"}):
                with self.assertRaisesRegex(module["DotError"], "manifest conflict"):
                    merge({"repositories": [{**legacy, **mismatch}]})

    def test_homelab_private_reference_upgrade_and_conflict(self):
        module = runpy.run_path(str(DOT))
        merge = module["merged_repositories"]
        legacy = {"name": "homelab-infra", "path": "~/repos/homelab-infra",
                  "url": "git@github.com:DovieW/homelab-infra.git", "profiles": []}
        self.assertEqual(merge({"repositories": [legacy]}), merge({}))
        for change in ({"name": "other"}, {"path": "~/repos/other"}, {"url": "other"}):
            with self.assertRaisesRegex(module["DotError"], "manifest conflict"):
                merge({"repositories": [{**legacy, **change}]})

    def test_homelab_forwards_commands_to_private_cli(self):
        module = runpy.run_path(str(DOT))
        parser = module["build_parser"]()
        for values in (["hosts", "desktop", "--json"], ["repos", "status", "--json"],
                       ["rollback", "truenas", "some-id"]):
            args = parser.parse_args(["homelab", *values])
            cli = Path("/tmp/fixture/bin/homelab")
            run = mock.Mock()
            with mock.patch.dict(args.func.__globals__, {
                    "homelab_command": lambda: cli, "run": run,
                    "bw_session": mock.Mock(side_effect=AssertionError)}):
                args.func(args)
            run.assert_called_once_with([str(cli), *values], cwd=cli.parents[1])

    def test_homelab_keeps_legacy_checkout_and_refuses_a_duplicate(self):
        module = runpy.run_path(str(DOT))
        checkout = module["homelab_checkout"]
        with tempfile.TemporaryDirectory() as tmp:
            new, old = Path(tmp) / "homelab", Path(tmp) / "homelab-infra"
            with mock.patch.dict(checkout.__globals__, {"HOMELAB_REPO": new}):
                self.assertEqual(checkout(), new)
                old.mkdir()
                self.assertEqual(checkout(), old)
                new.mkdir()
                with self.assertRaises(module["DotError"]):
                    checkout()
                new.rmdir()
                new.symlink_to(old)
                self.assertEqual(checkout().resolve(), old)

    def test_homelab_sync_stops_at_pending_work_or_divergence(self):
        module = runpy.run_path(str(DOT))
        sync = module["sync_homelab_checkout"]
        for case in ("dirty", "ahead", "clean", "unexpected"):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                (root / ".git").mkdir()
                calls = []

                def run(cmd, **_kwargs):
                    calls.append(cmd)
                    text = ""
                    if "get-url" in cmd:
                        text = "other" if case == "unexpected" else module["HOMELAB_REPOSITORY"]["url"]
                    elif "rev-parse" in cmd:
                        text = "origin/master"
                    elif "branch" in cmd:
                        text = "master"
                    elif "status" in cmd:
                        text = "?? unfinished" if case == "dirty" else ""
                    code = int("merge-base" in cmd and case == "ahead")
                    return subprocess.CompletedProcess(cmd, code, stdout=text)

                with mock.patch.dict(sync.__globals__, {"homelab_checkout": lambda: root, "run": run}):
                    if case in ("ahead", "unexpected"):
                        with self.assertRaises(module["DotError"]):
                            sync()
                    else:
                        sync()
                self.assertEqual(any("--ff-only" in call for call in calls), case == "clean")
                self.assertFalse(any("reset" in call or "stash" in call for call in calls))
                if case == "unexpected":
                    self.assertFalse(any("fetch" in call for call in calls))

    def test_repository_manifest_merge_and_https_bootstrap_url(self):
        module = runpy.run_path(str(DOT))
        official = json.loads((ROOT / "repositories/official.yml").read_text())
        duplicate = dict(official["repositories"][0])
        merged = module["merged_repositories"]({"repositories": [duplicate]})
        self.assertEqual(len(merged), len(official["repositories"]))
        self.assertEqual(
            module["github_https_url"]("git@github.com:DovieW/example.git"),
            "https://github.com/DovieW/example.git",
        )
        conflict = {**duplicate, "url": "git@github.com:DovieW/other.git"}
        with self.assertRaises(module["DotError"]):
            module["merged_repositories"]({"repositories": [conflict]})

    def test_bootstrap_media_verifies_checksums_bundle_and_secret_policy(self):
        module = runpy.run_path(str(DOT))
        with tempfile.TemporaryDirectory() as directory:
            media = Path(directory)
            payload = media / "payload"
            payload.mkdir()
            subprocess.run(
                ["git", "bundle", "create", str(payload / "dotfiles.bundle"), "HEAD"],
                cwd=ROOT,
                check=True,
                capture_output=True,
            )
            manifest = {
                "schema_version": 1,
                "commit": subprocess.run(
                    ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True,
                    check=True, capture_output=True,
                ).stdout.strip(),
                "contains_secrets": False,
            }
            (media / "manifest.json").write_text(json.dumps(manifest))
            paths = [media / "manifest.json", payload / "dotfiles.bundle"]
            import hashlib
            (media / "SHA256SUMS").write_text("".join(
                f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.relative_to(media).as_posix()}\n"
                for path in paths
            ))
            self.assertEqual(module["verify_bootstrap_media"](media)["commit"], manifest["commit"])
            (media / "manifest.json").write_text('{"contains_secrets": true}')
            with self.assertRaises(module["DotError"]):
                module["verify_bootstrap_media"](media)

    def test_bootstrap_media_rejects_unstable_device_paths(self):
        module = runpy.run_path(str(DOT))
        for target in ("/dev/sda", "/dev/disk/by-id/nvme-example", "relative"):
            with self.subTest(target=target), self.assertRaises(module["DotError"]):
                module["bootstrap_usb_info"](target)

    def test_bootstrap_media_recovers_usb_serial_from_udev(self):
        module = runpy.run_path(str(DOT))
        device = Path("/dev/disk/by-id/usb-Test_Drive_SERIAL123-0:0")
        lsblk = mock.Mock(
            stdout=json.dumps({
                "blockdevices": [{
                    "path": "/dev/sdz", "type": "disk", "tran": "usb",
                    "rm": True, "size": 1024, "model": "Test Drive",
                    "serial": None, "children": [],
                }]
            })
        )
        udev = mock.Mock(stdout="ID_SERIAL_SHORT=SERIAL123\n")
        findmnt = mock.Mock(stdout="/dev/nvme0n1p2\n")
        ancestry = mock.Mock(stdout="/dev/nvme0n1\n/dev/nvme0n1p2\n")
        function = module["bootstrap_usb_info"]
        with mock.patch.object(Path, "resolve", return_value=Path("/dev/sdz")), \
             mock.patch.dict(function.__globals__, {"run": mock.Mock(side_effect=[lsblk, udev, findmnt, ancestry])}):
            _, info = function(str(device))
        self.assertEqual(info["serial"], "SERIAL123")

    def test_bootstrap_media_recovers_partition_metadata_from_udev(self):
        module = runpy.run_path(str(DOT))
        device = Path("/dev/disk/by-id/usb-Test_Drive_SERIAL123-0:0")
        lsblk = mock.Mock(
            stdout=json.dumps({
                "blockdevices": [{
                    "path": "/dev/sdz", "type": "disk", "tran": "usb",
                    "rm": True, "size": 1024, "model": "Test Drive",
                    "serial": None, "children": [{
                        "path": "/dev/sdz1", "type": "part", "fstype": None,
                        "label": None, "mountpoints": [],
                    }],
                }]
            })
        )
        disk_udev = mock.Mock(stdout="ID_SERIAL_SHORT=SERIAL123\n")
        partition_udev = mock.Mock(
            stdout="ID_FS_TYPE=vfat\nID_FS_LABEL=DOTBOOT\n"
        )
        findmnt = mock.Mock(stdout="/dev/nvme0n1p2\n")
        ancestry = mock.Mock(stdout="/dev/nvme0n1\n/dev/nvme0n1p2\n")
        function = module["bootstrap_usb_info"]
        with mock.patch.object(Path, "resolve", return_value=Path("/dev/sdz")), \
             mock.patch.dict(function.__globals__, {"run": mock.Mock(side_effect=[
                 lsblk, disk_udev, partition_udev, findmnt, ancestry,
             ])}):
            _, info = function(str(device))
        partition = module["bootstrap_partition"](info)
        self.assertEqual(partition["fstype"], "vfat")
        self.assertEqual(partition["label"], "DOTBOOT")

    def test_bootstrap_media_uses_policykit_without_passwordless_sudo(self):
        module = runpy.run_path(str(DOT))
        function = module["bootstrap_media_privilege_prefix"]
        denied = mock.Mock(returncode=1)
        with mock.patch.dict(
            function.__globals__,
            {
                "run": mock.Mock(return_value=denied),
                "command_exists": mock.Mock(return_value=True),
            },
        ):
            self.assertEqual(function(), ["pkexec"])

    def test_bootstrap_prerequisites_and_chrome_are_managed(self):
        script = (ROOT / "scripts/bootstrap-prerequisites").read_text()
        launcher = (ROOT / "bootstrap-media/START-LINUX.sh").read_text()
        role = (ROOT / "ansible/tasks/chrome.yml").read_text()
        source = (ROOT / "config/apt/google-chrome.sources").read_text()
        kubuntu = json.loads((ROOT / "profiles/kubuntu-laptop.yml").read_text())
        windows = json.loads((ROOT / "profiles/windows-host.yml").read_text())
        self.assertTrue(kubuntu["features"]["google_chrome"])
        self.assertIn("EB4C1BFD4F042F6DDDCCEC917721F63BD38B4796", script)
        self.assertIn("HOMEBREW_NO_ASK=1 brew install ansible bitwarden-cli gh jq", script)
        playbook = (ROOT / "ansible/local.yml").read_text()
        for action in ("install", "upgrade"):
            task = playbook.split('argv: [brew, ' + action + ', "{{ item }}"]', 1)[1].split("changed_when:", 1)[0]
            self.assertIn('HOMEBREW_NO_ASK: "1"', task)
        self.assertIn("EB4C1BFD4F042F6DDDCCEC917721F63BD38B4796", role)
        self.assertGreaterEqual(role.count("check_mode: false"), 2)
        self.assertIn("Signed-By: /usr/share/keyrings/google-chrome.gpg", source)
        for package in (
            "Bitwarden.CLI", "GitHub.cli", "Google.Chrome", "Python.Python.3.13"
        ):
            self.assertIn(package, windows["packages"]["winget"])
        self.assertIn("https://github.com/DovieW/dotfiles.git", launcher)
        self.assertIn("verified USB bundle", launcher)

    def test_kubuntu_laptop_maps_copilot_to_right_control_with_keyd(self):
        profile = json.loads((ROOT / "profiles/kubuntu-laptop.yml").read_text())
        playbook = (ROOT / "ansible/local.yml").read_text()
        task = (ROOT / "ansible/tasks/keyd.yml").read_text()
        config = (
            ROOT / "config/keyd/copilot-right-control.conf"
        ).read_text()

        self.assertTrue(profile["features"]["copilot_right_control"])
        self.assertIn("keyd", profile["packages"]["apt"])
        self.assertIn("tasks/keyd.yml", playbook)
        self.assertIn('"keyd",', DOT.read_text())
        self.assertIn("keyd.rvaiya, reload", task)
        self.assertIn("keyd.service", task)
        self.assertIn("systemctl, is-active, keyd.service", task)
        self.assertIn("rightcontrol = rightcontrol", config)
        self.assertIn("leftmeta+leftshift+f23 = rightcontrol", config)

    def test_kubuntu_profiles_share_local_switching_during_keyboard_grabs(self):
        load_profile = runpy.run_path(str(DOT))["load_profile"]
        for name in ("kubuntu-laptop", "kubuntu-desktop"):
            with self.subTest(profile=name):
                features = load_profile(name)["features"]
                self.assertTrue(features["local_virtual_desktop_keys"])
                self.assertTrue(features["copilot_right_control"])
        config = (ROOT / "config/keyd/copilot-right-control.conf").read_text()
        task = (ROOT / "ansible/tasks/keyd.yml").read_text()
        for source in (config, task):
            self.assertIn("dot_profile_data.features.local_virtual_desktop_keys", source)
        for number, key in enumerate("zxc", 1):
            self.assertIn(f"{key} = command(/usr/local/bin/dot-keyd-desktop {number})", config)

    def test_remote_support_precedes_identity_and_requires_tailscale(self):
        cli = DOT.read_text()
        support = (ROOT / "scripts/bootstrap-remote-support").read_text()
        self.assertLess(
            cli.index('phase("remote-support", configure_remote_support)'),
            cli.index('phase("identity", authenticate)'),
        )
        self.assertIn('f"--advertise-tags={REMOTE_SUPPORT_TAILSCALE_TAG}"', cli)
        self.assertIn('REMOTE_SUPPORT_TAILSCALE_TAG = "tag:personal"', cli)
        self.assertIn("active_tags", cli)
        self.assertIn('Remote support ready: ssh ', cli)
        self.assertIn("PasswordAuthentication no", support)
        self.assertIn("KbdInteractiveAuthentication no", support)
        self.assertIn("PermitRootLogin no", support)
        self.assertIn("ListenAddress ${tailscale_ip}", support)
        self.assertIn('ipaddress.ip_network("100.64.0.0/10")', support)
        self.assertIn("authorized_keys.d/dotfiles-github", support)
        self.assertIn('mode="${3:-}"', support)
        self.assertIn('if [[ "$mode" == "--keys-only" ]]', support)
        keys_only = support.split('if [[ "$mode" == "--keys-only" ]]', 1)[1]
        keys_only = keys_only.split("exit 0", 1)[0]
        self.assertNotIn("sudo", keys_only)
        self.assertIn("privilege=(pkexec)", support)
        self.assertNotIn("tailscale ssh", support.lower())

    def test_bootstrap_preflight_rejects_identity_drift(self):
        module = runpy.run_path(str(DOT))
        function = module["bootstrap_preflight"]
        with tempfile.TemporaryDirectory() as directory, \
             mock.patch.dict(function.__globals__, {
                 "STATE_DIR": Path(directory),
                 "BOOTSTRAP_PREFLIGHT": Path(directory) / "preflight.json",
                 "inferred_device_id": mock.Mock(return_value="new-device"),
                 "capture_inventory_command": mock.Mock(
                     side_effect=lambda command: (
                         "rw,nosuid,nodev" if command[0] == "findmnt"
                         else "exit 0; no output"
                     )
                 ),
                 "run": mock.Mock(return_value=mock.Mock(returncode=0)),
             }):
            with self.assertRaises(module["DotError"]) as raised:
                function(module["load_profile"]("kubuntu-laptop"), "old-device")
        self.assertIn("dotfiles device rename old-device new-device", str(raised.exception))
        self.assertIn(str(ROOT / "bin/dotfiles"), str(raised.exception))

    def test_bootstrap_offers_to_migrate_hostname_identity_drift(self):
        cli = DOT.read_text()
        self.assertIn(
            "Migrate the existing device identity to the hostname now? [Y/n]: ",
            cli,
        )
        self.assertIn("cmd_device_rename(", cli)

    def test_ansible_does_not_repeat_the_authoritative_kde_drift_check(self):
        playbook = (ROOT / "ansible/local.yml").read_text()
        task = playbook.split("- name: Apply portable configuration", 1)[1]
        task = task.split("- name: Configure native application window frames", 1)[0]
        self.assertIn("- --direct", task)
        self.assertNotIn("- --force-kde", task)
        self.assertIn('DOTFILES_KDE_PREFLIGHT_OK: "1"', task)

    def test_live_kde_shortcuts_retry_asynchronous_action_registration(self):
        module = runpy.run_path(str(DOT))
        function = module["activate_kglobal_shortcuts"]
        action = ("kwin", "managed-action", "KWin", "Managed Action")
        desired = {action: [123]}
        state = {action: []}
        attempts = 0

        def set_shortcut(action_id, keys):
            nonlocal attempts
            attempts += 1
            if attempts >= 2:
                state[action_id] = keys

        with mock.patch.dict(
            function.__globals__,
            {
                "kglobal_shortcut": lambda action_id: state[action_id],
                "set_kglobal_shortcut": set_shortcut,
            },
        ), mock.patch("time.sleep"):
            function(desired)

        self.assertEqual(attempts, 2)
        self.assertEqual(state[action], [123])

    def test_removed_and_disabled_shortcuts_are_already_inactive(self):
        function = runpy.run_path(str(DOT))["activate_kglobal_shortcuts"]
        action = ("kwin", "dot-dolphin", "KWin", "Open or Focus Dolphin")
        for current in ([], [0]):
            with self.subTest(current=current):
                setter = mock.Mock()
                with mock.patch.dict(function.__globals__, {
                    "kglobal_shortcut": lambda _: current,
                    "set_kglobal_shortcut": setter,
                }):
                    function({action: [0]}, timeout=0)
                setter.assert_not_called()

    def test_disabling_an_active_shortcut_can_return_an_empty_array(self):
        function = runpy.run_path(str(DOT))["activate_kglobal_shortcuts"]
        action = ("kwin", "dot-dolphin", "KWin", "Open or Focus Dolphin")
        state = {action: [268435525]}
        def clear(action_id, _keys):
            state[action_id] = []
        with mock.patch.dict(function.__globals__, {
            "kglobal_shortcut": lambda action_id: state[action_id],
            "set_kglobal_shortcut": clear,
        }):
            function({action: [0]}, timeout=0)
        self.assertEqual(state[action], [])

    def test_enabling_an_unregistered_shortcut_still_fails(self):
        module = runpy.run_path(str(DOT))
        function = module["activate_kglobal_shortcuts"]
        action = ("kwin", "dot-nemo", "KWin", "Open or Focus Nemo")
        with mock.patch.dict(function.__globals__, {
            "kglobal_shortcut": lambda _: [],
            "set_kglobal_shortcut": mock.Mock(),
        }):
            with self.assertRaisesRegex(module["DotError"], "did not activate.*dot-nemo"):
                function({action: [268435525]}, timeout=0)

    def test_ssh_apply_inherits_only_safe_plasma_session_environment(self):
        module = runpy.run_path(str(DOT))
        function = module["inherit_graphical_session_environment"]
        manager = mock.Mock(
            returncode=0,
            stdout=(
                "DISPLAY=:0\n"
                "WAYLAND_DISPLAY=wayland-0\n"
                "XDG_RUNTIME_DIR=/run/user/1000\n"
                "SECRET_SHOULD_NOT_CROSS=private\n"
            ),
        )
        environment = {"PATH": os.environ.get("PATH", "")}
        with mock.patch.dict(os.environ, environment, clear=True), mock.patch.dict(
            function.__globals__,
            {
                "command_exists": lambda command: command == "systemctl",
                "run": lambda *args, **kwargs: manager,
            },
        ):
            function()
            self.assertEqual(os.environ["DISPLAY"], ":0")
            self.assertEqual(os.environ["WAYLAND_DISPLAY"], "wayland-0")
            self.assertEqual(os.environ["QT_QPA_PLATFORM"], "wayland")
            self.assertNotIn("SECRET_SHOULD_NOT_CROSS", os.environ)

    def test_new_computer_finalization_is_a_repository_protocol(self):
        cli = DOT.read_text()
        agents = (ROOT / "AGENTS.md").read_text()
        docs = (ROOT / "docs/finalize-computer.md").read_text()
        example = json.loads((ROOT / "devices/example-device.yml").read_text())

        self.assertIn('choices=["auto", "new", "existing"]', cli)
        self.assertIn("FINALIZATION_DEFERRED_TAGS", cli)
        self.assertIn('command.extend(["--skip-tags", skip_tags])', cli)
        self.assertIn("write_finalization_handoff", cli)
        self.assertIn("finalize prepare", agents)
        self.assertIn("Finalize this computer", docs)
        self.assertEqual(example["schema_version"], 1)
        self.assertTrue(example["finalized"])
        self.assertFalse(any("serial" in key.lower() for key in example))

    def test_device_manifest_validation_is_strict(self):
        module = runpy.run_path(str(DOT))
        function = module["load_device_manifest"]
        with tempfile.TemporaryDirectory() as directory, mock.patch.dict(
            function.__globals__, {"DEVICE_DIR": Path(directory)}
        ):
            manifest = {
                "schema_version": 1,
                "device_id": "test-device",
                "profile": "kubuntu-laptop",
                "finalized": True,
                "approved_tags": ["gpu"],
            }
            (Path(directory) / "test-device.yml").write_text(json.dumps(manifest))
            self.assertEqual(function("test-device"), manifest)
            manifest["approved_tags"] = ["unknown-tag"]
            (Path(directory) / "test-device.yml").write_text(json.dumps(manifest))
            with self.assertRaises(module["DotError"]):
                function("test-device")

            manifest["approved_tags"] = ["gpu"]
            manifest["sleep_safety"] = {
                "closed_lid_awake_timeout_sec": 18000,
                "suspend_hibernate_delay_sec": 54000,
                "closed_lid_resume_action": "suspend",
                "hibernate_failure_action": "suspend",
            }
            (Path(directory) / "test-device.yml").write_text(json.dumps(manifest))
            self.assertEqual(function("test-device"), manifest)
            manifest["sleep_safety"]["closed_lid_awake_timeout_sec"] = 0
            (Path(directory) / "test-device.yml").write_text(json.dumps(manifest))
            with self.assertRaisesRegex(module["DotError"], "sleep-safety"):
                function("test-device")

    def test_ideapad_has_a_distinct_finalized_laptop_manifest(self):
        laptop = json.loads(
            (ROOT / "devices/dovie-ideapad-linux.yml").read_text()
        )
        desktop = json.loads(
            (ROOT / "devices/dovie-desktop-linux.yml").read_text()
        )
        self.assertEqual(laptop["device_id"], "dovie-ideapad-linux")
        self.assertEqual(laptop["profile"], "kubuntu-laptop")
        self.assertTrue(laptop["finalized"])
        self.assertEqual(
            laptop["approved_tags"],
            ["gpu", "meshcentral", "nomachine", "touchpad"],
        )
        self.assertEqual(
            laptop["sleep_safety"],
            {
                "closed_lid_awake_timeout_sec": 18000,
                "suspend_hibernate_delay_sec": 54000,
                "closed_lid_resume_action": "suspend",
                "hibernate_failure_action": "suspend",
            },
        )
        self.assertEqual(desktop["device_id"], "dovie-desktop-linux")
        self.assertEqual(desktop["profile"], "kubuntu-desktop")
        self.assertNotEqual(laptop["device_id"], desktop["device_id"])
        self.assertNotIn("gpu", desktop["approved_tags"])
        for manifest in (laptop, desktop):
            serialized = json.dumps(manifest).lower()
            self.assertNotIn("serial", serialized)
            self.assertNotIn("uuid", serialized)
            self.assertNotIn("token", serialized)

    def test_sleep_safety_controller_enforces_closed_deadlines_and_resume(self):
        module = runpy.run_path(str(ROOT / "config/power/dot-sleep-safety"))
        policy = {
            "closed_lid_awake_timeout_sec": 18000,
            "suspend_hibernate_delay_sec": 54000,
            "closed_lid_resume_action": "suspend",
            "hibernate_failure_action": "suspend",
        }
        controller = module["SafetyController"](policy)
        globals_dict = controller.refresh_lid.__globals__
        with mock.patch.dict(globals_dict, {
            "lid_is_closed": lambda: True,
            "arm_closed_lid_timer": mock.Mock(
                return_value=subprocess.CompletedProcess([], 0, "", "")
            ),
        }), mock.patch.object(
            globals_dict["time"], "monotonic", side_effect=[100.0, 18100.0]
        ), mock.patch.object(controller, "start_action") as action:
            self.assertTrue(controller.refresh_lid())
            self.assertTrue(controller.evaluate_closed_timeout())
            action.assert_called_once_with(
                "suspend", "lid remained closed for configured limit"
            )

        controller = module["SafetyController"](policy)
        with mock.patch.dict(controller.refresh_lid.__globals__, {
            "lid_is_closed": lambda: True,
            "systemctl": mock.Mock(return_value=subprocess.CompletedProcess([], 0, "", "")),
            "arm_closed_lid_timer": mock.Mock(
                return_value=subprocess.CompletedProcess([], 0, "", "")
            ),
        }), mock.patch.object(controller, "start_action") as action:
            controller.prepare_for_sleep(False)
            action.assert_called_once_with(
                "suspend", "system resumed while lid remained closed"
            )

    def test_sleep_safety_power_button_wake_restarts_closed_lid_budget(self):
        module = runpy.run_path(str(ROOT / "config/power/dot-sleep-safety"))
        controller = module["SafetyController"]({
            "closed_lid_awake_timeout_sec": 18000,
            "suspend_hibernate_delay_sec": 54000,
        })
        counter = Path("power-button/event_count")
        ok = subprocess.CompletedProcess([], 0, "", "")
        systemctl = mock.Mock(return_value=ok)
        arm = mock.Mock(return_value=ok)
        with mock.patch.dict(controller.refresh_lid.__globals__, {
            "lid_is_closed": lambda: True,
            "power_button_events": mock.Mock(side_effect=[{counter: 7}, {counter: 8}]),
            "systemctl": systemctl,
            "arm_closed_lid_timer": arm,
            "arm_hibernate_timer": mock.Mock(return_value=ok),
        }), mock.patch.object(controller, "start_action") as action:
            controller.closed_since = 10
            controller.prepare_for_sleep(True)
            controller.prepare_for_sleep(False)
            action.assert_not_called()
            self.assertGreater(controller.closed_since, 10)
            arm.assert_called_once_with(18000)
            systemctl.assert_any_call("stop", "dot-closed-lid-suspend.timer")
            controller.prepare_for_sleep(False)
            action.assert_called_once_with("suspend", "system resumed while lid remained closed")

    def test_sleep_safety_hibernate_failure_returns_to_suspend(self):
        module = runpy.run_path(str(ROOT / "config/power/dot-sleep-safety"))
        calls = []

        def fake_systemctl(*arguments, **_kwargs):
            calls.append(arguments)
            return subprocess.CompletedProcess([], 1 if "dot-managed-hibernate@request.service" in arguments else 0, "failed", "")

        with mock.patch.dict(module["hibernate_or_suspend"].__globals__, {"systemctl": fake_systemctl}):
            self.assertEqual(module["hibernate_or_suspend"]("test"), 0)
        self.assertEqual(calls, [("start", "dot-managed-hibernate@request.service"), ("--no-block", "suspend")])

    def test_sleep_safety_hibernation_success_does_not_suspend(self):
        module = runpy.run_path(str(ROOT / "config/power/dot-sleep-safety"))
        command = mock.Mock(return_value=subprocess.CompletedProcess([], 0, "", ""))
        with mock.patch.dict(module["hibernate_or_suspend"].__globals__, {"systemctl": command}):
            self.assertEqual(module["hibernate_or_suspend"]("test"), 0)
        command.assert_called_once_with("start", "dot-managed-hibernate@request.service")

    def test_sleep_safety_open_lid_resume_does_not_sleep(self):
        module = runpy.run_path(str(ROOT / "config/power/dot-sleep-safety"))
        controller = module["SafetyController"]({})
        with mock.patch.dict(controller.refresh_lid.__globals__, {
            "lid_is_closed": lambda: False,
            "systemctl": mock.Mock(return_value=subprocess.CompletedProcess([], 0, "", "")),
        }), mock.patch.object(controller, "start_action") as action:
            controller.prepare_for_sleep(False)
            action.assert_not_called()

    def test_sleep_safety_async_hibernate_failure_preserves_session(self):
        fallback = (ROOT / "config/systemd/system/dot-sleep-safety-suspend.service").read_text()
        dropin = (ROOT / "config/systemd/system/60-dotfiles-hibernate-safety.conf").read_text()
        self.assertIn("OnFailure=dot-sleep-safety-suspend.service", dropin)
        self.assertIn("ExecStart=/usr/bin/systemctl --no-block suspend", fallback)
        self.assertNotIn("poweroff", fallback)

    def test_device_identity_rejects_path_traversal(self):
        module = runpy.run_path(str(DOT))
        function = module["ensure_device"]
        for device in ("../outside", "UPPERCASE", "contains space", ""):
            with self.subTest(device=device), self.assertRaises(module["DotError"]):
                function(device)

    def test_device_rename_requires_matching_system_hostname(self):
        module = runpy.run_path(str(DOT))
        function = module["cmd_device_rename"]
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "config"
            state = Path(directory) / "state"
            config.mkdir()
            (config / "device.json").write_text(json.dumps({
                "schema_version": 1, "device_id": "old-device",
            }))
            with mock.patch.dict(
                function.__globals__, {"CONFIG_DIR": config, "STATE_DIR": state}
            ), mock.patch("socket.gethostname", return_value="different-device"):
                with self.assertRaises(module["DotError"]):
                    function(argparse.Namespace(
                        profile="kubuntu-laptop",
                        old_device="old-device",
                        new_device="new-device",
                    ))

    def test_device_restore_local_preserves_colliding_device_credentials(self):
        module = runpy.run_path(str(DOT))
        function = module["cmd_device_restore_local"]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / "config"
            state_dir = root / "state"
            bootstrap_dir = state_dir / "bootstrap"
            home = root / "home"
            ssh_dir = home / ".ssh"
            config.mkdir()
            bootstrap_dir.mkdir(parents=True)
            ssh_dir.mkdir(parents=True)
            desired_public = ssh_dir / "dotfiles-personal-new-device.pub"
            public_key = "ssh-ed25519 AAAATEST new-device"
            desired_public.write_text(public_key + "\n")
            (config / "git-personal.gitconfig").write_text(
                "[user]\n"
                f"\tsigningkey = {desired_public}\n"
            )
            (config / "device.json").write_text(json.dumps({
                "schema_version": 1,
                "device_id": "other-device",
            }))
            state_path = bootstrap_dir / "kubuntu-laptop.json"
            state_path.write_text(json.dumps({
                "schema_version": 1,
                "profile": "kubuntu-laptop",
                "device": "other-device",
                "completed": ["identity"],
            }))
            handoff = mock.Mock()
            with mock.patch.object(Path, "home", return_value=home), \
                 mock.patch.dict(function.__globals__, {
                     "CONFIG_DIR": config,
                     "STATE_DIR": state_dir,
                     "inferred_device_id": mock.Mock(return_value="new-device"),
                     "bitwarden_agent_public_keys": mock.Mock(
                         return_value=(home / ".bitwarden-ssh-agent.sock", [public_key])
                     ),
                     "write_finalization_handoff": handoff,
                 }):
                function(argparse.Namespace(profile="kubuntu-laptop"))
            self.assertEqual(
                json.loads((config / "device.json").read_text())["device_id"],
                "new-device",
            )
            self.assertEqual(json.loads(state_path.read_text())["device"], "new-device")
            self.assertTrue(desired_public.exists())
            handoff.assert_called_once_with("kubuntu-laptop", "new-device")

    def test_device_restore_local_requires_existing_agent_key(self):
        module = runpy.run_path(str(DOT))
        function = module["cmd_device_restore_local"]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / "config"
            state = root / "state"
            home = root / "home"
            ssh_dir = home / ".ssh"
            config.mkdir()
            ssh_dir.mkdir(parents=True)
            desired_public = ssh_dir / "dotfiles-personal-new-device.pub"
            desired_public.write_text("ssh-ed25519 AAAATEST new-device\n")
            (config / "git-personal.gitconfig").write_text(
                "[user]\n"
                f"\tsigningkey = {desired_public}\n"
            )
            (config / "device.json").write_text(json.dumps({
                "schema_version": 1,
                "device_id": "other-device",
            }))
            with mock.patch.object(Path, "home", return_value=home), \
                 mock.patch.dict(function.__globals__, {
                     "CONFIG_DIR": config,
                     "STATE_DIR": state,
                     "inferred_device_id": mock.Mock(return_value="new-device"),
                     "bitwarden_agent_public_keys": mock.Mock(
                         return_value=(None, [])
                     ),
                 }):
                with self.assertRaisesRegex(
                    module["DotError"], "Bitwarden SSH agent"
                ):
                    function(argparse.Namespace(profile="kubuntu-laptop"))
            self.assertEqual(
                json.loads((config / "device.json").read_text())["device_id"],
                "other-device",
            )

    def test_chrome_hostname_lock_cleanup_is_guarded(self):
        module = runpy.run_path(str(DOT))
        function = module["clear_stale_chrome_hostname_lock"]
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            chrome = home / ".config/google-chrome"
            chrome.mkdir(parents=True)
            (chrome / "SingletonLock").symlink_to("old-device-1234")
            (chrome / "SingletonCookie").symlink_to("cookie")
            (chrome / "SingletonSocket").symlink_to("/tmp/chrome/socket")
            stopped = mock.Mock(returncode=1)
            with mock.patch.object(Path, "home", return_value=home), \
                 mock.patch.dict(function.__globals__, {"run": mock.Mock(return_value=stopped)}):
                self.assertTrue(function("old-device"))
            self.assertFalse((chrome / "SingletonLock").exists())
            self.assertFalse((chrome / "SingletonCookie").exists())
            self.assertFalse((chrome / "SingletonSocket").exists())

    def test_chrome_hostname_lock_cleanup_preserves_active_chrome(self):
        module = runpy.run_path(str(DOT))
        function = module["clear_stale_chrome_hostname_lock"]
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            chrome = home / ".config/google-chrome"
            chrome.mkdir(parents=True)
            lock = chrome / "SingletonLock"
            lock.symlink_to("old-device-1234")
            running = mock.Mock(returncode=0)
            with mock.patch.object(Path, "home", return_value=home), \
                 mock.patch.dict(function.__globals__, {"run": mock.Mock(return_value=running)}):
                self.assertFalse(function("old-device"))
            self.assertTrue(lock.is_symlink())

    def test_device_rename_migrates_state_and_preserves_key_material(self):
        module = runpy.run_path(str(DOT))
        function = module["cmd_device_rename"]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / "config"
            state_dir = root / "state"
            home = root / "home"
            bootstrap_dir = state_dir / "bootstrap"
            config.mkdir()
            bootstrap_dir.mkdir(parents=True)
            home.mkdir()
            (config / "device.json").write_text(json.dumps({
                "schema_version": 1, "device_id": "old-device",
            }))
            state_path = bootstrap_dir / "kubuntu-laptop.json"
            state_path.write_text(json.dumps({
                "schema_version": 1,
                "profile": "kubuntu-laptop",
                "device": "old-device",
                "completed": ["identity"],
            }))
            item = {"id": "item-id", "name": "dotfiles/ssh/personal/old-device"}
            get_item = mock.Mock(side_effect=lambda name, *_args, **_kwargs: (
                dict(item) if name.endswith("/old-device") else None
            ))
            edit_item = mock.Mock(side_effect=lambda value, _session: dict(value))
            with mock.patch.object(Path, "home", return_value=home), \
                 mock.patch("socket.gethostname", return_value="new-device"), \
                 mock.patch.dict(function.__globals__, {
                     "CONFIG_DIR": config,
                     "STATE_DIR": state_dir,
                     "bw_session": mock.Mock(return_value=("session", False)),
                     "bw_get_item": get_item,
                     "bw_edit_item": edit_item,
                     "parse_bootstrap": mock.Mock(return_value={
                         "git_identities": {"personal": {
                             "name": "Dovie", "email": "dovie@example.com",
                         }}
                     }),
                     "key_parts": mock.Mock(return_value=("PRIVATE", "PUBLIC")),
                     "write_identity": mock.Mock(),
                     "write_finalization_handoff": mock.Mock(),
                     "run": mock.Mock(),
                 }):
                function(argparse.Namespace(
                    profile="kubuntu-laptop",
                    old_device="old-device",
                    new_device="new-device",
                ))
            self.assertEqual(
                json.loads((config / "device.json").read_text())["device_id"],
                "new-device",
            )
            self.assertEqual(json.loads(state_path.read_text())["device"], "new-device")
            self.assertEqual(
                (home / ".ssh/dotfiles-personal-new-device.pub").read_text(),
                "PUBLIC\n",
            )
            self.assertEqual(
                edit_item.call_args.args[0]["name"],
                "dotfiles/ssh/personal/new-device",
            )

    def test_codex_remote_control_uses_native_daemon_lifecycle(self):
        service = (
            ROOT / "config/systemd/system/codex-remote-control.service.j2"
        ).read_text()
        managed = "{{ ansible_facts.user_dir }}/.codex/packages/standalone/current/codex"

        self.assertIn(f"ConditionFileIsExecutable={managed}", service)
        self.assertIn(
            f"ExecStart={managed} app-server daemon bootstrap --remote-control",
            service,
        )
        self.assertIn(f"ExecStop={managed} app-server daemon stop", service)
        self.assertIn("Type=oneshot", service)
        self.assertIn("RemainAfterExit=yes", service)
        self.assertIn(
            "ExecStartPre=-/usr/bin/pkill -TERM -u {{ ansible_facts.user_uid }}",
            service,
        )
        self.assertIn("ManagedOOMPreference=avoid", service)
        self.assertIn("OOMScoreAdjust=-500", service)
        self.assertIn("MemoryHigh=70%", service)
        self.assertIn("CPUWeight=200", service)
        self.assertIn("IOWeight=200", service)
        self.assertIn("Restart=on-failure", service)
        self.assertIn("RestartSec=1s", service)
        self.assertIn("StartLimitIntervalSec=5min", service)
        self.assertIn("StartLimitBurst=5", service)
        self.assertNotIn(" app-server --remote-control --listen ", service)
        headless_desktop = (
            ROOT / "config/applications/chatgpt-headless.desktop"
        ).read_text()
        self.assertIn("Hidden=true", headless_desktop)
        self.assertFalse((ROOT / "config/bin/dot-chatgpt").exists())
        self.assertFalse(
            (ROOT / "config/bin/dot-codex-remote-control").exists()
        )
        laptop = json.loads((ROOT / "profiles/kubuntu-laptop.yml").read_text())
        desktop = json.loads((ROOT / "profiles/kubuntu-desktop.yml").read_text())
        self.assertEqual(
            laptop["features"]["codex_remote_control_mode"], "headless"
        )
        self.assertEqual(
            desktop["features"]["codex_remote_control_mode"], "headless"
        )
        self.assertFalse(desktop["features"]["chatgpt_desktop"])
        self.assertFalse(
            (ROOT / "config/systemd/user/codex-remote-control-refresh.path").exists()
        )
        self.assertFalse(
            (ROOT / "config/systemd/user/codex-remote-control-refresh.service").exists()
        )
        self.assertFalse(
            (ROOT / "config/systemd/user/codex-remote-control.service").exists()
        )

        role = (ROOT / "ansible/tasks/codex-remote-control.yml").read_text()
        self.assertIn("/etc/systemd/system/codex-remote-control.service", role)
        self.assertIn("disable, --now, codex-remote-control.service", role)
        self.assertIn("dot_codex_remote_system_unit_install.changed", role)

        cli = DOT.read_text()
        self.assertIn('"app-server", "daemon", "version"', cli)
        self.assertIn('"codex-remote-control-refresh.path"', cli)
        self.assertIn("Codex native Remote Control daemon", cli)
        playbook = (ROOT / "ansible/local.yml").read_text()
        self.assertRegex(playbook, r"(?s)Apply portable configuration.*?- codex")

    def test_meshcentral_generated_command_is_parsed_without_shell_execution(self):
        module = runpy.run_path(str(DOT))
        parse = module["parse_meshcentral_install_command"]
        mesh_id = "a" * 31 + "@" + "b" * 31 + "$"
        command = (
            '(wget "https://mc.example.test/meshagents?script=1" '
            '-O ./meshinstall.sh || wget '
            '"https://mc.example.test/meshagents?script=1" '
            '-O ./meshinstall.sh --no-proxy) && '
            'chmod 755 ./meshinstall.sh && sudo -E ./meshinstall.sh '
            f"https://mc.example.test '{mesh_id}'"
        )
        self.assertEqual(
            parse(command),
            {
                "schema_version": 1,
                "server_url": "https://mc.example.test",
                "installer_url": "https://mc.example.test/meshagents?script=1",
                "mesh_id": mesh_id,
            },
        )

    def test_meshcentral_enrollment_rejects_insecure_or_cross_origin_urls(self):
        module = runpy.run_path(str(DOT))
        normalize = module["normalize_meshcentral_enrollment"]
        error = module["DotError"]
        baseline = {
            "schema_version": 1,
            "server_url": "https://mc.example.test",
            "installer_url": "https://mc.example.test/meshagents?script=1",
            "mesh_id": "a" * 64,
        }
        for changes in (
            {"server_url": "http://mc.example.test"},
            {"server_url": "https://mc.example.test/path"},
            {"installer_url": "https://evil.example/meshagents?script=1"},
            {"mesh_id": "a" * 63},
            {"mesh_id": "a" * 63 + "/"},
        ):
            with self.subTest(changes=changes), self.assertRaises(error):
                normalize({**baseline, **changes})

    def test_meshcentral_native_linux_fallback_validates_settings(self):
        module = runpy.run_path(str(DOT))
        install = module["install_meshcentral_enrollment"]
        raw_mesh_id = bytes(range(96))
        mesh_id = (
            module["base64"]
            .b64encode(raw_mesh_id)
            .decode()
            .replace("+", "@")
            .replace("/", "$")
        )
        enrollment = {
            "schema_version": 1,
            "server_url": "https://mc.example.test",
            "installer_url": "https://mc.example.test/meshagents?script=1",
            "mesh_id": mesh_id,
        }
        downloads = []

        def fake_download(url, destination, *, private_url=False):
            downloads.append((url, destination.name, private_url))
            if destination.name == "meshinstall.sh":
                return False
            if destination.name == "meshagent":
                destination.write_bytes(b"\x7fELF" + b"agent")
            else:
                destination.write_text(
                    "MeshName=Personal\n"
                    f"MeshID=0x{raw_mesh_id.hex()}\n"
                    f"ServerID={'A' * 96}\n"
                    "MeshServer=wss://mc.example.test:443/agent.ashx\n"
                )
            return True

        run_mock = mock.Mock(
            return_value=subprocess.CompletedProcess([], 0, stdout="", stderr="")
        )
        with mock.patch.dict(
            install.__globals__,
            {
                "download_meshcentral_asset": fake_download,
                "meshcentral_linux_agent_id": lambda: 6,
                "run": run_mock,
            },
        ):
            install(enrollment)

        self.assertIn(
            ("https://mc.example.test/meshagents?id=6", "meshagent", False),
            downloads,
        )
        self.assertTrue(
            any(name == "meshagent.msh" and private for _, name, private in downloads)
        )
        command = run_mock.call_args.args[0]
        self.assertEqual(command[0], "sudo")
        self.assertEqual(command[-2:], ["-fullinstall", "--copy-msh=1"])

    def test_meshcentral_native_settings_reject_wrong_group(self):
        module = runpy.run_path(str(DOT))
        validate = module["validate_meshcentral_settings"]
        error = module["DotError"]
        raw_mesh_id = bytes(range(96))
        mesh_id = (
            module["base64"]
            .b64encode(raw_mesh_id)
            .decode()
            .replace("+", "@")
            .replace("/", "$")
        )
        enrollment = {
            "server_url": "https://mc.example.test",
            "mesh_id": mesh_id,
        }
        with tempfile.TemporaryDirectory() as directory:
            settings = Path(directory) / "meshagent.msh"
            settings.write_text(
                "MeshID=0x" + ("F" * 192) + "\n"
                "ServerID=" + ("A" * 96) + "\n"
                "MeshServer=wss://mc.example.test:443/agent.ashx\n"
            )
            with self.assertRaises(error):
                validate(settings, enrollment)

    def test_kubuntu_meshcentral_integration_is_explicit_and_documented(self):
        profile = json.loads((ROOT / "profiles/kubuntu-laptop.yml").read_text())
        self.assertTrue(profile["features"]["meshcentral_agent"])
        self.assertIn(
            "tasks/meshcentral.yml",
            (ROOT / "ansible/local.yml").read_text(),
        )
        task = (ROOT / "ansible/tasks/meshcentral.yml").read_text()
        self.assertIn("meshagent.service", task)
        self.assertNotIn("mesh_id", task)
        docs = (ROOT / "docs/meshcentral.md").read_text()
        self.assertIn("dotfiles meshcentral enroll", docs)
        self.assertIn("never evaluated by a shell", docs)
        self.assertIn("does not depend on Bitwarden", docs)
        cli = DOT.read_text()
        self.assertIn(
            'if action in {"enroll", "enroll-and-store"}:',
            cli,
        )
        self.assertIn(
            'getpass.getpass("MeshCentral Linux install command: ")',
            cli,
        )
        self.assertIn('if action == "enroll-and-store":', cli)
        self.assertIn(
            'choices=["status", "enroll", "enroll-stored", "enroll-and-store"]',
            cli,
        )
        self.assertIn('if action in {"enroll", "enroll-and-store"}:', cli)
        self.assertIn("install_meshcentral_enrollment(enrollment)", cli)
        self.assertIn('getattr(args, "install_command_stdin", False)', cli)
        self.assertIn('"--install-command-stdin"', cli)

    def test_bw_session_logs_in_when_cli_is_unauthenticated(self):
        module = runpy.run_path(str(DOT))
        bw_session = module["bw_session"]
        globals_ = bw_session.__globals__
        commands = []

        def fake_run(command, **_kwargs):
            commands.append(command)
            return subprocess.CompletedProcess(
                command, 0, stdout='{"status":"unauthenticated"}\n', stderr=""
            )

        def fake_subprocess_run(command, **_kwargs):
            commands.append(command)
            return subprocess.CompletedProcess(
                command, 0, stdout="fresh-session\n", stderr=""
            )

        with (
            mock.patch.dict(
                globals_,
                {
                    "run": fake_run,
                    "require_commands": lambda *_args, **_kwargs: None,
                },
            ),
            mock.patch.object(
                globals_["subprocess"], "run", side_effect=fake_subprocess_run
            ),
            mock.patch.dict(
                os.environ,
                {"BW_SESSION": "", "DOTFILES_BW_LOCK_AFTER_USE": ""},
            ),
        ):
            self.assertEqual(bw_session(), ("fresh-session", False))

        self.assertEqual(commands[-1], ["bw", "login", "--raw"])

    def test_bw_session_recovers_from_stale_cli_crypto_state(self):
        module = runpy.run_path(str(DOT))
        bw_session = module["bw_session"]
        globals_ = bw_session.__globals__
        unlock = mock.Mock(return_value=("recovered-session", 0))

        def fake_run(command, **_kwargs):
            return subprocess.CompletedProcess(
                command,
                0,
                stdout=(
                    '{"status":"locked",'
                    '"userEmail":"person@example.test"}\n'
                ),
                stderr="",
            )

        with (
            mock.patch.dict(
                globals_,
                {
                    "run": fake_run,
                    "require_commands": lambda *_args, **_kwargs: None,
                    "_bw_unlock_session": unlock,
                },
            ),
            mock.patch.dict(
                os.environ,
                {"BW_SESSION": "", "DOTFILES_BW_LOCK_AFTER_USE": ""},
            ),
        ):
            self.assertEqual(bw_session(), ("recovered-session", False))

        unlock.assert_called_once_with("person@example.test")

    def test_bw_unlock_uses_an_anonymous_password_pipe(self):
        module = runpy.run_path(str(DOT))
        unlock = module["_bw_unlock_session"]
        globals_ = unlock.__globals__
        completed = subprocess.CompletedProcess(
            ["bw", "unlock"], 0, stdout="safe-session\n", stderr=""
        )
        with (
            mock.patch.object(globals_["getpass"], "getpass", return_value="private"),
            mock.patch.object(globals_["os"], "pipe", return_value=(50, 51)),
            mock.patch.object(globals_["os"], "write") as write,
            mock.patch.object(globals_["os"], "close") as close,
            mock.patch.object(
                globals_["subprocess"], "run", return_value=completed
            ) as process_run,
        ):
            self.assertEqual(unlock(), ("safe-session", 0))

        write.assert_called_once_with(51, b"private\n")
        self.assertEqual(close.call_args_list, [mock.call(51), mock.call(50)])
        command = process_run.call_args.args[0]
        self.assertEqual(
            command,
            [
                "bw",
                "unlock",
                "--passwordfile",
                "/proc/self/fd/50",
                "--raw",
            ],
        )
        self.assertEqual(process_run.call_args.kwargs["pass_fds"], (50,))
        self.assertNotIn("private", repr(process_run.call_args))

    def test_bw_unlock_reuses_password_for_stale_login_recovery(self):
        module = runpy.run_path(str(DOT))
        unlock = module["_bw_unlock_session"]
        globals_ = unlock.__globals__
        password_session = mock.Mock(
            side_effect=[(None, 1), ("recovered-session", 0)]
        )
        run = mock.Mock()
        with (
            mock.patch.object(globals_["getpass"], "getpass", return_value="private"),
            mock.patch.dict(
                globals_,
                {"_bw_password_session": password_session, "run": run},
            ),
        ):
            self.assertEqual(
                unlock("person@example.test"),
                ("recovered-session", 0),
            )

        self.assertEqual(
            password_session.call_args_list,
            [
                mock.call("unlock", "private"),
                mock.call("login", "private", email="person@example.test"),
            ],
        )
        run.assert_called_once_with(["bw", "logout"], check=False, capture=True)

    def test_bw_session_reuses_existing_in_process_session(self):
        module = runpy.run_path(str(DOT))
        bw_session = module["bw_session"]
        globals_ = bw_session.__globals__

        def fake_run(command, **_kwargs):
            return subprocess.CompletedProcess(
                command, 0, stdout='{"status":"unlocked"}\n', stderr=""
            )

        with (
            mock.patch.dict(
                globals_,
                {
                    "run": fake_run,
                    "require_commands": lambda *_args, **_kwargs: None,
                },
            ),
            mock.patch.object(globals_["subprocess"], "run") as process_run,
            mock.patch.dict(
                os.environ,
                {
                    "BW_SESSION": "existing-session",
                    "DOTFILES_BW_LOCK_AFTER_USE": "1",
                },
            ),
        ):
            self.assertEqual(bw_session(), ("existing-session", False))
            process_run.assert_not_called()

    def test_bw_session_can_lock_after_use_when_explicitly_requested(self):
        module = runpy.run_path(str(DOT))
        bw_session = module["bw_session"]
        globals_ = bw_session.__globals__
        status = subprocess.CompletedProcess(
            ["bw", "status"],
            0,
            stdout='{"status":"unauthenticated"}',
            stderr="",
        )
        with (
            mock.patch.dict(
                globals_,
                {
                    "run": mock.Mock(return_value=status),
                    "require_commands": lambda *_args, **_kwargs: None,
                    "_bw_capture_session": lambda _action: ("fresh-session", 0),
                },
            ),
            mock.patch.dict(
                os.environ,
                {"BW_SESSION": "", "DOTFILES_BW_LOCK_AFTER_USE": "1"},
            ),
        ):
            self.assertEqual(bw_session(), ("fresh-session", True))

    def test_profiles_are_parseable(self):
        for path in (ROOT / "profiles").glob("*.yml"):
            self.assertEqual(json.loads(path.read_text())["schema_version"], 1)

    def test_panel_profiles_are_complete_and_distinct(self):
        manifest = json.loads(
            (ROOT / "config/kde/panel-profiles.json").read_text()
        )
        self.assertEqual(manifest["default"], "windows-classic")
        self.assertEqual(
            list(manifest["profiles"]),
            [
                "windows-classic",
                "windows-refined",
                "centered-compact",
                "unified-pill",
            ],
        )
        profiles = manifest["profiles"]
        self.assertEqual(manifest["launcher_icon"], "windows11")
        self.assertEqual(
            manifest["launchers"],
            [
                "applications:google-chrome.desktop",
                "applications:com.mitchellh.ghostty.desktop",
                "applications:chatgpt.desktop",
                "applications:md.obsidian.Obsidian.desktop",
                "applications:code.desktop",
            ],
        )
        self.assertEqual(
            manifest["tray"]["shown_items"],
            [
                "org.kde.plasma.networkmanagement",
                "org.kde.plasma.volume",
                "org.kde.plasma.battery",
            ],
        )
        self.assertNotIn(
            "Bitwarden_status_icon_1",
            manifest["tray"]["hidden_items"],
        )
        self.assertEqual(profiles["windows-refined"]["width_percent"], 94)
        self.assertEqual(profiles["centered-compact"]["width_percent"], 62)
        self.assertTrue(
            all(profile["task_manager"] == "icons" for profile in profiles.values())
        )
        self.assertEqual(profiles["unified-pill"]["length_mode"], "fit")
        self.assertFalse(profiles["unified-pill"]["spacers"])
        self.assertTrue(
            all("launcher_icon" not in profile for profile in profiles.values())
        )
        cli = DOT.read_text()
        self.assertIn('panel.lengthMode = cfg.length_mode', cli)
        self.assertIn('panel.floating = cfg.floating', cli)
        self.assertIn('"launchers": ",".join(manifest["launchers"])', cli)
        self.assertIn("if (liveLaunchers) launchers = liveLaunchers", cli)
        self.assertIn("def live_panel_launchers()", cli)
        self.assertNotIn('firstSpacer = panel.addWidget', cli)
        self.assertIn('ds[i].wallpaperPlugin = "org.kde.color"', cli)
        self.assertIn(
            '.dotfiles-never-show-desktop-icons',
            cli,
        )
        self.assertIn('return False, "widget order does not match"', cli)
        self.assertIn(
            'return False, "always-hidden tray icons do not match"',
            cli,
        )
        self.assertIn('"Save taskbar preferences"', cli)
        self.assertIn('"Check taskbar and System Tray"', cli)
        self.assertIn('panel_sub.add_parser("save")', cli)

    def test_panel_list_uses_classic_as_the_host_default(self):
        with tempfile.TemporaryDirectory() as directory:
            env = os.environ.copy()
            env["XDG_CONFIG_HOME"] = directory
            result = subprocess.run(
                [str(DOT), "panel", "list"],
                text=True,
                capture_output=True,
                env=env,
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("* windows-classic", result.stdout)
        self.assertIn("windows-refined", result.stdout)
        self.assertIn("centered-compact", result.stdout)
        self.assertIn("unified-pill", result.stdout)

    def test_kde_normalization_ignores_runtime_shortcut_residue(self):
        normalize = runpy.run_path(str(DOT))["portable_kde_content"]
        tracked = b"""[kwin]\ndot-dolphin=Meta+E,none,Open Dolphin\nOther=Value\n\n[plasmashell]\nmanage activities=none,Meta+Q,Show Activity Switcher\nactivate widget 3=,none,Activate Launcher\n"""
        live = b"""[plasmashell]\nactivate widget 230=,none,Activate Launcher\nmanage activities=,Meta+Q,Show Activity Switcher\n\n[kwin]\nOther=Value\ndot-dolphin=Meta+E,none,Open Dolphin\n\n[services][com.mitchellh.ghostty.desktop]\n_launch=\n"""
        self.assertEqual(
            normalize(".config/kglobalshortcutsrc", tracked),
            normalize(".config/kglobalshortcutsrc", live),
        )

    def test_unknown_profile_is_actionable(self):
        result = self.run_dot("doctor", "--profile", "does-not-exist")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Cannot read", result.stderr)

    def test_windows_profile_does_not_install(self):
        profile = json.loads((ROOT / "profiles/windows-host.yml").read_text())
        self.assertTrue(profile["features"]["windows_inventory_only"])

    def test_package_apply_explains_missing_desktop_and_noninteractive_sudo(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fake_bin = root / "bin"
            fake_bin.mkdir()
            (fake_bin / "sudo").write_text("#!/bin/sh\nexit 1\n")
            (fake_bin / "ansible-playbook").write_text("#!/bin/sh\nexit 99\n")
            # Never discover the real desktop or show authentication UI in tests.
            (fake_bin / "systemctl").write_text("#!/bin/sh\nexit 1\n")
            (fake_bin / "kdialog").write_text("#!/bin/sh\nexit 99\n")
            (fake_bin / "sudo").chmod(0o755)
            (fake_bin / "ansible-playbook").chmod(0o755)
            (fake_bin / "systemctl").chmod(0o755)
            (fake_bin / "kdialog").chmod(0o755)
            env = os.environ.copy()
            env.pop("DISPLAY", None)
            env.pop("WAYLAND_DISPLAY", None)
            env["DOTFILES_AUTH_MODE"] = "auto"
            env["HOME"] = str(root / "home")
            env["XDG_STATE_HOME"] = str(root / "state")
            env["PATH"] = os.pathsep.join(
                [str(fake_bin), "/home/linuxbrew/.linuxbrew/bin", "/usr/bin", "/bin"]
            )
            for profile, tag in (
                ("wsl-personal", "packages"),
                ("kubuntu-laptop", "clipboard"),
                ("kubuntu-desktop", "memory"),
                ("kubuntu-laptop", "power"),
                ("kubuntu-laptop", "instant-connect-key"),
            ):
                with self.subTest(profile=profile, tag=tag):
                    result = subprocess.run(
                        [
                            str(DOT),
                            "apply",
                            "--profile",
                            profile,
                            "--tags",
                            tag,
                        ],
                        text=True,
                        capture_output=True,
                        stdin=subprocess.DEVNULL,
                        env=env,
                    )
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(
                        "requires a desktop session and kdialog",
                        result.stderr,
                    )

    def test_update_receipt_reports_only_actual_version_changes(self):
        module = runpy.run_path(str(DOT))
        render = module["render_update_receipt"]
        before = {
            ("APT", "curl"): "1.0",
            ("APT", "unchanged"): "3.0",
            ("Homebrew", "fzf"): "0.74.2",
            ("Snap", "removed-app"): "5.0",
        }
        after = {
            ("APT", "curl"): "2.0",
            ("APT", "unchanged"): "3.0",
            ("APT", "new-package"): "1.0",
            ("Homebrew", "fzf"): "0.74.3",
        }
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            render(before, after, {"APT", "Homebrew", "Snap"})
        receipt = output.getvalue()
        self.assertIn("Update receipt", receipt)
        self.assertIn("curl: 1.0 -> 2.0", receipt)
        self.assertIn("new-package: not installed -> 1.0", receipt)
        self.assertIn("fzf: 0.74.2 -> 0.74.3", receipt)
        self.assertIn("removed-app: 5.0 -> removed", receipt)
        self.assertNotIn("unchanged", receipt)
        self.assertIn("4 installed version change(s)", receipt)

    def test_interactive_package_apply_asks_ansible_for_become_password(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fake_bin = root / "bin"
            fake_bin.mkdir()
            ansible_marker = root / "ansible-ran"
            ansible_args = root / "ansible-args"
            (fake_bin / "sudo-rs").write_text("#!/bin/sh\nexit 99\n")
            # This privilege-routing test must not inspect or close real apps.
            (fake_bin / "pgrep").write_text("#!/bin/sh\nexit 1\n")
            (fake_bin / "pgrep").chmod(0o755)
            (fake_bin / "sudo").symlink_to(fake_bin / "sudo-rs")
            (fake_bin / "ansible-playbook").write_text(
                "#!/bin/sh\n"
                'printf "%s\\n" "$@" > "$DOT_TEST_ANSIBLE_ARGS"\n'
                'touch "$DOT_TEST_ANSIBLE_MARKER"\n'
            )
            (fake_bin / "sudo-rs").chmod(0o755)
            (fake_bin / "ansible-playbook").chmod(0o755)
            env = os.environ.copy()
            env["HOME"] = str(root / "home")
            env["XDG_STATE_HOME"] = str(root / "state")
            env["DOT_TEST_ANSIBLE_MARKER"] = str(ansible_marker)
            env["DOT_TEST_ANSIBLE_ARGS"] = str(ansible_args)
            env["PATH"] = os.pathsep.join(
                [str(fake_bin), "/home/linuxbrew/.linuxbrew/bin", "/usr/bin", "/bin"]
            )
            for tag in ("memory", "codex", "virtualization"):
                with self.subTest(tag=tag):
                    ansible_marker.unlink(missing_ok=True)
                    ansible_args.unlink(missing_ok=True)
                    pid, fd = pty.fork()
                    if pid == 0:
                        os.execve(
                            str(DOT),
                            [
                                str(DOT),
                                "apply",
                                "--profile",
                                "kubuntu-desktop",
                                "--tags",
                                tag,
                            ],
                            env,
                        )
                    output = bytearray()
                    while True:
                        try:
                            chunk = os.read(fd, 4096)
                        except OSError:
                            break
                        if not chunk:
                            break
                        output.extend(chunk)
                    _, status = os.waitpid(pid, 0)
                    os.close(fd)
                    self.assertEqual(
                        os.waitstatus_to_exitcode(status),
                        0,
                        output.decode(errors="replace"),
                    )
                    self.assertTrue(ansible_marker.exists())
                    arguments = ansible_args.read_text().splitlines()
                    self.assertIn("--ask-become-pass", arguments)
                    self.assertIn("sudo_rs", arguments)
                    self.assertIn(b"Administrator access is required", output)

    def test_sudo_rs_become_plugin_matches_wrapped_prompt_prefix(self):
        plugin = (ROOT / "ansible/become_plugins/sudo_rs.py").read_text()
        self.assertIn('self.prompt = f"[sudo: {self.prompt}]"', plugin)
        self.assertIn('name = "sudo_rs"', plugin)
        self.assertIn("default: -H -S", plugin)
        self.assertNotIn("default: -H -S -n", plugin)
        dotfiles = DOT.read_text()
        self.assertIn('Path("/usr/lib/cargo/bin/sudo")', dotfiles)
        self.assertIn('["--become-method", "sudo_rs"]', dotfiles)
        self.assertIn('apply_env["ANSIBLE_CONFIG"]', dotfiles)
        config = (ROOT / "ansible/ansible.cfg").read_text()
        self.assertIn("become_plugins = become_plugins", config)
        self.assertNotIn("become_ask_pass", config)

    def test_codex_manifest_tracks_official_stable_channel(self):
        manifest = json.loads((ROOT / "packages/codex.yml").read_text())
        self.assertEqual(manifest["schema_version"], 1)
        self.assertEqual(manifest["channel"], "stable")
        self.assertEqual(
            manifest["installer_url"],
            "https://chatgpt.com/codex/install.sh",
        )
        self.assertNotIn("release", manifest)
        self.assertNotIn("installer_sha256", manifest)

    def test_vite_plus_ensure_upgrades_legacy_cli_before_setting_policy(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            vp_home = home / ".vite-plus"
            release = vp_home / "0.3.0/bin"
            release.mkdir(parents=True)
            (vp_home / "bin").mkdir()
            vp = release / "vp"
            vp.write_text("""#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
home = Path(os.environ['VP_HOME'])
args = sys.argv[1:]
with (home / 'calls').open('a') as log:
    log.write(' '.join(args) + '\\n')
upgraded = (home / 'upgraded').exists()
if args == ['--version']:
    print('vp v1.0.0' if upgraded else 'vp v0.3.0')
elif args == ['env', 'on', '--help']:
    print('Usage: vp env on [node|pm]' if upgraded else 'Usage: vp env on')
elif args == ['upgrade', '--tag', 'latest']:
    (home / 'upgraded').touch()
elif args == ['env', 'on', 'pm'] and upgraded:
    config = json.loads((home / 'config.json').read_text())
    config['packageManagerShimModes'] = dict.fromkeys(['bun', 'npm', 'pnpm', 'yarn'], 'managed')
    (home / 'config.json').write_text(json.dumps(config))
else:
    sys.exit(2)
""")
            vp.chmod(0o755)
            (vp_home / "bin/vp").symlink_to(vp)
            (vp_home / "env").touch()
            (vp_home / "config.json").write_text('{"shimMode":"system","other":true}')
            env = dict(os.environ, HOME=str(home), VP_HOME=str(vp_home))
            installer = ROOT / "scripts/install-vite-plus"
            first = subprocess.run([installer, "--ensure"], env=env, capture_output=True, text=True)
            self.assertEqual(first.returncode, 0, first.stderr)
            calls = (vp_home / "calls").read_text().splitlines()
            self.assertLess(calls.index("upgrade --tag latest"), calls.index("env on pm"))
            config = json.loads((vp_home / "config.json").read_text())
            self.assertEqual(config["shimMode"], "system")
            self.assertTrue(config["other"])
            (vp_home / "calls").write_text("")
            for mode in ("--ensure", "--check"):
                result = subprocess.run([installer, mode], env=env, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn("upgrade", (vp_home / "calls").read_text())
            self.assertNotIn("env on", (vp_home / "calls").read_text())

    def test_vite_plus_manifest_tracks_official_stable_channel(self):
        manifest = json.loads((ROOT / "packages/vite-plus.yml").read_text())
        self.assertEqual(manifest["schema_version"], 1)
        self.assertEqual(manifest["channel"], "stable")
        self.assertEqual(manifest["installer_url"], "https://vite.plus")
        self.assertEqual(
            manifest["package_manager_modes"],
            {
                "bun": "managed",
                "npm": "managed",
                "pnpm": "managed",
                "yarn": "managed",
            },
        )
        self.assertNotIn("release", manifest)
        self.assertNotIn("installer_sha256", manifest)
        installer = (ROOT / "scripts/install-vite-plus").read_text()
        self.assertIn('"$vp_path" env on pm', installer)
        self.assertIn('config.get("packageManagerShimModes")', installer)

    def test_chatgpt_desktop_is_opt_in_and_uses_openai_repository(self):
        profile = json.loads((ROOT / "profiles/kubuntu-laptop.yml").read_text())
        catalog = json.loads((ROOT / "packages/catalog.yml").read_text())
        role = (ROOT / "ansible/tasks/chatgpt.yml").read_text()
        playbook = (ROOT / "ansible/local.yml").read_text()
        key = ROOT / "config/apt/chatgpt-archive-keyring.asc"
        source = ROOT / "config/apt/chatgpt.sources"

        self.assertFalse(profile["features"]["chatgpt_desktop"])
        self.assertNotIn("chatgpt", profile["packages"]["apt"])
        self.assertEqual(catalog["tools"]["chatgpt"]["provider"], "apt")
        self.assertIn("tasks/chatgpt.yml", playbook)
        self.assertIn(
            "https://persistent.oaistatic.com/codex-app-prod/linux/deb",
            source.read_text(),
        )
        self.assertIn("3BFA0E4AE8B8CC16A2D9BA684A3B4A566C4660E4", role)
        self.assertIn("state: latest", role)
        self.assertTrue(key.is_file())
        self.assertIn("BEGIN PGP PUBLIC KEY BLOCK", key.read_text())
        self.assertIn("Architectures: amd64", source.read_text())

    def test_kubuntu_and_wsl_own_native_docker_engine(self):
        for name in ("kubuntu-laptop", "wsl-personal", "wsl-work"):
            profile = json.loads((ROOT / f"profiles/{name}.yml").read_text())
            self.assertTrue(profile["features"]["docker_engine"])
        for name in ("wsl-personal", "wsl-work"):
            profile = json.loads((ROOT / f"profiles/{name}.yml").read_text())
            self.assertNotIn("docker", profile["packages"]["brew"])
            self.assertNotIn("docker-compose", profile["packages"]["brew"])

    def test_kubuntu_manages_interactive_memory_pressure(self):
        profile = json.loads((ROOT / "profiles/kubuntu-laptop.yml").read_text())
        playbook = (ROOT / "ansible/local.yml").read_text()
        task = (ROOT / "ansible/tasks/memory.yml").read_text()
        zram = (ROOT / "config/systemd/zram-generator.conf").read_text()
        oomd = (
            ROOT / "config/systemd/oomd/60-dotfiles-desktop.conf"
        ).read_text()
        user_slice = (
            ROOT
            / "config/systemd/system/user.slice.d/60-dotfiles-oomd.conf"
        ).read_text()
        cli = DOT.read_text()

        self.assertTrue(profile["features"]["memory_pressure_protection"])
        self.assertIn("tasks/memory.yml", playbook)
        self.assertIn("systemd-zram-generator", task)
        self.assertIn("systemd-oomd", task)
        self.assertIn("dev-zram0.swap", task)
        self.assertIn("zram-size = min(ram / 2, 8192)", zram)
        self.assertIn("compression-algorithm = zstd", zram)
        self.assertIn("swap-priority = 100", zram)
        self.assertIn("SwapUsedLimit=80%", oomd)
        self.assertIn("DefaultMemoryPressureLimit=50%", oomd)
        self.assertIn("ManagedOOMSwap=kill", user_slice)
        self.assertIn("ManagedOOMMemoryPressure=kill", user_slice)
        self.assertIn('get("memory_pressure_protection")', cli)
        self.assertIn("Compressed swap", cli)

    def test_workstation_swap_is_additive_and_desktop_only(self):
        playbook = (ROOT / "ansible/local.yml").read_text()
        block = playbook.split("file: tasks/workstation-swap.yml", 1)[1].split("\n\n", 1)[0]
        self.assertIn('when: dot_profile == "kubuntu-desktop"', block)
        task = (ROOT / "ansible/tasks/workstation-swap.yml").read_text()
        self.assertIn("creates: /workstationswap", task)
        self.assertIn("mkswap --file --size 64G", task)
        self.assertNotIn("swapoff", task)
        self.assertNotIn("/swapfile", task)
        self.assertIn("Priority=10", task)
        self.assertLess(task.index("state: started"), task.index("SwapUsedLimit=95%"))
        self.assertIn("state: reloaded", task)

    def test_kubuntu_manages_increased_inotify_capacity(self):
        profile = json.loads((ROOT / "profiles/kubuntu-laptop.yml").read_text())
        playbook = (ROOT / "ansible/local.yml").read_text()
        task = (ROOT / "ansible/tasks/inotify.yml").read_text()
        sysctl = (
            ROOT / "config/sysctl.d/60-dotfiles-inotify.conf"
        ).read_text()

        self.assertTrue(profile["features"]["inotify_capacity"])
        self.assertIn("tasks/inotify.yml", playbook)
        self.assertIn("/etc/sysctl.d/60-dotfiles-inotify.conf", task)
        self.assertIn("sysctl, --load=/etc/sysctl.d/60-dotfiles-inotify.conf", task)
        self.assertIn("fs.inotify.max_user_watches = 524288", sysctl)

    def test_tailscale_runs_on_native_hosts_not_inside_wsl(self):
        kubuntu = json.loads((ROOT / "profiles/kubuntu-laptop.yml").read_text())
        windows = json.loads((ROOT / "profiles/windows-host.yml").read_text())
        catalog = json.loads((ROOT / "packages/catalog.yml").read_text())
        role = (ROOT / "ansible/tasks/tailscale.yml").read_text()
        local = (ROOT / "ansible/local.yml").read_text()
        systray = (
            ROOT / "config/tailscale/tailscale-systray.desktop"
        ).read_text()
        cli = DOT.read_text()
        git_config = (ROOT / "config/git/default.gitconfig").read_text()

        self.assertTrue(kubuntu["features"]["tailscale"])
        self.assertIn("tailscale", kubuntu["packages"]["apt"])
        self.assertIn("Tailscale.Tailscale", windows["packages"]["winget"])
        self.assertEqual(catalog["tools"]["tailscale"]["provider"], "apt")
        for name in ("wsl-personal", "wsl-work"):
            profile = json.loads((ROOT / f"profiles/{name}.yml").read_text())
            self.assertFalse(profile["features"].get("tailscale", False))
            self.assertNotIn("tailscale", profile["packages"]["apt"])

        self.assertIn("https://pkgs.tailscale.com/stable/ubuntu", role)
        self.assertIn("2596A99EAAB33821893C0A79458CA832957F5868", role)
        self.assertIn("state: latest", role)
        self.assertIn("name: tailscaled", role)
        self.assertIn("sudo tailscale up", role)
        self.assertIn("tailscale, get, operator", role)
        self.assertIn(
            'tailscale, set, "--operator={{ ansible_facts[\'user_id\'] }}"', role
        )
        portable_apply = local.split("- name: Apply portable configuration", 1)[1].split(
            "- name: Configure native application window frames", 1
        )[0]
        self.assertIn("- screenshots", portable_apply)
        self.assertIn("- tailscale", portable_apply)
        self.assertNotIn("auth-key", role)
        self.assertNotIn("tailscale up --authkey", role)
        self.assertIn("Exec=tailscale systray", systray)
        self.assertIn("OnlyShowIn=KDE;", systray)
        self.assertIn(
            'ROOT / "config/tailscale/tailscale-systray.desktop"', cli
        )
        self.assertIn(
            'Path.home() / ".config/autostart/tailscale-systray.desktop"',
            cli,
        )
        self.assertIn('"Tailscale enrollment"', cli)
        self.assertIn("editor = nvim", git_config)

    def test_rustdesk_is_an_outbound_only_kubuntu_client(self):
        kubuntu = json.loads((ROOT / "profiles/kubuntu-laptop.yml").read_text())
        local = (ROOT / "ansible/local.yml").read_text()
        task = (ROOT / "ansible/tasks/rustdesk-client.yml").read_text()
        installer = (ROOT / "scripts/install-rustdesk-client").read_text()
        docs = (ROOT / "docs/rustdesk.md").read_text()
        cli = (ROOT / "bin/dotfiles").read_text()
        desktop = (ROOT / "config/rustdesk/rustdesk-client.desktop").read_text()
        launcher = (ROOT / "config/rustdesk/rustdesk-client").read_text()

        self.assertTrue(kubuntu["features"]["rustdesk_client"])
        self.assertIn("tasks/rustdesk-client.yml", local)
        self.assertIn("install-rustdesk-client", task)
        self.assertIn('stable-asset" rustdesk', installer)
        self.assertIn('asset="rustdesk-$version-x86_64.AppImage"', installer)
        self.assertIn("sha256sum --check --status", installer)
        self.assertIn("--appimage-extract", installer)
        self.assertIn('cmp -s -- - "$launcher"', installer)
        self.assertIn("systemctl is-enabled --quiet rustdesk.service", installer)
        self.assertIn("dpkg-query", installer)
        self.assertNotIn("rustdesk.service", local)
        self.assertIn("does not install, enable, or start", docs)
        self.assertIn('"RustDesk client"', cli)
        self.assertIn('Exec=/bin/sh -lc "exec ~/.local/bin/rustdesk"', desktop)
        self.assertIn("kscreen-doctor -o", launcher)
        self.assertIn("sed $'s/\\033\\\\[[0-9;]*m//g'", launcher)
        self.assertIn('export GDK_SCALE="${GDK_SCALE:-$scale}"', launcher)
        self.assertIn('exec "@APP_RUN@" "$@"', launcher)

    def test_nomachine_is_private_to_the_kubuntu_tailnet(self):
        kubuntu = json.loads((ROOT / "profiles/kubuntu-laptop.yml").read_text())
        local = (ROOT / "ansible/local.yml").read_text()
        task = (ROOT / "ansible/tasks/nomachine.yml").read_text()
        readiness = (ROOT / "scripts/wait-nomachine-tailscale").read_text()
        docs = (ROOT / "docs/nomachine.md").read_text()
        display = (ROOT / "scripts/nomachine-display").read_text()
        self.assertIn("_linux nomachine-display", display)
        remote_panel = (ROOT / "scripts/remote-panel").read_text()
        self.assertIn("_linux remote-panel", remote_panel)
        client = (ROOT / "scripts/nomachine-client").read_text()
        self.assertIn("_linux nomachine-client", client)
        microphone = (ROOT / "scripts/nomachine-microphone-guard").read_text()
        self.assertIn("_linux nomachine-microphone-guard", microphone)
        desktop = (ROOT / "config/nomachine/NoMachine-base.desktop").read_text()
        session_desktop = (
            ROOT / "config/nomachine/NoMachine-nxs.desktop"
        ).read_text()

        self.assertTrue(kubuntu["features"]["nomachine"])
        self.assertIn("Create the NoMachine systemd drop-in directory", task)
        self.assertIn("path: /etc/systemd/system/nxserver.service.d", task)
        self.assertIn("20-tailscale.conf", task)
        self.assertIn("ExecStartPre=/usr/local/libexec/wait-nomachine-tailscale 45", task)
        self.assertIn("ip -4 address show dev tailscale0", readiness)
        self.assertIn("tasks/nomachine.yml", local)
        self.assertIn("tailscale, ip, -4", task)
        self.assertIn("NoMachine was not installed", task)
        self.assertIn("failed_when: false", task)
        self.assertIn("NXDListenAddress", task)
        self.assertIn("NXUDPPort", task)
        self.assertIn("interface_in: tailscale0", task)
        self.assertIn('port: "4011:4999"', task)
        self.assertIn("state: enabled", task)
        self.assertIn("EnableLocalNetworkBroadcast", task)
        self.assertIn("EnableNetwork", task)
        self.assertIn("EnableUPnP", task)
        self.assertIn("UserScriptAfterSessionStart", task)
        self.assertIn("UserScriptAfterSessionDisconnect", task)
        self.assertIn("UserScriptAfterRemoteResize", task)
        self.assertIn("nomachine-display-connect", task)
        self.assertIn("nomachine-display-disconnect", task)
        self.assertIn("EnableScreenBlanking", task)
        self.assertIn("EnableScreenBlankingEffect", task)
        self.assertIn("EnableLockScreen", task)
        self.assertIn("gamescope", task)
        self.assertIn("nomachine-client", task)
        self.assertIn("previous hiding mode", docs)
        self.assertIn("physical monitor", docs)
        self.assertIn("including icons and controls", task)
        self.assertIn("nomachine-microphone-guard", task)
        self.assertIn("~/.local/bin/nomachine-client", desktop)
        self.assertIn("~/.local/bin/nomachine-client", session_desktop)
        self.assertNotIn("Exec=nomachine-client", desktop)
        self.assertIn('value: "0"', task)
        self.assertIn("local keyboard and mouse remain active", docs)
        self.assertIn("restored after the last session", docs)
        self.assertIn("sha256:", task)
        self.assertIn("nx://", task)
        self.assertIn("dotfiles apply --profile kubuntu-laptop --tags nomachine", docs)

    def test_kubuntu_desktop_manages_private_native_krdp(self):
        module = runpy.run_path(str(DOT))
        desktop = module["load_profile"]("kubuntu-desktop")
        laptop = module["load_profile"]("kubuntu-laptop")
        playbook = (ROOT / "ansible/local.yml").read_text()
        task = (ROOT / "ansible/tasks/krdp.yml").read_text()
        server = (ROOT / "scripts/krdp-server").read_text()
        client = (ROOT / "config/rdp/krdp-client").read_text()
        client_desktop = (
            ROOT / "config/rdp/io.github.doview.dotfiles.krdp.desktop"
        ).read_text()
        panel_watch = (ROOT / "scripts/krdp-panel-watch").read_text()
        scale = (ROOT / "scripts/krdp-scale").read_text()
        self.assertIn("_linux krdp-scale", scale)
        self.assertIn("/gfx", client)
        self.assertNotIn("AVC444", client)
        self.assertIn("WITH_GFX_H264=ON", client)
        self.assertIn("freerdp", laptop["packages"]["brew"])
        self.assertIn("bin/xfreerdp", client)
        self.assertNotIn("bin/sdl-freerdp", client)
        self.assertIn("kdialog --password", client)
        self.assertIn('flock -n 9', client)
        self.assertIn('krdp-client.lock', client)
        self.assertIn('pgrep -x xfreerdp', client)
        self.assertIn('/proc/$existing_pid/cmdline', client)
        self.assertIn('"/v:${host}:3389"', client)
        self.assertIn('Desktop (KRdp) is already connected', client)
        self.assertIn("/from-stdin:force", client)
        self.assertNotIn("--plasma", server)
        self.assertIn("/size:2880x1800", client)
        self.assertIn("/smart-sizing:2880x1800", client)
        service = (
            ROOT
            / "config/systemd/user/app-org.kde.krdpserver.service.d/override.conf"
        ).read_text()
        panel_service = (
            ROOT / "config/systemd/user/dot-krdp-panel-watch.service"
        ).read_text()
        architecture = (ROOT / "docs/architecture.md").read_text()
        manifest = json.loads(
            (ROOT / "devices/dovie-desktop-linux.yml").read_text()
        )

        self.assertTrue(desktop["features"]["krdp_server"])
        self.assertFalse(laptop["features"].get("krdp_server", False))
        self.assertIn("tasks/krdp.yml", playbook)
        self.assertIn("tailscale, ip, -4", task)
        self.assertIn("SystemUserEnabled", task)
        self.assertIn("flatpak", task)
        self.assertIn("permission-set", task)
        self.assertIn("interface_in: tailscale0", task)
        self.assertIn('port: "3389"', task)
        self.assertIn("app-org.kde.krdpserver.service", task)
        self.assertIn('--address "$tailscale_ip"', server)
        self.assertIn("--monitor 0", server)
        self.assertNotIn("--virtual-monitor", server)
        self.assertNotIn("--plasma", server)
        self.assertIn("ExecStart=%h/.local/libexec/krdp-server", service)
        self.assertIn("Wants=dot-krdp-panel-watch.service", service)
        self.assertIn("PartOf=app-org.kde.krdpserver.service", panel_service)
        self.assertIn("scripts/krdp-audio", task)
        self.assertIn("pulseaudio-utils", task)
        self.assertIn("krdp-audio-client", client)
        self.assertIn('ROOT / "config/rdp/krdp-audio-client"', DOT.read_text())
        self.assertIn(".local/libexec/krdp-scale prepare", client)
        self.assertIn("BatchMode=yes", client)
        self.assertIn("Install the KRdp scale-only session manager", task)
        self.assertIn("Remove the retired KRdp physical-display manager", task)
        self.assertNotIn("+dynamic-resolution", client)
        self.assertIn("+clipboard", client)
        self.assertIn("/cert:tofu", client)
        self.assertNotIn("/scale:", client)
        self.assertNotIn("/scale-desktop:", client)
        self.assertNotIn("/p:", client)
        self.assertIn("~/.local/bin/krdp-client", client_desktop)
        self.assertNotIn("Exec=krdp-client", client_desktop)
        self.assertIn(
            '"try-restart",\n                    "plasma-krunner.service"',
            DOT.read_text(),
        )
        self.assertIn('key in {"LANG", "LANGUAGE"}', DOT.read_text())
        self.assertIn("Physical autologin is deliberately", architecture)
        self.assertIn("krdp", manifest["approved_tags"])
        self.assertIn('"KRdp service"', DOT.read_text())
        self.assertIn('"KRdp private listener"', DOT.read_text())
        self.assertIn('"KRdp panel watcher"', DOT.read_text())
        self.assertIn(
            'expected_hiding = {"autohide", "none"}', DOT.read_text()
        )

    def test_ghostty_source_is_scoped_to_the_terminal_on_both_profiles(self):
        load = runpy.run_path(str(DOT))["load_profile"]
        for name in ("kubuntu-desktop", "kubuntu-laptop"):
            self.assertIn("ghostty", load(name)["packages"]["apt"])
        source = (ROOT / "config/apt/ghostty.sources").read_text()
        self.assertIn("Signed-By: /usr/share/keyrings/dotfiles-ghostty.asc", source)
        self.assertIn("Suites: resolute", source)
        policy = (ROOT / "config/apt/ghostty.pref").read_text()
        self.assertEqual(policy.strip().split("\n\n"), [
            f"Package: {package}\nPin: release o=LP-PPA-mkasberg-ghostty-ubuntu\nPin-Priority: {priority}"
            for package, priority in [("ghostty", 500), ("*", -1)]
        ])

    def test_kubuntu_manages_ghostty_as_a_minimal_shell_frontend(self):
        profile = json.loads((ROOT / "profiles/kubuntu-laptop.yml").read_text())
        config = (ROOT / "config/ghostty/config").read_text()
        kdeglobals = (ROOT / "config/kde/.config/kdeglobals").read_text()
        cli = DOT.read_text()
        kscreen = (ROOT / "scripts/kscreen-doctor").read_text()

        self.assertIn("ghostty", profile["packages"]["apt"])
        self.assertTrue(profile["features"]["firacode_nerd_font"])
        self.assertNotIn("command =", config)
        self.assertIn("window-decoration = none", config)
        self.assertIn("window-show-tab-bar = never", config)
        self.assertIn("gtk-titlebar = false", config)
        self.assertIn("scrollbar = never", config)
        self.assertIn("maximize = true", config)
        self.assertIn("font-family = FiraCode Nerd Font Mono", config)
        self.assertIn("font-feature = -calt", config)
        self.assertIn("cursor-style = bar", config)
        self.assertIn("cursor-style-blink = false", config)
        self.assertIn("cursor-opacity = 1", config)
        self.assertIn("link-url = false", config)
        self.assertIn(
            "TerminalService=com.mitchellh.ghostty.desktop",
            kdeglobals,
        )
        self.assertIn("TerminalApplication=/usr/bin/ghostty", kdeglobals)
        self.assertIn("WAYLAND_DISPLAY", kscreen)
        self.assertIn("exec /usr/bin/kscreen-doctor", kscreen)
        self.assertIn('ROOT / "scripts/kscreen-doctor"', cli)
        self.assertIn(
            "font=Segoe UI Variable,9,-1,5,50,0,0,0,0,0",
            kdeglobals,
        )
        self.assertIn(
            "menuFont=Segoe UI Variable,9,-1,5,50,0,0,0,0,0",
            kdeglobals,
        )
        self.assertIn(
            "smallestReadableFont=Segoe UI Variable,8,-1,5,50,0,0,0,0,0",
            kdeglobals,
        )
        self.assertIn(
            "toolBarFont=Segoe UI Variable,9,-1,5,50,0,0,0,0,0",
            kdeglobals,
        )
        self.assertIn(
            "activeFont=Segoe UI Variable,9,-1,5,63,0,0,0,0,0",
            kdeglobals,
        )
        panel = (
            ROOT
            / "config/kde/.config/plasma-org.kde.plasma.desktop-appletsrc"
        ).read_text()
        self.assertIn(
            "launchers=applications:google-chrome.desktop,"
            "applications:com.mitchellh.ghostty.desktop,"
            "applications:md.obsidian.Obsidian.desktop",
            panel,
        )
        self.assertNotIn("applications:org.kde.konsole.desktop", panel)
        self.assertIn('ROOT / "config/ghostty/config"', cli)
        self.assertIn(
            'ROOT / "config/environment.d/20-locale.conf"',
            cli,
        )
        self.assertIn(
            'ROOT / "config/environment.d/30-user-path.conf"',
            cli,
        )
        locale_environment = (
            ROOT / "config/environment.d/20-locale.conf"
        ).read_text()
        self.assertIn("LANG=en_US.UTF-8", locale_environment)
        self.assertIn("LC_TIME=en_US.UTF-8", locale_environment)
        user_path_environment = (
            ROOT / "config/environment.d/30-user-path.conf"
        ).read_text()
        self.assertIn("PATH=${HOME}/.vite-plus/bin:", user_path_environment)
        self.assertIn('"Ghostty configuration"', cli)
        self.assertIn('"terminal font"', cli)
        installer = (ROOT / "scripts/install-firacode-nerd-font").read_text()
        self.assertIn("releases/latest", installer)
        self.assertIn("FiraCode.tar.xz", installer)
        self.assertIn("SHA-256.txt", installer)
        self.assertNotIn("v3.", installer)

    def test_native_frame_updater_preserves_private_application_state(self):
        updater = ROOT / "scripts/configure-native-frames"
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            chrome = home / ".config/google-chrome/Default/Preferences"
            obsidian = home / ".config/obsidian/obsidian.json"
            chrome.parent.mkdir(parents=True)
            obsidian.parent.mkdir(parents=True)
            chrome.write_text(
                json.dumps(
                    {
                        "browser": {"custom_chrome_frame": True},
                        "private": {"account": "preserve-me"},
                    }
                )
            )
            obsidian.write_text(
                json.dumps(
                    {
                        "frame": "hidden",
                        "vaults": {"private-id": {"path": "/private/vault"}},
                    }
                )
            )
            environment = os.environ | {"HOME": str(home)}

            check = subprocess.run(
                [str(updater), "--check"],
                text=True,
                capture_output=True,
                env=environment,
            )
            self.assertEqual(check.returncode, 1)
            subprocess.run(
                [str(updater), "--ensure"],
                check=True,
                text=True,
                capture_output=True,
                env=environment,
            )

            chrome_data = json.loads(chrome.read_text())
            obsidian_data = json.loads(obsidian.read_text())
            self.assertIs(chrome_data["browser"]["custom_chrome_frame"], False)
            self.assertEqual(chrome_data["private"]["account"], "preserve-me")
            self.assertEqual(obsidian_data["frame"], "native")
            self.assertIs(obsidian_data["cli"], True)
            self.assertEqual(
                obsidian_data["vaults"]["private-id"]["path"],
                "/private/vault",
            )

    def test_native_frame_updater_initializes_obsidian_preferences(self):
        updater = ROOT / "scripts/configure-native-frames"
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            environment = os.environ | {"HOME": str(home)}

            check = subprocess.run(
                [str(updater), "--check"],
                text=True,
                capture_output=True,
                env=environment,
            )
            self.assertEqual(check.returncode, 1)
            self.assertIn("DRIFT Obsidian", check.stdout)

            subprocess.run(
                [str(updater), "--ensure"],
                check=True,
                text=True,
                capture_output=True,
                env=environment,
            )
            obsidian = home / ".config/obsidian/obsidian.json"
            self.assertEqual(
                json.loads(obsidian.read_text()),
                {"frame": "native", "cli": True},
            )
            self.assertEqual(stat.S_IMODE(obsidian.stat().st_mode), 0o600)

    def test_docker_role_uses_official_native_engine_and_guards_wsl(self):
        role = (ROOT / "ansible/tasks/docker.yml").read_text()
        self.assertIn("https://download.docker.com/linux/ubuntu", role)
        self.assertIn("docker-ce", role)
        self.assertIn("docker-compose-plugin", role)
        self.assertIn("docker-buildx-plugin", role)
        self.assertIn("/run/systemd/system", role)
        self.assertIn("/mnt/wsl/docker-desktop/", role)
        self.assertIn("/var/run/docker.sock", role)
        self.assertIn("Docker Desktop WSL integration is active", role)
        self.assertIn("groups: docker", role)

    def test_docker_tag_requests_privilege_and_doctor_checks_runtime(self):
        text = DOT.read_text()
        self.assertIn(
            '"system-updates"',
            text,
        )
        self.assertIn('get("docker_engine", False)', text)
        self.assertIn('"Docker socket access"', text)
        self.assertIn('"WSL native Docker mode"', text)

    def test_external_debs_resolve_stable_github_assets(self):
        manifest = json.loads((ROOT / "packages/external-deb.yml").read_text())
        for package in manifest["packages"].values():
            self.assertEqual(package["channel"], "stable")
            self.assertIn("/", package["source"])
            self.assertTrue(package["tag_glob"])
            self.assertTrue(package["tag_regex"].startswith("^"))
            self.assertTrue(package["asset_regex"].endswith(r"\.deb$"))
            self.assertNotIn("version", package)
        resolver = (ROOT / "scripts/fetch-external-deb").read_text()
        self.assertIn("git ls-remote --tags", resolver)
        self.assertIn("releases/tags/$latest_tag", resolver)

    def test_bitwarden_desktop_deb_names(self):
        manifest = json.loads((ROOT / "packages/external-deb.yml").read_text())
        pattern = manifest["packages"]["bitwarden"]["asset_regex"]
        self.assertRegex("oss-Bitwarden-2026.11.2-amd64.deb", pattern)
        self.assertRegex("Bitwarden-2026.10.4-amd64.deb", pattern)
        self.assertNotRegex("bit-Bitwarden-2026.11.2-amd64.deb", pattern)
        self.assertNotRegex("oss-Bitwarden-2026.11.2-arm64.deb", pattern)

    def test_dbvr_on_wsl_and_kubuntu(self):
        profile = runpy.run_path(str(DOT))["load_profile"]
        for name in ("wsl-work", "wsl-personal", "kubuntu-desktop", "kubuntu-laptop"):
            with self.subTest(name=name):
                self.assertEqual(profile(name)["packages"]["deb"].count("dbvr"), 1)
        package = json.loads((ROOT / "packages/external-deb.yml").read_text())["packages"]["dbvr"]
        self.assertEqual(package["source"], "dbeaver/dbvr")
        self.assertRegex("dbvr-ce-26.3.1-linux-x86_64.deb", package["asset_regex"])
        self.assertNotRegex("dbvr-ce-26.3.1-linux-aarch64.deb", package["asset_regex"])

    def test_kubuntu_installs_teams_for_linux(self):
        profile = json.loads((ROOT / "profiles/kubuntu-laptop.yml").read_text())
        package = json.loads(
            (ROOT / "packages/external-deb.yml").read_text()
        )["packages"]["teams-for-linux"]

        self.assertIn("teams-for-linux", profile["packages"]["deb"])
        self.assertEqual(package["source"], "IsmaelMartinez/teams-for-linux")
        self.assertEqual(
            package["asset_regex"],
            r"^teams-for-linux_[0-9.]+_amd64\.deb$",
        )

    def test_kubuntu_removes_retired_rustdesk_remote_access(self):
        profile = json.loads((ROOT / "profiles/kubuntu-laptop.yml").read_text())
        manifest = json.loads((ROOT / "packages/external-deb.yml").read_text())
        playbook = (ROOT / "ansible/local.yml").read_text()

        self.assertNotIn("rustdesk", profile["packages"]["deb"])
        self.assertNotIn("rustdesk", manifest["packages"])
        self.assertIn("Remove retired remote-access packages", playbook)
        self.assertIn("- rustdesk", playbook)
        self.assertIn("state: absent", playbook)
        self.assertIn("purge: true", playbook)

    def test_kde_apply_preserves_uncaptured_local_settings_without_a_terminal(self):
        module = runpy.run_path(str(DOT))
        check = module["check_kde_apply_conflicts"]
        with tempfile.TemporaryDirectory() as directory:
            fake_home = Path(directory)
            config = fake_home / ".config"
            config.mkdir()
            shortcuts = config / "kglobalshortcutsrc"
            shortcuts.write_text("[kwin]\nWindow Close=Meta+S,none,Close Window\n")
            output = io.StringIO()
            with (
                mock.patch.object(Path, "home", return_value=fake_home),
                mock.patch.dict(check.__globals__, {"KDE_BASELINE": fake_home / "baseline.json"}),
                mock.patch.dict(os.environ, {"DOTFILES_KDE_CHOICES": "{}", "DOTFILES_KDE_REVIEW_VALUES": "{}"}),
                mock.patch("sys.stdin.isatty", return_value=False),
                contextlib.redirect_stderr(output),
            ):
                check(only={".config/kglobalshortcutsrc"})
            self.assertIn("Keeping local Keyboard shortcuts preferences", output.getvalue())
            self.assertEqual(shortcuts.read_text(), "[kwin]\nWindow Close=Meta+S,none,Close Window\n")

    def test_linux_shell_profile_installs_dot_command(self):
        source = (ROOT / "bin/dotfiles").resolve()
        text = DOT.read_text()
        self.assertIn('link_file(ROOT / "bin/dotfiles", bindir / "dotfiles")', text)
        self.assertTrue(source.is_file())

    def test_linux_shell_profile_installs_transcribe_command(self):
        source = ROOT / "config/transcription/transcribe"
        text = DOT.read_text()
        profile = json.loads((ROOT / "profiles/common-linux.yml").read_text())
        self.assertIn('transcribe_current.is_file()', text)
        self.assertIn('ROOT / "config/transcription/transcribe"', text)
        self.assertIn('Path.home() / ".local/bin/transcribe"', text)
        self.assertTrue(source.is_file())
        self.assertTrue(source.stat().st_mode & 0o111)
        self.assertIn("ffmpeg", profile["packages"]["apt"])
        self.assertIn("yt-dlp", profile["packages"]["brew"])

        ffmpeg = ROOT / "config/shell/ffmpeg"
        self.assertTrue(ffmpeg.stat().st_mode & 0o111)
        self.assertEqual(ffmpeg.read_text().splitlines()[-1], 'exec /usr/bin/ffmpeg "$@"')
        self.assertIn(
            'ROOT / "config/shell/ffmpeg": Path.home() / ".local/bin/ffmpeg"',
            text,
        )

    def test_transcribe_installer_is_managed_by_dot(self):
        installer = ROOT / "scripts/install-transcribe"
        self.assertTrue(installer.stat().st_mode & 0o111)
        installer_text = installer.read_text()
        self.assertIn("DovieW/transcribe-cli", installer_text)
        self.assertIn('VERSION="${TRANSCRIBE_VERSION:-latest}"', installer_text)
        self.assertIn("EXPECTED_SHA256", installer_text)
        self.assertIn("sha256sum --check", installer_text)
        self.assertNotIn("npm", installer_text)
        self.assertEqual(
            [path.name for path in (ROOT / "config/transcription").iterdir()],
            ["transcribe"],
        )
        cli = DOT.read_text()
        self.assertIn("def cmd_transcribe_install", cli)
        self.assertIn("def cmd_transcribe_update", cli)
        self.assertIn('sub.add_parser("transcribe")', cli)
        self.assertIn(
            '"transcribe",\n            transcribe_check.returncode == 0',
            cli,
        )

    def test_imagegen_version_inventory_does_not_trigger_first_use_install(self):
        module = runpy.run_path(str(DOT))
        snapshot = module["installed_version_snapshot"]
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / ".local/bin").mkdir(parents=True)
            (home / ".local/bin/imagegen").symlink_to(ROOT / "config/imagegen/imagegen")
            semver = mock.Mock(return_value="0.2.1")
            with mock.patch("pathlib.Path.home", return_value=home), mock.patch.dict(
                snapshot.__globals__, {"command_exists": lambda _: False, "command_semver": semver}
            ):
                versions, complete = snapshot({"features": {"shell": True}}, system=False, apps=True)
            semver.assert_not_called()
            self.assertNotIn(("Imagegen", "imagegen"), versions)
            self.assertIn("Imagegen", complete)

    def test_imagegen_commands_dispatch_to_the_managed_installer(self):
        module = runpy.run_path(str(DOT))
        for action in ("install", "update", "check"):
            handler = module[f"cmd_imagegen_{action}"]
            runner = mock.Mock()
            with mock.patch.dict(handler.__globals__, {"run": runner}):
                handler(argparse.Namespace())
            runner.assert_called_once_with(
                [str(ROOT / "scripts/install-imagegen"), f"--{action}"], cwd=ROOT
            )
        source = ROOT / "config/imagegen/imagegen"
        self.assertTrue(source.is_file())
        self.assertTrue(source.stat().st_mode & 0o111)
        text = DOT.read_text()
        self.assertIn('else ROOT / "config/imagegen/imagegen"', text)
        self.assertIn('cmd_imagegen_update(args)', text)
        self.assertIn('imagegen_check.returncode == 0', text)

    def test_kde_diff_uses_delta_interactively(self):
        text = DOT.read_text()
        self.assertIn('["delta", "--paging=always"]', text)
        self.assertIn("sys.stdout.isatty()", text)

    def test_fzf_save_covers_preferences_and_shortcuts(self):
        text = DOT.read_text()
        self.assertIn('".config/spectaclerc"', text)
        self.assertIn('".config/kglobalshortcutsrc"', text)
        self.assertIn('"panel": {', text)
        self.assertIn('"Panel geometry and visibility"', text)
        self.assertIn('"Settings to save › "', text)
        self.assertIn('"Save, validate, commit, and push"', text)
        self.assertIn('"Capture selected KDE files"', text)
        self.assertIn("palette_kde_files", text)

    def test_update_orchestrates_every_native_provider(self):
        cli = DOT.read_text()
        playbook = (ROOT / "ansible/local.yml").read_text()
        help_result = self.run_dot("update", "--help")

        self.assertEqual(help_result.returncode, 0, help_result.stderr)
        self.assertIn("--system", help_result.stdout)
        self.assertIn("--apps", help_result.stdout)
        self.assertIn("--check", help_result.stdout)
        self.assertNotIn("--profile PROFILE is required", help_result.stdout)
        self.assertIn("upgrade: dist", playbook)
        self.assertIn("Refresh every installed Snap", playbook)
        self.assertIn("Upgrade all installed Homebrew formulae", playbook)
        self.assertIn("Install missing Homebrew formulae", playbook)
        self.assertIn('HOMEBREW_NO_INSTALL_CLEANUP: "1"', playbook)
        self.assertIn("Clean old Homebrew versions after upgrades finish", playbook)
        self.assertIn("upgrade_ansible_controller", cli)
        self.assertIn("item not in ['ansible', 'ansible-lint']", playbook)
        self.assertIn("tags: [packages, app-updates]", playbook)
        install_missing_brew = playbook.split(
            "- name: Install missing Homebrew formulae", 1
        )[1].split("- name: Read outdated Homebrew formulae", 1)[0]
        self.assertIn("tags: [packages, app-updates]", install_missing_brew)
        self.assertIn("active_package_transactions", cli)
        self.assertIn('return manifest["profile"] if manifest else "kubuntu-laptop"', cli)
        self.assertIn('"Update everything"', cli)
        self.assertIn('"Check for pending updates"', cli)
        self.assertIn("update_nvim_tools()", cli)
        self.assertIn("ThreadPoolExecutor", cli)
        self.assertIn("for future in as_completed(submitted)", cli)
        self.assertIn("results appear as they finish", cli)
        self.assertIn("{update.installed} -> {update.available}", cli)
        self.assertIn('"--json=v2"', cli)
        self.assertIn("check_nvim_updates", cli)
        self.assertIn("check_codex_updates", cli)
        self.assertIn("check_vite_plus_updates", cli)
        self.assertIn("[config, shell, tmux, app-updates]", playbook)

    def test_update_refuses_automatic_profile_for_another_hostname(self):
        module = runpy.run_path(str(DOT))
        function = module["update_profile"]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / "config"
            devices = root / "devices"
            config.mkdir()
            devices.mkdir()
            (config / "device.json").write_text(json.dumps({
                "schema_version": 1,
                "device_id": "other-computer",
            }))
            (devices / "other-computer.yml").write_text(json.dumps({
                "schema_version": 1,
                "device_id": "other-computer",
                "profile": "kubuntu-desktop",
                "finalized": True,
                "approved_tags": [],
            }))
            with mock.patch.dict(function.__globals__, {
                "infer_platform": lambda: "linux",
                "CONFIG_DIR": config,
                "DEVICE_DIR": devices,
            }), mock.patch("socket.gethostname", return_value="this-computer"):
                with self.assertRaisesRegex(
                    module["DotError"], "Refusing automatic profile selection"
                ):
                    function(None)
                self.assertEqual(function("kubuntu-laptop"), "kubuntu-laptop")

    def test_codex_permissions_are_managed_without_replacing_other_config(self):
        script = ROOT / "scripts/configure-codex"
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "config.toml"
            config.write_text('model = "gpt-5.6-terra"\n\n[plugins]\nenabled = true\n')
            environment = os.environ.copy()
            environment["CODEX_CONFIG_FILE"] = str(config)
            applied = subprocess.run(
                [str(script)], text=True, capture_output=True, env=environment
            )
            self.assertEqual(applied.returncode, 0, applied.stderr)
            text = config.read_text()
            self.assertIn('default_permissions = ":danger-full-access"', text)
            self.assertIn('approval_policy = "never"', text)
            self.assertIn('model = "gpt-5.6-terra"', text)
            self.assertIn("[plugins]\nenabled = true", text)
            self.assertIn(
                "[features]\ndefault_mode_request_user_input = false", text
            )
            self.assertEqual(
                tomllib.loads(text)["tui"]["keymap"]["global"]["toggle_fast_mode"],
                "alt-shift-f",
            )
            checked = subprocess.run(
                [str(script), "--check"], text=True, capture_output=True, env=environment
            )
            self.assertEqual(checked.returncode, 0, checked.stderr)

    def test_codex_fast_shortcut_preserves_other_keybindings_and_check_is_read_only(self):
        script = ROOT / "scripts/configure-codex"
        for current in (
            "",
            '[tui]\nstatus_line = ["model"]\n',
            '[tui.keymap.global] # custom shortcuts\n'
            'copy = "alt-c"\ntoggle_fast_mode = "alt-x"\n'
            '[tui.keymap.composer]\nsubmit = "ctrl-enter"\n',
        ):
            with self.subTest(current=current), tempfile.TemporaryDirectory() as directory:
                config = Path(directory) / "config.toml"
                config.write_text(current)
                environment = {**os.environ, "CODEX_CONFIG_FILE": str(config)}
                checked = subprocess.run(
                    [str(script), "--check"], text=True, capture_output=True, env=environment
                )
                self.assertEqual(checked.returncode, 1, checked.stderr)
                self.assertEqual(config.read_text(), current)
                applied = subprocess.run(
                    [str(script)], text=True, capture_output=True, env=environment
                )
                self.assertEqual(applied.returncode, 0, applied.stderr)
                expected = config.read_text()
                data = tomllib.loads(expected)
                self.assertEqual(
                    data["tui"]["keymap"]["global"]["toggle_fast_mode"], "alt-shift-f"
                )
                original = tomllib.loads(current)
                if "tui" in original:
                    if "status_line" in original["tui"]:
                        self.assertEqual(data["tui"]["status_line"], ["model"])
                    else:
                        self.assertEqual(data["tui"]["keymap"]["global"]["copy"], "alt-c")
                        self.assertEqual(
                            data["tui"]["keymap"]["composer"]["submit"], "ctrl-enter"
                        )
                for arguments in ([], ["--check"]):
                    result = subprocess.run(
                        [str(script), *arguments], text=True, capture_output=True, env=environment
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(config.read_text(), expected)

    def test_codex_disables_unstable_request_user_input_feature(self):
        script = ROOT / "scripts/configure-codex"
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "config.toml"
            config.write_text(
                "[features]\n"
                "hooks = true\n"
                "default_mode_request_user_input = true\n"
                "memories = true\n"
            )
            environment = os.environ.copy()
            environment["CODEX_CONFIG_FILE"] = str(config)
            applied = subprocess.run(
                [str(script)], text=True, capture_output=True, env=environment
            )
            self.assertEqual(applied.returncode, 0, applied.stderr)
            text = config.read_text()
            self.assertIn("default_mode_request_user_input = false", text)
            self.assertIn("hooks = true", text)
            self.assertIn("memories = true", text)

    def test_single_package_picker_runs_only_selected_provider_and_audits(self):
        module = runpy.run_path(str(DOT))
        function = module["palette_update_one_package"]
        update = module["AvailableUpdate"]
        result = module["UpdateCheckResult"]
        checks = {"check_apt_package_candidates": lambda: result("APT", (update("curl", "1", "2"),)),
                  "check_snap_updates": lambda: result("Snap", (update("firefox", "1", "2"),)),
                  "check_brew_updates": lambda: result("Homebrew", ())}
        audit = json.dumps({"stale_processes": [], "unreadable_processes": 3, "reboot_required": False})
        runner = mock.Mock(return_value=subprocess.CompletedProcess([], 0, audit, ""))
        picker = mock.Mock(return_value="Snap:firefox")
        with mock.patch.dict(function.__globals__, {**checks, "command_exists": lambda _: True,
                "installed_provider_packages": lambda provider: {}, "fzf_menu": picker, "active_package_transactions": lambda: [], "run": runner}), \
             contextlib.redirect_stdout(io.StringIO()) as output:
            function("selected")
        self.assertEqual(runner.call_args_list[0].args[0], ["sudo", "snap", "refresh", "firefox"])
        self.assertIn("audit-updated-processes.py", str(runner.call_args_list[1].args[0]))
        self.assertIn("3 inaccessible", output.getvalue())
        self.assertEqual(len(picker.call_args.args[0]), 2)

    def test_single_apt_update_audits_even_after_failure(self):
        module = runpy.run_path(str(DOT))
        function = module["palette_update_one_package"]
        result = module["UpdateCheckResult"]("APT", (module["AvailableUpdate"]("curl", "1", "2"),))
        audit = json.dumps({"stale_processes": [{"program": "curl", "pid": 42, "reasons": ["replaced executable"]}],
                            "unreadable_processes": 1, "reboot_required": True})
        runner = mock.Mock(side_effect=[subprocess.CalledProcessError(1, "apt"),
                         subprocess.CompletedProcess([], 0, "", ""),
                         subprocess.CompletedProcess([], 0, audit, "")])
        with mock.patch.dict(function.__globals__, {"command_exists": lambda name: name == "apt-get",
                "check_apt_package_candidates": lambda: result, "installed_provider_packages": lambda provider: {}, "fzf_menu": lambda *a, **k: "APT:curl",
                "active_package_transactions": lambda: [], "run": runner}), \
             contextlib.redirect_stdout(io.StringIO()) as output:
            with self.assertRaises(subprocess.CalledProcessError):
                function("selected")
        self.assertIn("curl (PID 42)", output.getvalue())
        self.assertIn("reboot", output.getvalue())
        self.assertIn("1 inaccessible", output.getvalue())

    def test_single_package_failed_provider_still_offers_other_results(self):
        module = runpy.run_path(str(DOT))
        function = module["palette_update_one_package"]
        result = module["UpdateCheckResult"]("Snap", (module["AvailableUpdate"]("firefox", "1", "2"),))
        picker = mock.Mock(return_value=None)
        failure = mock.Mock(side_effect=subprocess.TimeoutExpired("apt-get", 30))
        with mock.patch.dict(function.__globals__, {"command_exists": lambda name: name != "brew",
                "check_apt_package_candidates": failure, "check_snap_updates": lambda: result, "installed_provider_packages": lambda provider: {},
                "fzf_menu": picker}), contextlib.redirect_stdout(io.StringIO()) as output:
            function("selected")
        self.assertIn("[FAIL] APT updates", output.getvalue())
        self.assertIn("[OK] Snap: 1 installed, 1 pending", output.getvalue())
        self.assertEqual(picker.call_args.args[0][0][0], "Snap:firefox")

    def test_single_package_cancel_never_runs_transaction(self):
        module = runpy.run_path(str(DOT))
        function = module["palette_update_one_package"]
        result = module["UpdateCheckResult"]("APT", (module["AvailableUpdate"]("curl", "1", "2"),))
        runner = mock.Mock()
        with mock.patch.dict(function.__globals__, {"command_exists": lambda name: name == "apt-get",
                "check_apt_package_candidates": lambda: result, "installed_provider_packages": lambda provider: {}, "fzf_menu": lambda *a, **k: None, "run": runner}), \
             contextlib.redirect_stdout(io.StringIO()):
            function("selected")
        runner.assert_not_called()

    def test_fzf_dims_current_packages_without_coloring_selection_keys(self):
        module = runpy.run_path(str(DOT))
        menu = module["fzf_menu"]
        choose = mock.Mock(return_value=["APT:ghostty\t\x1b[90mghostty\x1b[0m\tcurrent"])
        with mock.patch.dict(menu.__globals__, {"fzf_choose": choose}), \
             mock.patch.dict(os.environ, {"TERM": "xterm"}, clear=True):
            selected = menu([("APT:ghostty", "ghostty", "current")], prompt="test", dim_ids={"APT:ghostty"}, no_sort=True)
        self.assertEqual(selected, "APT:ghostty")
        self.assertIn("\x1b[90mghostty", choose.call_args.args[0][0])
        self.assertTrue(choose.call_args.kwargs["ansi"])
        self.assertTrue(choose.call_args.kwargs["no_sort"])

    def test_single_package_lists_current_after_pending_and_does_not_update_it(self):
        module = runpy.run_path(str(DOT))
        function = module["palette_update_one_package"]
        result = module["UpdateCheckResult"]("APT", (module["AvailableUpdate"]("curl", "1", "2"),))
        picker = mock.Mock(return_value="APT:ghostty")
        runner = mock.Mock()
        with mock.patch.dict(function.__globals__, {"command_exists": lambda name: name == "apt-get",
                "check_apt_package_candidates": lambda: result,
                "installed_provider_packages": lambda provider: {"ghostty": "1.3", "curl": "1"},
                "fzf_menu": picker, "run": runner}), contextlib.redirect_stdout(io.StringIO()) as output:
            function("selected")
        self.assertEqual([item[0] for item in picker.call_args.args[0]], ["APT:curl", "APT:ghostty"])
        self.assertEqual(picker.call_args.kwargs["dim_ids"], {"APT:ghostty"})
        self.assertTrue(picker.call_args.kwargs["no_sort"])
        runner.assert_not_called()
        self.assertIn("no selectable update", output.getvalue())

    def test_apt_color_respects_terminal_and_no_color(self):
        module = runpy.run_path(str(DOT))
        result = module["UpdateCheckResult"]("APT", (module["AvailableUpdate"]("curl", "1", "2"),))
        for terminal, no_color, expected in ((True, False, True), (False, False, False), (True, True, False)):
            output = io.StringIO()
            output.isatty = lambda: terminal
            env = {"TERM": "xterm"}
            if no_color:
                env["NO_COLOR"] = "1"
            with self.subTest(terminal=terminal, no_color=no_color), \
                 mock.patch.dict(os.environ, env, clear=True), contextlib.redirect_stdout(output):
                module["render_update_result"](result, 0)
            self.assertEqual("\x1b[" in output.getvalue(), expected)

    def test_apt_check_reports_package_sizes_and_transaction_totals(self):
        module = runpy.run_path(str(DOT))
        check = module["check_apt_updates"]
        results = [
            subprocess.CompletedProcess([], 0, "Inst curl [1] (2 repo [amd64])\n", ""),
            subprocess.CompletedProcess([], 0, "Package: curl\nVersion: 2\nArchitecture: amd64\nSize: 2048\nInstalled-Size: 3\n\n", ""),
            subprocess.CompletedProcess([], 1, "Need to get 2 kB/4 kB of archives.\nAfter this operation, 1 kB of additional disk space will be used.\n", "Abort."),
        ]
        with mock.patch.dict(check.__globals__, {"run": mock.Mock(side_effect=results)}):
            result = check()
        self.assertEqual(result.updates[0].archive_bytes, 2048)
        self.assertEqual(result.updates[0].installed_bytes, 3072)
        self.assertEqual(len(result.storage_summary), 2)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            module["render_update_result"](result, 0)
        self.assertIn("Archive: 2.0 KiB; installed size: 3.0 KiB", output.getvalue())
        self.assertIn("Need to get 2 kB/4 kB", output.getvalue())

    def test_apt_update_display_sorts_and_preserves_long_versions(self):
        module = runpy.run_path(str(DOT))
        update = module["AvailableUpdate"]
        result = module["UpdateCheckResult"]("APT", (
            update("z-long-package-name", "1.0-ubuntu-long-version", "2.0-ubuntu-long-version"),
            update("alpha", "not installed", "1.0"),
        ))
        output = io.StringIO()
        with mock.patch("shutil.get_terminal_size", return_value=os.terminal_size((40, 24))), \
             contextlib.redirect_stdout(output):
            self.assertEqual(module["render_update_result"](result, 1.0), 2)
        text = output.getvalue()
        self.assertLess(text.index("alpha"), text.index("z-long-package-name"))
        self.assertIn("1.0-ubuntu-long-version", text)
        self.assertIn("2.0-ubuntu-long-version", text)
        self.assertIn("not installed → 1.0", text)

    def test_update_metadata_preserves_installed_and_available_versions(self):
        module = runpy.run_path(str(DOT))

        apt_updates = module["parse_apt_updates"](
            "Inst curl [8.5.0-2ubuntu10.6] "
            "(8.5.0-2ubuntu10.8 Ubuntu:26.04/update [amd64])\n"
        )
        self.assertEqual(len(apt_updates), 1)
        self.assertEqual(apt_updates[0].name, "curl")
        self.assertEqual(apt_updates[0].installed, "8.5.0-2ubuntu10.6")
        self.assertEqual(apt_updates[0].available, "8.5.0-2ubuntu10.8")

        brew_updates = module["parse_brew_updates"](
            json.dumps(
                {
                    "formulae": [
                        {
                            "name": "fzf",
                            "installed_versions": ["0.61.1"],
                            "current_version": "0.62.0",
                        }
                    ]
                }
            )
        )
        self.assertEqual(len(brew_updates), 1)
        self.assertEqual(brew_updates[0].installed, "0.61.1")
        self.assertEqual(brew_updates[0].available, "0.62.0")

    def test_palette_uses_described_columns_and_exposes_every_workflow(self):
        text = DOT.read_text()
        self.assertIn('with_nth="2,3"', text)
        self.assertIn("DESCRIPTION  ·  {header}", text)
        for label in (
            "Update",
            "Apply and repair",
            "Save and configuration",
            "Neovim",
            "Repositories and packages",
            "Network and services",
            "Diagnostics",
            "Bootstrap and secrets",
            "Switch active profile",
        ):
            self.assertIn(f'"{label}"', text)
        for action in (
            "Update Neovim language tools",
            "Update Tmux plugins",
            "Add a package",
            "Sync managed repositories",
            "Install or repair Tailscale",
            "Sync secrets without GitHub",
            "Restore a configuration backup",
            "Rollback plugins",
        ):
            self.assertIn(f'"{action}"', text)

    def test_palette_renders_description_column_and_can_exit(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fake_bin = root / "bin"
            fake_bin.mkdir()
            menu_log = root / "menu.log"
            args_log = root / "args.log"
            fake_fzf = fake_bin / "fzf"
            fake_fzf.write_text(
                "#!/bin/sh\n"
                'printf "%s\\n" "$@" > "$DOT_TEST_FZF_ARGS"\n'
                'rows="$(mktemp)"\n'
                'trap \'rm -f "$rows"\' EXIT\n'
                'tee "$DOT_TEST_FZF_LOG" > "$rows"\n'
                'if grep -q "^wsl-work[[:space:]]" "$rows"; then grep "^wsl-work[[:space:]]" "$rows"; exit 0; fi\n'
                "awk -F '\\t' '$1 == \"exit\" { print; found=1; exit } "
                "END { if (!found) exit 1 }' \"$rows\"\n"
            )
            fake_fzf.chmod(0o755)
            env = os.environ.copy()
            env["HOME"] = str(root / "home")
            env["XDG_CONFIG_HOME"] = str(root / "config")
            env["XDG_STATE_HOME"] = str(root / "state")
            env["DOT_TEST_FZF_LOG"] = str(menu_log)
            env["DOT_TEST_FZF_ARGS"] = str(args_log)
            env["PATH"] = os.pathsep.join(
                [
                    str(fake_bin),
                    "/home/linuxbrew/.linuxbrew/bin",
                    "/usr/bin",
                    "/bin",
                ]
            )
            pid, fd = pty.fork()
            if pid == 0:
                os.execve(str(DOT), [str(DOT)], env)
            output = bytearray()
            while True:
                try:
                    chunk = os.read(fd, 4096)
                except OSError:
                    break
                if not chunk:
                    break
                output.extend(chunk)
            _, status = os.waitpid(pid, 0)
            os.close(fd)
            self.assertEqual(
                os.waitstatus_to_exitcode(status),
                0,
                output.decode(errors="replace"),
            )
            rows = menu_log.read_text()
            self.assertIn("exit\tExit", rows)
            self.assertIn("Close the dotfiles command palette", rows)
            self.assertIn("--with-nth=2,3", args_log.read_text())

    def test_native_plasma_panel_and_application_palette_are_managed(self):
        cli = DOT.read_text()
        panel = (ROOT / "config/kde/.config/plasma-org.kde.plasma.desktop-appletsrc").read_text()
        geometry = (ROOT / "config/kde/.config/plasmashellrc").read_text()
        runners = (ROOT / "config/kde/.config/krunnerrc").read_text()
        shortcuts = (ROOT / "config/kde/.config/kglobalshortcutsrc").read_text()
        kwin = (ROOT / "config/kde/.config/kwinrc").read_text()
        kdeglobals = (ROOT / "config/kde/.config/kdeglobals").read_text()
        input_config = (ROOT / "config/kde/.config/kcminputrc").read_text()
        launch_feedback = (ROOT / "config/kde/.config/klaunchrc").read_text()
        lock_screen = (ROOT / "config/kde/.config/kscreenlockerrc").read_text()
        plasma_pa = (ROOT / "config/kde/.config/plasmaparc").read_text()
        plasma_notify = (
            ROOT / "config/kde/.config/plasmanotifyrc"
        ).read_text()
        colors = (ROOT / "config/kde/GitHubDark.colors").read_text()

        self.assertIn("plugin=org.kde.plasma.icontasks", panel)
        self.assertNotIn("plugin=org.kde.plasma.taskmanager", panel)
        self.assertIn("plugin=org.kde.desktopcontainment", panel)
        self.assertIn("wallpaperplugin=org.kde.color", panel)
        self.assertIn("Color=0,0,0", panel)
        self.assertIn("PopupPosition=BottomRight", plasma_notify)
        self.assertIn("[Daemon]\nAutolock=true\nLockOnResume=true\nTimeout=3", lock_screen)
        self.assertIn('".config/plasmanotifyrc",', cli)
        self.assertIn('".config/klaunchrc",', cli)
        self.assertIn("BusyCursor=false", launch_feedback)
        self.assertIn("TaskbarButton=true", launch_feedback)
        self.assertIn(
            "Notification position is held by a process-wide Plasma singleton",
            cli,
        )
        self.assertNotIn("[Containments][1][Wallpaper][org.kde.image]", panel)
        self.assertNotIn("plugin=org.kde.plasma.folder", panel)
        self.assertEqual(panel.count("plugin=org.kde.plasma.panelspacer"), 1)
        self.assertEqual(panel.count("plugin=org.kde.plasma.kickoff"), 1)
        self.assertNotIn("plugin=org.kde.plasma.pager", panel)
        self.assertNotIn("plugin=org.kde.plasma.showdesktop", panel)
        self.assertIn("AppletOrder=3;5;29;7;22", panel)
        self.assertIn("middleClickAction=Close", panel)
        self.assertIn("onlyGroupWhenFull=false", panel)
        self.assertIn("separateLaunchers=true", panel)
        self.assertIn("showOnlyCurrentDesktop=true", panel)
        self.assertIn("unhideOnAttention=false", panel)
        self.assertIn("sortingStrategy=1", panel)
        self.assertIn("panelLengthMode=0", geometry)
        self.assertIn("panelVisibility=1", geometry)
        self.assertIn("thickness=40", geometry)

        enabled = [
            line
            for line in runners.splitlines()
            if line.endswith("Enabled=true")
        ]
        self.assertEqual(enabled, ["krunner_servicesEnabled=true"])
        self.assertIn("FreeFloating=true", runners)
        self.assertIn("_launch=Alt+Space\\tAlt+F2", shortcuts)
        self.assertIn("activate application launcher=Meta\\tAlt+F1", shortcuts)
        self.assertIn("dot-panel-desktop=Meta+D", shortcuts)
        self.assertIn("Window Close=Meta+Q\\tAlt+F4", shortcuts)
        self.assertIn("Window Maximize=Meta+Up\\tMeta+PgUp", shortcuts)
        self.assertIn("Window Quick Tile Top=,Meta+Up", shortcuts)
        self.assertIn("Overview=Meta+Tab\\tMeta+W", shortcuts)
        self.assertIn("Walk Through Windows=Alt+Tab", shortcuts)
        self.assertIn("Walk Through Windows (Reverse)=Alt+Shift+Tab", shortcuts)
        self.assertIn(
            "_launch=Ctrl+Shift+Esc,none,System Monitor",
            shortcuts,
        )
        self.assertIn("manage activities=none,Meta+Q", shortcuts)
        self.assertIn("sync_managed_kglobal_shortcuts()", cli)
        self.assertIn("org.kde.KGlobalAccel.setShortcut", cli)
        self.assertIn('"manage activities"', cli)
        self.assertIn('"Window Close"', cli)
        self.assertIn('"Window Maximize"', cli)
        self.assertIn('"Window Quick Tile Top"', cli)
        self.assertIn('"Overview"', cli)
        self.assertIn('"Walk Through Windows"', cli)
        self.assertIn('"org_kde_plasma-systemmonitor_desktop"', cli)
        self.assertIn("117440512", cli)
        self.assertIn('"org.kde.dolphin.desktop"', cli)
        self.assertIn('"dot-window-desktop-left"', cli)
        self.assertIn('"dot-window-desktop-right"', cli)
        self.assertIn("268435525", cli)
        self.assertIn("419430418", cli)
        self.assertIn("419430420", cli)
        self.assertIn("screenedgeEnabled=false", kwin)
        self.assertIn("shakecursorEnabled=false", kwin)
        self.assertIn("hidecursorEnabled=true", kwin)
        self.assertIn("[Effect-hidecursor]", kwin)
        self.assertIn("HideOnTyping=true", kwin)
        self.assertIn("InactivityDuration=1", kwin)
        self.assertIn("[TabBox]", kwin)
        self.assertIn("HighlightWindows=false", kwin)
        self.assertIn("LayoutName=io.github.doview.dotfiles.large-list", kwin)
        self.assertIn("ShowOutline=false", kwin)
        self.assertIn("ShowTabBox=true", kwin)
        self.assertIn('"Alt+Tab task switcher"', cli)
        switcher = ROOT / "config/kwin/tabbox-large-list"
        metadata = json.loads((switcher / "metadata.json").read_text())
        switcher_qml = (switcher / "contents/ui/main.qml").read_text()
        self.assertEqual(
            metadata["KPlugin"]["Id"],
            "io.github.doview.dotfiles.large-list",
        )
        self.assertIn("screenGeometry.width * 0.32", switcher_qml)
        self.assertIn("iconSizes.medium", switcher_qml)
        self.assertIn("font.pointSize", switcher_qml)
        self.assertIn("config/kwin/tabbox-large-list/metadata.json", cli)
        self.assertIn("task_switcher_destination", cli)
        self.assertIn("[org.kde.kdecoration2]", kwin)
        self.assertIn("ButtonsOnLeft=\n", kwin)
        self.assertIn("ButtonsOnRight=IAX", kwin)
        self.assertIn("BorderlessMaximizedWindows=true", kwin)
        self.assertIn("KWIN_ENABLED_EFFECTS", cli)
        self.assertIn('KWIN_ENABLED_EFFECTS = ("hidecursor", "slide")', cli)
        disabled_effects = cli.split("KWIN_DISABLED_EFFECTS = (", 1)[1].split(")", 1)[0]
        self.assertNotIn('"hidecursor"', disabled_effects)
        self.assertIn('"zoom"', disabled_effects)
        self.assertIn('"window frames"', cli)
        self.assertIn('"native application frames"', cli)
        self.assertIn("configure-native-frames", cli)
        self.assertIn('"pointer visibility"', cli)
        self.assertIn("Name_1=General", kwin)
        self.assertIn("Name_2=Money", kwin)
        self.assertIn("Name_3=Work", kwin)
        self.assertIn("Number=3", kwin)
        self.assertIn("[Tiling][f9dc656f-0cd5-48cd-9c07-7a11c3635d64]", kwin)
        self.assertIn("[com.kolboo.app]", shortcuts)
        self.assertIn("toggle-0-f3=F3,F3,Start or stop voice dictation", shortcuts)
        self.assertIn("desktopchangeosdEnabled=false", kwin)
        self.assertIn("AnimationDurationFactor=0.08838834764831843", kdeglobals)
        self.assertIn("slideEnabled=true", kwin)
        for effect in (
            "blendchanges",
            "fade",
            "fadedesktop",
            "fadingpopups",
            "fullscreen",
            "glide",
            "magiclamp",
            "maximize",
            "scale",
            "sheet",
            "slideback",
            "slidingpopups",
            "squash",
            "translucency",
            "windowaperture",
            "wobblywindows",
            "zoom",
        ):
            self.assertIn(f"{effect}Enabled=false", kwin)
        self.assertIn("ElectricBorderDelay=0", kwin)
        self.assertIn("ElectricBorderCooldown=50", kwin)
        self.assertIn("[ElectricBorders]", kwin)
        for edge in (
            "Bottom",
            "BottomLeft",
            "BottomRight",
            "Left",
            "Right",
            "Top",
            "TopLeft",
            "TopRight",
        ):
            self.assertIn(f"{edge}=None", kwin)
        self.assertIn("ElectricBorderAllScreenCorner=false", kwin)
        self.assertIn("ElectricBorderMaximize=false", kwin)
        self.assertIn("ElectricBorders=0", kwin)
        self.assertIn("ElectricBorderTiling=false", kwin)
        self.assertIn(
            "[Effect-overview]\nBorderActivate=9\nTouchBorderActivate=9",
            kwin,
        )
        self.assertIn(
            "[Effect-windowview]\nBorderActivate=9\nTouchBorderActivate=9",
            kwin,
        )
        self.assertIn("[Greeter][LnF]\nshowMediaControls=false", lock_screen)
        self.assertIn("FillMode=2", lock_screen)
        self.assertNotIn("leaves_wallpaper", lock_screen)
        self.assertIn('"lock-screen media controls"', cli)
        self.assertIn('"lock-screen theme"', cli)
        self.assertIn('"lock-screen wallpaper"', cli)
        self.assertIn("LOCKSCREEN_PACKAGE_ID", cli)
        self.assertIn('"lockscreen-preview"', cli)
        self.assertIn('"lockscreen-apply"', cli)
        self.assertIn('"lockscreen-stock"', cli)
        self.assertIn("repos/files/leaves_wallpaper.jpg", cli)
        self.assertIn(
            ".local/share/wallpapers/dotfiles/leaves_wallpaper.jpg",
            cli,
        )
        self.assertIn(
            '("Greeter][Wallpaper][org.kde.image][General", "Image")',
            cli,
        )
        shell_state = (
            ROOT / "config/kde/.config/plasmashellrc"
        ).read_text()
        self.assertIn(
            "ShellPackage=io.github.doview.dotfiles.lockscreen",
            shell_state,
        )
        lock_package = (
            ROOT
            / "config/plasma/shells/io.github.doview.dotfiles.lockscreen"
        )
        metadata = json.loads((lock_package / "metadata.json").read_text())
        lock_qml = (
            lock_package / "contents/lockscreen/LockScreen.qml"
        ).read_text()
        self.assertEqual(metadata["KPackageStructure"], "Plasma/Shell")
        self.assertEqual(metadata["X-Plasma-APIVersion"], "2")
        self.assertEqual(
            metadata["X-Plasma-FallbackPackage"],
            "org.kde.plasma.desktop",
        )
        self.assertIn(
            'stock_shell = Path("/usr/share/plasma/shells/org.kde.plasma.desktop")',
            cli,
        )
        self.assertIn(
            "link_file(LOCKSCREEN_PACKAGE_SOURCE, LOCKSCREEN_PACKAGE_DESTINATION)",
            cli,
        )
        self.assertNotIn(
            "LOCKSCREEN_PACKAGE_SOURCE / \"contents/lockscreen\"",
            cli,
        )
        self.assertIn('changes += provision_lockscreen_assets()\n        powerdevil_changed', cli)
        self.assertNotIn("MediaControls", lock_qml)
        self.assertIn("Segoe UI Variable", lock_qml)
        self.assertIn('displayName: "Dovie Weinstock"', lock_qml)
        self.assertIn("PasswordState.password", lock_qml)
        self.assertIn("Keyboards.KWinVirtualKeyboard", lock_qml)
        self.assertIn("PlasmaNM.ConnectionIcon", lock_qml)
        self.assertIn("Window.window.active", lock_qml)
        self.assertNotIn("uiVisible", lock_qml)
        self.assertNotIn("fadeTimer", lock_qml)
        self.assertNotIn("Fingerprint", lock_qml)
        self.assertNotIn("unlockButton", lock_qml)
        self.assertNotIn("go-next-symbolic", lock_qml)
        self.assertIn("entranceFade.start();", lock_qml)
        self.assertIn('displayName: "Dovie Weinstock"', lock_qml)
        self.assertIn('selectionColor: "#55ffffff"', lock_qml)
        self.assertIn('Qt.formatTime(clockSource.dateTime, "h:mm AP")', lock_qml)
        self.assertIn("Layout.preferredHeight: 48", lock_qml)
        password_state = (lock_package / "contents/lockscreen/PasswordState.qml").read_text()
        self.assertIn("PasswordState.initialize(authenticator);", lock_qml)
        self.assertIn("PasswordState.submit()", lock_qml)
        self.assertIn("Qt.callLater(root.focusPassword);", lock_qml)
        self.assertIn("onAboutToSuspend()", lock_qml)
        self.assertNotIn("initialShortcutGuard", lock_qml)
        self.assertNotIn("authenticator.graceLocked", lock_qml)
        self.assertIn("backend.respond(response);", password_state)
        self.assertIn("onLoginFailedDelayStarted", password_state)

        native_frames = (ROOT / "scripts/configure-native-frames").read_text()
        self.assertIn('"custom_chrome_frame"', native_frames)
        self.assertIn('data["frame"] = "native"', native_frames)
        self.assertIn('data["cli"] = True', native_frames)
        self.assertIn("Configure native application window frames", (ROOT / "ansible/local.yml").read_text())

        self.assertIn("ColorScheme=GitHubDark", kdeglobals)
        self.assertIn("LookAndFeelPackage=org.kde.breezedark.desktop", kdeglobals)
        self.assertIn("BackgroundNormal=13,17,23", colors)
        self.assertIn("PointerAccelerationProfile=1", input_config)
        self.assertIn("ScrollFactor=0.1", input_config)
        self.assertIn("DisableWhileTyping=true", input_config)
        self.assertIn(
            "[Libinput][1133][16511][Logitech G502]\n"
            "PointerAcceleration=-1.000\n"
            "PointerAccelerationProfile=1\n"
            "ScrollFactor=0.5",
            input_config,
        )
        self.assertIn("[Mouse]\ncursorSize=32\ncursorTheme=Breeze_Light", input_config)
        self.assertIn('"plasma-apply-cursortheme"', cli)
        self.assertIn('"Breeze_Light"', cli)
        self.assertIn("AudioFeedback=false", plasma_pa)
        self.assertIn("VolumeStep=10", plasma_pa)
        self.assertIn(
            "dot-brightness-down=Monitor Brightness Down,none,"
            "Decrease Screen Brightness (5% at 20% and below)",
            shortcuts,
        )
        self.assertIn(
            "dot-brightness-up=Monitor Brightness Up,none,Increase Screen Brightness by 20%",
            shortcuts,
        )
        self.assertIn(
            "Increase Screen Brightness=none,Monitor Brightness Up,Increase Screen Brightness",
            shortcuts,
        )
        hardware_keys = (
            ROOT / "config/kwin/dot-hardware-keys/contents/code/main.js"
        ).read_text()
        self.assertIn("io.github.doview.Panel", hardware_keys)
        self.assertIn('props["IsInternal"]', (ROOT / "scripts/dot-panel").read_text())
        self.assertIn("dot-hardware-keysEnabled=true", kwin)
        self.assertIn('"dot-hardware-keys": Path.home()', cli)
        self.assertIn('".config/plasmaparc"', cli)
        self.assertIn(
            '["systemctl", "--user", "restart", "plasma-kded6.service"]',
            cli,
        )
        self.assertIn('"Updates", "PlasmaViews][Panel 2][Defaults"', cli)
        self.assertIn("plasma_evaluate(panel_profile_script(selected_panel))", cli)
        self.assertIn(
            '"restart",\n                    "plasma-plasmashell.service"',
            cli,
        )
        self.assertIn("Plasma Shell did not return after applying the panel", cli)
        self.assertIn('"systemctl", "--user", "restart", "plasma-krunner.service"', cli)
        self.assertIn('"qdbus6", "org.kde.KWin", "/KWin", "org.kde.KWin.reconfigure"', cli)
        self.assertIn('"org.kde.kwin.Effects.unloadEffect"', cli)
        self.assertIn("restore_backup(backup_run_id)", cli)
        self.assertIn('"Plasma panel layout"', cli)
        self.assertIn("Validate the panel", cli)
        self.assertIn("panel_profile_matches(selected_panel)", cli)
        self.assertIn('"KWin screen edges"', cli)
        self.assertIn('"KRunner application palette"', cli)

    def test_meta_e_uses_one_normally_visible_dolphin_window(self):
        cli = DOT.read_text()
        shortcuts = (
            ROOT / "config/kde/.config/kglobalshortcutsrc"
        ).read_text()
        kwin = (ROOT / "config/kde/.config/kwinrc").read_text()
        rules = (ROOT / "config/kde/.config/kwinrulesrc").read_text()
        script = (
            ROOT / "config/kwin/dot-dolphin/contents/code/main.js"
        ).read_text()
        service = (
            ROOT / "config/systemd/user/dot-dolphin-launch.service"
        ).read_text()
        metadata = (
            ROOT / "config/kwin/dot-dolphin/metadata.json"
        ).read_text()

        self.assertIn("dot-dolphinEnabled=true", kwin)
        self.assertIn("dot-dolphin=Meta+E", shortcuts)
        self.assertIn("_launch=none,Meta+E,Dolphin", shortcuts)
        self.assertIn("dot-nemoEnabled=false", kwin)
        self.assertIn("dot-nemo=none,none", shortcuts)
        self.assertNotIn("wmclass=dolphin", rules)
        self.assertNotIn("wmclass=org.kde.dolphin", rules)
        self.assertNotIn("wmclass=bitwarden", rules)
        self.assertIn(
            "rules=emoji-selector-ephemeral,"
            "emoji-picker-ephemeral,flameshot-ephemeral,"
            "system-settings-ephemeral,system-monitor-ephemeral,clipq-center",
            rules,
        )
        self.assertIn("[clipq-center]", rules)
        self.assertIn("placement=Centered\nplacementrule=2\nwmclass=clipq", rules)
        self.assertIn("[emoji-selector-ephemeral]", rules)
        self.assertIn("wmclass=org.kde.plasma.emojier", rules)
        self.assertIn("skippager=true", rules)
        self.assertIn("skippagerrule=2", rules)
        self.assertIn("skipswitcher=true", rules)
        self.assertIn("skipswitcherrule=2", rules)
        self.assertIn("[emoji-picker-ephemeral]", rules)
        self.assertIn("wmclass=emoji-picker", rules)
        self.assertNotIn("[copyq-ephemeral]", rules)
        self.assertNotIn("wmclass=com.github.hluk.copyq", rules)
        self.assertIn("[flameshot-ephemeral]", rules)
        self.assertIn("wmclass=flameshot", rules)
        self.assertNotIn("[ghostty-all-desktops]", rules)
        self.assertNotIn("wmclass=com.mitchellh.ghostty", rules)
        self.assertIn("[system-settings-ephemeral]", rules)
        self.assertIn("wmclass=systemsettings", rules)
        self.assertNotIn("[bitwarden-ephemeral]", rules)
        self.assertIn("[system-monitor-ephemeral]", rules)
        self.assertIn("wmclass=org.kde.plasma-systemmonitor", rules)
        self.assertIn("workspace.stackingOrder", script)
        self.assertIn("workspace.activeWindow = window", script)
        self.assertIn("dot-dolphin-launch.service", script)
        self.assertIn('plugin_key = f"{script_name}Enabled"', cli)
        self.assertIn("registerShortcut(", script)
        self.assertIn('"KPackageStructure": "KWin/Script"', metadata)
        self.assertIn("ExecStart=/usr/bin/dolphin", service)
        self.assertIn('".config/kwinrulesrc"', cli)
        self.assertIn('"config/kwin/dot-dolphin/metadata.json"', cli)
        self.assertIn('"config/kwin/dot-dolphin/contents/code/main.js"', cli)
        self.assertIn('"systemctl", "--user", "daemon-reload"', cli)
        self.assertIn('"org.kde.KGlobalAccel.unregister"', cli)
        self.assertIn('"dot-obsidian": ()', cli)
        self.assertIn('"Dolphin singleton shortcut"', cli)
        self.assertIn('"Bitwarden and file manager visibility"', cli)

    def test_obsidian_launcher_is_desktop_aware(self):
        cli = DOT.read_text()
        kwin = (ROOT / "config/kde/.config/kwinrc").read_text()
        script = (
            ROOT / "config/kwin/dot-obsidian/contents/code/main.js"
        ).read_text()
        launcher = (ROOT / "config/obsidian/dot-obsidian.desktop").read_text()
        mime_launcher = (ROOT / "config/obsidian/obsidian.desktop").read_text()
        service = (
            ROOT / "config/systemd/user/dot-obsidian-launch.service"
        ).read_text()
        launch = (ROOT / "scripts/obsidian-launch").read_text()

        self.assertIn("dot-obsidianEnabled=true", kwin)
        self.assertIn('["obsidian", "md.obsidian.Obsidian"]', script)
        self.assertIn("window.skipTaskbar = false", script)
        self.assertIn("workspace.windowAdded.connect(manageObsidian)", script)
        self.assertNotIn("registerShortcut", script)
        self.assertIn("systemctl --user start dot-obsidian-launch.service", launcher)
        self.assertIn("StartupWMClass=dot-obsidian-launcher", launcher)
        self.assertIn(
            "Exec=/home/dovie/.local/bin/obsidian %U",
            mime_launcher,
        )
        self.assertIn(
            "Icon=/usr/share/icons/hicolor/512x512/apps/obsidian.png",
            mime_launcher,
        )
        self.assertIn(
            "Environment=SSH_AUTH_SOCK=%h/.bitwarden-ssh-agent.sock",
            service,
        )
        self.assertIn(
            "ExecStart=%h/.local/bin/dot-obsidian-launch", service
        )
        self.assertIn("obsidian-cli command id=workspace:open-in-new-window", launch)
        self.assertIn("systemd-run --user --unit=dot-obsidian-app", launch)
        self.assertIn('ROOT / "scripts/obsidian-launch"', cli)
        self.assertIn('"config/kwin/dot-obsidian/metadata.json"', cli)
        self.assertIn('"config/obsidian/dot-obsidian.desktop"', cli)
        self.assertIn('"config/obsidian/obsidian.desktop"', cli)
        self.assertIn(
            '".local/share/applications/md.obsidian.Obsidian.desktop"',
            cli,
        )
        self.assertIn('"Obsidian desktop-aware launcher"', cli)

    def test_alt_meta_arrows_move_active_window_and_follow_desktop(self):
        cli = DOT.read_text()
        kwin = (ROOT / "config/kde/.config/kwinrc").read_text()
        shortcuts = (
            ROOT / "config/kde/.config/kglobalshortcutsrc"
        ).read_text()
        script = (
            ROOT / "config/kwin/dot-window-desktop/contents/code/main.js"
        ).read_text()

        self.assertNotIn("demandsAttention", script)

        self.assertIn("dot-window-desktopEnabled=true", kwin)
        self.assertIn(
            "dot-window-desktop-left=Meta+Alt+Left",
            shortcuts,
        )
        self.assertIn(
            "dot-window-desktop-right=Meta+Alt+Right",
            shortcuts,
        )
        self.assertIn(
            "Switch Window Left=,Meta+Alt+Left",
            shortcuts,
        )
        self.assertIn(
            "Switch Window Right=,Meta+Alt+Right",
            shortcuts,
        )
        self.assertIn("window.desktops = [targetDesktop]", script)
        self.assertIn("workspace.currentDesktop = targetDesktop", script)
        self.assertIn("workspace.activeWindow = window", script)
        self.assertIn('if (!window || window.onAllDesktops)', script)
        self.assertIn('"dot-window-desktop-left"', script)
        self.assertIn('"dot-window-desktop-right"', script)
        self.assertIn('"config/kwin/dot-window-desktop/metadata.json"', cli)
        self.assertIn('"move window and follow shortcuts"', cli)

    def test_kubuntu_manages_windows_style_touchpad_gestures(self):
        profile = json.loads((ROOT / "profiles/kubuntu-laptop.yml").read_text())
        manifest = json.loads((ROOT / "packages/inputactions.yml").read_text())
        gestures = (ROOT / "config/inputactions/config.yaml").read_text()
        desktop_adapter = (
            ROOT / "config/inputactions/dot-show-desktop"
        ).read_text()
        kwin = (ROOT / "config/kde/.config/kwinrc").read_text()
        playbook = (ROOT / "ansible/local.yml").read_text()
        cli = DOT.read_text()
        builder = (ROOT / "scripts/build-inputactions").read_text()

        self.assertTrue(profile["features"]["inputactions"])
        self.assertEqual(manifest["channel"], "stable")
        self.assertNotIn("version", manifest)
        self.assertIn("latest_stable_tag", builder)
        self.assertIn("kwin_package_version", builder)
        self.assertIn("InputActions rebuilt from latest stable releases", builder)
        self.assertIn("tasks/inputactions.yml", playbook)
        self.assertIn("org.kde.kwin.Effects.loadEffect", playbook)
        self.assertIn("Apply the managed InputActions gesture configuration", playbook)
        self.assertIn("kwriteconfig6", playbook)
        self.assertNotIn(
            "tags: [config, shell, git, kde, tmux, gestures]",
            playbook,
        )
        self.assertIn("kwin_gesturesEnabled=true", kwin)
        self.assertIn(
            "type: pinch\n      fingers: 3\n      direction: any\n      block_events: true",
            gestures,
        )
        self.assertIn("fingers: 4", gestures)
        self.assertRegex(
            gestures,
            r"fingers: 3\n\s+angle: 45-135\n\s+bidirectional: true\n"
            r"\s+actions:\n\s+- on: update\n\s+interval: 16\n"
            r"\s+wait: true\n\s+command: >-\n[^\n]+\n"
            r"\s+printf \+ \| dd [^\n]*\n\s+of=\"[^\n]*dot-volume-swipe\"\n"
            r"\s+- on: update\n\s+interval: -16\n"
            r"\s+wait: true\n\s+command: >-\n[^\n]+\n"
            r"\s+printf -- - \| dd [^\n]*\n\s+of=\"[^\n]*dot-volume-swipe\"",
        )
        self.assertIn("printf '|' | dd", gestures)
        socket = (ROOT / "config/systemd/user/dot-volume-swipe.socket").read_text()
        service = (ROOT / "config/systemd/user/dot-volume-swipe.service").read_text()
        self.assertIn("ListenFIFO=%t/dot-volume-swipe", socket)
        self.assertIn("StandardInput=socket", service)
        self.assertIn("plasma_shortcut: kwin,Walk Through Windows", gestures)
        self.assertNotIn("Switch One Desktop to the", gestures)
        self.assertIn(
            "command: $HOME/.local/bin/dot-show-desktop show",
            gestures,
        )
        self.assertIn(
            "command: $HOME/.local/bin/dot-show-desktop hide",
            gestures,
        )
        self.assertNotIn("plasma_shortcut: kwin,Show Desktop", gestures)
        self.assertIn("org.kde.kglobalaccel.Component.invokeShortcut", desktop_adapter)
        self.assertIn('"Show Desktop"', desktop_adapter)
        self.assertIn("org.freedesktop.DBus.Properties.Get", desktop_adapter)
        self.assertIn("dot-show-desktop", playbook)
        self.assertIn("dot-show-desktop", cli)
        self.assertIn("Backspace+Space+Enter", gestures)
        self.assertIn("def cmd_gestures", cli)
        self.assertIn('"InputActions KWin effect"', cli)
        self.assertIn('"services][org.kde.krunner.desktop"', cli)
        self.assertIn('"services][com.mitchellh.ghostty.desktop"', cli)
        self.assertIn('"gestures"', cli)

    def test_volume_swipe_batches_steps_and_preserves_reversal_at_the_limit(self):
        swipe = runpy.run_path(str(ROOT / "config/inputactions/dot-volume-swipe"))["VolumeSwipe"]
        osd = mock.Mock()
        gesture = swipe(osd)
        backend = mock.Mock(side_effect=["id 27, type PipeWire:Interface:Node", "Volume: 0.96", ""])
        with mock.patch.dict(swipe.apply_motion.__globals__, {"wpctl": backend}):
            gesture.receive(b"+++--")
        self.assertEqual(backend.call_args_list, [
            mock.call("inspect", "@DEFAULT_AUDIO_SINK@"),
            mock.call("get-volume", "27"),
            mock.call("set-volume", "27", "92%"),
        ])
        osd.assert_called_once_with(92)

    def test_volume_swipe_refreshes_overlay_at_limits_without_audio_writes(self):
        swipe = runpy.run_path(str(ROOT / "config/inputactions/dot-volume-swipe"))["VolumeSwipe"]
        for level, motion, percent in [
            ("0.00", b"-", 0),
            ("0.00 [MUTED]", b"-", 0),
            ("1.00", b"+", 100),
        ]:
            with self.subTest(level=level):
                osd = mock.Mock()
                gesture = swipe(osd)
                backend = mock.Mock(side_effect=["id 27, type PipeWire:Interface:Node", f"Volume: {level}"])
                with mock.patch.dict(swipe.apply_motion.__globals__, {"wpctl": backend}):
                    gesture.receive(motion * 3)
                    gesture.receive(motion + b"|")
                self.assertEqual(backend.call_count, 2)
                self.assertEqual(osd.call_args_list, [mock.call(percent), mock.call(percent)])

    def test_volume_swipe_unmutes_when_raised_from_zero(self):
        swipe = runpy.run_path(str(ROOT / "config/inputactions/dot-volume-swipe"))["VolumeSwipe"]
        gesture = swipe(mock.Mock())
        backend = mock.Mock(side_effect=["id 27, type PipeWire:Interface:Node", "Volume: 0.00 [MUTED]", "", ""])
        with mock.patch.dict(swipe.apply_motion.__globals__, {"wpctl": backend}):
            gesture.receive(b"+")
        self.assertEqual(backend.call_args_list[-2:], [
            mock.call("set-volume", "27", "4%"),
            mock.call("set-mute", "27", "0"),
        ])

    def test_volume_swipe_reuses_output_until_the_gesture_ends(self):
        swipe = runpy.run_path(str(ROOT / "config/inputactions/dot-volume-swipe"))["VolumeSwipe"]
        gesture = swipe(mock.Mock())
        backend = mock.Mock(side_effect=[
            "id 27, type PipeWire:Interface:Node", "Volume: 0.50", "", "",
            "id 30, type PipeWire:Interface:Node", "Volume: 0.24", "",
        ])
        with mock.patch.dict(swipe.apply_motion.__globals__, {"wpctl": backend}):
            gesture.receive(b"-")
            gesture.receive(b"-|-")
        self.assertEqual(backend.call_args_list, [
            mock.call("inspect", "@DEFAULT_AUDIO_SINK@"),
            mock.call("get-volume", "27"),
            mock.call("set-volume", "27", "46%"),
            mock.call("set-volume", "27", "42%"),
            mock.call("inspect", "@DEFAULT_AUDIO_SINK@"),
            mock.call("get-volume", "30"),
            mock.call("set-volume", "30", "20%"),
        ])

    def test_kubuntu_scopes_touchpad_jump_workaround(self):
        profile = json.loads((ROOT / "profiles/kubuntu-laptop.yml").read_text())
        playbook = (ROOT / "ansible/local.yml").read_text()
        tasks = (ROOT / "ansible/tasks/touchpad.yml").read_text()
        quirk = (
            ROOT / "config/libinput/local-overrides.quirks"
        ).read_text()
        cli = DOT.read_text()

        self.assertTrue(profile["features"]["touchpad_jump_workaround"])
        self.assertIn("tasks/touchpad.yml", playbook)
        self.assertIn("libinput-tools", tasks)
        self.assertIn("quirks", tasks)
        self.assertIn("validate", tasks)
        self.assertIn("/etc/libinput/local-overrides.quirks", tasks)
        self.assertIn("MatchName=CIRQ1080:00 0488:1054 Touchpad", quirk)
        self.assertIn("MatchVendor=0x0488", quirk)
        self.assertIn("MatchProduct=0x1054", quirk)
        self.assertIn(
            "MatchDMIModalias=dmi:*:svnLENOVO:pn83JM:"
            "pvrIdeaPadPro516IAH10:*",
            quirk,
        )
        self.assertIn("ModelLenovoX1Gen6Touchpad=1", quirk)
        self.assertIn("[keyd virtual keyboard]", quirk)
        self.assertIn("MatchUdevType=keyboard", quirk)
        self.assertIn("MatchName=keyd virtual keyboard", quirk)
        self.assertIn("MatchDMIModalias=dmi:*:svnLENOVO:pn83JM:*", quirk)
        self.assertIn("AttrKeyboardIntegration=internal", quirk)
        self.assertIn('"touchpad jump workaround"', cli)
        self.assertIn('"touchpad libinput match"', cli)
        self.assertIn('"touchpad"', cli)

    def test_kubuntu_routes_gui_ssh_through_bitwarden(self):
        cli = DOT.read_text()
        environment = (
            ROOT / "config/environment.d/10-bitwarden-ssh-agent.conf"
        ).read_text()
        self.assertIn(
            "SSH_AUTH_SOCK=${HOME}/.bitwarden-ssh-agent.sock",
            environment,
        )
        self.assertIn(
            'ROOT / "config/environment.d/10-bitwarden-ssh-agent.conf"',
            cli,
        )
        self.assertIn(
            '["systemctl", "--user", "mask", "--now", "ssh-agent.socket"]',
            cli,
        )
        self.assertIn('"dbus-update-activation-environment"', cli)
        self.assertIn('"set-environment"', cli)
        self.assertIn('"graphical SSH agent routing"', cli)
        self.assertIn('"competing OpenSSH agent disabled"', cli)
        self.assertIn('["ssh-add", "-L"]', cli)
        self.assertIn("timeout=5", cli)

    def test_kubuntu_avoids_idle_sleep_and_keeps_five_percent_countdown(self):
        cli = DOT.read_text()
        profile_data = json.loads(
            (ROOT / "profiles/kubuntu-laptop.yml").read_text()
        )
        powerdevil = (ROOT / "config/kde/.config/powerdevilrc").read_text()
        for profile in ("AC", "Battery", "LowBattery"):
            section = f"[{profile}][SuspendAndShutdown]"
            self.assertIn(section, powerdevil)
        self.assertEqual(powerdevil.count("AutoSuspendAction=0"), 3)
        self.assertEqual(powerdevil.count("LidAction=0"), 3)
        self.assertEqual(powerdevil.count("PowerButtonAction=1"), 3)
        self.assertNotIn("[AC][Performance]", powerdevil)
        self.assertNotIn("[Battery][Performance]", powerdevil)
        self.assertNotIn("[LowBattery][Performance]", powerdevil)
        battery = powerdevil.split("[BatteryManagement]\n", 1)[1].split("\n[", 1)[0]
        self.assertIn("BatteryLowLevel=20", battery.splitlines())
        self.assertIn("BatteryCriticalLevel=5", battery.splitlines())
        self.assertNotIn("BatteryCriticalAction=", battery)
        self.assertIn(
            "[Inhibitions]\n"
            "BlockedInhibitions=/opt/teams-for-linux/teams-for-linux:Electron",
            powerdevil,
        )
        self.assertIn(
            "[AC][Display]\nDisplayBrightness=100\nUseProfileSpecificDisplayBrightness=false",
            powerdevil,
        )
        self.assertIn(
            "[Battery][Display]\nDisplayBrightness=100\nUseProfileSpecificDisplayBrightness=false",
            powerdevil,
        )
        self.assertIn(
            "[LowBattery][Display]\nDisplayBrightness=40\nUseProfileSpecificDisplayBrightness=false",
            powerdevil,
        )
        logind = (ROOT / "config/systemd/logind/60-dotfiles-lid.conf").read_text()
        self.assertIn("HandleLidSwitch=ignore", logind)
        self.assertIn("HandleLidSwitchExternalPower=ignore", logind)
        self.assertIn("HandleLidSwitchDocked=ignore", logind)
        self.assertIn("HandlePowerKey=suspend", logind)
        self.assertIn("IdleAction=ignore", logind)
        self.assertIn('"restart", "plasma-powerdevil.service"', cli)
        self.assertIn('"live lid action"', cli)
        self.assertTrue(profile_data["features"]["lid_power_saver"])
        self.assertIn("power-profiles-daemon", profile_data["packages"]["apt"])
        self.assertIn("upower", profile_data["packages"]["apt"])
        self.assertIn("libglib2.0-bin", profile_data["packages"]["apt"])
        lid_script = (ROOT / "config/power/dot-lid-power").read_text()
        self.assertIn('if [[ "$lid" == "true" ]]', lid_script)
        self.assertIn("power-saver", lid_script)
        self.assertIn("performance", lid_script)
        self.assertIn("balanced", lid_script)
        self.assertIn('DOT_LID_POWER_DEBOUNCE_SECONDS:-5', lid_script)
        self.assertIn('DOT_LID_POWER_AC_DEBOUNCE_SECONDS:-30', lid_script)
        self.assertIn('DOT_LID_POWER_MAX_DEBOUNCE_SECONDS:-30', lid_script)
        self.assertIn("safe_unstable_state", lid_script)
        self.assertNotIn("SetBrightness", lid_script)
        self.assertIn(
            '"$gdbus_command" monitor --system --dest org.freedesktop.UPower',
            lid_script,
        )
        self.assertIn('read -r -t 0.5 event_line', lid_script)
        self.assertIn('current_state="$(desired_state)"', lid_script)
        self.assertIn('"$previous_lid" == "true"', lid_script)
        self.assertIn("org.kde.Solid.PowerManagement", lid_script)
        self.assertIn("wakeup", lid_script)
        lid_unit = (
            ROOT / "config/systemd/user/dot-lid-power.service"
        ).read_text()
        self.assertIn("plasma-powerdevil.service", lid_unit)
        self.assertIn("PartOf=graphical-session.target", lid_unit)
        self.assertIn("WantedBy=graphical-session.target", lid_unit)
        self.assertIn("dot-lid-power watch", lid_unit)
        self.assertIn("Restart=on-failure", lid_unit)
        self.assertIn("RestartSec=30s", lid_unit)
        self.assertIn("StartLimitBurst=5", lid_unit)
        sleep_safety = (ROOT / "config/power/dot-sleep-safety").read_text()
        self.assertIn("closed_lid_awake_timeout_sec", sleep_safety)
        self.assertIn("system resumed while lid remained closed", sleep_safety)
        self.assertIn("hibernate_or_suspend", sleep_safety)
        self.assertIn("WakeSystem=true", sleep_safety)
        safety_unit = (
            ROOT / "config/systemd/system/dot-sleep-safety.service"
        ).read_text()
        self.assertIn("WantedBy=multi-user.target", safety_unit)
        self.assertIn("Restart=on-failure", safety_unit)
        self.assertIn('"lid power-saver service"', cli)
        self.assertIn('"lid-aware power profile"', cli)
        self.assertIn('"closed-lid sleep safety"', cli)
        self.assertIn('"hibernate resume path"', cli)
        playbook = (ROOT / "ansible/local.yml").read_text()
        self.assertIn("path: /etc/systemd/logind.conf.d", playbook)
        self.assertIn("dot_device_manifest.sleep_safety", playbook)
        self.assertIn("configure-hibernation", playbook)
        quiet_resume = (
            ROOT / "config/grub/99-dotfiles-quiet-resume.cfg"
        ).read_text()
        self.assertIn("quiet splash loglevel=3", quiet_resume)
        self.assertIn("systemd.show_status=false", quiet_resume)
        self.assertIn("rd.systemd.show_status=false", quiet_resume)
        self.assertIn("vt.global_cursor_default=0", quiet_resume)
        self.assertIn("dest: /etc/default/grub.d/99-dotfiles-quiet-resume.cfg", playbook)
        self.assertIn("argv: [update-grub]", playbook)
        portable_apply = playbook.split("- name: Apply portable configuration", 1)[1].split(
            "- name: Configure native application window frames", 1
        )[0]
        for tag in ("git", "kde", "lockscreen", "power", "tmux"):
            self.assertIn(f"- {tag}", portable_apply)

    def test_kubuntu_uses_ubuntu_recommended_nvidia_driver(self):
        profile = json.loads((ROOT / "profiles/kubuntu-laptop.yml").read_text())
        role = (ROOT / "ansible/tasks/nvidia.yml").read_text()
        autostart = (
            ROOT / "config/nvidia/nvidia-settings-autostart.desktop"
        ).read_text()
        cli = DOT.read_text()
        self.assertTrue(profile["features"]["nvidia_driver"])
        self.assertFalse(profile["features"]["nvidia_dynamic_boost"])
        self.assertFalse(profile["features"]["nvidia_settings_autostart"])
        self.assertIn("ubuntu-drivers, devices", role)
        self.assertIn("recommended", role)
        self.assertIn("state: latest", role)
        self.assertIn("prime-select, on-demand", role)
        self.assertIn("nvidia-powerd.service", role)
        self.assertIn("systemctl, is-failed, --quiet, nvidia-powerd.service", role)
        self.assertIn("dot_nvidia_powerd_failed.rc == 0", role)
        self.assertIn("nvidia-settings-autostart.desktop", role)
        self.assertIn("reset-failed", role)
        self.assertIn("nvidia-settings-autostart.desktop", cli)
        self.assertIn("Hidden=true", autostart)
        self.assertIn('"NVIDIA userspace"', cli)
        self.assertIn('"NVIDIA settings autostart"', cli)
        self.assertIn('"NVIDIA Dynamic Boost workaround"', cli)
        self.assertNotIn("nvidia-driver-595", role)
        self.assertIn('"gpu",', cli)

    def test_kubuntu_manages_factory_internal_display_policy(self):
        profile = json.loads((ROOT / "profiles/kubuntu-laptop.yml").read_text())
        manifest = json.loads(
            (
                ROOT
                / "config/display/lenovo-ideapad-pro-5-16iah10.json"
            ).read_text()
        )
        display = (ROOT / "scripts/configure-display").read_text()
        cli = DOT.read_text()
        playbook = (ROOT / "ansible/local.yml").read_text()

        self.assertTrue(profile["features"]["factory_display_profile"])
        self.assertEqual(
            manifest["panel"]["edid_identifier"],
            "SDC 16900 0 0 2024 0",
        )
        self.assertEqual(manifest["schema_version"], 2)
        self.assertEqual(manifest["default_mode"], "windows-native")
        self.assertEqual(
            manifest["modes"]["windows-native"]["windows_filename"],
            "TPLCD_8BAD_Native.icm",
        )
        self.assertEqual(
            manifest["modes"]["windows-native"]["windows_color_state"],
            7,
        )
        self.assertEqual(
            manifest["modes"]["factory-accurate"]["windows_filename"],
            "TPLCD_8BAD_Default.icm",
        )
        self.assertEqual(
            manifest["modes"]["factory-accurate"]["windows_color_state"],
            4,
        )
        self.assertEqual(manifest["policy"]["adaptive_sync"], "Never")
        self.assertEqual(manifest["policy"]["rgb_range"], "Automatic")
        self.assertEqual(manifest["policy"]["color_profile_source"], "ICC")
        self.assertEqual(
            manifest["policy"]["color_power_tradeoff"],
            "PreferAccuracy",
        )
        self.assertFalse(manifest["policy"]["hdr"])
        self.assertFalse(manifest["policy"]["wide_color_gamut"])
        self.assertEqual(manifest["policy"]["max_bits_per_color"], 0)
        self.assertEqual(manifest["policy"]["sdr_gamut_wideness"], 1.0)
        self.assertIn('"udisksctl", "mount"', display)
        self.assertIn('"kscreen-doctor", command', display)
        self.assertIn("colorProfileSource", display)
        self.assertIn("maxbpc", display)
        self.assertIn("sdrGamut", display)
        self.assertIn('"factory_display_profile"', cli)
        self.assertIn('"Internal OLED display"', cli)
        self.assertIn('sub.add_parser("display")', cli)
        self.assertIn('"Internal OLED color mode"', cli)
        self.assertIn('"--mode"', display)
        self.assertIn('"--status"', display)
        self.assertIn('"internal display policy"', cli)
        portable_apply = playbook.split("- name: Apply portable configuration", 1)[1].split(
            "- name: Configure native application window frames", 1
        )[0]
        for tag in ("tmux", "nvim", "display", "vscode"):
            self.assertIn(f"- {tag}", portable_apply)

        chrome_wrapper = (ROOT / "config/chromium/google-chrome-stable").read_text()
        default_chrome_wrapper = (
            ROOT / "config/chromium/google-chrome-stable-default"
        ).read_text()
        code_wrapper = (ROOT / "config/chromium/code").read_text()
        obsidian_wrapper = (ROOT / "config/obsidian/obsidian").read_text()
        chrome_desktop = (ROOT / "config/chromium/google-chrome.desktop").read_text()
        code_desktop = (ROOT / "config/chromium/code.desktop").read_text()
        obsidian_desktop = (ROOT / "config/obsidian/obsidian.desktop").read_text()
        for managed in (
            chrome_wrapper,
            code_wrapper,
            obsidian_wrapper,
            code_desktop,
        ):
            self.assertIn("--disable-features=WaylandWpColorManagerV1", managed)
        self.assertIn(
            'export SSH_AUTH_SOCK="${HOME}/.bitwarden-ssh-agent.sock"',
            obsidian_wrapper,
        )
        self.assertIn("config/chromium/google-chrome-stable", cli)
        self.assertIn(".local/bin/google-chrome-stable", cli)
        self.assertIn("scripts/configure-native-frames", chrome_wrapper)
        self.assertIn('"$frame_tool" --ensure', chrome_wrapper)
        for launcher in (chrome_wrapper, default_chrome_wrapper):
            self.assertIn("--force-prefers-no-reduced-motion", launcher)
        self.assertIn("--password-store=kwallet6", chrome_wrapper)
        self.assertIn("--password-store=kwallet6", default_chrome_wrapper)
        self.assertIn("scripts/configure-native-frames", default_chrome_wrapper)
        self.assertLess(default_chrome_wrapper.index('"$frame_tool" --ensure'),
                        default_chrome_wrapper.index("exec /usr/bin/google-chrome-stable"))
        self.assertIn('Path.home() / ".local/bin/google-chrome"', cli)
        self.assertIn("/proc/self/oom_score_adj", chrome_wrapper)
        self.assertIn("printf '500\\n'", chrome_wrapper)
        self.assertIn("/proc/self/oom_score_adj", default_chrome_wrapper)
        self.assertIn("printf '500\\n'", default_chrome_wrapper)
        self.assertIn("google-chrome-stable-default", cli)
        self.assertIn(
            "Exec=/home/dovie/.local/bin/google-chrome-stable %U",
            chrome_desktop,
        )
        self.assertIn("config/chromium/code", cli)
        self.assertIn(".local/bin/code", cli)
        self.assertIn("config/obsidian/obsidian", cli)
        self.assertIn(".local/bin/obsidian", cli)
        self.assertIn("Chromium native-gamut policy", cli)
        self.assertIn("Exec=/home/dovie/.local/bin/google-chrome-stable", cli)

    def test_kubuntu_manages_vscode_and_fullscreen_rdp_files(self):
        profile = json.loads((ROOT / "profiles/kubuntu-laptop.yml").read_text())
        catalog = json.loads((ROOT / "packages/catalog.yml").read_text())
        playbook = (ROOT / "ansible/local.yml").read_text()
        vscode = (ROOT / "ansible/tasks/vscode.yml").read_text()
        rdp_role = (ROOT / "ansible/tasks/rdp.yml").read_text()
        rdp_launcher = (ROOT / "config/rdp/dot-rdp").read_text()
        remmina_launcher = (
            ROOT / "config/rdp/dot-remmina-f5"
        ).read_text()
        remmina_preferences = (
            ROOT / "config/rdp/configure-remmina"
        ).read_text()
        rdp_desktop = (
            ROOT / "config/rdp/io.github.doview.dotfiles.rdp.desktop"
        ).read_text()
        rdp_mime = (ROOT / "config/rdp/rdp-mime.xml").read_text()
        safe_paste_task = (
            ROOT / "ansible/tasks/safe-keystroke-paste.yml"
        ).read_text()
        safe_paste_installer = (
            ROOT / "scripts/install-safe-keystroke-paste"
        ).read_text()
        shortcuts = (
            ROOT / "config/kde/.config/kglobalshortcutsrc"
        ).read_text()
        cli = DOT.read_text()

        self.assertTrue(profile["features"]["vscode"])
        self.assertTrue(profile["features"]["rdp_files"])
        self.assertTrue(profile["features"]["safe_keystroke_paste"])
        self.assertIn("code", profile["packages"]["apt"])
        self.assertIn("freerdp", profile["packages"]["brew"])
        self.assertEqual(catalog["tools"]["code"]["provider"], "apt")
        for stock in ("remmina", "remmina-plugin-rdp", "freerdp-sdl"):
            self.assertNotIn(stock, profile["packages"]["apt"])
            self.assertNotIn("- " + stock, rdp_role)
        self.assertIn("tasks/vscode.yml", playbook)
        self.assertIn("tasks/rdp.yml", playbook)
        self.assertIn("tasks/safe-keystroke-paste.yml", playbook)
        self.assertIn("desktop-mods-release", safe_paste_installer)
        self.assertIn("python3-pyqt6", safe_paste_task)
        self.assertIn("dot-safe-keystroke-paste=Meta+Shift+V", shortcuts)
        self.assertIn("dot-safe-keystroke-paste-cancel=Meta+Shift+C", shortcuts)
        self.assertIn("https://packages.microsoft.com/repos/code", vscode)
        self.assertIn(
            "BC528686B50D79E339D3721CEB3E94ADBE1229CF",
            vscode,
        )
        self.assertIn("Pin-Priority: 9999", vscode)
        self.assertIn("state: latest", vscode)
        self.assertIn("libgtk-3-dev", rdp_role)
        self.assertIn("scripts/install-reminenow", cli)
        self.assertIn(".local/bin/reminenow", rdp_launcher)
        self.assertIn('exec "$client" --connect "$rdp_file"', rdp_launcher)
        self.assertNotIn("exec remmina ", rdp_launcher)
        self.assertNotIn("sdl-freerdp", rdp_launcher)
        self.assertNotIn("cert:ignore", rdp_launcher)
        self.assertNotIn("/p:", rdp_launcher)
        self.assertIn('"scale": "1"', remmina_launcher)
        self.assertIn('"resolution_mode": "0"', remmina_launcher)
        self.assertIn('candidate.get("primary")', remmina_launcher)
        self.assertIn('output["scale"]', remmina_launcher)
        self.assertIn('"--desktop-scale"', remmina_launcher)
        self.assertIn('"--device-scale"', remmina_launcher)
        self.assertIn('"resolution_width": resolution_width', remmina_launcher)
        self.assertIn('"resolution_height": resolution_height', remmina_launcher)
        self.assertIn('"viewmode": "4"', remmina_launcher)
        self.assertIn('"quality": "9"', remmina_launcher)
        self.assertNotIn('"--enable-fullscreen"', remmina_launcher)
        self.assertIn("DOT_REMMINA_CONFIGURE", remmina_launcher)
        self.assertIn('"cert_ignore": "0"', remmina_launcher)
        self.assertIn('"ignore-tls-errors": "0"', remmina_launcher)
        self.assertIn('"rdp_desktopScaleFactor"', remmina_preferences)
        self.assertIn('"rdp_deviceScaleFactor"', remmina_preferences)
        self.assertIn('"rdp_quality_9": "80"', remmina_preferences)
        self.assertIn('"start_dynres": "false"', remmina_preferences)
        self.assertIn('"fullscreen_toolbar_visibility": "2"', remmina_preferences)
        self.assertIn('"confirm_close": "false"', remmina_preferences)
        self.assertIn('"deny_screenshot_clipboard": "false"', remmina_preferences)
        self.assertIn('"shortcutkey_clipboard": "118"', remmina_preferences)
        self.assertIn('"shortcutkey_minimize": "109"', remmina_preferences)
        self.assertIn('"shortcutkey_viewonly": "65478"', remmina_preferences)
        self.assertIn('"keyboard_grab": "1"', remmina_launcher)
        self.assertIn('"disableclipboard": "0"', remmina_launcher)
        self.assertIn('"sound": "local"', remmina_launcher)
        self.assertIn('"microphone": "sys:pulse"', remmina_launcher)
        self.assertIn(
            "MimeType=application/x-rdp;application/x-remmina;",
            rdp_desktop,
        )
        self.assertIn('type="application/x-rdp"', rdp_mime)
        self.assertIn('pattern="*.rdp"', rdp_mime)
        self.assertIn('pattern="*.rdpw"', rdp_mime)
        self.assertIn('"Visual Studio Code"', cli)
        self.assertIn('"Remote Desktop files"', cli)
        self.assertIn('"io.github.doview.dotfiles.rdp.desktop"', cli)
        self.assertIn('"application/x-remmina"', cli)
        self.assertIn("Always write an explicit default", cli)

    def test_kubuntu_manages_android_tools(self):
        profile = json.loads((ROOT / "profiles/kubuntu-laptop.yml").read_text())
        catalog = json.loads((ROOT / "packages/catalog.yml").read_text())

        self.assertIn("adb", profile["packages"]["apt"])
        self.assertIn("scrcpy", profile["packages"]["apt"])
        self.assertEqual(catalog["tools"]["adb"]["provider"], "apt")
        self.assertEqual(catalog["tools"]["scrcpy"]["provider"], "apt")

    def test_kubuntu_manages_agent_friendly_game_development(self):
        profile = json.loads((ROOT / "profiles/kubuntu-laptop.yml").read_text())
        catalog = json.loads((ROOT / "packages/catalog.yml").read_text())
        playbook = (ROOT / "ansible/local.yml").read_text()
        task = (ROOT / "ansible/tasks/godot.yml").read_text()
        installer = (ROOT / "scripts/install-godot").read_text()

        self.assertTrue(profile["features"]["godot_engine"])
        self.assertIn("blender", profile["packages"]["apt"])
        self.assertIn("dotnet-sdk-10.0", profile["packages"]["apt"])
        self.assertEqual(catalog["tools"]["blender"]["provider"], "apt")
        self.assertEqual(catalog["tools"]["dotnet-sdk-10.0"]["provider"], "apt")
        self.assertIn("tasks/godot.yml", playbook)
        self.assertIn("blender", task)
        self.assertIn("dotnet-sdk-10.0", task)
        self.assertIn("godotengine/godot-builds", installer)
        self.assertIn("mono_linux_${godot_arch}.zip", installer)
        self.assertIn("mono_export_templates.tpz", installer)
        self.assertIn("sha256sum --check --status", installer)
        self.assertIn('temporary_root="$install_root"', installer)
        self.assertIn('cp -a "$editor_home"/. "$new_release/"', installer)
        self.assertIn('-d "$release_dir/GodotSharp/Api/Debug"', installer)
        self.assertIn('ln -sfn "$release_dir/godot" "$bin_home/godot"', installer)
        self.assertIn('ln -sfn "$release_dir/godot" "$bin_home/godot4"', installer)

    def test_kubuntu_retires_anydesk_in_favor_of_ssh_and_nomachine(self):
        profile = json.loads((ROOT / "profiles/kubuntu-laptop.yml").read_text())
        playbook = (ROOT / "ansible/local.yml").read_text()

        self.assertFalse(profile["features"]["anydesk"])
        self.assertNotIn("anydesk", profile["packages"]["apt"])
        self.assertIn("Remove retired remote-access packages", playbook)
        self.assertIn("Remove retired AnyDesk repository configuration", playbook)
        self.assertIn("- anydesk", playbook)

    def test_kubuntu_profiles_mount_smb_for_native_desktop_apps(self):
        load = runpy.run_path(str(DOT))["load_profile"]
        for name in ("kubuntu-desktop", "kubuntu-laptop"):
            packages = load(name)["packages"]["apt"]
            self.assertIn("gvfs-backends", packages)
            self.assertIn("gvfs-fuse", packages)

    def test_kubuntu_desktop_inherits_workstation_policy_without_laptop_hardware(self):
        module = runpy.run_path(str(DOT))
        profile = module["load_profile"]("kubuntu-desktop")
        manifest = json.loads(
            (ROOT / "devices/dovie-desktop-linux.yml").read_text()
        )

        self.assertTrue(profile["features"]["kde"])
        self.assertTrue(profile["features"]["tailscale"])
        self.assertTrue(profile["features"]["nomachine"])
        self.assertTrue(profile["features"]["krdp_server"])
        self.assertTrue(profile["features"]["meshcentral_agent"])
        self.assertFalse(profile["features"]["anydesk"])
        self.assertFalse(profile["features"]["factory_display_profile"])
        self.assertTrue(profile["features"]["inputactions"])
        self.assertFalse(profile["features"]["ideapad_fn_lock"])
        self.assertFalse(profile["features"]["lid_power_saver"])
        self.assertFalse(profile["features"]["nvidia_driver"])
        self.assertFalse(profile["features"]["touchpad_jump_workaround"])
        self.assertIn("openssh-server", profile["packages"]["apt"])
        self.assertIn("ratbagd", profile["packages"]["apt"])
        self.assertNotIn("anydesk", profile["packages"]["apt"])
        self.assertTrue(any("G502" in note and "900 DPI" in note for note in manifest["notes"]))
        self.assertEqual(manifest["profile"], "kubuntu-desktop")
        self.assertEqual(
            manifest["approved_tags"], ["krdp", "meshcentral", "nomachine"]
        )

    def test_kubuntu_manages_openssh_server(self):
        profile = json.loads((ROOT / "profiles/kubuntu-laptop.yml").read_text())
        catalog = json.loads((ROOT / "packages/catalog.yml").read_text())

        self.assertIn("openssh-server", profile["packages"]["apt"])
        self.assertEqual(catalog["tools"]["openssh-server"]["provider"], "apt")

    def test_tmux_configuration_is_managed(self):
        cli = DOT.read_text()
        config = (ROOT / "config/tmux/tmux.conf").read_text()
        playbook = (ROOT / "ansible/local.yml").read_text()
        self.assertIn('ROOT / "config/tmux/tmux.conf"', cli)
        self.assertIn('Path.home() / ".config/tmux/tmux.conf"', cli)
        self.assertIn("set -g prefix C-Space", config)
        self.assertIn("C-MouseDown1Pane", config)
        self.assertIn("dot-open-link", config)
        self.assertIn("#{q:mouse_hyperlink}", config)
        self.assertIn("#{q:mouse_word}", config)
        self.assertIn("#{mouse_x}", config)
        self.assertIn("#{pane_left}", config)
        self.assertIn("#{q:mouse_line}", config)
        self.assertIn("--hyperlink=", config)
        self.assertIn("--line=", config)
        self.assertIn("extkeys", config)
        self.assertIn("set -s extended-keys always", config)
        self.assertIn("set -s extended-keys-format csi-u", config)
        self.assertIn("tmux-plugins/tpm", config)
        self.assertIn("~/.config/tmux/plugins/tpm/tpm", config)
        opener = (ROOT / "config/tmux/open-link").read_text()
        self.assertIn("http://*|https://*|mailto:*|file://*", opener)
        self.assertIn("DOT_TMUX_LINK_DRY_RUN", opener)
        self.assertIn('ROOT / "config/tmux/open-link"', cli)
        self.assertIn("Install or update tmux plugin manager", playbook)
        self.assertIn("Install configured tmux plugins", playbook)
        self.assertIn("'FATAL:' in dot_tmux_plugins_install.stderr", playbook)

    def test_portable_clipboard_commands_are_managed(self):
        cli = DOT.read_text()
        common = (ROOT / "config/shell/common.sh").read_text()
        powershell = (ROOT / "config/powershell/profile.ps1").read_text()
        termux = json.loads((ROOT / "profiles/termux.yml").read_text())

        self.assertIn('ROOT / "config/shell/clip"', cli)
        self.assertIn('ROOT / "config/shell/cclip"', cli)
        self.assertIn('Path.home() / ".local/bin/clip"', cli)
        self.assertIn('Path.home() / ".local/bin/cclip"', cli)
        self.assertIn('"clipboard commands"', cli)
        self.assertIn("function cclip", powershell)
        self.assertIn("clip.exe", powershell)
        self.assertIn("termux-api", termux["packages"]["pkg"])
        self.assertNotIn("alias clip=", common)

    def test_kubuntu_uses_separate_clipboard_and_emoji_tools(self):
        cli = DOT.read_text()
        profile = json.loads((ROOT / "profiles/kubuntu-laptop.yml").read_text())
        copyq = (ROOT / "config/copyq/configure.js").read_text()
        shortcuts = (ROOT / "config/kde/.config/kglobalshortcutsrc").read_text()
        installer = (ROOT / "scripts/install-emoji-picker").read_text()
        copyq_installer = (ROOT / "scripts/install-copyq").read_text()
        copyq_configurer = (ROOT / "scripts/configure-copyq").read_text()
        copyq_helper = (ROOT / "config/copyq/dot-copyq-paste").read_text()
        copyq_acceptance = (ROOT / "scripts/test-copyq-paste").read_text()
        copyq_theme = (ROOT / "config/copyq/github-dark.ini").read_text()
        copyq_tasks = (ROOT / "ansible/tasks/copyq.yml").read_text()
        uinput_rule = (ROOT / "config/udev/99-dotfiles-uinput.rules").read_text()
        emoji_config = json.loads(
            (ROOT / "config/emoji-picker/config.json").read_text()
        )

        self.assertTrue(profile["features"]["copyq"])
        self.assertTrue(profile["features"]["emoji_picker"])
        self.assertIn("python3-pyqt6", profile["packages"]["apt"])
        self.assertIn("python3-gi-cairo", profile["packages"]["apt"])
        self.assertIn("ydotool", profile["packages"]["apt"])
        self.assertLess(copyq_tasks.index("name: [acl, ydotool]"),
                        copyq_tasks.index("name: ydotool.service"))
        self.assertIn("wl-clipboard", profile["packages"]["apt"])
        self.assertIn("['Clipboard', 'Snippets', 'Prompts', 'Notes']", copyq)
        self.assertIn("maxitems: 100000", copyq)
        self.assertIn("text/uri-list.*:512K;(text/html|text/rtf|application/rtf).*:2M;text/.*:1M;image/.*:100M;.*:4M", copyq)
        self.assertIn("autostart: false", copyq)
        self.assertNotIn("Emoji", copyq)
        self.assertIn("dot-copyq-history-meta=Meta+V", shortcuts)
        self.assertIn("dot-copyq-history-ctrl=Ctrl+`", shortcuts)
        self.assertIn("dot-emoji-picker=Meta+.", shortcuts)
        self.assertIn("stock_emoji_picker: [0]", cli)
        self.assertIn("clipboard_history_meta: [268435542]", cli)
        self.assertIn("clipboard_history_ctrl: [67108960]", cli)
        self.assertNotIn("isGlobalShortcut: true", copyq)
        clipboard_script = (
            ROOT / "config/kwin/dot-clipboard/contents/code/main.js"
        ).read_text()
        history_script = (ROOT / "config/copyq/dot-copyq-history").read_text()
        copyq_service = (
            ROOT / "config/systemd/user/dot-copyq.service"
        ).read_text()
        copyq_desktop = (
            ROOT / "config/copyq/com.github.hluk.copyq.desktop"
        ).read_text()
        self.assertIn('"Meta+V"', clipboard_script)
        self.assertIn('"Ctrl+`"', clipboard_script)
        self.assertIn('"Meta+."', clipboard_script)
        self.assertIn("dot-copyq-history.service", clipboard_script)
        self.assertIn("dot-emoji-picker.service", clipboard_script)
        self.assertIn('"RestartUnit"', clipboard_script)
        self.assertIn('"dot-paste-image-path.service", "fail"', clipboard_script)
        self.assertIn('window.resourceClass === "clipq"', clipboard_script)
        self.assertNotIn('com.github.hluk.copyq', clipboard_script)
        self.assertLess(
            history_script.index('"$clipq" activate'),
            history_script.index("systemctl --user start dot-clipq.service"),
        )
        self.assertIn('exec "$clipq" show', history_script)
        self.assertNotIn('dot-copyq.service', history_script)
        recorder = (ROOT / "config/systemd/user/dot-clipq.service").read_text()
        self.assertIn('clipq --background', recorder)
        self.assertIn('WantedBy=graphical-session.target', recorder)
        self.assertIn("Type=forking", copyq_service)
        self.assertIn("Restart=on-failure", copyq_service)
        self.assertIn("ExecStartPre=-%h/.local/bin/copyq exit", copyq_service)
        self.assertIn("ExecStart=%h/.local/bin/copyq --start-server", copyq_service)
        self.assertIn("ConditionEnvironment=WAYLAND_DISPLAY", copyq_service)
        self.assertIn("PartOf=graphical-session.target", copyq_service)
        self.assertIn("WantedBy=graphical-session.target", copyq_service)
        self.assertNotIn("WantedBy=default.target", copyq_service)
        self.assertFalse((ROOT / "config/copyq/copyq.desktop").exists())
        self.assertIn(
            "Exec=copyq show Clipboard",
            copyq_desktop,
        )
        self.assertIn("jockel09/emoji-picker", installer)
        self.assertIn("releases/latest", installer)
        self.assertNotIn("cmake", installer.lower())
        self.assertIn("QT_QPA_PLATFORM=wayland", copyq_installer)
        self.assertNotIn("export COPYQ_CLIPBOARD_MIME_SIZE_LIMIT", copyq_installer)
        self.assertIn("--appimage-extract", copyq_installer)
        self.assertIn('mktemp -d "$app_root/.install.XXXXXX"', copyq_installer)
        self.assertNotIn('work_dir="$(mktemp -d)"', copyq_installer)
        self.assertIn('chmod 0755 "$source_image"', copyq_installer)
        self.assertLess(
            copyq_installer.index('chmod 0755 "$source_image"'),
            copyq_installer.index('"$source_image" --appimage-extract'),
        )
        luna_installer = (ROOT / "scripts/install-luna-ocr").read_text()
        self.assertIn("desktop-mods-release", luna_installer)
        self.assertIn('current_link="$app_root/current"', copyq_installer)
        self.assertIn('expected_file="$release_dir/image.sha512"', copyq_installer)
        self.assertIn("sha512sum --check --status", copyq_installer)
        self.assertIn("activate_release", copyq_installer)
        self.assertIn('mv -Tf -- "$temporary_link" "$current_link"', copyq_installer)
        self.assertIn('export APPDIR=', copyq_installer)
        self.assertIn('exec "$APPDIR/usr/bin/copyq" "$@"', copyq_installer)
        self.assertIn("CHANGED CopyQ launcher updated.", copyq_tasks)
        self.assertIn(r'exec \"$current_run\"', copyq_installer)
        self.assertIn("global.dotfilesPasteVersion = 5", copyq)
        self.assertIn("global.dotfilesPasteHelper", copyq)
        self.assertIn("str(env('HOME')) + '/.local/bin'", copyq)
        self.assertNotIn("str(info('home')) + '/.local/bin'", copyq)
        self.assertIn("execute(global.dotfilesPasteHelper, '--paste')", copyq)
        self.assertNotIn("execute('dot-copyq-paste')", copyq)
        self.assertIn("global.dotfilesPaste = function()", copyq)
        self.assertNotIn("global.paste = function()", copyq)
        self.assertIn("Object.defineProperty(global, 'paste'", copyq)
        self.assertIn("var managedScriptResult = eval(managedScript)", copyq)
        self.assertIn("CopyQ Wayland paste override is not loaded.", copyq_configurer)
        self.assertNotIn('"$copyq_bin" exit', copyq_configurer)
        self.assertIn("global.paste === global.dotfilesPaste", copyq_configurer)
        self.assertIn("global.dotfilesPasteHelper, '--check'", copyq_configurer)
        self.assertIn("/usr/bin/systemctl", copyq_helper)
        self.assertIn("/usr/bin/ydotool", copyq_helper)
        self.assertIn("--paste|--check", copyq_helper)
        self.assertIn("dot-uinput", copyq_tasks)
        self.assertIn("gpasswd", copyq_tasks)
        self.assertIn('KERNEL=="uinput", GROUP="dot-uinput", MODE="0660"', uinput_rule)
        self.assertIn("Meta+V", copyq_acceptance)
        self.assertIn("Ctrl+`", copyq_acceptance)
        self.assertIn("image/png", copyq_acceptance)
        self.assertIn('copyq("read", "?", "0"', copyq_acceptance)
        self.assertIn('copyq("disable")', copyq_acceptance)
        self.assertIn('"restart", "dot-copyq.service"', copyq_acceptance)
        self.assertIn("loadTheme(arguments[1])", copyq_configurer)
        self.assertIn("CopyQ GitHub Dark theme drifted.", copyq_configurer)
        self.assertIn("bg=#0d1117", copyq_theme)
        self.assertIn("fg=#e6edf3", copyq_theme)
        self.assertIn("sel_bg=#1f6feb", copyq_theme)
        self.assertIn("style_main_window=true", copyq_theme)
        self.assertIn('"clipboard",', cli)
        self.assertIn('"emoji",', cli)
        self.assertIn("startswith('CHANGED ')", (ROOT / "ansible/tasks/copyq.yml").read_text())
        emoji_tasks = (ROOT / "ansible/tasks/emoji-picker.yml").read_text()
        self.assertIn("startswith('CHANGED ')", emoji_tasks)
        self.assertIn("- /usr/bin/python3", emoji_tasks)
        self.assertEqual(emoji_config["insert_method"], "ydotool")
        self.assertTrue(emoji_config["close_on_select"])
        self.assertIn("def palette_clipboard_menu", cli)
        self.assertIn("def emoji_picker_runtime", cli)
        self.assertIn("def clipboard_shortcuts_runtime", cli)
        self.assertIn("PangoCairo.create_layout", cli)
        self.assertIn('"CopyQ clipboard history"', cli)
        self.assertIn('"Emoji Picker"', cli)
        self.assertNotIn(
            "            palette_execute(execute)\n\n\ndef palette_clipboard_menu",
            cli,
        )
        self.assertIn('clipboard = sub.add_parser("clipboard")', cli)
        self.assertIn("def copyq_runtime", cli)
        self.assertIn("def managed_clipboard_callback_ok", cli)
        self.assertIn("dot-clipboard-probe.service", cli)
        self.assertIn('elif action == "test":', cli)
        self.assertIn("dot-test-copyq-paste", cli)
        self.assertNotIn('["systemctl", "--user", "reenable", copyq_unit]', cli)
        self.assertIn("(?:@ai )?", cli)

    def test_kubuntu_routes_screenshot_shortcuts(self):
        cli = DOT.read_text()
        shortcuts = (ROOT / "config/kde/.config/kglobalshortcutsrc").read_text()
        kwin = (ROOT / "config/kde/.config/kwinrc").read_text()
        script = (
            ROOT / "config/kwin/dot-screenshots/contents/code/main.js"
        ).read_text()
        region_service = (
            ROOT / "config/systemd/user/dot-flameshot-region-clipboard.service"
        ).read_text()
        full_service = (
            ROOT / "config/systemd/user/dot-flameshot-full-clipboard.service"
        ).read_text()
        window_service = (
            ROOT / "config/systemd/user/dot-active-window-clipboard.service"
        ).read_text()
        editor_service = (
            ROOT / "config/systemd/user/dot-flameshot-region-editor.service"
        ).read_text()
        probe_service = (
            ROOT / "config/systemd/user/dot-screenshots-probe.service"
        ).read_text()
        luna_ocr_service = (
            ROOT / "config/systemd/user/dot-luna-ocr-region.service"
        ).read_text()
        luna_assist_service = (
            ROOT / "config/systemd/user/dot-luna-assist-region.service"
        ).read_text()
        xkb_rules = (ROOT / "config/xkb/rules/evdev").read_text()
        xkb_symbols = (ROOT / "config/xkb/symbols/dotfiles").read_text()
        keyboard_config = (ROOT / "config/kde/.config/kxkbrc").read_text()
        active_capture = (ROOT / "scripts/capture-active-window").read_text()
        self.assertIn("_linux capture-active-window", active_capture)
        flameshot_capture = (ROOT / "scripts/capture-flameshot").read_text()
        self.assertIn("_linux capture-flameshot", flameshot_capture)
        config = (ROOT / "config/flameshot/flameshot.ini").read_text()

        self.assertIn("dot-screenshotsEnabled=true", kwin)
        self.assertIn(
            "dot-flameshot-region-clipboard=Meta+Shift+S",
            shortcuts,
        )
        self.assertIn("dot-flameshot-full-clipboard=Print", shortcuts)
        self.assertIn(
            "dot-active-window-clipboard=Alt+Print\\tMeta+Print",
            shortcuts,
        )
        self.assertIn("dot-flameshot-region-editor=Meta+Ctrl+Shift+S", shortcuts)
        self.assertIn("dot-luna-ocr-region=Meta+Shift+T", shortcuts)
        for item, chord, title in (
            ("dot-luna-ocr-region", "T", "Copy Text from Screen Region"),
            ("dot-luna-assist-region", "L", "Ask AI about Screen Region"),
        ):
            self.assertIn(f"{item}=Meta+Shift+{chord},none,{title}", shortcuts)
            self.assertIn(f'"{title}"', cli)
            self.assertIn(f'"{title}"', script)
        self.assertIn("ActiveWindowScreenShot=\n", shortcuts)
        self.assertIn("FullScreenScreenShot=\n", shortcuts)
        self.assertIn("RectangularRegionScreenShot=\n", shortcuts)
        self.assertIn("[services][org.kde.spectacle.desktop]\n_launch=", shortcuts)
        self.assertIn('"_launch",\n        "Spectacle",\n        "Launch Spectacle"', cli)
        self.assertIn('"RestartUnit"', script)
        self.assertIn('"dot-flameshot-region-clipboard.service"', script)
        self.assertIn('"dot-screenshots-probe.service"', script)
        self.assertIn('"dot-luna-ocr-region.service"', script)
        self.assertIn('"dot-luna-assist-region.service"', script)
        self.assertIn('"Alt+Print"', script)
        self.assertIn('capture("dot-active-window-clipboard")', script)
        direct = (ROOT / "config/systemd/user/dot-active-window-clipboard@.service").read_text()
        self.assertIn("ExecStart=%h/.local/lib/desktop-mods/current/mods _linux capture-active-window\n", direct)
        self.assertNotIn("systemd-run", direct)
        self.assertIn('capture("dot-flameshot-full-clipboard")', script)
        direct = (ROOT / "config/systemd/user/dot-flameshot-full-clipboard@.service").read_text()
        self.assertIn("ExecStart=%h/.local/lib/desktop-mods/current/mods _linux capture-full-screen\n", direct)
        self.assertNotIn("systemd-run", direct)
        self.assertIn('"StartUnit"', script)
        self.assertIn('unit + "@" + now + ".service"', script)
        for unit, action in (
            (region_service, "capture-flameshot region"),
            (full_service, "capture-full-screen"),
            (window_service, "capture-active-window"),
        ):
            # KWin restarts this launcher. The previous clipboard owner must
            # survive a failed capture or Escape, including on the same key.
            start, = (line for line in unit.splitlines() if line.startswith("ExecStart="))
            self.assertTrue(start.startswith("ExecStart=/usr/bin/systemd-run --user --quiet --collect --service-type=exec "))
            self.assertTrue(start.endswith("-- %h/.local/lib/desktop-mods/current/mods _linux " + action))
            self.assertNotIn("--unit=", start)
            self.assertNotIn("--wait", start)
            self.assertIn("StartLimitIntervalSec=1s", unit)
        self.assertIn('ROOT / "scripts/capture-full-screen"', cli)
        self.assertIn('ROOT / "scripts/capture-flameshot"', cli)
        self.assertIn("--setenv=QT_QPA_PLATFORM=wayland", window_service)
        self.assertIn("screenshot capture --edit", editor_service)
        self.assertIn("exec /usr/bin/flameshot gui", editor_service)
        self.assertNotIn("--pin", editor_service)
        self.assertIn("RemainAfterExit=yes", probe_service)
        self.assertIn("luna-ocr capture", luna_ocr_service)
        self.assertIn("luna-ocr ask", luna_assist_service)
        self.assertIn(
            "LoadCredentialEncrypted=luna-ocr-openai-api-key",
            luna_ocr_service,
        )
        self.assertIn("showHelp=false", config)
        self.assertIn("uiColor=#161b22", config)
        self.assertIn("contrastUiColor=#58a6ff", config)
        self.assertIn("def sync_managed_screenshot_shortcuts", cli)
        self.assertIn("def managed_screenshot_callback_ok", cli)
        self.assertIn("org.kde.KGlobalAccel.unregister", cli)
        self.assertIn("kwin-dot-screenshots-runtime", cli)
        self.assertIn("config/xkb/rules/evdev", cli)
        self.assertIn("config/xkb/symbols/dotfiles", cli)
        self.assertIn('".config/kxkbrc"', cli)
        self.assertIn("dotfiles:alt_print", xkb_rules)
        self.assertIn("+dotfiles(alt_print)", xkb_rules)
        self.assertIn('type[Group1] = "TWO_LEVEL"', xkb_symbols)
        self.assertIn("[ Print, Print ]", xkb_symbols)
        self.assertIn("Options=dotfiles:alt_print", keyboard_config)
        self.assertIn('selected("screenshots", "kde")', cli)
        self.assertIn('"screenshots",', cli)
        fn_lock = (
            ROOT / "config/udev/90-dotfiles-ideapad-fn-lock.rules"
        ).read_text()
        playbook = (ROOT / "ansible/local.yml").read_text()
        self.assertIn('KERNEL=="VPC2004:00"', fn_lock)
        self.assertIn('ATTR{fn_lock}="1"', fn_lock)
        self.assertIn("Make the IdeaPad screenshot key emit Print", playbook)
        self.assertIn("--sysname-match=VPC2004:00", playbook)

    def test_kubuntu_manages_bun_with_vite_plus(self):
        profile = json.loads((ROOT / "profiles/kubuntu-laptop.yml").read_text())
        catalog = json.loads((ROOT / "packages/catalog.yml").read_text())
        manifest = json.loads((ROOT / "packages/vite-plus.yml").read_text())
        self.assertNotIn("bun", profile["packages"]["brew"])
        self.assertNotIn("bun", catalog["tools"])
        self.assertEqual(manifest["package_manager_modes"]["bun"], "managed")

    def test_linux_workstations_explicitly_manage_deno_with_homebrew(self):
        profile = json.loads((ROOT / "profiles/common-linux.yml").read_text())
        catalog = json.loads((ROOT / "packages/catalog.yml").read_text())

        self.assertIn("deno", profile["packages"]["brew"])
        self.assertEqual(catalog["tools"]["deno"]["provider"], "brew")

    def test_tailcat_is_managed_on_kubuntu_and_windows(self):
        laptop = json.loads((ROOT / "profiles/kubuntu-laptop.yml").read_text())
        desktop = runpy.run_path(str(DOT))["load_profile"]("kubuntu-desktop")
        windows = json.loads((ROOT / "profiles/windows-host.yml").read_text())
        catalog = json.loads((ROOT / "packages/catalog.yml").read_text())

        self.assertIn("tailcat", laptop["packages"]["brew"])
        self.assertIn("tailcat", desktop["packages"]["brew"])
        self.assertIn("tailcat", windows["packages"]["scoop"])
        self.assertEqual(catalog["tools"]["tailcat"]["provider"], "brew")

    def test_kubuntu_manages_ynab_cli_with_bun(self):
        laptop = json.loads((ROOT / "profiles/kubuntu-laptop.yml").read_text())
        desktop = runpy.run_path(str(DOT))["load_profile"]("kubuntu-desktop")
        catalog = json.loads((ROOT / "packages/catalog.yml").read_text())
        playbook = (ROOT / "ansible/local.yml").read_text()
        cli = DOT.read_text()

        self.assertIn("@stephendolan/ynab-cli", laptop["packages"]["bun"])
        self.assertIn("@stephendolan/ynab-cli", desktop["packages"]["bun"])
        self.assertIn("libsecret-1-dev", laptop["packages"]["apt"])
        self.assertEqual(
            catalog["tools"]["@stephendolan/ynab-cli"]["provider"], "bun"
        )
        self.assertEqual(
            catalog["tools"]["@stephendolan/ynab-cli"]["command"], "ynab"
        )
        self.assertIn("Install or upgrade managed Bun CLI packages", playbook)
        self.assertIn("argv: [bun, install, --global", playbook)
        self.assertIn('PATH: "{{ ansible_facts.env.HOME }}/.vite-plus/bin:{{ ansible_facts.env.PATH }}"', playbook)
        self.assertIn('BUN_INSTALL: "{{ ansible_facts.env.HOME }}/.bun"', playbook)
        self.assertIn('packages.get("bun", [])', cli)
        self.assertIn('["bun", "pm", "ls", "--global"]', cli)
        self.assertIn('bun_env["BUN_INSTALL"]', cli)

    def test_ansible_reports_task_timing_during_long_updates(self):
        config = (ROOT / "ansible/ansible.cfg").read_text()

        self.assertIn("callbacks_enabled = ansible.posix.profile_tasks", config)
        self.assertIn("[callback_profile_tasks]", config)
        self.assertIn("summary_only = False", config)

    def test_linux_workstations_manage_cloudflare_cli_with_npm(self):
        profile = json.loads((ROOT / "profiles/common-linux.yml").read_text())
        catalog = json.loads((ROOT / "packages/catalog.yml").read_text())
        playbook = (ROOT / "ansible/local.yml").read_text()

        self.assertIn("cf", profile["packages"]["npm"])
        self.assertEqual(catalog["tools"]["cf"]["provider"], "npm")
        self.assertIn("Install or upgrade managed npm CLI packages", playbook)
        self.assertIn("argv: [npm, install, --global", playbook)
        self.assertIn("tags: [packages, npm, app-updates]", playbook)
        self.assertIn('packages.get("npm", [])', DOT.read_text())
        self.assertIn('if not command_exists(catalog.get(package, {}).get("command", package))', DOT.read_text())
        package_scope = DOT.read_text().split("package_apply_selected =", 1)[1].split(
            "kde_system_apply_selected =", 1
        )[0]
        self.assertNotIn('"npm"', package_scope)

    def test_kubuntu_profiles_manage_slidev(self):
        module = runpy.run_path(str(DOT))
        for profile in ("kubuntu-laptop", "kubuntu-desktop"):
            self.assertIn("@slidev/cli", module["load_profile"](profile)["packages"]["npm"])
        catalog = json.loads((ROOT / "packages/catalog.yml").read_text())
        self.assertEqual(catalog["tools"]["@slidev/cli"], {"provider": "npm", "command": "slidev"})

    def test_herdr_workspace_close_shortcuts(self):
        keys = tomllib.loads((ROOT / "config/herdr/config.toml").read_text())["keys"]
        commands = {item["key"]: item["command"] for item in keys["command"]}
        self.assertEqual(keys["close_workspace"], "")
        self.assertEqual(commands["ctrl+w"], ":")
        self.assertEqual(commands["ctrl+shift+w"], "dot-herdr-workspace close")
        self.assertEqual(commands["ctrl+shift+t"], "dot-herdr-workspace reopen")
        self.assertIn("keybind = ctrl+shift+w=unbind", (ROOT / "config/ghostty/config").read_text().splitlines())

    def test_linux_workstations_manage_herdr_with_homebrew(self):
        profile = json.loads((ROOT / "profiles/common-linux.yml").read_text())
        catalog = json.loads((ROOT / "packages/catalog.yml").read_text())
        config = (ROOT / "config/herdr/config.toml").read_text()
        nvim = (ROOT / "config/nvim/lua/dovie/plugins/init.lua").read_text()
        cli = DOT.read_text()
        self.assertIn("herdr", profile["packages"]["brew"])
        self.assertEqual(catalog["tools"]["herdr"]["provider"], "brew")
        self.assertIn('prefix = "ctrl+space"', config)
        self.assertIn('split_vertical = "prefix+shift+backslash"', config)
        self.assertIn('command = "dot-herdr-navigate left alt+h"', config)
        self.assertIn('command = "dot-herdr-navi"', config)
        self.assertIn('ROOT / "config/herdr/config.toml"', cli)
        self.assertIn('ROOT / "scripts/configure-herdr"', cli)
        self.assertIn('selected("shell", "tmux", "herdr")', cli)
        self.assertIn("vim.env.HERDR_PANE_ID == nil", nvim)

    def test_luna_ocr_release_installer_is_managed(self):
        cli = DOT.read_text()
        installer = (ROOT / "scripts/install-luna-ocr").read_text()
        profile = json.loads((ROOT / "profiles/kubuntu-laptop.yml").read_text())
        self.assertTrue(profile["features"]["luna_ocr"])
        self.assertIn("desktop-mods-release", installer)
        self.assertIn("--check) action=check", installer)
        self.assertIn('sub.add_parser("luna-ocr")', cli)
        self.assertIn('ROOT / "scripts/install-luna-ocr"', cli)

    def test_zsh_uses_fzf_for_normal_tab_completion(self):
        common = json.loads((ROOT / "profiles/common-linux.yml").read_text())
        catalog = json.loads((ROOT / "packages/catalog.yml").read_text())
        zshrc = (ROOT / "config/shell/zshrc").read_text()

        self.assertIn("fzf-tab", common["packages"]["brew"])
        self.assertEqual(catalog["tools"]["fzf-tab"]["provider"], "brew")
        self.assertIn("opt/fzf-tab/share/fzf-tab/fzf-tab.zsh", zshrc)
        self.assertIn("zstyle ':completion:*' menu no", zshrc)
        self.assertIn("zstyle ':fzf-tab:*' fzf-flags", zshrc)
        self.assertIn("zle -A fzf-tab-complete _dot_fzf_tab_upstream", zshrc)
        self.assertIn("commands[dd]=/usr/bin/true", zshrc)
        self.assertIn("commands[gdd]=/usr/bin/true", zshrc)
        self.assertIn("zle -N fzf-tab-complete _dot_fzf_tab_complete", zshrc)
        self.assertLess(
            zshrc.index("opt/fzf-tab/share/fzf-tab/fzf-tab.zsh"),
            zshrc.index("share/zsh-autosuggestions/zsh-autosuggestions.zsh"),
        )

    def test_fzf_theme_is_shared_while_previews_remain_contextual(self):
        cli = DOT.read_text()
        shell = (ROOT / "config/shell/common.sh").read_text()
        zshrc = (ROOT / "config/shell/zshrc").read_text()
        git_switcher = (ROOT / "config/git/bin/git-switcher").read_text()
        powershell = (ROOT / "config/powershell/profile.ps1").read_text()
        neovim = (ROOT / "config/nvim/lua/dovie/plugins/init.lua").read_text()

        self.assertIn('ROOT / "config/fzf/fzfrc"', cli)
        self.assertIn('ROOT / "config/fzf/preview"', cli)
        self.assertIn("FZF_DEFAULT_OPTS_FILE", shell)
        self.assertIn("FZF_CTRL_T_OPTS", shell)
        self.assertIn("dot-fzf-preview {}", shell)
        self.assertNotIn("--preview", shell.split("FZF_CTRL_R_OPTS=", 1)[1].splitlines()[0])
        self.assertIn("fzf-preview", zshrc)
        self.assertIn("Recent commits", git_switcher)
        self.assertIn("FZF_DEFAULT_OPTS_FILE", powershell)
        self.assertIn('title = " FZF "', neovim)

    def test_git_sync_is_managed_and_enabled_for_primary_branches(self):
        cli = DOT.read_text()
        playbook = (ROOT / "ansible/local.yml").read_text()
        root_gitconfig = (ROOT / "config/git/root.gitconfig").read_text()
        sync_gitconfig = (ROOT / "config/git/sync.gitconfig").read_text()
        installer = (ROOT / "scripts/install-git-sync").read_text()

        self.assertIn('scripts/install-git-sync', cli)
        self.assertIn('scripts/install-git-sync', playbook)
        self.assertIn('tags: [packages, config, git, app-updates]', playbook)
        self.assertIn('path = ~/repos/dotfiles/config/git/sync.gitconfig', root_gitconfig)
        self.assertIn('[branch "master"]', sync_gitconfig)
        self.assertIn('[branch "main"]', sync_gitconfig)
        self.assertEqual(sync_gitconfig.count("syncNewFiles = true"), 2)
        self.assertIn('https://github.com/simonthum/git-sync.git', installer)
        self.assertIn('git ls-remote', installer)

    def test_neovim_is_modern_managed_and_shared_with_wsl(self):
        common = json.loads((ROOT / "profiles/common-linux.yml").read_text())
        catalog = json.loads((ROOT / "packages/catalog.yml").read_text())
        cli = DOT.read_text()
        plugins = (ROOT / "config/nvim/lua/dovie/plugins/init.lua").read_text()
        lsp = (ROOT / "config/nvim/lua/dovie/plugins/lsp.lua").read_text()

        self.assertTrue(common["features"]["neovim"])
        for package in ("neovim", "stylua", "tree-sitter-cli"):
            self.assertIn(package, common["packages"]["brew"])
            self.assertEqual(catalog["tools"][package]["provider"], "brew")
        self.assertIn('ROOT / "config/nvim"', cli)
        self.assertIn('Path.home() / ".config/nvim"', cli)
        self.assertIn("def cmd_nvim", cli)
        self.assertIn("dot-nvim-", cli)
        self.assertIn("publish_nvim_lock", cli)
        self.assertIn('"ibhagwan/fzf-lua"', plugins)
        self.assertIn('"stevearc/oil.nvim"', plugins)
        self.assertIn('"ThePrimeagen/harpoon"', plugins)
        self.assertIn('"sindrets/diffview.nvim"', plugins)
        self.assertIn('"okuuva/auto-save.nvim"', plugins)
        self.assertIn('"saghen/blink.cmp"', lsp)
        self.assertIn("vim.lsp.config", lsp)
        self.assertIn('lsp_format = "fallback"', lsp)
        self.assertNotIn("telescope.nvim", plugins.lower())
        self.assertNotIn("noice.nvim", plugins.lower())
        self.assertNotIn("copilot", plugins.lower())

    def test_glow_is_managed_for_kubuntu_wsl_and_termux(self):
        common = json.loads((ROOT / "profiles/common-linux.yml").read_text())
        catalog = json.loads((ROOT / "packages/catalog.yml").read_text())
        termux = json.loads((ROOT / "profiles/termux.yml").read_text())

        self.assertIn("glow", common["packages"]["brew"])
        self.assertEqual(catalog["tools"]["glow"]["provider"], "brew")
        self.assertIn("glow", termux["packages"]["pkg"])
        for name in ("kubuntu-laptop", "wsl-personal", "wsl-work"):
            profile = json.loads((ROOT / f"profiles/{name}.yml").read_text())
            self.assertIn("common-linux", profile["inherits"])

    def test_neovim_lockfile_is_populated(self):
        lock = json.loads((ROOT / "config/nvim/lazy-lock.json").read_text())
        self.assertGreaterEqual(len(lock), 20)
        for plugin in ("lazy.nvim", "fzf-lua", "oil.nvim", "nvim-lspconfig"):
            self.assertIn(plugin, lock)

    def test_neovim_deployment_backs_up_and_restores_an_existing_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            home = root / "home"
            legacy = home / ".config/nvim"
            legacy.mkdir(parents=True)
            (legacy / "legacy.lua").write_text("-- keep me\n")
            env = os.environ.copy()
            env["HOME"] = str(home)
            env["XDG_CONFIG_HOME"] = str(home / ".config")
            env["XDG_STATE_HOME"] = str(root / "state")
            env["PATH"] = os.pathsep.join(
                ["/home/linuxbrew/.linuxbrew/bin", "/usr/bin", "/bin"]
            )

            applied = subprocess.run(
                [
                    str(DOT),
                    "apply",
                    "--profile",
                    "wsl-personal",
                    "--direct",
                    "--tags",
                    "nvim",
                ],
                text=True,
                capture_output=True,
                env=env,
            )
            self.assertEqual(applied.returncode, 0, applied.stderr)
            self.assertTrue(legacy.is_symlink())
            backups = list((root / "state/dotfiles/backups").iterdir())
            self.assertEqual(len(backups), 1)

            restored = subprocess.run(
                [str(DOT), "rollback", backups[0].name],
                text=True,
                capture_output=True,
                env=env,
            )
            self.assertEqual(restored.returncode, 0, restored.stderr)
            self.assertTrue(legacy.is_dir())
            self.assertFalse(legacy.is_symlink())
            self.assertEqual((legacy / "legacy.lua").read_text(), "-- keep me\n")


if __name__ == "__main__":
    unittest.main()
