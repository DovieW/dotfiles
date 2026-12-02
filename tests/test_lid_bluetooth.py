import runpy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, call


policy = runpy.run_path(str(Path(__file__).parents[1] / "config/power/dot-lid-bluetooth"))
ADAPTER, DEVICE = policy["ADAPTER"], policy["DEVICE"]


class LidBluetoothTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.state = Path(tmp.name)
        self.radio = {"Address": "00:00:00:00:00:01", "Powered": True}
        self.path = "/org/bluez/hci0"
        self.objects = {self.path: {ADAPTER: self.radio}}
        self.set_power = Mock(side_effect=lambda path, on: self.objects[path][ADAPTER].update(Powered=on))

    def reconcile(self, closed):
        policy["reconcile"](closed, self.objects, self.state, self.set_power)

    def test_waits_for_last_connected_device_then_restores_once(self):
        self.objects["a"] = {DEVICE: {"Connected": True}}
        self.objects["b"] = {DEVICE: {"Connected": True}}
        self.reconcile(True)
        self.objects["a"][DEVICE]["Connected"] = False
        self.reconcile(True)
        self.set_power.assert_not_called()
        self.objects.pop("b")
        self.reconcile(True)
        self.reconcile(True)
        self.set_power.assert_called_once_with(self.path, False)
        self.reconcile(False)
        self.reconcile(False)
        self.assertEqual(self.set_power.call_args_list, [call(self.path, False), call(self.path, True)])

    def test_already_off_and_incomplete_connection_state(self):
        self.objects["a"] = {DEVICE: {}}
        self.reconcile(True)
        self.objects.pop("a")
        self.radio["Powered"] = False
        self.reconcile(True)
        self.reconcile(False)
        self.set_power.assert_not_called()

    def test_restarts_and_hotplug_restore_only_the_same_radio(self):
        self.reconcile(True)
        self.objects.clear()
        self.reconcile(False)
        self.objects[self.path] = {ADAPTER: {"Address": "00:00:00:00:00:02", "Powered": False}}
        self.reconcile(False)
        self.set_power.assert_called_once_with(self.path, False)
        self.objects["/org/bluez/hci1"] = {ADAPTER: self.radio}
        self.reconcile(False)
        self.set_power.assert_called_with("/org/bluez/hci1", True)
        self.assertFalse(self.objects[self.path][ADAPTER]["Powered"])

    def test_failed_power_off_and_failed_restore(self):
        write_power = self.set_power.side_effect
        self.set_power.side_effect = OSError("failed")
        with self.assertRaises(OSError):
            self.reconcile(True)
        self.assertEqual(list(self.state.iterdir()), [])
        self.set_power.side_effect = write_power
        self.reconcile(True)
        self.set_power.side_effect = OSError("failed")
        with self.assertRaises(OSError):
            self.reconcile(False)
        self.set_power.side_effect = write_power
        self.reconcile(False)
        self.assertTrue(self.radio["Powered"])
        self.assertEqual(list(self.state.iterdir()), [])

    def test_airplane_mode_cancels_automatic_restore(self):
        self.reconcile(True)
        self.radio["PowerState"] = "off-blocked"
        self.reconcile(False)
        self.radio["PowerState"] = "off"
        self.reconcile(False)
        self.set_power.assert_called_once_with(self.path, False)
