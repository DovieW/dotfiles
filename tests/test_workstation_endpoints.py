import json
from pathlib import Path
import os
import runpy
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class EndpointsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.path = self.home / "config/dotfiles/endpoints.json"
        self.path.parent.mkdir(parents=True)
        self.cli = self.home / ".local/bin/homelab"
        self.cli.parent.mkdir(parents=True)
        env = patch.dict(os.environ, HOME=str(self.home), XDG_CONFIG_HOME=str(self.home / "config"))
        env.start()
        self.addCleanup(env.stop)
        self.peers = runpy.run_path(str(ROOT / "scripts/workstation-endpoints.py"))["endpoints"]
        self.rex = runpy.run_path(str(ROOT / "scripts/mac-rex.py"))["desired_hosts"]
        self.data = {a: {"ansible_host": a + ".example.ts.net", "ansible_user": "test"}
                     for a in ("desktop", "laptop", "nas")}

    def test_without_private_config_no_implicit_targets(self):
        self.assertEqual(self.peers(), {})
        with self.assertRaises(SystemExit):
            self.rex()

    def test_file_overrides_registry_and_uses_only_public_interface(self):
        self.cli.write_text("#!/bin/sh\nexit 17\n")
        self.cli.chmod(0o700)
        with patch("subprocess.check_output", return_value=json.dumps(self.data).encode()) as run:
            self.assertEqual(self.peers()["nas"], {"host": "nas.example.ts.net"})
            run.assert_called_once_with([str(self.cli), "hosts", "--json"], timeout=10)
        self.path.write_text(json.dumps(self.data))
        self.assertEqual(self.rex(), {"Desktop": "ssh://test@desktop.example.ts.net",
                                      "IdeaPad": "ssh://test@laptop.example.ts.net"})

    def test_invalid_private_input_never_falls_back_to_a_stale_target(self):
        for change in ({"ansible_host": "short"}, {"ansible_host": "bad.ts.net/dir"},
                       {"ansible_host": "laptop.example.ts.net"}, {"ansible_user": "bad name"}):
            with patch.dict(self.data["desktop"], change):
                self.path.write_text(json.dumps(self.data))
                with self.assertRaises(ValueError):
                    self.peers()
        self.path.write_text('{"laptop": null}')
        with self.assertRaises(ValueError):
            self.peers()
