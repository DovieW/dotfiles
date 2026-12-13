#!/usr/bin/env python3
"""Regression tests for the encrypted, session-scoped two-way audio bridge."""

from pathlib import Path
import runpy
import subprocess
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]


class AudioClientTests(unittest.TestCase):
    def test_client_uses_reverse_unix_forwarding_and_stops_on_pid_reuse(self):
        module = runpy.run_path(str(ROOT / "config/rdp/krdp-audio-client"))
        process = mock.Mock()
        process.poll.return_value = None
        with mock.patch.dict(module["main"].__globals__, {
            "identity": mock.Mock(side_effect=["original", "original", "original", "new", "new", "new"]),
            "time": mock.Mock(),
        }), mock.patch("sys.argv", ["audio-client", "test-desktop", "test-user", "123"]), mock.patch(
            "signal.signal"
        ), mock.patch("pathlib.Path.is_socket", return_value=True), mock.patch(
            "subprocess.run", return_value=mock.Mock(stdout="/run/user/2000/dotfiles\n")
        ), mock.patch("subprocess.Popen", return_value=process) as launch:
            self.assertEqual(module["main"](), 0)
        argv = launch.call_args.args[0]
        forward = argv[argv.index("-R") + 1]
        self.assertRegex(forward, r"^/run/user/2000/dotfiles/krdp-audio-[0-9a-f]{16}\.sock:/run/user/\d+/pulse/native$")
        self.assertIn("BatchMode=yes", argv)
        self.assertIn("ExitOnForwardFailure=yes", argv)
        self.assertIn("test-user@test-desktop", argv)
        process.stdin.write.assert_called_once_with(b"alive\n")
        process.stdin.close.assert_called_once()
        process.wait.assert_called_once_with(timeout=5)

    def test_broken_control_pipe_still_reaps_the_ssh_child(self):
        function = runpy.run_path(str(ROOT / "config/rdp/krdp-audio-client"))["terminate"]
        process = mock.Mock()
        process.stdin.close.side_effect = BrokenPipeError()
        process.wait.side_effect = [subprocess.TimeoutExpired("ssh", 5), 0]
        function(process)
        process.terminate.assert_called_once()
        self.assertEqual(process.wait.call_count, 2)


if __name__ == "__main__":
    unittest.main()
