import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESK = "alsa_output.usb-Burr-Brown_from_TI_USB_Audio_CODEC-00.analog-stereo-output"
KVM = "alsa_output.usb-JetKVM_USB_Emulation_Device-03.analog-stereo"


class DeskAudioTests(unittest.TestCase):
    def route(self, seat, sinks):
        # Supply a fake Pulse server with a stream on each sink plus unrelated HDMI.
        stub = """
pactl() {
    case "$*" in
        'list short sinks') printf '%s\n' "$SINKS" ;;
        'list short sink-inputs') printf '4 11 app\n5 12 app\n6 13 other\n' ;;
        *) echo "$*" ;;
    esac
}
"""
        switch = (ROOT / "config/desk-audio/switch").read_text().replace("/usr/bin/pactl", "pactl")
        return subprocess.check_output(
            ["bash", "-c", stub + switch, "switch", seat],
            env={"SINKS": sinks}, text=True,
        ).splitlines()

    def test_move_only_opposite_stream(self):
        sinks = f"11 {DESK}\n12 {KVM}\n13 hdmi"
        for side, name, stream in [("desk", DESK, 5), ("jetkvm", KVM, 4)]:
            self.assertEqual(self.route(side, sinks), [
                f"set-default-sink {name}", f"move-sink-input {stream} {name}",
            ])

    def test_unavailable_and_unknown_leave_audio_alone(self):
        self.assertEqual(self.route("desk", f"12 {KVM}"), [])
        self.assertEqual(self.route("jetkvm", f"11 {DESK}"), [])
        self.assertEqual(self.route("other", f"11 {DESK}\n12 {KVM}"), [])

    def test_only_workstation_opts_in(self):
        enabled = [p.stem for p in (ROOT / "devices").glob("*.yml")
                   if json.loads(p.read_text()).get("desk_audio")]
        self.assertEqual(enabled, ["workstation"])
