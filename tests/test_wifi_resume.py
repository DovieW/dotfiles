import importlib.machinery
import importlib.util
import unittest
from pathlib import Path
from unittest.mock import Mock


LOADER = importlib.machinery.SourceFileLoader(
    "wifi_resume", str(Path(__file__).resolve().parents[1] / "config/power/dot-wifi-resume"),
)
MODULE = importlib.util.module_from_spec(importlib.util.spec_from_loader(LOADER.name, LOADER))
LOADER.exec_module(MODULE)


class WifiResumeTest(unittest.TestCase):
    def test_the_last_successful_wifi_profile_precedes_the_deduplicated_fallbacks(self):
        rows = "\n".join((
            "a:802-11-wireless:10:Tangerine",
            "b:802-11-wireless:15:green",
            "c:802-3-ethernet:30:Wired",
            "d:802-11-wireless:0:Never used",
        ))
        self.assertEqual(MODULE.profile_order(rows, ["Tangerine", "green"]),
                         [("b", "green"), ("a", "Tangerine")])

    def setUp(self):
        self.clock = Mock(return_value=0.0)
        self.network = Mock()
        self.network.lid_closed.return_value = False
        self.network.wifi_enabled.return_value = True
        self.network.wifi_devices.return_value = ["/device"]
        self.network.device_state.return_value = MODULE.DISCONNECTED
        self.network.candidates.return_value = [("first", "Tangerine"), ("second", "green")]
        self.network.activate.side_effect = ["/attempt/1", "/attempt/2"]
        self.network.activation_ended.return_value = False
        self.resume = MODULE.Resume(self.network, ["Tangerine", "green"], (RuntimeError,), self.clock)

    def test_timeout_cancels_only_the_owned_attempt_before_fallback(self):
        self.assertTrue(self.resume.tick())
        self.clock.return_value = MODULE.ATTEMPT_SECONDS
        self.network.device_state.return_value = 70
        self.assertTrue(self.resume.tick())
        self.network.deactivate.assert_called_once_with("/attempt/1")
        self.network.device_state.return_value = MODULE.DEACTIVATING
        self.assertTrue(self.resume.tick())
        self.network.device_state.return_value = MODULE.DISCONNECTED
        self.assertTrue(self.resume.tick())
        self.network.activate.assert_called_with("second", "/device")
        self.network.device_state.return_value = MODULE.ACTIVATED
        self.assertFalse(self.resume.tick())
        self.network.deactivate.assert_called_once()

    def test_native_activation_takes_precedence_after_a_failed_attempt(self):
        self.assertTrue(self.resume.tick())
        self.network.activation_ended.return_value = True
        self.network.device_state.return_value = 70
        self.assertTrue(self.resume.tick())
        self.assertFalse(self.resume.tick())
        self.network.activate.assert_called_once()
        self.network.deactivate.assert_not_called()

    def test_closed_lid_wake_does_not_activate_wifi(self):
        self.network.lid_closed.return_value = True
        self.assertTrue(self.resume.tick())
        self.clock.return_value = MODULE.READY_SECONDS
        self.assertFalse(self.resume.tick())
        self.network.activate.assert_not_called()

    def test_already_connected_leaves_wifi_alone(self):
        self.network.device_state.return_value = MODULE.ACTIVATED
        self.assertFalse(self.resume.tick())
        self.network.activate.assert_not_called()

    def test_disabled_wifi_stays_off(self):
        self.network.wifi_enabled.return_value = False
        self.assertFalse(self.resume.tick())
        self.network.activate.assert_not_called()
