import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import tarfile
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / 'bin/dotfiles'
RELEASE = ROOT / 'scripts/desktop-mods-release'


class BoundaryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.env = dict(HOME=tmp.name, DOTFILES_TESTING="1", PATH="/usr/bin:/bin")
        self.bin = self.home / '.local/bin'
        self.bin.mkdir(parents=True)

    def test_shell_alias_is_interactive_and_does_not_replace_graphviz(self):
        with mock.patch.dict(os.environ, self.env):
            link = runpy.run_path(str(CLI))['link_provisioner']
            legacy = self.bin / "dot"
            legacy.symlink_to(ROOT / "bin/dot")
            self.assertEqual(link(), 2)
            self.assertFalse(legacy.is_symlink())
            self.assertEqual((self.bin / 'dotfiles').resolve(), CLI)
            self.assertEqual(link(), 0)
            legacy.symlink_to("/usr/bin/dot")
            self.assertEqual(link(), 0)
            self.assertTrue(legacy.is_symlink())
            self.assertIn("alias dot=dotfiles", (ROOT / "config/shell/common.sh").read_text())
        flags = ["profiles", "--json"]
        for path in [CLI, ROOT / "bin/dot", self.bin / "dotfiles"]:
            listing = json.loads(subprocess.check_output([path, *flags], env=self.env))
            self.assertIn("kubuntu-desktop", listing)
        packages = json.loads(subprocess.check_output([CLI, "packages", "--profile", "kubuntu-laptop"], env=self.env))
        self.assertIn("apt", packages)

    def test_bootstrap_without_gh_or_mods_and_ai_handoff(self):
        for name in ("install-luna-ocr", "install-safe-keystroke-paste"):
            status = json.loads(subprocess.check_output([ROOT / "scripts" / name, "--ensure"], env=self.env))
            self.assertIsNone(status["installed"])
        args = [CLI, "mods", "status"]
        self.assertIsNone(json.loads(subprocess.check_output(args, env=self.env))["installed"])
        self.assertFalse((self.home / ".local/lib/desktop-mods").exists())
        args = [CLI, "ai", "status", "--json"]
        result = subprocess.run(args, env=self.env, capture_output=True)
        self.assertIn(result.returncode, [69, 126])
        if not os.geteuid():
            return
        app = self.home / ".local/lib/desktop-mods/current/mods"
        app.parent.mkdir(parents=True)
        app.write_text("#!/bin/sh\nprintf '%s\\n' \"$@\"\n")
        app.chmod(0o755)
        self.assertEqual(subprocess.check_output(args, env=self.env).splitlines(),
                         [b"_ai", b"status", b"--json"])
        for name in ["capture-flameshot", "dot-paste-image-path", "instant-wifi-connect",
                     "nomachine-display", "dot-traffic", "krdp-scale", "dot-charge-ui"]:
            result = subprocess.check_output([ROOT / "scripts" / name, "a b"], env=self.env)
            self.assertEqual(result.splitlines(), [b"_linux", name.encode(), b"a b"])

    def test_no_machine_hooks_never_block_a_login(self):
        script = self.bin / "nomachine-display-connect"
        script.symlink_to(ROOT / "scripts/nomachine-display")
        subprocess.run([script, "session"], check=True, env=self.env)


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.api = runpy.run_path(str(RELEASE))
        self.commit = "ab" * 20
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.current = self.path / "current"

    def patch_api(self, **kwargs):
        self.enterContext(mock.patch.dict(self.api["run"].__globals__, SELECTED=self.current, **kwargs))

    def test_private_stable_tags_only(self):
        def api(path):
            if not path:
                return {"visibility": "private", "id": 1494507628, "owner": {"login": "DovieW"}}
            if path.startswith("/commits/"):
                self.assertEqual(path, "/commits/desktop-v1.10.0")
                return {"sha": self.commit}
            return [dict(tag_name=tag, draft=draft, prerelease=pre, assets=[])
                    for tag, draft, pre in [
                        ("browser-v3.0.0", False, False), ("desktop-v2.0.0", True, False),
                        ("desktop-v3.0.0", False, True), ("desktop-v2.0.0-rc.1", False, False),
                        ("desktop-v1.9.9", False, False), ("desktop-v1.10.0", False, False)]]
        self.patch_api(api=api)
        self.assertEqual(self.api["published"]()[:2], ("1.10.0", self.commit))
        for identity in [{"id": 1}, {"owner": {"login": "someone-else"}}, {"visibility": "public"}]:
            self.patch_api(api=lambda path: {**api(""), **identity})
            with self.assertRaisesRegex(ValueError, "repository"):
                self.api["published"]()
        self.patch_api(api=lambda path: {"visibility": "public"})
        with self.assertRaisesRegex(ValueError, "repository"):
            self.api["published"]()

    def test_release_digest_and_checksum(self):
        name, sums = self.api["NAME"], self.api["SUMS"]
        archive = b"test package"
        def digest(data):
            return hashlib.sha256(data).hexdigest()
        for i, invalid in enumerate(("digest", "sha256", None)):
            directory = self.path / str(i)
            directory.mkdir()
            data = {1: archive, 2: (digest(archive if invalid != "sha256" else b"other") + "  " + name).encode()}
            assets = [{"name": n, "id": key, "state": "uploaded", "digest": "sha256:" + digest(data[key])}
                      for key, n in [(1, name), (2, sums)]]
            if invalid == "digest":
                data[1] = b"tampered"
            self.patch_api(api=lambda url, out: out.write(data[int(url.rsplit("/", 1)[1])]))
            if invalid:
                with self.assertRaises(ValueError):
                    self.api["download"](directory, assets)
            else:
                self.assertEqual(self.api["download"](directory, assets).read_bytes(), archive)

    def test_palette_starts_only_with_explicit_desktop_activation(self):
        args = argparse.Namespace(
            action="install", archive=None, version=None, revision=None, sha256=None,
            wsl_companion=False, migrate_browser=True, enable_palette=True, dry_run=True,
        )
        package = self.path / "package"
        invoke = mock.Mock(return_value={"verified": True, "selected": True, "revision": self.commit})
        self.patch_api(published=lambda: ("1.0.0", self.commit, []), download=lambda *_: None,
                       package=lambda *_: package, invoke=invoke, audit=lambda: {})
        with mock.patch("os.geteuid", return_value=1000), mock.patch("platform.machine", return_value="x86_64"):
            self.api["run"](args)
            invoke.assert_not_called()
            args.dry_run = False
            self.api["run"](args)
            invoke.assert_any_call(package, "--migrate-browser", "--enable-palette")
            invoke.reset_mock()
            args.enable_palette = False
            args.migrate_browser = False
            self.api["run"](args)
            self.assertEqual(invoke.call_args_list, [
                mock.call(package, "--verify"), mock.call(package), mock.call(self.current, "--check"),
            ])
        for flags in (["check"], ["install", "--wsl-companion"]):
            result = subprocess.run([RELEASE, *flags, "--enable-palette"], capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn(b"requires a desktop installation", result.stderr)

    def test_paused_service_check_cannot_restart_or_fetch(self):
        self.current.mkdir()
        (self.current / "release.json").write_text('{"version":"1.2.3"}')
        invoke = mock.Mock(return_value={"verified": True})
        self.patch_api(api=mock.Mock(side_effect=AssertionError), invoke=invoke,
                       audit=lambda: {"unavailable": True})
        status = self.api["run"](argparse.Namespace(action="check"))
        invoke.assert_called_once_with(self.current, "--check")
        self.assertTrue(status["process_audit"]["unavailable"])

    def test_mismatched_commit_and_traversal_cannot_run_installer(self):
        for case in ("commit", "traversal"):
            folder = self.path / case
            folder.mkdir()
            pkg = folder / "release.tar.gz"
            with tarfile.open(pkg, "w:gz") as archive:
                name = "release.json" if case == "commit" else "../unsafe"
                contents = json.dumps({"revision": "c"*40, "version": "0.2.0",
                                       "platform": "kde-linux-x64"}).encode()
                info = tarfile.TarInfo(name)
                info.size = len(contents)
                archive.addfile(info, io.BytesIO(contents))
            with self.assertRaises((tarfile.TarError, ValueError)):
                self.api["package"](folder, pkg, "0.2.0", self.commit)
            self.assertFalse((folder / "unsafe").exists())
