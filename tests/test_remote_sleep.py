from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class RemoteSleepTests(unittest.TestCase):
    def test_keep_awake_preserves_idle(self):
        api = runpy.run_path(str(ROOT / "bin/dotfiles"))
        self.assertTrue(api["load_profile"]("kubuntu-desktop")["features"]["workstation_keep_awake"])
        self.assertFalse(api["load_profile"]("kubuntu-laptop")["features"].get("workstation_keep_awake"))
        apply = api["configure_workstation_keep_awake"]
        unit = "workstation-keep-awake.service"
        with tempfile.TemporaryDirectory() as temp, patch.object(Path, "home", return_value=Path(temp)):
            target = Path(temp) / ".config/systemd/user" / unit
            calls = []

            def systemctl(cmd, **kwargs):
                calls.append(cmd[2])
                return subprocess.CompletedProcess(cmd, int(cmd[2].startswith("is-")), stdout="")

            with patch.dict(apply.__globals__, run=systemctl):
                self.assertEqual(apply(True), 1)
                self.assertFalse(target.exists())
                self.assertEqual(calls, ["is-enabled", "is-active"])
                self.assertEqual(apply(False), 1)
                self.assertEqual(calls[-3:], ["daemon-reload", "enable", "start"])
                self.assertIn("--what=sleep ", target.read_text())
                self.assertNotIn("idle", target.read_text())
