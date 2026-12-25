from pathlib import Path
import runpy
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
DOT = runpy.run_path(str(ROOT / "bin/dotfiles"))


class RecoveryTests(unittest.TestCase):
    def test_masks_before_prerequisites_and_on_resume(self):
        text = (ROOT / "bin/dotfiles").read_text().split("def cmd_bootstrap(args:", 1)[1]
        self.assertLess(text.index("protect_desktop_access("), text.index("state_path ="))
        fn = DOT["protect_desktop_access"]
        run = mock.Mock()
        check = mock.Mock(side_effect=[False, True, True])
        with mock.patch.dict(fn.__globals__, {"run": run, "desktop_sleep_disabled": check}):
            for profile in ("kubuntu-laptop", "wsl-personal", "kubuntu-desktop", "kubuntu-desktop"):
                fn(profile)
        run.assert_called_once_with(["sudo", "systemctl", "mask", *DOT["DESKTOP_SLEEP_TARGETS"]])
        self.assertEqual(check.call_count, 3)
        play = (ROOT / "ansible/local.yml").read_text().split("tags: [config, power, tailscale, desktop-awake]")[0]
        for target in DOT["DESKTOP_SLEEP_TARGETS"]:
            self.assertIn(" - " + target, play)

    def test_incomplete_mask_stops_bootstrap(self):
        fn = DOT["protect_desktop_access"]
        with mock.patch.dict(fn.__globals__, {"run": mock.Mock(),
                "desktop_sleep_disabled": mock.Mock(return_value=False)}):
            with self.assertRaises(DOT["DotError"]):
                fn("kubuntu-desktop")

    def test_wired_only_and_private_record(self):
        fn = DOT["wired_inventory"]
        save = DOT["save_wake_inventory"]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("eth0", "wifi", "bridge"):
                nic = root / name
                nic.mkdir()
                if name != "bridge":
                    (nic / "device").mkdir()
                if name == "wifi":
                    (nic / "wireless").mkdir()
                for field, value in {"type": "1", "address": "02:00:00:00:00:01",
                                     "operstate": "up", "addr_assign_type": "3"}.items():
                    (nic / field).write_text(value)
            capture = mock.Mock(side_effect=["Supports Wake-on: pg\n Wake-on: g",
                                             "Permanent address: 00:11:22:33:44:55"])
            with mock.patch.dict(fn.__globals__, {"command_exists": lambda _: True,
                                                  "capture_inventory_command": capture}):
                records = fn(root)
            self.assertEqual([r["interface"] for r in records], ["eth0"])
            self.assertEqual(records[0]["permanent_mac"], "00:11:22:33:44:55")
            self.assertEqual(records[0]["wake_on_lan"], "g")
            with mock.patch.dict(fn.__globals__, {"command_exists": lambda _: False}):
                self.assertEqual(fn(root)[0]["permanent_mac"], "unknown")
            with mock.patch.dict(save.__globals__, {"STATE_DIR": root, "wired_inventory": lambda: records}):
                save()
            self.assertEqual((root / "wake-inventory.json").stat().st_mode & 0o777, 0o600)
