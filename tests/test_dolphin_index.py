from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]


class DolphinIndexTests(unittest.TestCase):
    def test_index_scope_and_repeat_apply(self):
        api = runpy.run_path(str(ROOT / "bin/dotfiles"))
        profile = api["load_profile"]
        self.assertTrue(profile("kubuntu-desktop")["features"]["dolphin_media_index"])
        self.assertFalse(profile("kubuntu-laptop")["features"].get("dolphin_media_index"))
        apply = api["configure_dolphin_index"]
        run = Mock(return_value=Mock(returncode=0))
        with tempfile.TemporaryDirectory() as temp, patch.object(Path, "home", return_value=Path(temp)):
            path = Path(temp) / ".config/baloofilerc"
            with patch.dict(apply.__globals__, run=run, backup_paths=Mock()):
                self.assertEqual(apply(True), 1)
                self.assertFalse(path.exists())
                self.assertEqual(apply(False), 1)
                self.assertEqual(apply(False), 0)
                path.write_text("[General]\nfolders=/old/\ndbVersion=2\n")
                self.assertEqual(apply(False), 1)
                content = path.read_text()
                self.assertIn("dbVersion=2", content)
                self.assertNotIn("/old/", content)
                self.assertIn("folders[$e]=$HOME/Downloads/,$HOME/Pictures/", content)
                self.assertIn("only basic indexing=false", content)
                self.assertIn("Indexing-Enabled=true", content)
                self.assertEqual(apply(True), 0)
