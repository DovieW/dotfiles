import importlib.machinery
import importlib.util
from pathlib import Path
import subprocess
import tempfile
import io
import os
import unittest
from unittest import mock

try:
    from PyQt6.QtGui import QImage
except ImportError:
    QImage = None

ROOT = Path(__file__).resolve().parents[1]
loader = importlib.machinery.SourceFileLoader("image_path", str(ROOT / "scripts/dot-paste-image-path"))
spec = importlib.util.spec_from_loader(loader.name, loader)
helper = importlib.util.module_from_spec(spec)
loader.exec_module(helper)


class ImagePathTests(unittest.TestCase):
    def setUp(self):
        self.cache = tempfile.TemporaryDirectory()
        self.addCleanup(self.cache.cleanup)
        self.cache_path = Path(self.cache.name)
        patch = mock.patch.object(helper, 'image_cache_dir', return_value=self.cache_path)
        patch.start()
        self.addCleanup(patch.stop)

    def test_copyq_configuration_requires_the_image_path_paste_executable(self):
        with tempfile.TemporaryDirectory() as directory:
            bin_dir = Path(directory) / "bin"
            bin_dir.mkdir()
            copyq = bin_dir / "copyq"
            copyq.write_text(
                '#!/bin/sh\ntest -x "$XDG_BIN_HOME/dot-paste-image-path" || exit 1\nprintf ready\n'
            )
            copyq.chmod(0o755)
            env = {
                **os.environ,
                "XDG_BIN_HOME": str(bin_dir),
                "XDG_DATA_HOME": directory,
                "XDG_STATE_HOME": directory,
            }
            configure = [str(ROOT / "scripts/configure-copyq")]
            image_helper = bin_dir / "dot-paste-image-path"

            check = subprocess.run([*configure, "--check"], env=env, capture_output=True, text=True)
            self.assertEqual(check.returncode, 1)
            self.assertIn("Image-path paste helper is missing", check.stderr)
            self.assertFalse(image_helper.exists())

            subprocess.run([*configure, "--ensure"], env=env, check=True, capture_output=True)
            self.assertTrue(image_helper.is_symlink())
            self.assertEqual(image_helper.resolve(), ROOT / "scripts/dot-paste-image-path")

    @unittest.skipIf(QImage is None, "PyQt6 desktop image codecs unavailable")
    def test_clipboard_image_is_converted_to_private_png_without_writing_clipboard(self):
        from PyQt6.QtCore import QBuffer, QIODevice
        image = QImage(2, 2, QImage.Format.Format_RGB32)
        image.fill(0xff123456)
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        self.assertTrue(image.save(buffer, "JPEG"))
        with mock.patch.object(helper, "run", side_effect=[
            subprocess.CompletedProcess([], 0, b"text/plain\nimage/jpeg\n"),
            subprocess.CompletedProcess([], 0, bytes(buffer.data())),
        ]) as run:
            path = helper.save_image()
        try:
            self.assertEqual(path.parent, self.cache_path)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertTrue(path.read_bytes().startswith(b'\x89PNG\r\n\x1a\n'))
            self.assertTrue(all(call.args[0][0] == 'wl-paste' for call in run.call_args_list))
        finally:
            path.unlink()

    @unittest.skipIf(QImage is None, "PyQt6 desktop image codecs unavailable")
    def test_invalid_image_never_creates_file(self):
        for data in (b'not an image', helper.PNG_SIGNATURE + b'invalid PNG'):
            with self.subTest(data=data), mock.patch.object(helper.tempfile, 'mkstemp') as create:
                with self.assertRaises(RuntimeError):
                    helper.save_image(data)
                create.assert_not_called()

    def test_cached_image_skips_image_decoding_and_export(self):
        import hashlib
        data = b'already staged image source'
        path = self.cache_path / (hashlib.sha256(data).hexdigest()[:32] + '.png')
        path.write_bytes(b'prepared png')
        path.chmod(0o600)
        with mock.patch.object(helper.tempfile, 'mkstemp') as create:
            self.assertEqual(helper.save_image(data), path)
            create.assert_not_called()

    def test_unsafe_cached_path_is_rejected(self):
        import hashlib
        data = b'source'
        path = self.cache_path / (hashlib.sha256(data).hexdigest()[:32] + '.png')
        target = self.cache_path / 'target'
        target.write_bytes(b'keep')
        path.symlink_to(target)
        with self.assertRaises(RuntimeError):
            helper.save_image(data)
        self.assertEqual(target.read_bytes(), b'keep')

    @unittest.skipIf(QImage is None, "PyQt6 desktop image codecs unavailable")
    def test_new_images_and_missing_cached_files_are_prepared_again(self):
        from PyQt6.QtCore import QBuffer, QIODevice
        def png(color):
            image = QImage(2, 2, QImage.Format.Format_RGB32)
            image.fill(color)
            buffer = QBuffer()
            buffer.open(QIODevice.OpenModeFlag.WriteOnly)
            self.assertTrue(image.save(buffer, 'PNG', 100))
            return bytes(buffer.data())
        first = png(0xff123456)
        second = png(0xff654321)
        path = helper.save_image(first)
        other = helper.save_image(second)
        self.assertNotEqual(path, other)
        self.assertEqual(path.read_bytes(), first)
        self.assertEqual(other.read_bytes(), second)
        path.unlink()
        self.assertEqual(helper.save_image(first), path)
        self.assertEqual(path.read_bytes(), first)
        self.assertFalse(list(self.cache_path.glob('.staging-*')))

    def test_stage_mode_never_types_or_requires_desktop(self):
        with mock.patch.object(helper.sys, 'argv', ['helper', '--stage']), mock.patch.object(helper.sys, 'stdin', buffer=io.BytesIO(b'image')), mock.patch.object(helper, 'save_image', return_value=Path('/tmp/staged.png')) as save, mock.patch.object(helper, 'check') as check, mock.patch.object(helper, 'paste_path') as paste:
            self.assertEqual(helper.main(), 0)
            save.assert_called_once_with(b'image')
            check.assert_not_called()
            paste.assert_not_called()

    def test_text_clipboard_falls_back_to_copyq_without_selecting(self):
        with mock.patch.object(helper, 'run', side_effect=[
            subprocess.CompletedProcess([], 0, b'text/plain\n'),
            subprocess.CompletedProcess([], 0, b'image bytes'),
        ]) as run:
            self.assertEqual(helper.read_image_data(), b'image bytes')
        command = run.call_args_list[-1]
        self.assertEqual(command.args[0][1:], ['eval', '-'])
        self.assertEqual(command.kwargs['input'], helper.COPYQ_IMAGE_SCRIPT.encode())

    def test_unavailable_live_clipboard_still_reads_history(self):
        with mock.patch.object(helper, 'run', side_effect=[
            subprocess.CalledProcessError(1, 'wl-paste'),
            subprocess.CompletedProcess([], 0, b'history image'),
        ]):
            self.assertEqual(helper.read_image_data(), b'history image')

    def test_missing_history_or_copyq_fails_without_creating_file(self):
        for error in [FileNotFoundError(), subprocess.CalledProcessError(1, 'copyq')]:
            with self.subTest(error=error), mock.patch.object(helper, 'run', side_effect=[
                subprocess.CompletedProcess([], 0, b'text/plain\n'), error,
            ]), mock.patch.object(helper.tempfile, 'mkstemp') as create:
                with self.assertRaises(RuntimeError):
                    helper.save_image()
                create.assert_not_called()

    def test_path_is_typed_only_after_physical_release(self):
        events = []
        with mock.patch.object(helper, 'run', side_effect=lambda *a, **k: events.append(('type', a[0]))), mock.patch.object(helper, 'wait_for_desktop_release', side_effect=lambda: events.append(('release', None))):
            helper.paste_path(Path('/tmp/dot-image-test.png'))
        self.assertEqual([event[0] for event in events], ['release', 'type'])
        command = events[1][1]
        self.assertEqual(command[1], 'type')
        self.assertEqual(command[-1], '/tmp/dot-image-test.png ')
        self.assertNotIn('\n', command[-1])

    def test_held_modifiers_prevent_typing(self):
        with mock.patch.object(helper, 'wait_for_desktop_release', side_effect=RuntimeError('held')), mock.patch.object(helper, 'run') as run:
            with self.assertRaises(RuntimeError):
                helper.paste_path(Path('/tmp/dot-image-test.png'))
            run.assert_not_called()

    def test_wait_requires_stable_release_and_times_out_when_held(self):
        clock = [0.0]
        def advance(seconds):
            clock[0] += seconds
        with mock.patch.object(helper.time, 'monotonic', side_effect=lambda: clock[0]), mock.patch.object(helper.time, 'sleep', side_effect=advance):
            helper.wait_for_modifiers(lambda: clock[0] < 0.5, lambda: None)
            self.assertGreaterEqual(clock[0], 0.85)
            with self.assertRaises(RuntimeError):
                helper.wait_for_modifiers(lambda: True, lambda: None, timeout=1)

    def test_check_never_saves_or_types(self):
        with mock.patch.object(helper.sys, 'argv', ['helper', '--check']), mock.patch.object(helper, 'check'), mock.patch.object(helper, 'save_image') as save, mock.patch.object(helper, 'paste_path') as paste:
            self.assertEqual(helper.main(), 0)
            save.assert_not_called()
            paste.assert_not_called()
