import base64
import copy
import os
from pathlib import Path
import runpy
import socket
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
PAIR = runpy.run_path(str(ROOT / "scripts/crash-enrollment.py"))
GLOBALS = PAIR["stage"].__globals__


def public(number):
    encoded = base64.b64encode(b"\0\0\0\x0bssh-ed25519\0\0\0\x20" + bytes([number]) * 32)
    return "ssh-ed25519 " + encoded.decode()


def entry(name, number):
    return {"hostname": name + ".example.ts.net", "user": "operator", "address": f"100.64.1.{number}",
            "host_key": public(number), "client_key": public(number + 2)}


class PairTests(unittest.TestCase):
    def setUp(self):
        self.data = {"local": entry("first", 1), "peer": entry("second", 2)}
        self.identity = self.data["local"].copy()
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.pending = self.root / "pending.json"
        self.active = self.root / "active.json"
        changes = patch.dict(GLOBALS, DIRECTORY=self.root, PENDING=self.pending, ACTIVE=self.active,
                             KEY=self.root / "id_ed25519", AUTHORIZED=self.root / "authorized_keys",
                             identity=lambda: self.identity)
        changes.start()
        self.addCleanup(changes.stop)
        mock_host = patch.object(socket, "gethostname", return_value="first")
        mock_host.start()
        self.addCleanup(mock_host.stop)

    def test_staging_is_private_repeatable_and_never_activates(self):
        PAIR["stage"](self.data)
        self.assertEqual(PAIR["load"](self.pending), self.data)
        original = self.pending.stat()
        self.assertEqual(original.st_mode & 0o777, 0o600)
        PAIR["stage"](self.data)
        self.assertEqual(original.st_ino, self.pending.stat().st_ino)
        changed = copy.deepcopy(self.data)
        changed["peer"]["client_key"] = public(7)
        with self.assertRaises(ValueError):
            PAIR["stage"](changed)
        self.assertEqual(PAIR["load"](self.pending), self.data)
        self.assertFalse(self.active.exists())

    def test_reject_unsafe_data_before_writing(self):
        for role, field, value in [
                ("peer", "client_key", public(3)), ("peer", "host_key", public(8) + "\nextra"),
                ("local", "host_key", public(8)), ("peer", "user", "x,command=y"),
                ("local", "user", "somebody"), ("peer", "address", "*"),
                ("peer", "address", "100.64.1.1"), ("peer", "address", "192.0.2.2"),
                ("peer", "hostname", "first.example.ts.net"), ("peer", "hostname", "short"),
                ("local", "hostname", "other.example.ts.net"), ("peer", "hostname", "peer.other.ts.net"),
                ("local", "mirror_connection_uuid", "123"), ("peer", "crashkernel_mib", 256),
                ("local", "crashkernel_mib", "256"), ("peer", "other", True)]:
            with self.subTest(role=role, field=field), self.assertRaises(ValueError):
                changed = copy.deepcopy(self.data)
                changed[role][field] = value
                PAIR["stage"](changed)
        self.assertFalse(self.pending.exists())

    def test_revalidate_saved_identity_mode_and_symlinks(self):
        self.data["local"].update(crashkernel_mib=512, mirror_connection_uuid="11111111-1111-4111-8111-111111111111")
        PAIR["stage"](self.data)
        self.assertEqual(PAIR["load"](self.pending), self.data)
        self.active.symlink_to(self.pending)
        with self.assertRaises(ValueError):
            PAIR["load"](self.active)
        os.chmod(self.pending, 0o644)
        with self.assertRaises(ValueError):
            PAIR["load"](self.pending)
        os.chmod(self.pending, 0o600)
        self.identity["client_key"] = public(9)
        with self.assertRaises(ValueError):
            PAIR["load"](self.pending)

    def test_refuse_duplicate_managed_entries_and_symlinks(self):
        path = self.root / "authorized_keys"
        PAIR["check_destination"]()
        marker = "other dot-crash-peer-managed  \n"
        path.write_text("unrelated\n" + marker)
        os.chmod(path, 0o600)
        PAIR["check_destination"]()
        path.write_text(marker * 2)
        with self.assertRaises(ValueError):
            PAIR["check_destination"]()
        path.unlink()
        path.symlink_to(self.pending)
        with self.assertRaises(ValueError):
            PAIR["check_destination"]()

    def test_never_replace_a_partial_identity(self):
        (self.root / "id_ed25519.pub").touch()
        with patch("subprocess.run") as run, patch("os.umask"):
            PAIR["initialize"]()
            run.assert_not_called()
