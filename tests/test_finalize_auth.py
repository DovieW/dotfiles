import argparse
from pathlib import Path
import runpy
import subprocess
import unittest
from unittest import mock


class FinalizeAuth(unittest.TestCase):
    def test_one_prompt_and_clear_on_failure(self):
        cli = runpy.run_path(str(Path(__file__).resolve().parents[1] / "bin/dotfiles"))
        fn = cli["cmd_finalize"]
        prompt = mock.Mock(return_value="synthetic")
        admin = mock.Mock()
        args = argparse.Namespace(profile="kubuntu-desktop", finalize_action="apply")
        profile = {"name": args.profile, "features": {"tailscale": True}}
        manifest = {"profile": args.profile, "approved_tags": ["krdp"]}
        def fail(*unused):
            self.assertEqual(fn.__globals__["_CODEX_ADMIN_PASSWORD"], "synthetic")
            raise RuntimeError("test")
        with mock.patch.dict(fn.__globals__, {
            "ensure_device": lambda _: "example",
            "load_profile": lambda _: profile,
            "load_device_manifest": lambda *a, **k: manifest,
            "run": mock.Mock(return_value=subprocess.CompletedProcess([], 1)),
            "administrator_password": prompt,
            "codex_admin_command": admin,
            "apply_finalization_policy": fail,
        }), mock.patch("os.geteuid", return_value=1000):
            with self.assertRaisesRegex(RuntimeError, "test"):
                fn(args)
            self.assertIsNone(fn.__globals__["_CODEX_ADMIN_PASSWORD"])
            prompt.assert_called_once()
            admin.assert_called_once_with(["-k", "-v"])
