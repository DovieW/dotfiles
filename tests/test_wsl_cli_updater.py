import hashlib
import importlib.util
import io
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch


path = Path(__file__).resolve().parents[1] / "scripts/wsl-cli-updater.py"
spec = importlib.util.spec_from_file_location("wsl_cli_updater", path)
updater = importlib.util.module_from_spec(spec)
spec.loader.exec_module(updater)


class UpdaterTests(unittest.TestCase):
    def test_schedules_partition_the_full_inventory(self):
        daily = set(updater.scheduled_tools("daily"))
        rest = set(updater.scheduled_tools("rest"))
        self.assertEqual(daily, {"copilot", "gh", "codex", "claude", "opencode", "pi"})
        self.assertFalse(daily & rest)
        self.assertEqual(daily | rest, set(updater.TOOLS))
        self.assertEqual(updater.scheduled_tools("daily", remote=True), ())
        self.assertEqual(set(updater.scheduled_tools("rest", remote=True)), set(updater.TOOLS))

    def test_selects_exact_stable_asset(self):
        release = '{"tag_name":"v1.2.3","draft":false,"prerelease":false,"assets":[' \
                  '{"name":"gh_1.2.3_linux_amd64.tar.gz"},' \
                  '{"name":"gh_1.2.3_linux_arm64.tar.gz"}]}'
        with patch.object(updater, "capture", return_value=release):
            self.assertEqual(updater.release("gh")[1]["name"], "gh_1.2.3_linux_amd64.tar.gz")
        with patch.object(updater, "capture", return_value=release.replace("1.2.3", "1.2.3-rc.1")):
            with self.assertRaisesRegex(ValueError, "stable release"):
                updater.release("gh")

    def test_selects_codex_native_asset_under_rust_release_tag(self):
        release = '{"tag_name":"rust-v1.2.3","draft":false,"prerelease":false,"assets":[' \
                  '{"name":"codex-x86_64-unknown-linux-musl.tar.gz"},' \
                  '{"name":"codex-package-x86_64-unknown-linux-musl.tar.gz"}]}'
        with patch.object(updater, "capture", return_value=release):
            tag, asset = updater.release("codex")
        self.assertEqual(tag, "1.2.3")
        self.assertEqual(asset["name"], "codex-x86_64-unknown-linux-musl.tar.gz")

    def test_selects_glibc_opencode_v2_asset(self):
        release = '{"tag_name":"v2.5.1","draft":false,"prerelease":false,"assets":[' \
                  '{"name":"opencode-linux-x64.tar.gz"},' \
                  '{"name":"opencode-linux-x64-musl.tar.gz"}]}'
        with patch.object(updater, "capture", return_value=release):
            tag, asset = updater.release("opencode")
        self.assertEqual(tag, "2.5.1")
        self.assertEqual(asset["name"], "opencode-linux-x64.tar.gz")

    def test_pi_publish_preserves_runtime_files_for_both_targets(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            local, dest, backup, stage = (root / name for name in ("local", "bin", "backup", "stage"))
            for path in (local, dest, backup, stage):
                path.mkdir()
            archive = stage / "pi"
            files = {
                "pi/pi": (b'#!/bin/sh\ncat "$(dirname "$0")/assets/version"\n', 0o755),
                "pi/assets/version": (b"1.10.0\n", 0o644),
            }
            with tarfile.open(archive, "w:gz") as package:
                for name, (content, mode) in files.items():
                    entry = tarfile.TarInfo(name)
                    entry.size, entry.mode = len(content), mode
                    package.addfile(entry, io.BytesIO(content))
            updater.replace_local("pi", archive, local / "pi", backup)
            self.assertEqual(updater.probe(local / "pi", "pi"), updater.version("1.10.0"))

            digest = hashlib.sha256(archive.read_bytes()).hexdigest()
            result = subprocess.run(
                ["sh", "-s", "--", dest, backup, stage, "pi", "missing", "-", digest],
                input="expected_mount=/test-volume; findmnt() { echo /test-volume; }\n" + updater.REMOTE_PUBLISH,
                text=True, capture_output=True, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(updater.probe(dest / "pi", "pi"), updater.version("1.10.0"))

    def test_codex_standalone_launcher_updates_through_its_owner(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            path = home / "codex"
            standalone = home / ".codex/packages/standalone/current/bin/codex"
            standalone.parent.mkdir(parents=True)
            standalone.touch()
            path.symlink_to(standalone)
            with patch.object(updater, "HOME", home), patch.object(updater, "LOCAL", home):
                with patch.dict(updater.os.environ, {"CODEX_HOME": str(home / ".codex")}):
                    self.assertEqual(updater.local_install("codex"), ("codex-standalone", path, None))
            with patch.object(updater.subprocess, "run") as run:
                with patch.object(updater, "local_version", return_value=updater.version("1.2.3")):
                    updater.managed_update("codex", "1.2.3", "codex-standalone", path, None)
            run.assert_called_once_with([path, "update"], check=True, timeout=600)

    def test_explicit_missing_is_distinct_from_failed_probe(self):
        latest = updater.version("1.2.3")
        self.assertTrue(updater.needs_update(None, latest, missing=True))
        self.assertTrue(updater.needs_update(updater.version("1.1.0"), latest))
        self.assertTrue(updater.needs_update(updater.version("1.2.3-rc.2"), latest))
        self.assertFalse(updater.needs_update(updater.version("GitHub Copilot CLI 1.2.3."), latest))
        self.assertFalse(updater.needs_update(updater.version("1.3.0"), latest))
        with self.assertRaisesRegex(ValueError, "could not be determined"):
            updater.needs_update(None, latest)

    def test_remote_inventory_rejects_missing_or_duplicate_entries(self):
        row = "DOT_BIN\tgh\tmissing\t-\t-\n"
        self.assertEqual(updater.parse_inventory("banner\n" + row, ["gh"])["gh"][0], "missing")
        with self.assertRaisesRegex(ValueError, "incomplete"):
            updater.parse_inventory(row, ["gh", "xyz"])
        with self.assertRaisesRegex(ValueError, "invalid"):
            updater.parse_inventory(row * 2, ["gh"])

    def test_bad_release_digest_blocks_install(self):
        asset = {
            "browser_download_url": "https://github.com/herdrdev/herdr/releases/download/v1.2.3/herdr-linux-x86_64",
            "digest": "sha256:" + hashlib.sha256(b"expected download").hexdigest(),
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)

            def download(args, **kwargs):
                args[args.index("--output") + 1].write_bytes(b"corrupted download")

            with patch.object(updater.subprocess, "run", side_effect=download):
                with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                    updater.fetch("herdr", "1.2.3", asset, path)
            self.assertFalse((path / "herdr").exists())

    def test_scp_failure_never_publishes(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "gh"
            source.write_bytes(b"staged")
            failure = subprocess.CalledProcessError(1, ["scp"])
            with patch.object(updater.subprocess, "run", side_effect=failure):
                with patch.object(updater, "remote") as remote:
                    with self.assertRaises(subprocess.CalledProcessError):
                        updater.publish("vm", "/stage", "gh", source, ("missing", "-", None))
                    remote.assert_not_called()

    def test_vm_publish_checks_mount_races_and_staged_digest_before_replacing(self):
        with tempfile.TemporaryDirectory() as directory:
            dest, backup, stage = (Path(directory) / name for name in ("bin", "old", "stage"))
            for path in (dest, backup, stage):
                path.mkdir()
            live, incoming = dest / "gh", stage / "gh"
            original, updated = b"old binary", b"#!/bin/sh\necho 'gh version 2.0.0'\n"
            live.write_bytes(original)
            incoming.write_bytes(updated)

            def publish(old_digest, new_digest, mount="/test-volume"):
                return subprocess.run(
                    ["sh", "-s", "--", dest, backup, stage, "gh", "present", old_digest, new_digest],
                    input=f"expected_mount=/test-volume; findmnt() {{ echo {mount}; }}\n" + updater.REMOTE_PUBLISH,
                    text=True, capture_output=True, check=False,
                ).returncode

            old_digest = hashlib.sha256(original).hexdigest()
            new_digest = hashlib.sha256(updated).hexdigest()
            self.assertNotEqual(publish(old_digest, new_digest, "/"), 0)
            lock = backup / ".dot-wsl-cli-update.lock"
            lock.symlink_to(live)
            self.assertEqual(publish(old_digest, new_digest), 7)
            lock.unlink()
            self.assertEqual(publish("wrong", new_digest), 3)
            self.assertEqual(publish(old_digest, "wrong"), 4)
            self.assertEqual(live.read_bytes(), original)
            self.assertEqual(list(backup.glob("gh.*")), [])
            self.assertEqual(publish(old_digest, new_digest), 0)
            self.assertEqual(live.read_bytes(), updated)
            self.assertFalse(incoming.exists())
            self.assertEqual([path.read_bytes() for path in backup.glob("gh.*")], [original])
