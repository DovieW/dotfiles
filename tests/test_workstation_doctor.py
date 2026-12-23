from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import patch

CLI = runpy.run_path(str(Path(__file__).resolve().parents[1] / "bin/dotfiles"))


class WorkstationDoctor(unittest.TestCase):
    def test_package_alias(self):
        check = CLI["check_external_deb_update"]
        results = [subprocess.CompletedProcess([], 0, line, "") for line in
                   ("asset.deb", "dbvr-ce", "26.3.1", "26.3.1")]
        results.append(subprocess.CompletedProcess([], 1))
        with patch.dict(check.__globals__, run=unittest.mock.Mock(side_effect=results)):
            run = check.__globals__["run"]
            self.assertFalse(check("dbvr").updates)
            self.assertEqual(run.call_args_list[3].args[0][-1], "dbvr-ce")

    def test_native_daemon(self):
        check = CLI["codex_daemon_aligned"]
        with tempfile.TemporaryDirectory() as root:
            cli = Path(root) / "standalone/current/codex"
            daemon = Path(root) / "app-server-daemon/current/bin/codex"
            for path in (cli, daemon):
                path.parent.mkdir(parents=True)
                path.write_bytes(b"same")
            status = dict(managedCodexPath=str(daemon), managedCodexVersion="1",
                          appServerVersion="1", cliVersion="1")
            self.assertTrue(check(cli, status))
            self.assertFalse(check(cli, dict(status, cliVersion="2")))
            self.assertFalse(check(cli, {}))
            daemon.write_bytes(b"stale")
            self.assertFalse(check(cli, status))
            daemon.unlink()
            self.assertFalse(check(cli, status))

    def test_stock_runner_shortcuts(self):
        check = CLI["krunner_shortcuts_ok"]
        for keys, expected in [([134217760, 150994993, 16777362], True), ([134217760], False)]:
            with patch.dict(check.__globals__, kglobal_shortcut=lambda action: keys):
                self.assertEqual(check(""), expected)
