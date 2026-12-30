import hashlib
import json
import unittest
from pathlib import Path
from unittest.mock import Mock

from scripts import install_release


class ReleaseInstallerTests(unittest.TestCase):
    def setUp(self):
        self.version = "0.4.1"
        self.wheel_name = "disk_view-0.4.1-py3-none-any.whl"
        self.wheel_url = (
            "https://github.com/zharia/disk_view/releases/download/v0.4.1/"
            + self.wheel_name
        )
        self.checksum_url = (
            "https://github.com/zharia/disk_view/releases/download/v0.4.1/SHA256SUMS"
        )
        self.wheel = b"verified wheel fixture"
        self.digest = hashlib.sha256(self.wheel).hexdigest()
        self.payload = {
            "tag_name": "v0.4.1",
            "draft": False,
            "prerelease": False,
            "assets": [
                {"name": self.wheel_name, "browser_download_url": self.wheel_url},
                {"name": "SHA256SUMS", "browser_download_url": self.checksum_url},
            ],
        }

    def test_latest_release_selects_version_matched_wheel_and_checksums(self):
        def read_url(url, *, limit):
            self.assertEqual(url, install_release.LATEST_RELEASE_API)
            return json.dumps(self.payload).encode()
        self.assertEqual(
            install_release.latest_release(read_url),
            (self.version, self.wheel_name, self.wheel_url, self.checksum_url),
        )

    def test_install_uses_pipx_with_canonical_wheel_name_and_cleans_temp_file(self):
        manifest = f"{self.digest}  {self.wheel_name}\n".encode()
        responses = {
            install_release.LATEST_RELEASE_API: json.dumps(self.payload).encode(),
            self.checksum_url: manifest,
            self.wheel_url: self.wheel,
        }
        def read_url(url, *, limit):
            return responses[url]
        observed = []
        def runner(args, **kwargs):
            self.assertEqual(args[:2], ["/usr/bin/pipx", "install"])
            self.assertIn("--force", args)
            path = Path(args[-1])
            self.assertEqual(path.name, self.wheel_name)
            self.assertEqual(path.read_bytes(), self.wheel)
            observed.append(path)
            return Mock(returncode=0)
        self.assertEqual(
            install_release.install_latest(read_url=read_url, which=lambda _: "/usr/bin/pipx", runner=runner),
            self.version,
        )
        self.assertEqual(len(observed), 1)
        self.assertFalse(observed[0].exists())

    def test_checksum_mismatch_prevents_pipx_install(self):
        responses = {
            install_release.LATEST_RELEASE_API: json.dumps(self.payload).encode(),
            self.checksum_url: (("0" * 64) + "  " + self.wheel_name + "\n").encode(),
            self.wheel_url: self.wheel,
        }
        runner = Mock()
        with self.assertRaisesRegex(install_release.InstallerError, "SHA-256 verification failed"):
            install_release.install_latest(
                read_url=lambda url, **kwargs: responses[url],
                which=lambda _: "/usr/bin/pipx",
                runner=runner,
            )
        runner.assert_not_called()

    def test_missing_pipx_fails_before_network_access(self):
        read_url = Mock()
        with self.assertRaisesRegex(install_release.InstallerError, "pipx is required"):
            install_release.install_latest(read_url=read_url, which=lambda _: None)
        read_url.assert_not_called()

    def test_non_github_asset_url_is_rejected(self):
        with self.assertRaisesRegex(install_release.InstallerError, "non-GitHub"):
            install_release._asset_url("https://example.com/file.whl", "wheel")


if __name__ == "__main__":
    unittest.main()
