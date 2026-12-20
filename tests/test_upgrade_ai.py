import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/upgrade_ai"))
import core


class Dashboard(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state = patch.object(core, "STATE", Path(tmp.name) / "test")
        state.start()
        self.addCleanup(state.stop)
        self.row = dict(
            host="local",
            tool="rex",
            owner="native",
            installed="1.0.0",
            latest="1.1.0",
            path="rex",
            state=["update"],
        )

    def test_order(self):
        versions = ["1.1.0-preview.2", "1.1.0-preview.12", "1.1.0", "1.2.0"]
        self.assertEqual(sorted(reversed(versions), key=core.key), versions)
        with self.assertRaises(core.Issue):
            core.key("n/a")

    def test_runtime(self):
        states = core.classify
        self.assertEqual(
            states(dict(self.row, running="0.9.0")), ["update", "activate"]
        )
        self.assertEqual(
            states(dict(self.row, latest="0.9.0", running="inactive")), ["ahead"]
        )
        self.assertEqual(
            states(dict(self.row, latest=None, running="unknown")),
            ["unknown", "unverified"],
        )
        self.assertEqual(
            states(dict(self.row, latest="1.0.0", running="1.0.0")), ["current"]
        )

    def test_cache_and_refresh(self):
        with patch.object(
            core,
            "manifest",
            return_value={"version": "1.1.0", "createdAt": "2026-01-02"},
        ) as m:
            core.release("rex")
            core.release("rex")
            core.release("rex", True)
            self.assertEqual(m.call_count, 2)

    def test_partial(self):
        site = Mock()
        site.inventory.side_effect = [{"rows": [self.row]}, OSError("private error")]
        with patch.object(core, "release", return_value={"latest": "1.1.0"}):
            rows = core.gather(site, ["a", "b"], ["rex"])
        self.assertEqual(rows[1]["state"], ["unknown"])
        self.assertNotIn("private error", str(rows))

    def test_recommended(self):
        site = Mock(hosts=["local"])
        site.inventory.return_value = {"rows": [self.row], "free": 2**32}
        site.install.return_value = "requested"
        with (
            patch.object(core, "confirm", return_value=True),
            patch.object(core, "audit"),
            patch.object(core, "gather", return_value=[]),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            core.apply(
                site,
                [
                    self.row,
                    dict(self.row, shared=True),
                    dict(self.row, warning="shadowed"),
                    dict(self.row, state=["update", "unverified"]),
                ],
                True,
            )
        site.install.assert_called_once_with(self.row)

    def test_noninteractive(self):
        with (
            patch.object(sys.stdin, "isatty", return_value=False),
            patch.object(sys, "argv", ["upgrade-ai", "update"]),
            contextlib.redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit),
        ):
            core.main()

    def test_rollback_and_checksum(self):
        target = core.STATE / "bin" / "rex"
        target.parent.mkdir(parents=True)

        def install(v):
            target.write_text("#!/bin/sh\necho rex " + v + "\n")
            target.chmod(0o755)

        install("1.0.0")
        saved = core.backup(target, "rex", "1.0.0")
        install("1.1.0")
        with (
            patch.object(core.up, "LOCAL", target.parent),
            patch.object(core, "audit"),
            patch.object(core, "pick", return_value=[0]),
            patch.object(core, "confirm", return_value=True),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            original = saved.read_bytes()
            saved.write_bytes(b"changed")
            with self.assertRaises(core.Issue):
                core.rollback(core.Local())
            saved.write_bytes(original)
            core.rollback(core.Local())
            self.assertEqual(core.history()[0]["latest"], "1.0.0")
            self.assertIn("1.0.0", target.read_text())

    def test_numbered_picker(self):
        with (
            patch.object(core.shutil, "which", return_value=None),
            patch.object(sys.stdin, "isatty", return_value=True),
            patch.object(sys.stdout, "isatty", return_value=True),
            patch("builtins.input", return_value="2 1 1 9"),
            patch("builtins.print"),
        ):
            self.assertEqual(core.pick("test", ["a", "b"], True), [1, 0])
