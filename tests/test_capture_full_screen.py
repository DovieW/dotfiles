import importlib.machinery
import importlib.util
import os
import tempfile
import time
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
loader = importlib.machinery.SourceFileLoader(
    "capture_full_screen", str(ROOT / "scripts/capture-full-screen")
)
spec = importlib.util.spec_from_loader(loader.name, loader)
capture = importlib.util.module_from_spec(spec)
loader.exec_module(capture)


class FullScreenCaptureTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.pictures = Path(directory.name) / "Pictures"
        self.pictures.mkdir()
        self.path = self.pictures / "Screenshot_20261130_123456.png"
        self.started_ns = time.time_ns()

    def test_returns_the_original_png_without_leaving_a_file(self):
        data = capture.PNG_SIGNATURE + b"original image bytes"
        self.path.write_bytes(data)
        with capture.open_portal_png(self.path, self.pictures, self.started_ns) as image:
            self.assertFalse(self.path.exists())
            self.assertEqual(os.read(image.fileno(), len(data)), data)

    def test_rejects_an_unexpected_file_without_removing_it(self):
        other = self.pictures.parent / self.path.name
        other.write_bytes(capture.PNG_SIGNATURE + b"other file")
        with self.assertRaises(capture.CaptureError):
            capture.open_portal_png(other, self.pictures, self.started_ns)
        self.assertTrue(other.is_file())

    def test_rejects_a_stale_file_without_removing_it(self):
        self.path.write_bytes(capture.PNG_SIGNATURE + b"earlier image")
        after = self.path.stat().st_mtime_ns + 1
        with self.assertRaises(capture.CaptureError):
            capture.open_portal_png(self.path, self.pictures, after)
        self.assertTrue(self.path.is_file())

    def test_does_not_follow_a_symlink_to_another_file(self):
        original = self.pictures / "original.png"
        original.write_bytes(capture.PNG_SIGNATURE + b"original image bytes")
        self.path.symlink_to(original)
        with self.assertRaises(OSError):
            capture.open_portal_png(self.path, self.pictures, self.started_ns)
        self.assertTrue(original.is_file())

    def test_rejects_malformed_portal_output(self):
        self.path.write_bytes(b"not a PNG")
        with self.assertRaises(capture.CaptureError):
            capture.open_portal_png(self.path, self.pictures, self.started_ns)
        self.assertFalse(self.path.exists())


if __name__ == "__main__":
    unittest.main()
