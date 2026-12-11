import json
import runpy
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch


handoff = runpy.run_path(str(Path(__file__).parents[1] / "scripts/instant_connect_handoff.py"))


class AndroidModsHandoffTests(unittest.TestCase):
    def setUp(self):
        self.config = {"host": "phone.example.ts.net", "port": 8472, "token": "test-token"}
        self.address = "02:00:00:0a:00:01"
        self.http = MagicMock()
        self.response = self.http.getresponse.return_value.__enter__.return_value
        self.response.status = 200
        self.request = handoff["request_android_mods"]
        mock = patch.object(handoff["http"].client, "HTTPConnection", return_value=self.http)
        self.addCleanup(mock.stop)
        self.connection = mock.start()

    def test_authenticated_connect_and_release_require_verified_state(self):
        for action, state in [("connect", "connected"), ("release", "disconnected")]:
            with self.subTest(action=action):
                self.response.read.return_value = json.dumps({"state": state}).encode()
                self.assertEqual(self.request(self.config, action, self.address), state)
                self.connection.assert_called_with("phone.example.ts.net", 8472, timeout=12)
                args, kwargs = self.http.request.call_args
                self.assertEqual(args, ("POST", f"/v1/bluetooth/{action}"))
                self.assertEqual(json.loads(kwargs["body"]), {"address": self.address.upper()})
                self.assertEqual(kwargs["headers"]["Authorization"], "Bearer test-token")
        self.assertEqual(self.http.close.call_count, 2)

    def test_unknown_headset_is_reported_and_timeout_is_a_failure(self):
        self.response.read.return_value = b'{"state":"not_paired"}'
        self.assertEqual(self.request(self.config, "connect", self.address), "not_paired")
        self.response.status = 503
        with self.assertRaisesRegex(ValueError, "HTTP 503"):
            self.request(self.config, "connect", self.address)

    def test_unsafe_endpoint_is_rejected_before_connecting(self):
        for updates in ({"host": "phone"}, {"port": True}, {"token": "invalid\nheader"}):
            with self.subTest(updates=updates), self.assertRaises(ValueError):
                self.request({**self.config, **updates}, "release", self.address)
        self.connection.assert_not_called()
