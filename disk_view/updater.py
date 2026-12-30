"""Secure, explicit self-updates from published GitHub releases."""

from __future__ import annotations

import hashlib
import re
import subprocess
import sys
import sysconfig
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote, urlparse
from typing import Callable

REPOSITORY = "zharia/disk_view"
LATEST_RELEASE_URL = f"https://github.com/{REPOSITORY}/releases/latest"
USER_AGENT = "Disk-View-Updater"
REQUEST_TIMEOUT = 20
MAX_ASSET_BYTES = 128 * 1024 * 1024
MAX_CHECKSUM_BYTES = 1024 * 1024


class UpdateError(RuntimeError):
    """Raised when a release cannot be safely checked or installed."""


@dataclass(frozen=True)
class Release:
    version: str
    tag: str
    wheel_name: str
    wheel_url: str
    checksums_url: str
    published_at: str | None = None


def _version_key(value: str) -> tuple[int, int, int]:
    match = re.fullmatch(r"v?(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", value)
    if not match:
        raise UpdateError(f"Unsupported release version {value!r}; expected MAJOR.MINOR.PATCH.")
    return tuple(int(part) for part in match.groups())


def _read_url(url: str, *, limit: int) -> bytes:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": "application/octet-stream"},
    )
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            data = response.read(limit + 1)
    except urllib.error.HTTPError as exc:
        raise UpdateError(f"Could not retrieve release data: {exc}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise UpdateError(f"Could not retrieve release data: {exc}") from exc
    if len(data) > limit:
        raise UpdateError("Release asset exceeds the permitted download size.")
    return data


def _latest_release_tag() -> str:
    """Resolve GitHub's latest-stable redirect without consuming API rate limits."""
    request = urllib.request.Request(
        LATEST_RELEASE_URL,
        headers={"User-Agent": USER_AGENT},
    )
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            final_url = response.geturl()
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise UpdateError(
                f"No published stable release exists yet for {REPOSITORY}."
            ) from exc
        raise UpdateError(f"Could not resolve the latest GitHub release: {exc}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise UpdateError(f"Could not resolve the latest GitHub release: {exc}") from exc
    parsed = urlparse(final_url)
    if parsed.scheme != "https" or parsed.hostname != "github.com":
        raise UpdateError("GitHub latest-release redirect left github.com.")
    path = parsed.path.rstrip("/")
    prefix = f"/{REPOSITORY}/releases/tag/"
    if not path.startswith(prefix):
        raise UpdateError("GitHub did not redirect to a stable release tag.")
    return unquote(path[len(prefix):])


def _wheel_name_from_manifest(manifest: bytes, version: str) -> str:
    try:
        content = manifest.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise UpdateError("The release checksum manifest is not valid UTF-8.") from exc
    prefix = f"disk_view-{version}-"
    wheels = []
    for line in content.splitlines():
        match = re.fullmatch(r"([0-9a-fA-F]{64})\s+\*?(.+)", line.strip())
        if match and match.group(2).startswith(prefix) and match.group(2).endswith(".whl"):
            wheels.append(match.group(2))
    if len(wheels) != 1:
        raise UpdateError(
            f"Expected exactly one version-matched wheel in SHA256SUMS; found {len(wheels)}."
        )
    return wheels[0]


def fetch_latest_release(
    latest_tag: Callable[[], str] = _latest_release_tag,
    *,
    read_url: Callable[..., bytes] = _read_url,
) -> Release:
    """Fetch the latest stable tag and validate its wheel/checksum assets."""
    tag = latest_tag()
    if not isinstance(tag, str) or not re.fullmatch(
        r"v(0|[1-9][0-9]*)\\.(0|[1-9][0-9]*)\\.(0|[1-9][0-9]*)", tag
    ):
        raise UpdateError("The latest release tag must use the vMAJOR.MINOR.PATCH form.")
    release_version = tag[1:]
    _version_key(release_version)
    checksums_url = (
        f"https://github.com/{REPOSITORY}/releases/download/{tag}/SHA256SUMS"
    )
    manifest = read_url(checksums_url, limit=MAX_CHECKSUM_BYTES)
    wheel_name = _wheel_name_from_manifest(manifest, release_version)
    wheel_url = (
        f"https://github.com/{REPOSITORY}/releases/download/{tag}/{wheel_name}"
    )
    return Release(
        version=release_version,
        tag=tag,
        wheel_name=wheel_name,
        wheel_url=wheel_url,
        checksums_url=checksums_url,
    )


def check_for_update(installed_version: str) -> tuple[Release, bool]:
    release = fetch_latest_release()
    return release, _version_key(release.version) > _version_key(installed_version)


def _expected_checksum(manifest: bytes, filename: str) -> str:
    try:
        text = manifest.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise UpdateError("The release checksum manifest is not valid UTF-8.") from exc
    for line in text.splitlines():
        match = re.fullmatch(r"([0-9a-fA-F]{64})\s+\*?(.+)", line.strip())
        if match and match.group(2) == filename:
            return match.group(1).lower()
    raise UpdateError(f"SHA256SUMS does not contain an entry for {filename}.")


def _is_externally_managed_environment() -> bool:
    """Return whether pip would be blocked by PEP 668 in this interpreter."""
    # PEP 668 applies to the base interpreter. Virtual environments (including
    # pipx environments) are intentionally writable and remain supported.
    if sys.prefix != sys.base_prefix:
        return False
    stdlib = Path(sysconfig.get_path("stdlib"))
    return (stdlib / "EXTERNALLY-MANAGED").is_file()


def install_latest_release(
    installed_version: str,
    *,
    runner: Callable[..., subprocess.CompletedProcess] = subprocess.run,
) -> tuple[Release, bool]:
    """Download, verify and install the latest wheel into this Python environment."""
    release, available = check_for_update(installed_version)
    if not available:
        return release, False

    if _is_externally_managed_environment():
        raise UpdateError(
            "This installation runs from an externally managed system Python (PEP 668), "
            "so Disk View cannot update itself with pip. Install Disk View in an isolated "
            "environment with pipx, then manage upgrades with pipx; alternatively use "
            "the package manager that installed it. No files were changed."
        )

    manifest = _read_url(release.checksums_url, limit=MAX_CHECKSUM_BYTES)
    expected = _expected_checksum(manifest, release.wheel_name)
    wheel_data = _read_url(release.wheel_url, limit=MAX_ASSET_BYTES)
    actual = hashlib.sha256(wheel_data).hexdigest()
    if actual != expected:
        raise UpdateError(
            f"Checksum verification failed for {release.wheel_name}; nothing was installed."
        )

    with tempfile.TemporaryDirectory(prefix="disk-view-update-") as temporary_dir:
        # pip validates wheel filenames against the wheel naming convention;
        # a generic temporary basename is not a valid wheel even with a .whl suffix.
        temporary_path = Path(temporary_dir) / release.wheel_name
        temporary_path.write_bytes(wheel_data)
        result = runner(
            [
                sys.executable, "-m", "pip", "install", "--upgrade",
                "--force-reinstall", str(temporary_path),
            ],
            check=False,
        )
        if result.returncode != 0:
            raise UpdateError(
                "The verified release was downloaded, but pip could not install it. "
                "Check the environment's package permissions and pip output."
            )
    return release, True
