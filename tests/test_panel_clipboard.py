from pathlib import Path
import runpy
import subprocess
import unittest
from unittest.mock import Mock, patch


API = """<node><interface name="org.kde.klipper.klipper">
<method name="getClipboardContents"><arg direction="out" type="s"/></method>
<method name="setClipboardContents"><arg direction="in" type="s"/></method>
</interface></node>"""


class PanelClipboard(unittest.TestCase):
    def setUp(self):
        cli = runpy.run_path(str(Path(__file__).parents[1] / "bin/dotfiles"))
        self.env = cli["klipper_status"].__globals__

    def test_only_introspects_exact_object_and_interface(self):
        for xml in (API, API.replace("klipper.klipper", "other"),
                    API.replace("setClipboardContents", "missing"),
                    API.replace('direction="out"', 'direction="in"'), "<invalid"):
            probe = Mock(return_value=subprocess.CompletedProcess([], 0, xml))
            with self.subTest(xml=xml), patch.dict(self.env, run=probe):
                self.assertEqual(self.env["klipper_status"]()[0], xml == API)
                args = probe.call_args.args[0]
                self.assertEqual(args[-3:], ["introspect", "org.kde.klipper", "/klipper"])
                self.assertIn("--auto-start=no", args)

    def test_missing_object_and_timeout_fail_status_without_restart(self):
        for outcome in (subprocess.CompletedProcess([], 1, "", "UnknownObject"),
                        subprocess.TimeoutExpired("busctl", 2)):
            probe = Mock(side_effect=[outcome])
            with patch.dict(self.env, run=probe):
                with self.assertRaisesRegex(self.env["DotError"], "plasma-plasmashell"):
                    self.env["verify_panel_clipboard"]()
                probe.assert_called_once()

    def test_switch_and_rollback_wait_for_stable_replacement(self):
        for rollback in (False, True):
            probe = Mock(side_effect=[(True, "old"), (False, "gone"),
                                      (True, "new"), (True, "new")])
            evaluate = Mock(return_value="applied=new;panel=2")
            save = Mock()
            with self.subTest(rollback=rollback), patch.dict(
                self.env, panel_profiles=lambda: {"new": {"label": "New"}},
                active_panel_profile=lambda: "old", backup_paths=Mock(),
                panel_profile_matches=Mock(side_effect=[(True, ""), (not rollback, "bad")]),
                sync_panel_widgets=Mock(), panel_profile_script=str, plasma_evaluate=evaluate, atomic_text=save,
                klipper_status=probe, time=Mock(monotonic=lambda: 0),
            ):
                if rollback:
                    with self.assertRaisesRegex(self.env["DotError"], "bad"):
                        self.env["switch_panel_profile"]("new")
                    evaluate.assert_called_with("old")
                    save.assert_not_called()
                else:
                    self.env["switch_panel_profile"]("new")
                    save.assert_called_once()
                self.assertEqual(probe.call_count, 4)

    def test_persistent_failure_is_bounded(self):
        clock = Mock()
        clock.monotonic.side_effect = [0, 1, 6]
        with patch.dict(self.env, time=clock, klipper_status=lambda: (False, "missing")):
            with self.assertRaisesRegex(self.env["DotError"], "missing"):
                self.env["verify_panel_clipboard"](rebuilt=True)
            clock.sleep.assert_called_once()
