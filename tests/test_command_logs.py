import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class CommandLogs(unittest.TestCase):
    def test_private_history_and_failure_lookup(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp)
            env = dict(os.environ, XDG_STATE_HOME=tmp, DOTFILES_TESTING="1")

            def cli(*args):
                return subprocess.run(
                    [ROOT / "bin/dotfiles", *args], env=env, capture_output=True, text=True
                )

            directory = state / "dotfiles/logs"
            directory.mkdir(parents=True)
            for number in range(32):
                (directory / f"run-0-{number}.log").touch()
            result = cli("apply", "--profile", "fake-sensitive-value", "--check")
            self.assertNotEqual(result.returncode, 0)
            self.assertTrue(json.loads(cli("profiles", "--json").stdout))
            self.assertIn("finish ok", cli("logs").stdout)
            failed = cli("logs", "--failed").stdout
            self.assertIn("start apply", failed)
            self.assertIn("finish failed", failed)
            self.assertNotIn("fake-sensitive-value", failed)
            self.assertEqual(len(list(directory.iterdir())), 30)
            self.assertEqual(directory.stat().st_mode & 0o777, 0o700)
            for path in directory.iterdir():
                if path.stat().st_size:
                    self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    @unittest.skipUnless(shutil.which("ansible-playbook"), "requires Ansible")
    def test_task_diagnostics_exclude_raw_results(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "events"
            log.touch(mode=0o600)
            env = dict(os.environ, ANSIBLE_CONFIG=str(ROOT / "ansible/ansible.cfg"),
                       DOTFILES_TASK_LOG=str(log))
            with tempfile.NamedTemporaryFile(dir=ROOT, suffix=".yml", mode="w") as play:
                play.write("""- hosts: localhost
  gather_facts: false
  tasks:
    - name: Hidden label
      ansible.builtin.fail:
        msg: Permission denied
      no_log: true
      ignore_errors: true
    - name: Fake package failure
      ansible.builtin.fail:
        msg: lock-frontend sensitive-test-value
""")
                play.flush()
                result = subprocess.run(["ansible-playbook", play.name], env=env, capture_output=True)
            self.assertEqual(result.returncode, 2)
            text = log.read_text()
            self.assertIn("failed package manager locked", text)
            self.assertIn("Fake package failure", text)
            self.assertNotIn("sensitive-test-value", text)
            self.assertNotIn("Hidden label", text)
            self.assertNotIn("permission denied", text)
