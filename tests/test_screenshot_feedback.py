import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class ScreenshotFeedbackTests(unittest.TestCase):
    def test_first_install_and_user_preferences(self):
        seed = runpy.run_path(str(ROOT / "bin/dotfiles"))["seed_screenshot_feedback"]
        with tempfile.TemporaryDirectory() as home, patch.object(Path, "home", return_value=Path(home)):
            path = Path(home) / ".config/mods/screenshot-feedback.json"
            self.assertEqual(seed(check=True), 1)
            self.assertFalse(path.parent.exists())
            self.assertEqual(seed(check=False), 1)
            settings = json.loads(path.read_text())
            self.assertEqual(settings["style"], "glow")
            glow = settings["styles"]["glow"]
            self.assertEqual((glow["color"], glow["edge"], glow["duration"]), ("#84BDFF", "all", 450))
            self.assertEqual(seed(check=False), 0)
            path.write_text('{"style":"none"}')
            self.assertEqual(seed(check=False), 0)
            self.assertEqual(path.read_text(), '{"style":"none"}')
            path.unlink()
            path.symlink_to("missing")
            self.assertEqual(seed(check=False), 0)
            self.assertTrue(path.is_symlink())
            self.assertFalse(path.exists())
