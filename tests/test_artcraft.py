import json
from pathlib import Path
import runpy
import unittest

ROOT = Path(__file__).resolve().parents[1]


class CraftPackages(unittest.TestCase):
    def test_personal_kubuntu_defaults_and_release_selection(self):
        profile = runpy.run_path(str(ROOT / "bin/dotfiles"))["load_profile"]
        packages = json.loads((ROOT / "packages/external-deb.yml").read_text())["packages"]
        names = """photocraft vectorcraft filmcraft lightcraft pdfcraft effectcraft anicraft
                   designcraft figcraft texturecraft materialcraft soundcraft wordcraft
                   deckcraft cadcraft stencilcraft gridcraft craft-anything solidcraft artcraft-launcher""".split()
        for target in ("kubuntu-desktop", "kubuntu-laptop"):
            selected = profile(target)["packages"]["deb"]
            for name in names:
                self.assertEqual(selected.count(name), 1, (target, name))
        for name in names:
            source = {"solidcraft": "tangency-labs/solidcraft",
                      "artcraft-launcher": "storytold/craft-launcher"}.get(name, "storytold/" + name)
            self.assertEqual(packages[name]["source"], source)
            pattern = packages[name]["asset_regex"]
            self.assertRegex(f"{name}-0.25.0-linux-x86_64.deb", pattern)
            self.assertNotRegex(f"{name}-0.25.0-linux-aarch64.deb", pattern)
            self.assertNotRegex(f"{name}-linux-x86_64.deb", pattern)
            self.assertNotRegex(f"{name}-0.25.0-linux-x86_64.deb.asc", pattern)
