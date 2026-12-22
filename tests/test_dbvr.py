import io
import runpy
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
CHECK = runpy.run_path(str(ROOT / "scripts/db-check"))
INSTALL = runpy.run_path(str(ROOT / "scripts/install-dbvr-jdbc"))


class DatabaseTests(unittest.TestCase):
    def test_view_is_bounded(self):
        sql = CHECK["query"]("oracle", "warehouse.stock")
        self.assertEqual(sql, "SELECT * FROM warehouse.stock WHERE 1=0")
        for bad in ["a", "a.b.c", "a.b;update", "a.b@link", "a.b --"]:
            with self.assertRaises(ValueError):
                CHECK["query"]("informix", bad)

    def test_rejected_login_does_not_store(self):
        main = CHECK["main"]
        keyring = mock.Mock()
        result = subprocess.CompletedProcess([], 1, b"", b"login error")
        with mock.patch.dict(main.__globals__, binding=lambda *_: "target",
                             keyring=keyring, invoke=lambda *_: result), \
                mock.patch("sys.argv", ["db-check", "oracle", "--save"]), \
                mock.patch("sys.stdin.isatty", return_value=True), \
                mock.patch("sys.stderr.isatty", return_value=True), \
                mock.patch("builtins.input", return_value="fixture"), \
                mock.patch("getpass.getpass", return_value="test-only"):
            with self.assertRaises(ValueError):
                main()
            keyring.assert_not_called()

    def test_changed_address_stops_before_login(self):
        main = CHECK["main"]
        invoke = mock.Mock()
        with mock.patch.dict(main.__globals__, binding=lambda *_: "new",
                             keyring=lambda *_: b'{"target":"old"}', invoke=invoke), \
                mock.patch("sys.argv", ["db-check", "oracle", "--saved"]):
            with self.assertRaisesRegex(ValueError, "address changed"):
                main()
            invoke.assert_not_called()

    def test_catalog_metadata(self):
        for engine in CHECK["DRIVERS"]:
            statement = CHECK["view_names"](engine, "price,stock")
            self.assertIn("50", statement)
            self.assertIn("LIKE '%PRICE%'", statement)
            with self.assertRaises(ValueError):
                CHECK["view_names"](engine, "stock' OR '1'='1")

    def test_private_arguments(self):
        def check(command, **kwargs):
            self.assertEqual(len(command), 2)
            self.assertNotIn("test-only", str(command))
            self.assertIn("test-only", Path(command[1][1:]).read_text())
        with mock.patch("subprocess.run", side_effect=check):
            CHECK["invoke"](["sql", "--password=test-only"])

    def test_driver_install_and_integrity(self):
        install = INSTALL["install"]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root/"packages").mkdir()
            manifest = root/"packages/dbvr-jdbc.sha256"
            manifest.write_text("ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad com.oracle.database.jdbc ojdbc11 1\n")
            with mock.patch.dict(install.__globals__, ROOT=root), \
                    mock.patch("urllib.request.urlopen", return_value=io.BytesIO(b"abc")) as fetch:
                self.assertTrue(install(root, check=True))
                fetch.assert_not_called()
                self.assertTrue(install(root))
                self.assertFalse(install(root))
                fetch.assert_called_once()
                (root/"drivers/local/ojdbc11-1.jar").write_bytes(b"modified")
                with self.assertRaisesRegex(ValueError, "differs"):
                    install(root)
