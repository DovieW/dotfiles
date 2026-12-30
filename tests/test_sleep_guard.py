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

    def test_check_cannot_request_sleep(self):
        for ready in (False, True):
            with patch.dict(self.env, hibernate_ready=lambda: ready,
                            request_hibernation=Mock(side_effect=AssertionError)):
                self.assertEqual(self.api["system_cycle"]("check"), int(not ready))
                self.assertEqual(self.api["system_cycle"]("other"), 2)

    def test_restore_only_if_running_including_preparation_failure(self):
        for running in (True, False):
            with tempfile.TemporaryDirectory() as d, patch.dict(
                self.env, guard=lambda mode: 0, desktop_pids=lambda: iter([42] if running else []),
                close_desktop=Mock(side_effect=RuntimeError("failed")), reopen=Mock()
            ):
                marker = Path(d) / "reopen"
                if running:
                    with self.assertRaises(RuntimeError):
                        self.api["pause"](marker)
                else:
                    self.api["pause"](marker)
                self.api["restore"](marker)
                self.api["restore"](marker)
                self.assertEqual(self.env["reopen"].call_count, int(running))

    def test_timeout_kills_only_revalidated_desktop_process(self):
        waits = Mock(side_effect=[False, True])
        with patch.dict(self.env, exit_bitwarden=Mock(), wait_closed=waits,
                        desktop_pids=Mock(side_effect=[[42, 43], [42], []])), patch(
            "os.pidfd_open", side_effect=[10, 11]
        ), patch("os.close"), patch("signal.pidfd_send_signal") as kill:
            self.api["close_desktop"]()
            waits.assert_any_call(10)
            kill.assert_called_once_with(10, 9)

    def test_normal_exit_never_kills(self):
        with patch.dict(self.env, exit_bitwarden=Mock(), wait_closed=lambda seconds: True), patch(
            "os.pidfd_open", side_effect=AssertionError
        ):
            self.api["close_desktop"]()

    def test_waits_for_logind_before_returning(self):
        with patch("pathlib.Path.read_text", return_value="freeze mem disk"), patch(
            "subprocess.run", side_effect=[subprocess.CompletedProcess([], 0),
                                          subprocess.CompletedProcess([], 0, "b true"),
                                          subprocess.CompletedProcess([], 0, "b false")]
        ) as run, patch("time.sleep") as sleep:
            self.assertEqual(self.api["request_hibernation"](), 0)
            self.assertEqual(run.call_count, 3)
            sleep.assert_called_once()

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
