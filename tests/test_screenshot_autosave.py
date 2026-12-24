import os
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch


class ScreenshotAutosave(unittest.TestCase):
    def test_desktop_only_fresh_check_and_repeat(self):
        with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, HOME=home):
            apply = runpy.run_path(str(Path(__file__).parents[1] / "bin/dotfiles"))["apply_direct"]
            marker = Path(home) / ".config/mods/screenshot-autosave"
            tags = {"screenshot-autosave"}
            apply("kubuntu-laptop", selected_tags=tags)
            apply("kubuntu-desktop", selected_tags=tags, check=True)
            self.assertFalse(marker.exists())
            apply("kubuntu-desktop", selected_tags=tags)
            self.assertTrue(marker.is_file())
            before = marker.stat().st_mtime_ns
            apply("kubuntu-desktop", selected_tags=tags)
            self.assertEqual(before, marker.stat().st_mtime_ns)
