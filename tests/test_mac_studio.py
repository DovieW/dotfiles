import argparse
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class StudioTest(unittest.TestCase):
    def setUp(self):
        self.cli = runpy.run_path(str(ROOT / "bin/dotfiles"), run_name="studio_test")
        self.args = argparse.Namespace(profile="mac-studio", check=True, tags=None)

    def test_mac_has_no_linux_inheritance(self):
        profile = self.cli["load_profile"](self.args.profile)
        self.assertEqual(profile["features"], {"mac_studio": True})
        self.assertEqual(profile["inherits"], [])

    def test_refuse_non_mac(self):
        with patch("platform.system", return_value="Linux"):
            with self.assertRaises(self.cli["DotError"]):
                self.cli["_cmd_apply"](self.args)

    def test_apply_and_doctor_only_run_studio(self):
        with patch("platform.system", return_value="Darwin"), patch("subprocess.run") as run:
            self.cli["_cmd_apply"](self.args)
            self.args.check = False
            self.cli["cmd_doctor"](self.args)
            self.cli["_cmd_apply"](self.args)
            self.assertEqual(run.call_count, 3)
            for call, flags in zip(run.call_args_list, [["--check"], ["--check"], []]):
                self.assertEqual(call.args[0][1:], [str(ROOT / "scripts/mac-studio.py"), *flags])
