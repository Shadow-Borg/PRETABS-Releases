"""Synthetic validation tests; never download installers or call GitHub."""

from copy import deepcopy
import unittest

from publish_manifest import manifest


REPO = "example/PRETABS-Releases"


def release(version="0.10.16", date="2026-12-02T15:31:41Z", preview=True):
    tag = f"pretabs-v{version}"
    name = f"PRETABS-Essential-Licensed-{version}-Setup.exe"
    return {"tag_name": tag, "published_at": date, "prerelease": preview, "draft": False,
            "body": "This field must not be published", "assets": [{
                "name": name, "size": 100, "state": "uploaded",
                "browser_download_url": f"https://github.com/{REPO}/releases/download/{tag}/{name}",
                "digest": "sha256:" + "a" * 64, "uploader": {"login": "not-exported"}}]}


class ManifestTests(unittest.TestCase):
    def test_latest_prerelease_is_selected_across_pages_and_drafts_ignored(self):
        older = release("0.10.15", "2026-12-01T10:00:00Z", False)
        latest = release()
        draft = release("0.10.17", "2026-12-03T10:00:00Z")
        draft["draft"] = True
        result = manifest([[latest], [draft, older]], REPO)
        self.assertEqual(result[0]["tag_name"], latest["tag_name"])
        self.assertTrue(result[0]["prerelease"])
        self.assertEqual(set(result[0]), {"tag_name", "published_at", "prerelease", "draft", "assets"})
        self.assertEqual(set(result[0]["assets"][0]), {"name", "size", "state", "browser_download_url", "digest"})

    def test_missing_latest_installer_does_not_fall_back_to_older_release(self):
        latest = release()
        latest["assets"] = []
        with self.assertRaisesRegex(ValueError, "exactly one"):
            manifest([release("0.10.15", "2026-12-01T10:00:00Z"), latest], REPO)

    def test_nonlicensed_or_duplicate_installers_are_rejected(self):
        for change in ("unlicensed", "duplicate"):
            with self.subTest(change=change):
                data = release()
                if change == "unlicensed":
                    data["assets"][0]["name"] = "PRETABS-Essential-0.10.16-Setup.exe"
                else:
                    data["assets"].append(deepcopy(data["assets"][0]))
                with self.assertRaisesRegex(ValueError, "exactly one"):
                    manifest([data], REPO)

    def test_wrong_repository_host_tag_and_query_are_rejected(self):
        original = release()["assets"][0]["browser_download_url"]
        urls = [original.replace("/example/", "/someone-else/"),
                original.replace("github.com", "github.com.evil.example"),
                original.replace("/pretabs-v0.10.16/", "/another-tag/"), original + "?token=bad"]
        for url in urls:
            with self.subTest(url=url):
                data = release()
                data["assets"][0]["browser_download_url"] = url
                with self.assertRaises(ValueError):
                    manifest([data], REPO)

    def test_incomplete_size_state_and_digest_are_rejected(self):
        for field, value in (("size", 0), ("size", True), ("state", "new"), ("digest", "bad")):
            with self.subTest(field=field):
                data = release()
                data["assets"][0][field] = value
                with self.assertRaises(ValueError):
                    manifest([data], REPO)


if __name__ == "__main__":
    unittest.main()
