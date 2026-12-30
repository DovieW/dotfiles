import runpy
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]


class SleepGuard(unittest.TestCase):
    def setUp(self):
        self.api = runpy.run_path(str(ROOT / "config/power/dot-sleep-check"))
        self.env = self.api["guard"].__globals__

    def test_absent_current_stale_and_unavailable(self):
        with tempfile.TemporaryDirectory() as d:
            module = Path(d) / "module"
            library = Path(d) / "libnvidia-ml.so.620.85.02"
            check = self.api["mismatch"]
            with patch("subprocess.run") as run:
                self.assertFalse(check(module, library))
                run.assert_not_called()
                module.write_text("620.85.02\n")
                library.touch()
                run.return_value = subprocess.CompletedProcess([], 0, "620.85.02\n")
                self.assertFalse(check(module, library))
                module.write_text("595.112.07\n")
                self.assertIn("NVML 620", check(module, library))
                library.unlink()
                self.assertIn("installed module 620", check(module, library))
                run.side_effect = FileNotFoundError()
                self.assertFalse(check(module, library))
                library.touch()
                self.assertIn("NVML 620", check(module, library))

    def test_notification_timeout_does_not_bypass_guard(self):
        with patch.dict(self.env, mismatch=lambda: "test mismatch"), patch(
            "subprocess.run", side_effect=subprocess.TimeoutExpired("notify-send", 3)
        ) as run:
            self.assertEqual(self.api["guard"]("status"), 1)
            run.assert_not_called()
            self.assertEqual(self.api["guard"]("guard"), 1)
            self.assertEqual(self.api["guard"]("alert"), 0)
            self.assertEqual(run.call_count, 2)

    def test_prepare_only_exits_on_confirmation_and_never_sleeps(self):
        for answer in ("EXIT", "no"):
            leave = Mock(return_value=True)
            with patch.dict(self.env, guard=lambda mode: 0, hibernate_ready=Mock(
                side_effect=[False, True, True]), exit_bitwarden=leave), patch(
                "sys.stdin.isatty", return_value=True
            ), patch("builtins.input", return_value=answer), patch("subprocess.run") as run:
                self.assertEqual(self.api["prepare"](), int(answer != "EXIT"))
                self.assertEqual(leave.called, answer == "EXIT")
                run.assert_not_called()

    def test_guard_is_required_and_ordered_before_sleep_and_driver_hooks(self):
        unit = (ROOT / "config/systemd/system/dot-nvidia-guard.service").read_text()
        def names(key):
            return {name for line in unit.splitlines() if line.startswith(key + "=")
                    for name in line.split("=")[1].split()}
        self.assertEqual(names("RequiredBy"), names("Before"))
        for name in ("systemd-suspend", "systemd-hibernate", "systemd-suspend-then-hibernate",
                     "systemd-hybrid-sleep", "nvidia-suspend", "nvidia-hibernate"):
            self.assertIn(name + ".service", names("RequiredBy"))
        self.assertNotIn("RemainAfterExit=yes", unit)
