import argparse
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class RexTest(unittest.TestCase):
    def setUp(self):
        self.cli = runpy.run_path(str(ROOT / "bin/dotfiles"), run_name="rex_test")
        self.args = argparse.Namespace(profile="mac-rex", check=True, tags=None)

    def test_mac_has_no_linux_inheritance(self):
        profile = self.cli["load_profile"](self.args.profile)
        self.assertEqual(profile["features"], {"mac_rex": True})
        self.assertEqual(profile["inherits"], [])

    def test_refuse_non_mac(self):
        with patch("platform.system", return_value="Linux"):
            with self.assertRaises(self.cli["DotError"]):
                self.cli["_cmd_apply"](self.args)

    def test_apply_and_doctor_only_run_rex(self):
        with patch("platform.system", return_value="Darwin"), patch("subprocess.run") as run:
            self.cli["_cmd_apply"](self.args)
            self.args.check = False
            self.cli["cmd_doctor"](self.args)
            self.cli["_cmd_apply"](self.args)
            self.assertEqual(run.call_count, 3)
            for call, flags in zip(run.call_args_list, [["--check"], ["--check"], []]):
                self.assertEqual(call.args[0][1:], [str(ROOT / "scripts/mac-rex.py"), *flags])

    def test_only_missing_hosts_are_added(self):
        missing = runpy.run_path(str(ROOT / "scripts/mac-rex.py"))["missing_hosts"]
        rows = [{"host": {"label": "Desktop", "endpoints": ["ssh://a"]}}]
        desired = {"Desktop": "ssh://a", "IdeaPad": "ssh://b"}
        self.assertEqual(missing(desired, rows), {"IdeaPad": "ssh://b"})
        rows.append({"host": {"label": "IdeaPad", "endpoints": ["ssh://b"]}})
        self.assertEqual(missing(desired, rows), {})
        with self.assertRaises(SystemExit):
            missing({"Desktop": "ssh://other"}, rows)


class RexInstallTest(unittest.TestCase):
    def setUp(self):
        self.module = runpy.run_path(str(ROOT / "scripts/mac-rex.py"))
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)

    def test_new_install_then_reuse(self):
        ensure = self.module["ensure_rex"]
        installed = []

        def install(app):
            installed.append(app)
            cli = app / self.module["CLI"]
            cli.parent.mkdir(parents=True)
            cli.touch(mode=0o755)

        with patch.object(Path, "home", return_value=self.home), \
                patch("os.access", return_value=False), \
                patch.dict(ensure.__globals__, install=install, verify=lambda app: None), \
                patch("os.path.lexists", side_effect=lambda p: p != Path("/Applications/Rex.app")
                      and (p.is_symlink() or p.exists())):
            with self.assertRaises(SystemExit):
                ensure(True)
            self.assertEqual(installed, [])
            cli = ensure(False)
            self.assertEqual(ensure(False), cli)
            self.assertEqual(ensure(True), cli)
            self.assertEqual(installed, [self.home / "Applications/Rex.app"])
            link = self.home / ".local/bin/rex"
            self.assertEqual(link.resolve(), Path(cli).resolve())
            link.unlink()
            link.write_text("unrelated")
            with self.assertRaises(SystemExit):
                ensure(False)
            self.assertEqual(link.read_text(), "unrelated")

    def test_reject_corrupt_image_before_mount(self):
        def download(args, check):
            args[-2].write_bytes(b"corrupt")

        with patch("subprocess.run", side_effect=download) as run:
            with self.assertRaisesRegex(SystemExit, "checksum"):
                self.module["install"](self.home / "Rex.app")
            self.assertEqual(run.call_count, 1)
            self.assertFalse((self.home / "Rex.app").exists())

    def test_app_directory_merge(self):
        import json
        doc = {"formatVersion": 1, "records": [
            {"name": "Other", "id": "f" * 32, "locators": ["ssh://other"], "icon": "star"}]}
        desired = {"Desktop": "ssh://one"}
        rows = [{"host": {"id": "host:" + "a" * 32, "label": "Desktop"}}]
        missing = self.module["missing_app"]
        save = self.module["save_app"]
        with patch.dict(save.__globals__, directory=lambda: doc), patch("subprocess.run") as run:
            save(doc, missing(desired, doc), rows)
            saved = json.loads(bytes.fromhex(run.call_args.args[0][-1]))
        self.assertEqual(saved["records"][0], doc["records"][0])
        self.assertEqual(saved["records"][1]["id"], "AAAAAAAA-AAAA-AAAA-AAAA-AAAAAAAAAAAA")
        self.assertEqual(missing(desired, saved), {})
        with self.assertRaises(SystemExit):
            missing({"Desktop": "ssh://wrong"}, saved)

    def test_check_rejects_cli_only(self):
        sync = self.module["sync"]
        with patch.dict(sync.__globals__, ensure_rex=lambda check: "rex",
                        desired_hosts=lambda: {"Desktop": "ssh://test@pc.example.ts.net"},
                        directory=lambda: {"records": []}), patch("subprocess.run") as run:
            with self.assertRaisesRegex(SystemExit, "Missing Rex.app"):
                sync(True)
            run.assert_not_called()
