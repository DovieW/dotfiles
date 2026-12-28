import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from config.chromium import open_chrome_tabs as tabs


class ChromeTabsTest(unittest.TestCase):
    def test_only_plain_link_requests_use_devtools(self):
        url = "https://example.org/"
        for args in ([], ["--new-window"], ["--incognito", url], [url, "--profile-directory=Work"],
                     ["--user-data-dir=/tmp/other", url], ["javascript:alert(1)"], ["file://remote/path"]):
            self.assertIsNone(tabs.request(args))
        self.assertEqual(tabs.request(["--new-tab", url]), (False, [url]))
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(tabs.main([url], Path(folder)), tabs.PASS_THROUGH)

    def test_multiple_pages_request_one_new_window(self):
        urls = ["file:///tmp/one.html", "file:///tmp/two.html"]
        ws = Mock()
        ws.recv.side_effect = [json.dumps({"id": n, "result": {"targetId": str(n)}}) for n in (1, 2)]
        tabs.open_tabs(ws, *tabs.request(["--new-window", *urls]))
        calls = [json.loads(call.args[0]) for call in ws.send.call_args_list]
        self.assertEqual([c["method"] for c in calls], ["Target.createTarget"] * 2)
        self.assertEqual([c["params"] for c in calls], [
            {"url": urls[0], "newWindow": True}, {"url": urls[1], "newWindow": False}])

    def test_timeout_or_rejection_stops_without_retry(self):
        for failure in (TimeoutError(), '{"id":1,"error":{}}'):
            ws = Mock()
            ws.recv.side_effect = [failure]
            with self.assertRaises((TimeoutError, RuntimeError)):
                tabs.open_tabs(ws, True, ["https://example.org/"] * 2)
            ws.send.assert_called_once()

    def test_port_must_belong_to_the_profile_process(self):
        with tempfile.TemporaryDirectory() as folder:
            proc = Path(folder)
            (proc / "net").mkdir()
            (proc / "fd").mkdir()
            (proc / "net/tcp").write_text("header\n0: 0100007F:2406 x 0A x x x x x 123\n")
            self.assertFalse(tabs.owns_port(proc, 9222))
            (proc / "fd/1").symlink_to("socket:[123]")
            self.assertTrue(tabs.owns_port(proc, 9222))
            self.assertFalse(tabs.owns_port(proc, 9223))
            with patch.object(tabs, "owner", return_value=proc):
                self.assertEqual(tabs.main(["https://example.org/"], proc), tabs.PASS_THROUGH)
