import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]


class MirrorTests(unittest.TestCase):
    def setUp(self):
        self.module = runpy.run_path(str(ROOT / "scripts/jetkvm-mirror"))
        self.source = dict(name="DP-5", id=7, connected=True, enabled=True, priority=1, replicationSource=0)
        self.sink = dict(name="HDMI-A-2", id=9, connected=True, enabled=True, priority=2, replicationSource=0)
        self.identify = {"DP-5": "Gigabyte M32U", "HDMI-A-2": "JetKVM v1"}.get

    def test_scope(self):
        devices = [path.stem for path in (ROOT/"devices").glob("*.yml")
                   if json.loads(path.read_text()).get("jetkvm_mirror")]
        self.assertEqual(devices, ["workstation"])
        pair = self.module["pair"]
        self.assertEqual(pair([self.sink, self.source], self.identify), (self.source, self.sink))
        for outputs in [
            [self.sink], [self.source], [self.source, dict(self.sink, enabled=False)],
            [self.source, dict(self.sink, connected=False)], [dict(self.source, priority=2), self.sink],
            [dict(self.source, replicationSource=9), self.sink], [self.source, dict(self.sink, name="HDMI-A-1")],
            [self.source, self.sink, dict(self.source, name="DP-7")],
        ]:
            self.assertIsNone(pair(outputs, self.identify))

    def test_guest_profile_matches_only_the_observed_name(self):
        pair = self.module["pair"]
        names = {"DP-5": "Gigabyte M32U", "HDMI-A-2": "JetKVM Guest"}
        outputs = [self.source, self.sink]
        self.assertEqual(pair(outputs, names.get), (self.source, self.sink))
        names["HDMI-A-2"] = "JetKVM Guest Other"
        self.assertIsNone(pair(outputs, names.get))

    def test_edid_model_ignores_serial_and_fails_closed_on_corrupt_data(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/"edid"
            raw = bytearray(128)
            raw[72:90] = b"\0\0\0\xfc\0JetKVM v1\n   "
            raw[-1] = -sum(raw) % 256
            path.write_bytes(raw)
            with patch.object(Path, "glob", return_value=[path]):
                self.assertEqual(self.module["model"]("HDMI-A-2"), "JetKVM v1")
                raw[12] += 1
                path.write_bytes(raw)
                self.assertIsNone(self.module["model"]("HDMI-A-2"))

    def test_live_repair_check_and_repeat(self):
        reconcile = self.module["reconcile"]
        before = self.source, self.sink
        after = self.source, dict(self.sink, replicationSource=7)
        read = Mock(side_effect=[None, before, before, after, after, before, before])
        doctor = Mock()
        with patch.dict(reconcile.__globals__, read_pair=read, doctor=doctor):
            self.assertIn("idle", reconcile())
            with self.assertRaises(RuntimeError):
                reconcile(check=True)
            doctor.assert_not_called()
            self.assertEqual(reconcile(), "restored")
            self.assertEqual(reconcile(), "mirrored")
            doctor.assert_called_once_with("output.HDMI-A-2.mirror.DP-5")
            with self.assertRaisesRegex(RuntimeError, "read-back"):
                reconcile()
