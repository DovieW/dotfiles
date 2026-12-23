import runpy
import unittest
from pathlib import Path

resolve = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/stable-asset"))["resolve"]


class StableAssetTests(unittest.TestCase):
    def test_only_verified_stable_assets(self):
        asset = {
            "name": "uosc.zip",
            "digest": "sha256:" + "a" * 64,
            "browser_download_url": "https://github.com/tomasklaen/uosc/releases/download/1.2.3/uosc.zip",
        }
        data = dict(tag_name="1.2.3", prerelease=False, draft=False, assets=[asset])
        self.assertEqual(resolve("uosc", data), ("1.2.3", "a" * 64))
        for override in (
            dict(prerelease=True),
            dict(draft=True),
            dict(tag_name="../bad"),
            dict(assets=[dict(asset, digest=None)]),
            dict(assets=[dict(asset, browser_download_url="https://example.org")]),
        ):
            with self.assertRaises(ValueError):
                resolve("uosc", {**data, **override})
