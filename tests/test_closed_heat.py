import re
import runpy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]


class ClosedHeat(unittest.TestCase):
    def setUp(self):
        module = runpy.run_path(str(ROOT / "config/power/dot-sleep-safety"))
        self.controller = module["SafetyController"]({
            "closed_lid_awake_timeout_sec": 18000,
            "suspend_hibernate_delay_sec": 54000,
        })
        self.env = self.controller.check_heat.__globals__
        self.now = 0
        self.closed = True
        self.temp = 100000
        self.call = Mock(return_value=Mock(returncode=0))
        self.controller.start_action = Mock()
        self.enterContext(patch.dict(self.env, {
            "lid_is_closed": lambda: self.closed,
            "boot_seconds": lambda: self.now,
            "package_temperature": lambda: self.temp,
            "systemctl": self.call,
            "arm_closed_lid_timer": self.call,
            "arm_hibernate_timer": self.call,
            "power_button_events": lambda: {},
            "suspend_failures": lambda: 0,
        }))

    def sample(self, *times):
        for self.now in times:
            self.assertTrue(self.controller.check_heat())

    def test_sustained_heat(self):
        self.controller.sleeping = True
        self.sample(0, 10, 20, 30, 40, 50, 59)
        self.call.assert_not_called()
        self.sample(60, 70)
        self.call.assert_called_once_with("--no-block", "poweroff")

    def test_resets(self):
        self.sample(0, 10, 20, 30, 40, 50)
        self.temp = 99000
        self.sample(60)
        self.temp = 104000
        self.sample(70, 80, 90, 100, 110, 120)
        self.closed = False
        self.sample(130)
        self.closed = True
        self.sample(140, 150, 160, 170, 180, 190)
        self.sample(220, 230, 240, 250, 260, 270)
        with patch.dict(self.env, package_temperature=Mock(side_effect=OSError)):
            with self.assertLogs(level="ERROR"):
                self.sample(280)
        self.sample(290)
        self.call.assert_not_called()

    def test_package_sensor(self):
        read = runpy.run_path(str(ROOT / "config/power/dot-sleep-safety"))["package_temperature"]
        with tempfile.TemporaryDirectory() as tmp:
            device = Path(tmp) / "hwmon3"
            device.mkdir()
            (device / "name").write_text("coretemp")
            (device / "temp1_label").write_text("Package id 0")
            for value in ("bogus", "0", "999999"):
                (device / "temp1_input").write_text(value)
                with self.assertRaises(RuntimeError):
                    read(Path(tmp))
            (device / "temp1_input").write_text("104000")
            self.assertEqual(read(Path(tmp)), 104000)

    def test_backoff(self):
        c = self.controller
        c.closed_since = -20000
        for _ in range(3):
            c.prepare_for_sleep(True)
            self.now += 5
            c.prepare_for_sleep(False)
        self.now += 299
        c.evaluate_closed_timeout()
        self.assertEqual(c.start_action.call_count, 2)
        self.now += 1
        c.evaluate_closed_timeout()
        self.assertEqual(c.start_action.call_count, 3)
        self.closed = False
        c.refresh_lid()
        self.assertIsNone(c.retry_at)
        self.assertEqual(c.rapid_wakes, 0)

    def test_failed_suspend_is_logged_and_retried_only_while_closed(self):
        c = self.controller
        with patch.dict(self.env, suspend_failures=Mock(side_effect=[1, 2, 2, 3])):
            for self.closed in (True, False):
                c.prepare_for_sleep(True)
                with self.assertLogs(level="ERROR") as logs:
                    c.prepare_for_sleep(False)
                self.assertIn("kernel recorded a failed suspend", logs.output[0])
        c.start_action.assert_called_once_with(
            "suspend", "system resumed while lid remained closed"
        )
        self.assertIsNone(c.retry_at)

    def test_firmware(self):
        config = (ROOT / "config/apt/52-dotfiles-nvidia-firmware").read_text()
        pattern = re.search(r'NeverAutoRemove\s*\{\s*"([^"]+)"', config)[1]
        self.assertRegex("nvidia-firmware-595-595.99.02", pattern)
        self.assertNotRegex("nvidia-driver-595-open", pattern)
