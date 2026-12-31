"""Tests for explicit GitHub release update checks and installation."""
import hashlib
import unittest
import urllib.error
from unittest.mock import Mock, patch

from disk_view import updater


class ReleaseVersionTests(unittest.TestCase):
    def test_semantic_versions_are_compared_numerically(self):
        self.assertGreater(updater._version_key("0.10.0"), updater._version_key("0.9.9"))
        self.assertEqual(updater._version_key("v1.2.3"), (1, 2, 3))

    def test_interrupted_release_download_fails_closed(self):
        with patch(
            "disk_view.updater.urllib.request.urlopen",
            side_effect=urllib.error.URLError("connection reset"),
        ):
            with self.assertRaisesRegex(updater.UpdateError, "Could not retrieve release data"):
                updater._read_url(
                    "https://github.com/zharia/disk_view/releases/download/v0.4.1/SHA256SUMS",
                    limit=1024,
                )

    def test_missing_release_is_reported_clearly(self):
        error = __import__("urllib.error", fromlist=["HTTPError"]).HTTPError(
            updater.LATEST_RELEASE_URL, 404, "Not Found", None, None
        )
        with patch("disk_view.updater.urllib.request.urlopen", side_effect=error):
            with self.assertRaisesRegex(updater.UpdateError, "No published stable release exists yet"):
                updater.fetch_latest_release()

    def test_latest_release_redirect_is_parsed(self):
        class Response:
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return None
            def geturl(self):
                return "https://github.com/zharia/disk_view/releases/tag/v0.4.1"
        with patch("disk_view.updater.urllib.request.urlopen", return_value=Response()):
            self.assertEqual(updater._latest_release_tag(), "v0.4.1")

    def test_latest_release_uses_manifest_for_wheel_selection(self):
        wheel_name = "disk_view-0.4.1-py3-none-any.whl"
        manifest = f"{'a' * 64}  {wheel_name}\n".encode()
        read_url = Mock(return_value=manifest)
        release = updater.fetch_latest_release(lambda: "v0.4.1", read_url=read_url)
        self.assertEqual(release.version, "0.4.1")
        self.assertEqual(release.wheel_name, wheel_name)
        self.assertEqual(
            release.wheel_url,
            "https://github.com/zharia/disk_view/releases/download/v0.4.1/" + wheel_name,
        )
        read_url.assert_called_once_with(release.checksums_url, limit=updater.MAX_CHECKSUM_BYTES)

    def test_non_semantic_release_versions_are_rejected(self):
        with self.assertRaises(updater.UpdateError):
            updater._version_key("latest")

    def test_checksum_manifest_requires_exact_asset_name(self):
        digest = "a" * 64
        self.assertEqual(
            updater._expected_checksum(f"{digest}  disk_view-1.2.3-py3-none-any.whl\n".encode(), "disk_view-1.2.3-py3-none-any.whl"),
            digest,
        )
        with self.assertRaises(updater.UpdateError):
            updater._expected_checksum(f"{digest}  other.whl\n".encode(), "disk_view.whl")


class ReleaseInstallTests(unittest.TestCase):
    def setUp(self):
        self.release = updater.Release(
            version="0.4.0",
            tag="v0.4.0",
            wheel_name="disk_view-0.4.0-py3-none-any.whl",
            wheel_url="https://github.com/zharia/disk_view/releases/download/v0.4.0/disk_view-0.4.0-py3-none-any.whl",
            checksums_url="https://github.com/zharia/disk_view/releases/download/v0.4.0/SHA256SUMS",
        )

    def test_up_to_date_install_does_not_download_or_run_pip(self):
        runner = Mock()
        with patch.object(updater, "check_for_update", return_value=(self.release, False)), patch.object(
            updater, "_read_url"
        ) as read:
            release, installed = updater.install_latest_release("0.4.0", runner=runner)
        self.assertEqual(release, self.release)
        self.assertFalse(installed)
        read.assert_not_called()
        runner.assert_not_called()

    def test_verified_wheel_is_installed_and_temporary_file_removed(self):
        wheel = b"test wheel bytes"
        digest = hashlib.sha256(wheel).hexdigest()
        manifest = f"{digest}  {self.release.wheel_name}\n".encode()
        runner = Mock(return_value=Mock(returncode=0))
        observed_path = []

        def run_and_capture(args, **kwargs):
            observed_path.append(args[-1])
            from pathlib import Path
            candidate = Path(args[-1])
            self.assertTrue(candidate.is_file())
            self.assertEqual(candidate.name, self.release.wheel_name)
            return Mock(returncode=0)

        with patch.object(updater, "check_for_update", return_value=(self.release, True)), patch.object(
            updater, "_read_url", side_effect=[manifest, wheel]
        ):
            release, installed = updater.install_latest_release("0.3.0", runner=run_and_capture)
        self.assertEqual(release, self.release)
        self.assertTrue(installed)
        runner.assert_not_called()
        self.assertEqual(len(observed_path), 1)
        self.assertFalse(__import__("pathlib").Path(observed_path[0]).exists())

    def test_checksum_mismatch_prevents_installation(self):
        wheel = b"tampered wheel"
        manifest = f"{'0' * 64}  {self.release.wheel_name}\n".encode()
        runner = Mock()
        with patch.object(updater, "check_for_update", return_value=(self.release, True)), patch.object(
            updater, "_read_url", side_effect=[manifest, wheel]
        ):
            with self.assertRaisesRegex(updater.UpdateError, "Checksum verification failed"):
                updater.install_latest_release("0.3.0", runner=runner)
        runner.assert_not_called()

    def test_pep668_system_python_is_rejected_before_download_or_pip(self):
        with patch.object(updater, "check_for_update", return_value=(self.release, True)), patch.object(
            updater, "_is_externally_managed_environment", return_value=True
        ), patch.object(updater, "_read_url") as read:
            with self.assertRaisesRegex(
                updater.UpdateError, "externally managed system Python.*PEP 668"
            ):
                updater.install_latest_release("0.3.0", runner=Mock())
        read.assert_not_called()

    def test_pep668_marker_in_base_interpreter_is_detected(self):
        with patch.object(updater.sys, "prefix", "/usr"), patch.object(
            updater.sys, "base_prefix", "/usr"
        ), patch.object(updater.sysconfig, "get_path", return_value="/usr/lib/python3.13"), patch.object(
            updater.Path, "is_file", return_value=True
        ):
            self.assertTrue(updater._is_externally_managed_environment())

    def test_virtual_environment_is_not_treated_as_pep668_managed(self):
        with patch.object(updater.sys, "prefix", "/venv"), patch.object(
            updater.sys, "base_prefix", "/usr"
        ), patch.object(updater.sysconfig, "get_path", return_value="/usr/lib/python3.13"), patch.object(
            updater.Path, "is_file", return_value=True
        ):
            self.assertFalse(updater._is_externally_managed_environment())

    def test_failed_pip_install_reports_failure(self):
        wheel = b"valid wheel bytes"
        digest = hashlib.sha256(wheel).hexdigest()
        manifest = f"{digest}  {self.release.wheel_name}\n".encode()
        with patch.object(updater, "check_for_update", return_value=(self.release, True)), patch.object(
            updater, "_read_url", side_effect=[manifest, wheel]
        ):
            with self.assertRaisesRegex(updater.UpdateError, "pip could not install"):
                updater.install_latest_release(
                    "0.3.0", runner=Mock(return_value=Mock(returncode=1))
                )


if __name__ == "__main__":
    unittest.main()
