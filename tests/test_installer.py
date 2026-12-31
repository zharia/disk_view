import hashlib
import unittest
from pathlib import Path
from unittest.mock import Mock

from scripts import install_release


class ReleaseInstallerTests(unittest.TestCase):
    def setUp(self):
        self.version = "0.4.1"
        self.tag = "v0.4.1"
        self.wheel_name = "disk_view-0.4.1-py3-none-any.whl"
        self.checksum_url = (
            "https://github.com/zharia/disk_view/releases/download/v0.4.1/SHA256SUMS"
        )
        self.wheel_url = (
            "https://github.com/zharia/disk_view/releases/download/v0.4.1/"
            + self.wheel_name
        )
        self.wheel = b"verified wheel fixture"
        self.digest = hashlib.sha256(self.wheel).hexdigest()
        self.manifest = f"{self.digest}  {self.wheel_name}\n".encode()

    def test_latest_release_uses_stable_tag_redirect(self):
        self.assertEqual(
            install_release.latest_release(lambda: self.tag),
            (self.version, self.tag, self.checksum_url),
        )

    def test_manifest_must_contain_exactly_one_matching_wheel(self):
        with self.assertRaisesRegex(install_release.InstallerError, "exactly one"):
            install_release._wheel_name_from_manifest(
                self.manifest + self.manifest, self.version
            )

    def test_install_uses_pipx_with_canonical_wheel_name_and_cleans_temp_file(self):
        responses = {
            self.checksum_url: self.manifest,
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
            install_release.install_latest(
                read_url=read_url,
                latest_tag=lambda: self.tag,
                which=lambda _: "/usr/bin/pipx",
                runner=runner,
            ),
            self.version,
        )
        self.assertEqual(len(observed), 1)
        self.assertFalse(observed[0].exists())

    def test_checksum_mismatch_prevents_pipx_install(self):
        bad_manifest = (("0" * 64) + "  " + self.wheel_name + "\n").encode()
        responses = {self.checksum_url: bad_manifest, self.wheel_url: self.wheel}
        runner = Mock()
        with self.assertRaisesRegex(install_release.InstallerError, "SHA-256 verification failed"):
            install_release.install_latest(
                read_url=lambda url, **kwargs: responses[url],
                latest_tag=lambda: self.tag,
                which=lambda _: "/usr/bin/pipx",
                runner=runner,
            )
        runner.assert_not_called()

    def test_missing_pipx_fails_before_network_access(self):
        read_url = Mock()
        latest_tag = Mock()
        with self.assertRaisesRegex(install_release.InstallerError, "pipx is required"):
            install_release.install_latest(
                read_url=read_url, latest_tag=latest_tag, which=lambda _: None
            )
        read_url.assert_not_called()
        latest_tag.assert_not_called()

    def test_unsupported_release_tag_is_rejected(self):
        with self.assertRaisesRegex(install_release.InstallerError, "stable version tag"):
            install_release.latest_release(lambda: "v0.4.2rc1")


if __name__ == "__main__":
    unittest.main()
