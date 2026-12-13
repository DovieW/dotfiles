#!/usr/bin/env python3
"""Exercise KRdp display preparation without touching the real desktop."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class KrdpClientTests(unittest.TestCase):
    def run_client(self, **overrides):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            binaries = root / "bin"
            binaries.mkdir()
            events = root / "events"
            programs = {
                "audio-helper": """
if [[ "${KRDP_TEST_AUDIO_TRACE:-0}" == 1 ]]; then
  [[ "$1" == test-desktop && "$2" == test-user && "$3" =~ ^[0-9]+$ ]] || exit 95
  printf 'audio-start\\n' >> "$KRDP_TEST_EVENTS"
  trap 'printf "audio-stop\\n" >> "$KRDP_TEST_EVENTS"' EXIT
  trap 'exit 0' TERM
  while kill -0 "$3" 2>/dev/null; do sleep 0.05; done
fi
""",
                "pgrep": "exit 1\n",
                "kdialog": """
case "$1" in
  --password)
    printf 'prompt\\n' >> "$KRDP_TEST_EVENTS"
    printf 'simulated-input\\n'
    exit "${KRDP_TEST_PROMPT_EXIT:-0}" ;;
  --error) printf 'error-dialog\\n' >> "$KRDP_TEST_EVENTS" ;;
  --msgbox) printf 'login-dialog\\n' >> "$KRDP_TEST_EVENTS" ;;
esac
""",
                "ssh": """
action="${@: -1}"
printf 'ssh:%s\\n' "$action" >> "$KRDP_TEST_EVENTS"
case "$action" in
  true) exit "${KRDP_TEST_SSH_EXIT:-0}" ;;
  plasma-kwin_wayland.service)
    if [[ "${KRDP_TEST_PLASMA_RECOVERS:-0}" == 1 ]] &&
       [[ -f "${KRDP_TEST_EVENTS}.nomachine-closed" ]]; then
      exit 0
    fi
    exit "${KRDP_TEST_PLASMA_EXIT:-0}" ;;
  Xorg) exit "${KRDP_TEST_XORG_EXIT:-0}" ;;
  app-org.kde.krdpserver.service) exit "${KRDP_TEST_SERVER_EXIT:-0}" ;;
  prepare) exit "${KRDP_TEST_PREPARE_EXIT:-0}" ;;
  release) exit "${KRDP_TEST_RELEASE_EXIT:-0}" ;;
  *) exit 92 ;;
esac
""",
                "nomachine-client": "printf 'nomachine:%s\\n' \"$1\" >> \"$KRDP_TEST_EVENTS\"\ntouch \"${KRDP_TEST_EVENTS}.nomachine-closed\"\n",
                "xfreerdp": """
if [[ "$1" == /buildconfig ]]; then
  echo WITH_GFX_H264=ON
  exit 0
fi
printf 'client\\n' >> "$KRDP_TEST_EVENTS"
read -r input
[[ "$input" == simulated-input ]] || exit 93
for argument in "$@"; do
  [[ "$argument" != /p:* && "$argument" != *simulated-input* ]] || exit 94
done
[[ " $* " == *" /sec:tls "* ]] || exit 96
if [[ "${KRDP_TEST_AUDIO_TRACE:-0}" == 1 ]]; then sleep 0.3; fi
exit "${KRDP_TEST_CLIENT_EXIT:-0}"
""",
            }
            for name, body in programs.items():
                path = binaries / name
                path.write_text("#!/usr/bin/env bash\nset -eu\n" + body)
                path.chmod(0o755)
            recovery_session = root / "desktop.nxs"
            recovery_session.write_text("test connection")
            environment = {
                **os.environ,
                "PATH": f"{binaries}:{os.environ['PATH']}",
                "HOMEBREW_PREFIX": str(root),
                "XDG_RUNTIME_DIR": str(root / "runtime"),
                "KRDP_TEST_EVENTS": str(events),
                "DOT_KRDP_AUDIO_HELPER": str(binaries / "audio-helper"),
                "DOT_KRDP_USER": "test-user",
                "DOT_KRDP_RECOVERY_SESSION": str(recovery_session),
                "DOT_KRDP_RECOVERY_CLIENT": str(binaries / "nomachine-client"),
                **overrides,
            }
            result = subprocess.run(
                [str(ROOT / "config/rdp/krdp-client"), "test-desktop"],
                env=environment, text=True, capture_output=True, timeout=10,
            )
            return result, events.read_text().splitlines()

    def test_preparation_finishes_before_client_launch_and_releases_on_exit(self):
        result, events = self.run_client()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(events, ["ssh:true", "ssh:plasma-kwin_wayland.service", "ssh:app-org.kde.krdpserver.service", "prompt", "ssh:prepare", "client", "ssh:release"])

    def test_failed_preparation_never_connects_or_releases_another_preparation(self):
        result, events = self.run_client(KRDP_TEST_PREPARE_EXIT="1")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(events, ["ssh:true", "ssh:plasma-kwin_wayland.service", "ssh:app-org.kde.krdpserver.service", "prompt", "ssh:prepare", "error-dialog"])

    def test_cancelled_password_prompt_never_changes_the_display(self):
        result, events = self.run_client(KRDP_TEST_PROMPT_EXIT="1")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(events, ["ssh:true", "ssh:plasma-kwin_wayland.service", "ssh:app-org.kde.krdpserver.service", "prompt"])

    def test_failed_client_still_releases_and_preserves_its_exit_status(self):
        result, events = self.run_client(
            KRDP_TEST_CLIENT_EXIT="42", KRDP_TEST_RELEASE_EXIT="1",
        )
        self.assertEqual(result.returncode, 42, result.stderr)
        self.assertEqual(events, ["ssh:true", "ssh:plasma-kwin_wayland.service", "ssh:app-org.kde.krdpserver.service", "prompt", "ssh:prepare", "client", "ssh:release", "error-dialog"])

    def test_inactive_server_is_reported_before_requesting_password(self):
        result, events = self.run_client(KRDP_TEST_SERVER_EXIT="3")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(events, ["ssh:true", "ssh:plasma-kwin_wayland.service", "ssh:app-org.kde.krdpserver.service", "error-dialog"])

    def test_audio_tracks_the_client_and_stops_before_display_cleanup(self):
        result, events = self.run_client(KRDP_TEST_AUDIO_TRACE="1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("audio-start", events)
        self.assertIn("audio-stop", events)
        self.assertLess(events.index("ssh:prepare"), events.index("audio-start"))
        self.assertLess(events.index("audio-stop"), events.index("ssh:release"))

    def test_login_screen_opens_nomachine_before_password_prompt(self):
        result, events = self.run_client(KRDP_TEST_PLASMA_EXIT="3")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(events, [
            "ssh:true", "ssh:plasma-kwin_wayland.service", "ssh:Xorg", "login-dialog",
            "nomachine:--session", "ssh:plasma-kwin_wayland.service",
            "error-dialog",
        ])

    def test_wayland_greeter_does_not_start_a_reconnect_loop(self):
        result, events = self.run_client(
            KRDP_TEST_PLASMA_EXIT="3", KRDP_TEST_XORG_EXIT="1",
        )
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(events, [
            "ssh:true", "ssh:plasma-kwin_wayland.service", "ssh:Xorg",
            "error-dialog",
        ])

    def test_login_screen_continues_into_krdp_after_normal_login(self):
        result, events = self.run_client(
            KRDP_TEST_PLASMA_EXIT="3", KRDP_TEST_PLASMA_RECOVERS="1",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(events, [
            "ssh:true", "ssh:plasma-kwin_wayland.service", "ssh:Xorg", "login-dialog",
            "nomachine:--session", "ssh:plasma-kwin_wayland.service",
            "ssh:app-org.kde.krdpserver.service", "prompt", "ssh:prepare", "client", "ssh:release",
        ])

    def test_ssh_failure_does_not_claim_desktop_is_at_login_screen(self):
        result, events = self.run_client(KRDP_TEST_SSH_EXIT="255")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(events, ["ssh:true", "error-dialog"])


if __name__ == "__main__":
    unittest.main()
