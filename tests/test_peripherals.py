import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from peripherals import inspect_devices as devices


class PeripheralsTest(unittest.TestCase):
    def test_devices_and_receivers(self):
        with tempfile.TemporaryDirectory() as folder:
            bus = Path(folder)
            for device in ("046D:C539", "3434:D030", "B6A4:4101"):
                (bus / f"0003:{device}.0001").mkdir()
            self.assertFalse(any(d["detected"] for d in devices.inventory(bus).values()))
            for device in ("0003:3434:0B30.0001", "0003:3434:0B30.0002",
                           "0005:046D:B024.0003", "0003:046D:407F.0010"):
                (bus / device).mkdir()
            first = devices.inventory(bus)
            self.assertEqual(first, devices.inventory(bus))
            self.assertEqual(first["q3-he"]["detected"], ["0003:3434:0b30"])
            self.assertEqual(first["g604"]["detected"], ["0005:046d:b024"])
            self.assertEqual(first["g502"]["detected"], ["0003:046d:407f"])

    @patch.object(devices, "ratbag")
    def test_mouse_comparison(self, query):
        record = {"ratbag": "Logitech G502", "detected": ["0003:046d:407f"]}
        baseline = json.loads((devices.ROOT / "g502.json").read_text())
        query.return_value = "Model: usb:046d:4085:0"
        self.assertEqual(devices.compare_mouse(record, baseline)["status"], "model mismatch")
        answers = ["Model: usb:046d:407f:0", "1", "1000", "800dpi"]
        answers.extend(f"{dpi}dpi" for dpi in baseline["dpi_steps"])
        answers.extend(f"Button: {i} is mapped to '{action}'"
                       for i, action in enumerate(baseline["buttons"]) if action)
        answers[-1] = "private macro"
        query.side_effect = answers + ["1"]
        result = devices.compare_mouse(record, baseline)
        self.assertEqual(result["differences"], ["dpi", "button 10"])
        self.assertNotIn("private", str(result))
        query.side_effect = answers + ["0"]
        self.assertIn("changed", devices.compare_mouse(record, baseline)["status"])
