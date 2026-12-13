import importlib.machinery
import importlib.util
from http.client import HTTPConnection
from threading import Thread
import unittest
from pathlib import Path
from unittest.mock import Mock


LOADER = importlib.machinery.SourceFileLoader(
    "wifi_resume", str(Path(__file__).resolve().parents[1] / "config/power/dot-wifi-resume"),
)
MODULE = importlib.util.module_from_spec(importlib.util.spec_from_loader(LOADER.name, LOADER))
LOADER.exec_module(MODULE)


class HomeWifiTest(unittest.TestCase):
    def setUp(self):
        self.network = Mock()
        self.network.wifi_enabled.return_value = True
        self.network.wifi_devices.return_value = ["/wifi"]
        self.network.active_id.return_value = "green"
        self.network.device.return_value = {
            "ActiveConnection": "/active", "State": MODULE.ACTIVATED,
            "Autoconnect": True, "AvailableConnections": ["/home"],
        }
        self.network.candidates.return_value = [("/home", "Tangerine")]
        self.network.recent_ap.return_value = "/ap"
        self.clock = Mock(return_value=0)
        self.handoff = MODULE.JoinHome(self.network, {
            "profile": "Tangerine", "hotspots": ["green", "Phone hotspot"],
        }, (RuntimeError,), self.clock)

    def test_switches_either_hotspot_to_an_observed_home_access_point(self):
        for name in ("green", "Phone hotspot"):
            self.network.active_id.return_value = name
            self.assertFalse(self.handoff.tick())
            self.network.activate_ap.assert_called_with("/home", "/wifi", "/ap")
        self.assertEqual(self.network.activate_ap.call_count, 2)

    def test_wifi_off_or_another_connection_stays_as_it_is(self):
        self.network.wifi_enabled.return_value = False
        self.assertFalse(self.handoff.tick())
        self.network.wifi_devices.assert_not_called()
        self.network.wifi_enabled.return_value = True
        self.network.active_id.return_value = "Other Wi-Fi"
        self.assertFalse(self.handoff.tick())
        self.network.activate_ap.assert_not_called()
        self.network.scan_for.assert_not_called()

    def test_missing_home_access_point_gets_one_scan_and_expires(self):
        self.network.recent_ap.return_value = None
        self.assertTrue(self.handoff.tick())
        self.assertTrue(self.handoff.tick())
        self.network.scan_for.assert_called_once_with("/wifi", b"Tangerine")
        self.clock.return_value = MODULE.HOME_SCAN_SECONDS
        self.assertFalse(self.handoff.tick())
        self.network.activate_ap.assert_not_called()

    def test_manual_switch_during_scan_stops_the_pending_request(self):
        self.network.recent_ap.return_value = None
        self.assertTrue(self.handoff.tick())
        self.network.recent_ap.return_value = "/ap"
        self.network.device.return_value["ActiveConnection"] = "/different"
        self.assertFalse(self.handoff.tick())
        self.network.activate_ap.assert_not_called()

    def test_receiver_only_accepts_the_configured_peer(self):
        class LoopbackServer(MODULE.HomeHintServer):
            interface = "lo"

        notify = Mock()
        with LoopbackServer(("127.0.0.1", 0), MODULE.IPv4Address("127.0.0.1"), notify) as server:
            self.assertFalse(server.verify_request(None, ("127.0.0.2", 1)))
            thread = Thread(target=server.serve_forever)
            thread.start()
            try:
                for path, body, status in [
                    ("/v1/wifi/other", b"", 404),
                    ("/v1/wifi/home", b"x", 400),
                    ("/v1/wifi/home", b"", 202),
                    ("/v1/wifi/home", b"", 202),
                ]:
                    connection = HTTPConnection(*server.server_address, timeout=2)
                    try:
                        connection.request("POST", path, body=body)
                        with connection.getresponse() as response:
                            self.assertEqual(response.status, status)
                    finally:
                        connection.close()
            finally:
                server.shutdown()
                thread.join()
        notify.assert_called_once()

    def test_peer_uses_tailscale_status_and_full_dns_name(self):
        status = {"Peer": {"fixture": {"DNSName": "phone.example.ts.net.",
                                       "TailscaleIPs": ["100.64.0.10", "fd7a:115c:a1e0::10"]}}}
        self.assertEqual(MODULE.phone_peer("phone.example.ts.net", status), MODULE.IPv4Address("100.64.0.10"))
        with self.assertRaises(ValueError):
            MODULE.phone_peer("phone", status)
        with self.assertRaises(ValueError):
            MODULE.phone_peer("another.example.ts.net", status)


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
        self.device = {
            "State": MODULE.DISCONNECTED, "Autoconnect": True, "ActiveConnection": "/", "AvailableConnections": [],
        }
        self.network.device.return_value = self.device
        self.network.candidates.return_value = [("first", "Tangerine"), ("second", "green")]
        self.network.activate.side_effect = ["/attempt/1", "/attempt/2"]
        self.network.has_observed_ap.return_value = False
        self.resume = MODULE.Reconnect(self.network, ["Tangerine", "green"], (RuntimeError,), "lid open", self.clock)

    def test_waits_for_a_visible_fallback_without_cancelling_the_first_attempt(self):
        self.assertTrue(self.resume.tick())
        self.clock.return_value = MODULE.FALLBACK_SECONDS
        self.device.update(State=MODULE.CONFIG, ActiveConnection="/attempt/1")
        self.assertTrue(self.resume.tick())
        self.network.activate.assert_called_once_with("first", "/device")
        self.device["AvailableConnections"] = ["first", "second"]
        self.assertTrue(self.resume.tick())
        self.network.activate.assert_called_with("second", "/device")
        self.device["State"] = MODULE.ACTIVATED
        self.assertFalse(self.resume.tick())
        self.network.deactivate.assert_not_called()

    def test_observation_window_leaves_even_an_incomplete_connection_alone(self):
        self.assertTrue(self.resume.tick())
        self.clock.return_value = MODULE.OBSERVE_SECONDS
        self.device.update(State=MODULE.CONFIG, ActiveConnection="/attempt/1")
        self.assertFalse(self.resume.tick())
        self.network.activate.assert_called_once()
        self.network.deactivate.assert_not_called()

    def test_a_real_access_point_preserves_the_first_attempt(self):
        self.assertTrue(self.resume.tick())
        self.clock.return_value = MODULE.FALLBACK_SECONDS
        self.device.update(State=MODULE.CONFIG, ActiveConnection="/attempt/1", AvailableConnections=["second"])
        self.network.has_observed_ap.return_value = True
        self.assertTrue(self.resume.tick())
        self.network.activate.assert_called_once()

    def test_manual_or_native_activation_takes_precedence(self):
        self.assertTrue(self.resume.tick())
        self.clock.return_value = MODULE.FALLBACK_SECONDS
        self.device.update(State=MODULE.CONFIG, ActiveConnection="/other", AvailableConnections=["second"])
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
        self.device["State"] = MODULE.ACTIVATED
        self.assertFalse(self.resume.tick())
        self.network.activate.assert_not_called()

    def test_disabled_wifi_stays_off(self):
        self.network.wifi_enabled.return_value = False
        self.assertFalse(self.resume.tick())
        self.network.activate.assert_not_called()

    def test_respects_an_explicit_device_disconnect_on_lid_open(self):
        self.device["Autoconnect"] = False
        self.assertFalse(self.resume.tick())
        self.network.activate.assert_not_called()
