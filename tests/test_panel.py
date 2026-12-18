import runpy
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch


class PanelTests(unittest.TestCase):
    def test_steps_and_bounds(self):
        service = MagicMock()
        service.Object = object
        service.method.return_value = lambda method: method
        with patch.dict(sys.modules, {
            "dbus": MagicMock(service=service), "dbus.service": service,
            "dbus.mainloop.glib": MagicMock(), "gi.repository": MagicMock(),
        }):
            target = runpy.run_path(str(Path(__file__).parents[1] / "scripts/dot-panel"))["target"]
        for start, action, expected in [(40, "down", 20), (25, "down", 20),
                                        (20, "down", 15), (3, "down", 0),
                                        (90, "up", 100), (25, "up-small", 26),
                                        (25, "down-small", 24)]:
            self.assertEqual(target(start, 100, action), expected)
