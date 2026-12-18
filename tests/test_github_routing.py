"""Verify GitHub routing without any real credentials."""
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

loader = SourceFileLoader("routing", str(Path(__file__).resolve().parents[1] / "scripts/github-routing"))
routing = module_from_spec(spec_from_loader(loader.name, loader))
loader.exec_module(routing)


class RoutingTests(unittest.TestCase):
    def test_owner(self):
        for url in ["Org/Repo", "https://github.com/Org/repo.git", "git@github.com:Org/repo"]:
            self.assertEqual(routing.owner_of(url), "org")
        for url in ["https://example.org/Org/repo", "https://github.com.evil/Org/repo", "../repo/invalid"]:
            self.assertIsNone(routing.owner_of(url))

    def test_explicit_repository(self):
        for args in (["pr", "list", "-R", "Org/Repo"], ["api", "/repos/Org/Repo/branches"],
                     ["repo", "clone", "Org/Repo"]):
            self.assertEqual(routing.requested_repo(args), "Org/Repo")
        self.assertIsNone(routing.requested_repo(["auth", "status"]))

    def test_wrong_identity_and_missing_login_fail_closed(self):
        def ok(text):
            return subprocess.CompletedProcess([], 0, text)
        with patch.object(routing, "capture", side_effect=[ok("fixture"), ok("other")]):
            with self.assertRaisesRegex(RuntimeError, "verify"):
                routing.account_env("expected")
        with patch.object(routing, "capture", return_value=ok("")):
            with self.assertRaisesRegex(RuntimeError, "Missing"):
                routing.account_env("expected")
